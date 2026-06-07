"""
煮酒论英雄 - 个人挑战任务
=================================
参考 AHK 原版 (hero_challenge.ahk):
  支持两种攻击模式:
    单独攻击: 4个坐标, 默认间隔30秒
    集结攻击: 5个坐标, 默认间隔200秒
  点击序列: 第2个位置后等待2秒(处理弹窗), 其余位置间隔1秒
"""
import time
from loguru import logger


def run_hero_challenge(automator, config: dict):
    """
    煮酒论英雄-个人挑战

    流程 (参考 hero_challenge.ahk):
      1. 依次点击坐标序列 (特殊: 第2个位置后多等1秒)
      2. 等待间隔时间
      3. 重复

    配置项:
      positions:       点击坐标列表 [(x,y), ...]
      interval:        轮间间隔(秒), 单独30/集结200
      rounds:          执行次数
      click_interval:  点击间隔(秒), 默认1
      popup_extra_wait: 第2个位置后额外等待(秒), 默认1 (AHK中用2秒处理弹窗)
    """
    positions = config.get("positions", [])
    interval = config.get("interval", 30)
    rounds = config.get("rounds", 30)
    click_interval = config.get("click_interval", 1)
    popup_extra_wait = config.get("popup_extra_wait", 1)

    if not positions:
        logger.warning("英雄挑战: 未配置点击坐标, 请在「坐标管理」Tab 中捕获")
        return

    logger.info(f"英雄挑战: 开始, {rounds} 次, 间隔 {interval}s, "
                f"点击间隔 {click_interval}s, {len(positions)} 个位置")

    for i in range(rounds):
        if not automator._running:
            break

        logger.info(f"英雄挑战: 第 {i+1}/{rounds} 次")

        # 点击序列 (参考 AHK: index=2 时等2秒, 其余等1秒)
        for idx, (x, y) in enumerate(positions):
            if not automator._running:
                break
            automator.click(x, y)
            # 第2个位置(index=1)后等待更久以处理弹窗
            if idx == 1:
                time.sleep(click_interval + popup_extra_wait)
            else:
                time.sleep(click_interval)

        # 轮间等待
        if i < rounds - 1 and automator._running:
            _interruptible_sleep(interval, automator)

    logger.info(f"英雄挑战: 完成, 共执行 {rounds} 次")


def _interruptible_sleep(seconds: float, automator):
    """可中断的 sleep"""
    for _ in range(int(seconds * 10)):
        if not automator._running:
            break
        time.sleep(0.1)
