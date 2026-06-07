"""
核心自动化引擎
整合设备管理和图像识别，提供统一的自动化操作接口
"""
import os
import time
import threading
from typing import Callable, List, Optional, Tuple
from datetime import datetime
import yaml
from loguru import logger

from .device import DeviceManager
from .image_finder import ImageFinder


class SanguoAutomator:
    """三国：冰河时代 自动化引擎"""

    def __init__(self, config_path: str = "config/settings.yaml"):
        """
        初始化自动化引擎

        Args:
            config_path: 配置文件路径
        """
        self.config = self._load_config(config_path)
        self.device: Optional[DeviceManager] = None
        self.finder: Optional[ImageFinder] = None
        self._running = False
        self._paused = False
        self._thread = None
        self._tasks: List[dict] = []

        # 加载配置
        self._setup_logging()
        self._setup_device()
        self._setup_finder()

    def _load_config(self, path: str) -> dict:
        """加载YAML配置"""
        if not os.path.exists(path):
            logger.warning(f"配置文件不存在: {path}, 使用默认配置")
            return {}

        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def _setup_logging(self):
        """设置日志"""
        log_config = self.config.get("global", {})
        log_dir = log_config.get("log_dir", "./logs")
        log_level = log_config.get("log_level", "INFO")

        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, f"sanguo_{datetime.now():%Y%m%d}.log")

        logger.add(log_file, level=log_level, rotation="10 MB",
                   retention="7 days", encoding="utf-8")

    def _setup_device(self):
        """初始化设备连接"""
        device_config = self.config.get("device", {})
        platform = device_config.get("platform", "windows")

        if platform == "android":
            device_uri = device_config.get("android_serial", "")
            if device_uri:
                device_uri = f"Android://127.0.0.1:5037/{device_uri}"
            else:
                device_uri = "Android:///"
        else:
            device_uri = device_config.get("window_title", "")

        self.device = DeviceManager(platform=platform, device_uri=device_uri)

    def _setup_finder(self):
        """初始化图像识别器"""
        global_config = self.config.get("global", {})
        image_dir = global_config.get("screenshot_dir", "./images")
        self.finder = ImageFinder(image_dir=image_dir)

    def connect(self) -> bool:
        """连接设备并检测游戏窗口"""
        if not self.device.connect():
            return False
        # 激活游戏窗口
        self.ensure_game_foreground()
        return True

    def disconnect(self):
        """断开设备"""
        self.device.disconnect()

    def ensure_game_foreground(self) -> bool:
        """
        确保游戏窗口在前台。
        连接后调用一次，之后每次任务前也会调用。
        """
        if not self.device.is_game_window_alive():
            logger.warning("游戏窗口可能已关闭，尝试重新检测...")
            found, info = self.device.check_game_window()
            if not found:
                logger.error(f"游戏窗口检测失败: {info}")
                return False
        return self.device.activate_game_window()

    def is_game_ready(self) -> bool:
        """检查游戏是否就绪（窗口存在且响应）"""
        return self.device.is_game_window_alive()

    # ========== 基础操作 ==========

    def click(self, x: int, y: int, times: int = 1):
        """点击坐标"""
        self.device.click(x, y, times)

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration: float = 0.5):
        """
        鼠标左键点住从起点滑动到终点 (拖拽/滑动)

        Args:
            x1, y1: 起点坐标
            x2, y2: 终点坐标
            duration: 滑动持续时间(秒), 默认 0.5
        """
        self.device.swipe(x1, y1, x2, y2, duration=duration)
        logger.debug(f"滑动: ({x1},{y1}) -> ({x2},{y2}), {duration}s")

    def execute_steps(self, steps: List[dict],
                      swipe_duration: float = 0.5):
        """
        通用步骤执行器 — 按操作序列依次执行点击和滑动。

        每个 step 为 dict:
          {"type": "click", "pos": [x, y], "name": "步骤名", "delay_ms": 1000}
          {"type": "swipe", "start": [x1,y1], "end": [x2,y2], "name": "步骤名", "delay_ms": 1000}

        每个步骤执行后等待 delay_ms 毫秒再执行下一步。
        最后一步的延迟不生效 (因为没有下一步)。

        Args:
            steps:         操作序列 (含每步 delay_ms)
            swipe_duration: 滑动持续时间(秒)
        """
        if not self.device.is_game_window_alive():
            logger.warning("游戏窗口可能已关闭，尝试恢复...")
            self.ensure_game_foreground()

        total = len(steps)
        for i, step in enumerate(steps):
            if not self._running:
                break
            while self._paused:
                time.sleep(0.1)

            name = step.get("name", "?")
            stype = step["type"]

            if stype == "click":
                x, y = step["pos"]
                logger.info(f"  {name} ✓")
                self.device.click(x, y)

            elif stype == "swipe":
                x1, y1 = step["start"]
                x2, y2 = step["end"]
                logger.info(f"  {name} ✓")
                self.device.swipe(x1, y1, x2, y2, duration=swipe_duration)

            else:
                logger.warning(f"  {name} 未知操作，跳过")
                continue

            # 最后一步不需要延迟
            if i < total - 1:
                delay_ms = step.get("delay_ms", 1000)
                time.sleep(delay_ms / 1000.0)

        logger.info(f"  本轮 {total} 个步骤全部完成")

    def click_positions(self, positions: List[Tuple[int, int]],
                        interval: float = 2.0):
        """
        依次点击多个位置 (默认间隔 2 秒，匹配 AHK 原版)

        Args:
            positions: 坐标列表 [(x, y), ...]
            interval: 点击间隔(秒)，默认 2.0
        """
        if not positions:
            return
        # 点击前快速确认游戏窗口还在
        if not self.device.is_game_window_alive():
            logger.warning("游戏窗口可能已关闭，尝试恢复...")
            self.ensure_game_foreground()
        for x, y in positions:
            if not self._running:
                break
            while self._paused:
                time.sleep(0.1)
            self.device.click(x, y)
            time.sleep(interval)
        logger.info(f"序列点击完成: {len(positions)} 个位置")

    def click_position(self, positions: List[Tuple[int, int]],
                       interval: float = 0.5):
        """点击位置的别名"""
        self.click_positions(positions, interval)

    def wait(self, seconds: float):
        """等待"""
        self.device.wait(seconds)

    def screenshot(self, filename: Optional[str] = None) -> str:
        """截图"""
        return self.device.screenshot(filename)

    # ========== 任务框架 ==========

    def register_task(self, name: str, func: Callable, config: dict):
        """
        注册一个任务

        Args:
            name: 任务名称
            func: 任务函数
            config: 任务配置
        """
        self._tasks.append({
            "name": name,
            "func": func,
            "config": config
        })
        logger.info(f"已注册任务: {name}")

    def run_all_tasks(self):
        """运行所有已注册的任务 (顺序执行一轮)"""
        for task in self._tasks:
            if not self._running:
                break
            cfg = task["config"]
            if not cfg.get("enabled", True):
                continue

            logger.info(f"开始执行任务: {task['name']}")
            try:
                task["func"](self, cfg)
            except Exception as e:
                logger.error(f"任务 {task['name']} 执行失败: {e}")
            logger.info(f"任务完成: {task['name']}")

    def run_task_loop(self, name: str, func: Callable, config: dict):
        """
        循环执行单个任务

        Args:
            name: 任务名称
            func: 任务函数
            config: 任务配置 (需包含 interval 和 rounds)
        """
        rounds = config.get("rounds", 1)
        interval = config.get("interval", 60)

        logger.info(f"▶ 开始执行【{name}】，共 {rounds} 轮，每轮间隔 {interval} 秒")

        for round_num in range(1, rounds + 1):
            if not self._running:
                break

            while self._paused:
                time.sleep(0.1)

            if not self.ensure_game_foreground():
                logger.error(f"游戏窗口不可用，已暂停【{name}】")
                self._paused = True
                break

            logger.info(f"── 【{name}】第 {round_num}/{rounds} 轮 ──")
            try:
                func(self, config)
            except Exception as e:
                logger.error(f"【{name}】第 {round_num} 轮出错: {e}")

            if round_num < rounds and self._running:
                logger.info(f"等待 {interval} 秒后开始第 {round_num + 1} 轮...")
                for _ in range(int(interval)):
                    if not self._running:
                        break
                    time.sleep(1)

        logger.info(f"✅【{name}】全部完成，共执行 {rounds} 轮")

    # ========== 运行控制 ==========

    def start(self):
        """启动自动化"""
        if self._running:
            logger.warning("自动化已在运行中")
            return

        self._running = True
        self._paused = False
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info("自动化已启动")

    def _run_loop(self):
        """后台运行循环"""
        while self._running:
            self.run_all_tasks()
            time.sleep(1)  # 避免空转

    def pause(self):
        """暂停"""
        self._paused = True
        logger.info("自动化已暂停")

    def resume(self):
        """继续"""
        self._paused = False
        logger.info("自动化已恢复")

    def stop(self):
        """停止"""
        self._running = False
        logger.info("自动化已停止")

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_paused(self) -> bool:
        return self._paused
