"""
驻防自动派遣任务
=================================
参考 AHK 原版 (garrison_clicker.ahk):
  每队武将依次点击4个位置:
    1. 武将选择位置 (用户捕获)
    2. 确认发送位置 (用户捕获)
    3. 固定位置 (1080, 740)
    4. 固定位置 (1080, 800)
  间隔 delay 秒, 重复 troop_count 队
"""
import time
from datetime import datetime
from loguru import logger


def run_garrison(automator, config: dict):
    """
    驻防自动派遣

    流程 (参考 garrison_clicker.ahk):
      每队武将执行:
        1. 点击用户捕获的 positions[0]
        2. 点击用户捕获的 positions[1]
        3. 点击固定位置 (1080, 740)
        4. 点击固定位置 (1080, 800)
        间隔 delay 秒

    配置项:
      positions:   用户捕获的坐标 [(武将选择), (确认发送)]
      delay:       点击之间的延迟(秒), 默认1
      troop_count: 派遣队数, 默认2
      first_launch: 首次启动时间 (HH:MM), 留空立即启动
    """
    positions = config.get("positions", [])
    delay = config.get("delay", 1.0)
    troop_count = config.get("troop_count", 2)

    if len(positions) < 2:
        logger.warning("驻防派遣: 需要至少2个坐标 (武将选择 + 确认发送), "
                       "请在「坐标管理」Tab 中捕获")
        return

    logger.info(f"驻防派遣: 开始, {troop_count} 队武将, 延迟 {delay}s")

    for troop in range(troop_count):
        if not automator._running:
            break

        logger.debug(f"驻防派遣: 第 {troop+1}/{troop_count} 队")

        # 位置1: 武将选择
        automator.click(positions[0][0], positions[0][1])
        time.sleep(delay)

        # 位置2: 确认发送
        automator.click(positions[1][0], positions[1][1])
        time.sleep(delay)

        # 位置3: 固定 (1080, 740)
        automator.click(1080, 740)
        time.sleep(delay)

        # 位置4: 固定 (1080, 800)
        automator.click(1080, 800)

        if troop < troop_count - 1:
            time.sleep(2)  # 队间短暂间隔

    logger.info(f"驻防派遣: 完成, {troop_count} 队")


def wait_until_launch_time(first_launch: str):
    """
    等待到首次启动时间 (HH:MM 格式)

    Args:
        first_launch: HH:MM 格式的时间字符串, 留空立即返回
    """
    if not first_launch:
        return

    now = datetime.now()
    target = datetime.strptime(first_launch, "%H:%M").replace(
        year=now.year, month=now.month, day=now.day
    )

    # 如果目标时间已过, 设为明天
    if target < now:
        target = target.replace(day=now.day + 1)

    wait_seconds = (target - now).total_seconds()
    logger.info(f"驻防派遣: 等待到 {first_launch} (剩余 {wait_seconds:.0f} 秒)")
    time.sleep(wait_seconds)
