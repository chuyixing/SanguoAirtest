"""
资源采集任务
=================================
参考 AHK 原版 (sanguo_workflow.ahk 中的4个采集子任务):
  依次采集肉/木/煤/铁, 每项点击坐标序列(间隔2s), 各执行1轮
"""
from loguru import logger


def run_resource_collection(automator, config: dict):
    """
    资源采集: 依次采集肉、木、煤、铁

    流程 (参考 sanguo_workflow.ahk):
      对每种资源:
        1. 点击对应的坐标序列 (间隔2秒)
        2. 完成

    配置项:
      meat.positions:  采集肉坐标
      wood.positions:  采集木坐标
      coal.positions:  采集煤坐标
      iron.positions:  采集铁坐标
      click_interval:  点击间隔(秒), 默认2
    """
    resources = ["meat", "wood", "coal", "iron"]
    names = {"meat": "肉", "wood": "木", "coal": "煤", "iron": "铁"}
    click_interval = config.get("click_interval", 2)

    for res in resources:
        if not automator._running:
            break

        res_config = config.get(res, {})
        positions = res_config.get("positions", [])

        if not positions:
            logger.debug(f"资源采集-{names[res]}: 未配置坐标，跳过")
            continue

        logger.info(f"资源采集-{names[res]}: 开始, {len(positions)} 个位置, 间隔 {click_interval}s")
        automator.click_positions(positions, interval=click_interval)
        logger.info(f"资源采集-{names[res]}: 完成")
