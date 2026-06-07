"""
山贼营寨 & 流寇自动刷怪任务
=================================
共用 execute_steps 执行器, 按操作序列依次执行点击/滑动。
"""
from loguru import logger


# ============================================================
# 步骤序列定义 (操作序列参数)
# ============================================================

# 流寇刷怪 - 7 步
SANGUO_BANDIT_STEPS = [
    {"type": "click", "pos_key": "search_pos",          "delay_key": "search_delay",          "name": "① 搜索"},
    {"type": "swipe", "start_key": "swipe_start_pos",
                      "end_key":   "swipe_end_pos",      "delay_key": "swipe_delay",           "name": "② 滑动"},
    {"type": "click", "pos_key": "type_confirm_pos",     "delay_key": "type_confirm_delay",    "name": "③ 类型确认"},
    {"type": "click", "pos_key": "search_confirm_pos",   "delay_key": "search_confirm_delay",  "name": "④ 搜索确认"},
    {"type": "click", "pos_key": "attack_pos",           "delay_key": "attack_delay",          "name": "⑤ 攻击"},
    {"type": "click", "pos_key": "team_confirm_pos",     "delay_key": "team_confirm_delay",    "name": "⑥ 队伍确认"},
    {"type": "click", "pos_key": "dispatch_pos",         "delay_key": None,                     "name": "⑦ 出征"},
]

# 山贼营寨 - 8 步 (攻击后发起集结)
BANDIT_CAMP_STEPS = [
    {"type": "click", "pos_key": "search_pos",          "delay_key": "search_delay",          "name": "① 搜索"},
    {"type": "swipe", "start_key": "swipe_start_pos",
                      "end_key":   "swipe_end_pos",      "delay_key": "swipe_delay",           "name": "② 滑动"},
    {"type": "click", "pos_key": "type_confirm_pos",     "delay_key": "type_confirm_delay",    "name": "③ 类型确认(山贼)"},
    {"type": "click", "pos_key": "search_confirm_pos",   "delay_key": "search_confirm_delay",  "name": "④ 搜索确认"},
    {"type": "click", "pos_key": "attack_pos",           "delay_key": "attack_delay",          "name": "⑤ 攻击"},
    {"type": "click", "pos_key": "rally_pos",            "delay_key": "rally_delay",           "name": "⑥ 发起集结"},
    {"type": "click", "pos_key": "team_confirm_pos",     "delay_key": "team_confirm_delay",    "name": "⑦ 队伍确认"},
    {"type": "click", "pos_key": "dispatch_pos",         "delay_key": None,                     "name": "⑧ 出征"},
]


# ============================================================
# 通用: 将步骤配置 + config dict 解析为执行器参数
# ============================================================

def _resolve_steps(step_configs: list, config: dict) -> list:
    """
    将步骤定义中的 pos_key/start_key/end_key 从 config 解析为实际坐标,
    并从 delay_key 读取每步延迟(ms)。

    Returns:
        execute_steps 可直接使用的 steps 列表 (含 delay_ms)
    """
    resolved = []
    for sc in step_configs:
        stype = sc["type"]
        name = sc["name"]
        delay_key = sc.get("delay_key")
        delay_ms = config.get(delay_key, 1000) if delay_key else 1000

        if stype == "click":
            pos = config.get(sc["pos_key"], [])
            if len(pos) < 2:
                logger.warning(f"{sc['pos_key']} 未配置, 跳过 {name}")
                continue
            resolved.append({
                "type": "click", "pos": [pos[0], pos[1]],
                "name": name, "delay_ms": delay_ms,
            })

        elif stype == "swipe":
            start = config.get(sc["start_key"], [])
            end = config.get(sc["end_key"], [])
            if len(start) < 2 or len(end) < 2:
                logger.warning(f"滑动起/终点未配置, 跳过 {name}")
                continue
            resolved.append({
                "type": "swipe",
                "start": [start[0], start[1]],
                "end":   [end[0], end[1]],
                "name": name, "delay_ms": delay_ms,
            })

    return resolved


# ============================================================
# 任务函数
# ============================================================

def run_bandit_camp(automator, config: dict):
    """山贼营寨自动刷怪"""
    steps = _resolve_steps(BANDIT_CAMP_STEPS, config)
    if not steps:
        logger.warning("山贼营寨: 未配置坐标，请在设置面板中捕获")
        return
    automator.execute_steps(steps, swipe_duration=config.get("swipe_duration", 0.5))


def run_sanguo_bandit(automator, config: dict):
    """流寇自动刷怪"""
    steps = _resolve_steps(SANGUO_BANDIT_STEPS, config)
    if not steps:
        logger.warning("流寇刷怪: 未配置坐标，请在设置面板中捕获")
        return
    automator.execute_steps(steps, swipe_duration=config.get("swipe_duration", 0.5))
