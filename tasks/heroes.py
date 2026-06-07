"""
群雄混战自动任务
=================================
参考 AHK 原版 (sanguo_heroes.ahk):
  点击坐标序列(间隔2s) → 等待40秒战斗 → 点击确认战斗结果(1080,570) → 等待20秒 → 重复
"""
import time
from loguru import logger


def run_heroes(automator, config: dict):
    """
    群雄混战自动任务

    流程 (参考 sanguo_heroes.ahk):
      1. 依次点击配置的坐标序列 (间隔2秒)
      2. 等待 40 秒让战斗完成
      3. 点击 (1080, 570) 确认战斗结果
      4. 剩余等待由 run_task_loop 的 interval 控制 (总间隔约1分钟)

    配置项:
      positions:      点击坐标列表 [(x,y), ...]
      click_interval: 点击间隔(秒), 默认2
      battle_wait:    战斗等待时间(秒), 默认40
      confirm_pos:    确认战斗结果坐标, 默认 (1080, 570)
    """
    positions = config.get("positions", [])
    if not positions:
        logger.warning("群雄混战: 未配置点击坐标, 请在「坐标管理」Tab 中捕获")
        return

    click_interval = config.get("click_interval", 2)
    battle_wait = config.get("battle_wait", 40)
    confirm_x, confirm_y = config.get("confirm_pos", [1080, 570])

    # 第一步: 点击坐标序列
    logger.info(f"群雄混战: 点击 {len(positions)} 个位置, 间隔 {click_interval}s")
    automator.click_positions(positions, interval=click_interval)

    # 第二步: 等待战斗完成
    logger.info(f"群雄混战: 等待 {battle_wait}s 战斗...")
    _interruptible_sleep(battle_wait, automator)

    # 第三步: 确认战斗结果
    logger.info(f"群雄混战: 确认战斗结果 ({confirm_x}, {confirm_y})")
    automator.click(confirm_x, confirm_y)
    time.sleep(1)
    logger.info("群雄混战: 本轮完成")


def _interruptible_sleep(seconds: float, automator):
    """可中断的 sleep"""
    for _ in range(int(seconds * 10)):
        if not automator._running:
            break
        time.sleep(0.1)
