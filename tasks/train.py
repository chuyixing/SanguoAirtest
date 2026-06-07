"""
训练士兵自动任务
=================================
参考 AHK 原版 (sanguo_train.ahk):
  点击9个训练坐标(间隔2s) → 点击(1230,790)x2返回初始状态 → 等待9小时 → 重复
"""
import time
from loguru import logger


def run_train_soldiers(automator, config: dict):
    """
    训练士兵自动任务

    流程 (参考 sanguo_train.ahk):
      1. 依次点击9个兵种训练坐标 (间隔2秒)
      2. 点击 (1230, 790) 两次返回初始界面
      3. 等待9小时 (由 run_task_loop 的 interval 控制)

    配置项:
      positions:      点击坐标列表 [(x,y), ...]  -- 9个兵种位置
      click_interval: 点击间隔(秒), 默认2
      return_pos:     返回初始状态的点击坐标, 默认 (1230, 790)
    """
    positions = config.get("positions", [])
    if not positions:
        logger.warning("训练士兵: 未配置点击坐标, 请在「坐标管理」Tab 中捕获")
        return

    click_interval = config.get("click_interval", 2)
    return_x, return_y = config.get("return_pos", [1230, 790])

    # 第一步: 点击训练序列
    logger.info(f"训练士兵: 点击 {len(positions)} 个训练位置, 间隔 {click_interval}s")
    automator.click_positions(positions, interval=click_interval)

    # 第二步: 返回初始状态 (点两次)
    logger.info(f"训练士兵: 返回初始状态 ({return_x}, {return_y}) x2")
    automator.click(return_x, return_y)
    time.sleep(1)
    automator.click(return_x, return_y)
    time.sleep(1)
    logger.info("训练士兵: 本轮完成")
