#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
三国：冰河时代 Airtest 自动化主程序
==============================================
基于 Airtest 框架的微信小游戏自动化脚本
支持手机(Android ADB) 和电脑(Windows模拟器) 两种模式

快捷键:
  F1 = 开始/暂停
  F2 = 停止
  F3 = 帮助信息

用法:
  python main.py              # 默认启动
  python main.py --task treasure  # 仅运行抢宝藏
  python main.py --list       # 列出所有任务
"""
import os
import sys
import time
import argparse
from datetime import datetime

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from loguru import logger
from core.automator import SanguoAutomator

# 导入所有任务函数
from tasks import (
    run_bandit_camp, run_sanguo_bandit,
    run_heroes, run_train_soldiers,
    run_huatuo, run_hero_challenge,
    run_garrison, run_resource_collection,
    run_treasure, run_custom,
)

# 任务注册表
TASK_REGISTRY = {
    "treasure":       ("抢宝藏", run_treasure, "treasure"),
    "bandit_camp":    ("山贼营寨", run_bandit_camp, "bandit_camp"),
    "sanguo_bandit":  ("流寇刷怪", run_sanguo_bandit, "sanguo_bandit"),
    "heroes":         ("群雄混战", run_heroes, "heroes"),
    "train":          ("训练士兵", run_train_soldiers, "train_soldiers"),
    "huatuo":         ("华佗任务", run_huatuo, "huatuo"),
    "challenge":      ("英雄挑战", run_hero_challenge, "hero_challenge"),
    "garrison":       ("驻防派遣", run_garrison, "garrison"),
    "resource":       ("资源采集", run_resource_collection, "resource_collection"),
    "custom":         ("自定义", run_custom, "custom"),
}


def setup_hotkeys(automator: SanguoAutomator):
    """
    注册全局热键
    F1: 开始/暂停
    F2: 停止
    F3: 显示帮助
    """
    try:
        import keyboard
        keyboard.add_hotkey("F1", lambda: _toggle_pause(automator))
        keyboard.add_hotkey("F2", lambda: _stop(automator))
        keyboard.add_hotkey("F3", lambda: _show_help(automator))
        logger.info("热键已注册: F1=暂停/继续 F2=停止 F3=帮助")
        return True
    except ImportError:
        logger.warning("keyboard 库未安装，热键功能不可用")
        logger.warning("请执行: pip install keyboard")
        return False


def _toggle_pause(automator: SanguoAutomator):
    """切换暂停/继续"""
    if automator.is_paused:
        automator.resume()
        print("\n▶ 自动化已继续")
    else:
        automator.pause()
        print("\n⏸ 自动化已暂停")


def _stop(automator: SanguoAutomator):
    """停止自动化"""
    automator.stop()
    print("\n⏹ 自动化已停止")


def _show_help(automator: SanguoAutomator):
    """显示帮助信息"""
    print("""
