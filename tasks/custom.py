"""
自定义任务模块
用户可以自由组合点击和滑动动作，自定义每步延迟。
"""
from loguru import logger


def run_custom(automator, config: dict):
    """
    自定义任务 — 按用户配置的步骤序列执行。

    配置格式 (settings.yaml):
      custom:
        steps:
          - type: click
            pos: [1445, 680]
            delay_ms: 1000
            name: "点击搜索"
          - type: swipe
            start: [500, 300]
            end: [800, 600]
            delay_ms: 2000
            name: "滑动屏幕"
          - type: click
            pos: [1642, 859]
            delay_ms: 0
            name: "确认"
    """
    steps = config.get("steps", [])
    if not steps:
        logger.warning("自定义任务: 未配置步骤，请在设置面板中添加")
        return

    # 直接传给执行器 (格式与 execute_steps 兼容)
    resolved = []
    for s in steps:
        stype = s.get("type", "click")
        name = s.get("name", s.get("pos_key", "?"))
        delay = s.get("delay_ms", 1000)
        if stype == "click":
            pos = s.get("pos", [])
            if len(pos) >= 2:
                resolved.append({
                    "type": "click", "pos": [pos[0], pos[1]],
                    "name": name, "delay_ms": delay,
                })
        elif stype == "swipe":
            start = s.get("start", [])
            end = s.get("end", [])
            if len(start) >= 2 and len(end) >= 2:
                resolved.append({
                    "type": "swipe",
                    "start": [start[0], start[1]],
                    "end":   [end[0], end[1]],
                    "name": name, "delay_ms": delay,
                })

    if not resolved:
        logger.warning("自定义任务: 没有有效的步骤")
        return

    logger.info(f"执行自定义序列，共 {len(resolved)} 步")
    automator.execute_steps(resolved, swipe_duration=config.get("swipe_duration", 0.5))
