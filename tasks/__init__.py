"""
任务模块初始化
"""
from .bandit import run_bandit_camp, run_sanguo_bandit
from .heroes import run_heroes
from .train import run_train_soldiers
from .huatuo import run_huatuo
from .challenge import run_hero_challenge
from .garrison import run_garrison
from .resource import run_resource_collection
from .treasure import run_treasure
from .custom import run_custom

__all__ = [
    "run_bandit_camp", "run_sanguo_bandit",
    "run_heroes", "run_train_soldiers",
    "run_huatuo", "run_hero_challenge",
    "run_garrison", "run_resource_collection",
    "run_treasure", "run_custom",
]