╔══════════════════════════════════════════╗
║     三国：冰河时代 Airtest 自动化        ║
╠══════════════════════════════════════════╣
║  F1  = 开始 / 暂停                      ║
║  F2  = 停止                             ║
║  F3  = 帮助信息                         ║
╠══════════════════════════════════════════╣
║  任务列表:                              ║
""" + "\n".join([f"║  · {v[0]}" for v in TASK_REGISTRY.values()]) + """
╚══════════════════════════════════════════╝
""")


def run_all(automator: SanguoAutomator):
    """运行所有已注册的任务"""
    config = automator.config

    for task_key, (task_name, task_func, config_key) in TASK_REGISTRY.items():
        if not automator.is_running:
            break
        task_config = config.get(config_key, {})
        if not task_config.get("enabled", True):
            continue

        logger.info(f"=" * 40)
        logger.info(f"执行任务: {task_name}")

        try:
            automator.run_task_loop(task_name, task_func, task_config)
        except Exception as e:
            logger.error(f"任务 {task_name} 异常: {e}")


def run_single(automator: SanguoAutomator, task_key: str):
    """运行单个任务"""
    if task_key not in TASK_REGISTRY:
        logger.error(f"未知任务: {task_key}")
        logger.info(f"可用任务: {', '.join(TASK_REGISTRY.keys())}")
        return

    task_name, task_func, config_key = TASK_REGISTRY[task_key]
    task_config = automator.config.get(config_key, {})

    logger.info(f"单独运行任务: {task_name}")
    automator.run_task_loop(task_name, task_func, task_config)


def _run_capture_mode(config_path: str):
    """
    命令行截图捕获模式
    截取当前屏幕并保存，同时支持捕获鼠标位置坐标
    """
    print("\n📷 截图捕获模式")
    print("-" * 40)

    try:
        from PIL import ImageGrab
    except ImportError:
        print("请安装 Pillow: pip install Pillow")
        return

    # 加载配置获取截图目录
    image_dir = "./images"
    if os.path.exists(config_path):
        import yaml
        with open(config_path, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f) or {}
        image_dir = cfg.get("global", {}).get("screenshot_dir", "./images")

    os.makedirs(image_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # 截取全屏
    print("正在截取屏幕...")
    img = ImageGrab.grab()
    filepath = os.path.join(image_dir, f"screenshot_{timestamp}.png")
    img.save(filepath)
    print(f"✅ 全屏截图已保存: {filepath}")
    print(f"   尺寸: {img.width} × {img.height}")

    # 捕获坐标
    print("\n📍 坐标捕获")
    print("   移动鼠标到目标位置，然后回到此窗口按 Enter 记录坐标")
    print("   输入 'q' 退出坐标捕获")

    try:
        import pyautogui
        positions = []
        while True:
            cmd = input("\n按 Enter 捕获坐标 (q 退出): ").strip()
            if cmd.lower() == 'q':
                break
            x, y = pyautogui.position()
            positions.append((x, y))
            print(f"  ✅ 已记录坐标: ({x}, {y})")

        if positions:
            print(f"\n共捕获 {len(positions)} 个坐标:")
            for i, (x, y) in enumerate(positions, 1):
                print(f"  {i}. ({x}, {y})")
            print("\n请将以上坐标添加到 config/settings.yaml 的 positions 字段中")
            print("或使用 GUI 模式更方便: python main.py --gui")
    except ImportError:
        print("提示: 安装 pyautogui 可自动捕获鼠标坐标")
        print("      pip install pyautogui")
        print("      或使用 GUI 模式: python main.py --gui")

    print("\n💡 推荐使用 GUI 模式进行可视化操作:")
    print("   python main.py --gui")


def main():
    parser = argparse.ArgumentParser(
        description="三国：冰河时代 Airtest 自动化脚本"
    )
    parser.add_argument(
        "--task", "-t", type=str,
        help="指定要运行的任务 (单任务模式)"
    )
    parser.add_argument(
        "--config", "-c", type=str,
        default="config/settings.yaml",
        help="配置文件路径 (默认: config/settings.yaml)"
    )
    parser.add_argument(
        "--list", "-l", action="store_true",
        help="列出所有可用任务"
    )
    parser.add_argument(
        "--capture", action="store_true",
        help="截图捕获模式：截取屏幕并保存为模板"
    )
    parser.add_argument(
        "--gui", "-g", action="store_true",
        help="启动可视化操作面板 (GUI模式)"
    )

    args = parser.parse_args()

    # 列出任务
    if args.list:
        print("\n可用任务:")
        print("-" * 30)
        for key, (name, _, cfg_key) in TASK_REGISTRY.items():
            print(f"  {key:15s} -> {name}")
        print()
        return

    # GUI 模式
    if args.gui:
        from gui import MainWindow
        app = MainWindow(config_path=args.config)
        app.run()
        return

    # 截图捕获模式 (命令行版本)
    if args.capture:
        _run_capture_mode(args.config)
        return

    # 创建自动化引擎 (CLI 模式)
    automator = SanguoAutomator(config_path=args.config)

    # 连接设备
    if not automator.connect():
        logger.error("设备连接失败，请检查配置")
        sys.exit(1)

    logger.info("=" * 50)
    logger.info("  三国：冰河时代 Airtest 自动化")
    logger.info(f"  启动时间: {datetime.now():%Y-%m-%d %H:%M:%S}")
    logger.info("=" * 50)

    # 注册热键
    setup_hotkeys(automator)

    try:
        if args.task:
            # 单任务模式
            automator._running = True
            run_single(automator, args.task)
        else:
            # 全部任务模式
            automator.start()

            # 主循环保持运行
            while automator.is_running:
                time.sleep(0.5)

    except KeyboardInterrupt:
        logger.info("收到中断信号，正在停止...")
    finally:
        automator.stop()
        automator.disconnect()
        logger.info("自动化已退出")


if __name__ == "__main__":
    main()
