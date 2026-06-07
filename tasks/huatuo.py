"""
华佗任务自动执行
=================================
参考 AHK 原版 (sanguo_huatuo.ahk):
  点击坐标序列(间隔2s) → 等待5分钟 → 重复
"""
from loguru import logger


def run_huatuo(automator, config: dict):
    """
    华佗任务自动执行

    流程 (参考 sanguo_huatuo.ahk):
      1. 依次点击配置的坐标序列 (间隔2秒)
      2. 等待5分钟 (由 run_task_loop 的 interval 控制)
      3. 重复

    配置项:
      positions:     点击坐标列表 [(x,y), ...]
      click_interval: 点击间隔(秒), 默认2
    """
    positions = config.get("positions", [])
    if not positions:
        logger.warning("华佗任务: 未配置点击坐标, 请在「坐标管理」Tab 中捕获")
        return

    click_interval = config.get("click_interval", 2)

    logger.info(f"华佗任务: 开始, {len(positions)} 个位置, 间隔 {click_interval}s")
    automator.click_positions(positions, interval=click_interval)
    logger.info("华佗任务: 本轮完成")
