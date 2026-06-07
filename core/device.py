"""
设备连接管理模块
支持 Android(ADB/USB/WiFi) 和 Windows(模拟器/PC端微信) 两种模式
"""
import os
import time
from typing import Optional, Tuple, List
from loguru import logger
from airtest.core.api import (
    connect_device, device, shell, snapshot,
    touch, swipe, keyevent, text, wake, home
)

# 尝试导入 Windows 相关模块
try:
    import pywinauto
    from pywinauto.application import Application
    from pywinauto.findwindows import find_windows
    HAS_PYWINAUTO = True
except ImportError:
    HAS_PYWINAUTO = False

# 微信窗口特征
WECHAT_TITLES = ["微信", "WeChat"]


class DeviceManager:
    """设备管理器，封装 Airtest 设备操作"""

    def __init__(self, platform: str = "android", device_uri: str = ""):
        """
        初始化设备连接

        Args:
            platform: "android" 或 "windows"
            device_uri: Android设备URI (如 "Android://127.0.0.1:5037/设备号")
                        或 Windows窗口标题
        """
        self.platform = platform
        self.device_uri = device_uri
        self.device = None
        self.window_app = None
        self._game_hwnd = None
        self._game_window_title = None

    def connect(self) -> bool:
        """
        连接设备并检测游戏窗口

        Returns:
            bool: 连接是否成功
        """
        try:
            if self.platform == "android":
                self._connect_android()
            elif self.platform == "windows":
                self._connect_windows()
            else:
                logger.error(f"不支持的平台: {self.platform}")
                return False

            logger.info(f"设备连接成功: {self.device}")

            # 检测游戏窗口
            found, info = self.check_game_window()
            if found:
                logger.info(f"游戏窗口: {info}")
                # 尝试激活游戏窗口
                if self.platform == "windows":
                    self.activate_game_window()
            else:
                logger.warning(f"游戏窗口检测: {info}")

            return True
        except Exception as e:
            logger.error(f"设备连接失败: {e}")
            return False

    def _connect_android(self):
        """连接 Android 设备"""
        if self.device_uri:
            uri = self.device_uri
        else:
            # 自动连接第一个USB设备
            uri = "Android:///"

        self.device = connect_device(uri)
        logger.info(f"Android设备已连接: {uri}")

    def _connect_windows(self):
        """连接 Windows 桌面 (用于操控模拟器)"""
        # 使用Airtest的Windows模式，操作整个桌面
        self.device = connect_device("Windows:///")
        if self.device_uri and HAS_PYWINAUTO:
            try:
                # 尝试连接指定窗口
                app = Application(backend="uia").connect(title=self.device_uri)
                self.window_app = app.window(title=self.device_uri)
                logger.info(f"已绑定窗口: {self.device_uri}")
            except Exception as e:
                logger.warning(f"无法绑定窗口，将使用全屏坐标: {e}")

    # ================================================================
    # 游戏窗口检测
    # ================================================================

    def check_game_window(self) -> Tuple[bool, str]:
        """
        检测微信小游戏窗口是否存在。

        检测顺序:
          1. 检查已绑定的窗口是否仍然存在
          2. 用配置的 window_title 搜索
          3. 搜索微信窗口 ( "微信" / "WeChat" )
          4. 列出所有顶层窗口供排查

        Returns:
            (是否找到, 窗口标题/错误信息)
        """
        if self.platform == "android":
            try:
                shell("echo ok")
                return True, "Android设备"
            except Exception:
                return False, "Android 设备连接丢失"

        if not HAS_PYWINAUTO:
            return True, "Windows桌面 (未安装pywinauto，跳过窗口检测)"

        # 方式1: 检查已绑定的窗口
        if self.window_app:
            try:
                if self.window_app.exists():
                    return True, self.window_app.window_text()
            except Exception:
                self.window_app = None

        # 方式2: 用配置的标题搜索
        if self.device_uri:
            found = self._find_window_by_title(self.device_uri)
            if found:
                self._game_hwnd = found
                self._game_window_title = self.device_uri
                return True, self.device_uri

        # 方式3: 搜索微信窗口
        for name in WECHAT_TITLES:
            found = self._find_window_by_title(name)
            if found:
                try:
                    app = Application(backend="uia").connect(handle=found)
                    self.window_app = app.window(handle=found)
                    title = self.window_app.window_text()
                    self._game_hwnd = found
                    self._game_window_title = title
                    logger.info(f"检测到微信窗口: {title}")
                    return True, title
                except Exception:
                    continue

        # 全部未找到 → 提示用户打开微信
        return False, "未检测到微信窗口，请先打开微信并启动小游戏"

    def _find_window_by_title(self, title_part: str) -> Optional[int]:
        """按标题部分匹配查找窗口句柄"""
        try:
            # 枚举所有顶层窗口
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            found_hwnd = None

            def enum_callback(hwnd, lParam):
                nonlocal found_hwnd
                if user32.IsWindowVisible(hwnd):
                    length = user32.GetWindowTextLengthW(hwnd)
                    if length > 0:
                        buf = ctypes.create_unicode_buffer(length + 1)
                        user32.GetWindowTextW(hwnd, buf, length + 1)
                        win_title = buf.value
                        if win_title and title_part.lower() in win_title.lower():
                            found_hwnd = hwnd
                            return False  # 停止枚举
                return True

            WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
            user32.EnumWindows(WNDENUMPROC(enum_callback), 0)
            return found_hwnd
        except Exception:
            return None

    def _list_top_windows(self) -> List[str]:
        """列出当前所有可见顶层窗口标题"""
        windows = []
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32

            def enum_callback(hwnd, lParam):
                if user32.IsWindowVisible(hwnd):
                    length = user32.GetWindowTextLengthW(hwnd)
                    if length > 0:
                        buf = ctypes.create_unicode_buffer(length + 1)
                        user32.GetWindowTextW(hwnd, buf, length + 1)
                        title = buf.value
                        if title and len(title) > 1:
                            windows.append(title)
                return True

            WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
            user32.EnumWindows(WNDENUMPROC(enum_callback), 0)
        except Exception:
            pass
        return windows

    def activate_game_window(self) -> bool:
        """
        将游戏窗口激活到前台。

        Returns:
            bool: 是否成功
        """
        if self.platform == "android":
            wake()
            return True

        if self.window_app:
            try:
                self.window_app.set_focus()
                logger.debug("游戏窗口已激活")
                return True
            except Exception:
                pass

        if self._game_hwnd and HAS_PYWINAUTO:
            try:
                app = Application(backend="uia").connect(handle=self._game_hwnd)
                win = app.window(handle=self._game_hwnd)
                win.set_focus()
                logger.debug("游戏窗口已激活")
                return True
            except Exception:
                pass

        # 尝试用 Win32 API 激活
        if self._game_hwnd:
            try:
                import ctypes
                user32 = ctypes.windll.user32
                # 如果窗口最小化，先恢复
                if user32.IsIconic(self._game_hwnd):
                    user32.ShowWindow(self._game_hwnd, 9)  # SW_RESTORE
                user32.SetForegroundWindow(self._game_hwnd)
                time.sleep(0.3)
                return True
            except Exception:
                pass

        return False

    def is_game_window_alive(self) -> bool:
        """快速检查游戏窗口是否还活着"""
        if self.platform == "android":
            return True

        if self.window_app:
            try:
                return self.window_app.exists()
            except Exception:
                return False

        if self._game_hwnd:
            try:
                import ctypes
                return bool(ctypes.windll.user32.IsWindow(self._game_hwnd))
            except Exception:
                return False

        return True

    # ================================================================

    def click(self, x: int, y: int, times: int = 1, duration: float = 0.01):
        """
        点击指定坐标

        Args:
            x, y: 屏幕坐标
            times: 点击次数
            duration: 两次点击之间的间隔
        """
        for i in range(times):
            touch((x, y))
            if i < times - 1:
                time.sleep(duration)
        logger.debug(f"点击坐标: ({x}, {y}) x{times}")

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration: float = 0.5):
        """
        滑动操作

        Args:
            x1, y1: 起始坐标
            x2, y2: 结束坐标
            duration: 滑动持续时间(秒)
        """
        swipe((x1, y1), (x2, y2), duration=duration)
        logger.debug(f"滑动: ({x1},{y1}) -> ({x2},{y2})")

    def screenshot(self, filename: Optional[str] = None) -> str:
        """
        截取当前屏幕

        Args:
            filename: 保存的文件名，不指定则使用临时文件

        Returns:
            str: 截图文件路径
        """
        if filename is None:
            filename = f"snapshot_{int(time.time())}.png"
        path = snapshot(filename=filename)
        logger.debug(f"截图已保存: {path}")
        return path

    def wait(self, seconds: float):
        """等待指定秒数"""
        time.sleep(seconds)

    def get_screen_size(self) -> Tuple[int, int]:
        """获取屏幕分辨率"""
        if self.platform == "windows":
            import ctypes
            user32 = ctypes.windll.user32
            return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        else:
            # Android: 通过 adb 获取
            result = shell("wm size")
            # 解析 "Physical size: 1080x2340"
            size_str = result.strip().split(": ")[-1]
            w, h = size_str.split("x")
            return int(w), int(h)

    def run_command(self, cmd: str) -> str:
        """
        执行 ADB shell 命令 (仅Android模式)

        Args:
            cmd: shell命令

        Returns:
            str: 命令输出
        """
        if self.platform != "android":
            raise RuntimeError("仅Android模式支持shell命令")
        return shell(cmd)

    def disconnect(self):
        """断开设备连接"""
        if self.platform == "windows" and self.window_app:
            self.window_app = None
        self._game_hwnd = None
        self._game_window_title = None
        logger.info("设备已断开")
