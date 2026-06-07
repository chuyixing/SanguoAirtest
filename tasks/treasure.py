"""
抢宝藏任务 (两步识别流程)
===========================
宝藏流程:
  1. 宝藏出现倒计时 → 倒计时归零后显示"可抢"图标
  2. 脚本检测到"可抢图标" → 点击宝藏位置
  3. 游戏弹出确认对话框，出现"抢宝藏"按钮
  4. 脚本检测到"抢宝藏按钮" → 点击确认
  5. 等待结果，继续下一轮检测

需要两个模板图片:
  - treasure_icon.png   : 宝藏可抢时的图标 (第一步检测目标)
  - treasure_button.png : 弹出对话框中的"抢宝藏"按钮 (第二步检测目标)
"""
import time
from loguru import logger


def run_treasure(automator, config: dict):
    """
    自动抢宝藏 - 两步识别

    第一步: 屏幕中查找"可抢宝藏"图标 → 点击
    第二步: 等待弹出对话框 → 查找"抢宝藏"按钮 → 点击确认

    Args:
        automator: SanguoAutomator 实例
        config: 任务配置字典，需要包含以下字段:
            - treasure_icon   : 可抢宝藏图标模板路径 (默认 ./images/treasure_icon.png)
            - treasure_button : 抢宝藏按钮模板路径   (默认 ./images/treasure_button.png)
            - interval        : 检测间隔(秒)         (默认 2)
            - rounds          : 检测轮数             (默认 50)
            - threshold       : 匹配置信度 (0~1)     (默认 0.7)
            - wait_for_dialog : 点击宝藏后等待弹窗(秒)(默认 0.8)
            - wait_after_grab : 抢完后等待(秒)       (默认 1.0)
    """
    finder = automator.finder
    if not finder:
        logger.error("抢宝藏: 图像识别器未初始化")
        return

    # ── 配置读取 ──────────────────────────────────
    icon_template = config.get("treasure_icon", "./images/ready.png")
    button_template = config.get("treasure_button", "./images/click.png")
    interval = config.get("interval", 2)
    rounds = config.get("rounds", 50)
    threshold = config.get("threshold", 0.7)
    wait_for_dialog = config.get("wait_for_dialog", 0.8)
    wait_after_grab = config.get("wait_after_grab", 1.0)

    # 提取文件名 (去掉路径)
    icon_name = _basename(icon_template)
    button_name = _basename(button_template)

    logger.info(f"开始检测宝藏 (图标:{icon_name} 按钮:{button_name})")

    # ── 统计 ──────────────────────────────────────
    found_icon_count = 0
    grabbed_count = 0
    missed_button_count = 0

    for round_num in range(1, rounds + 1):
        if not automator._running:
            break

        logger.debug(f"抢宝藏: 第 {round_num}/{rounds} 轮检测")

        # ═══════════════════════════════════════════
        # 第一步：查找所有"可抢宝藏"图标
        # ═══════════════════════════════════════════
        icon_positions = finder.find_all(icon_name, threshold=threshold)

        if not icon_positions:
            # 没找到任何可抢图标，等待后进入下一轮
            if round_num < rounds and automator._running:
                _interruptible_sleep(interval, automator)
            continue

        found_icon_count += len(icon_positions)
        logger.info(f"  发现 {len(icon_positions)} 个可抢宝藏")

        # ═══════════════════════════════════════════
        # 第二步：逐个处理每个宝藏
        # ═══════════════════════════════════════════
        for i, (x, y) in enumerate(icon_positions):
            if not automator._running:
                break

            logger.debug(f"  处理宝藏 {i+1}/{len(icon_positions)} @ ({x}, {y})")

            # 2a. 点击宝藏位置
            automator.click(x, y)
            logger.debug(f"  已点击宝藏位置 ({x}, {y})")

            # 2b. 等待弹窗动画出现
            time.sleep(wait_for_dialog)

            # 2c. 查找"抢宝藏"按钮
            clicked = finder.find_and_click(
                button_name,
                threshold=threshold,
                timeout=2.0,            # 2秒内查找按钮
                wait_after=wait_after_grab
            )

            if clicked:
                grabbed_count += 1
                logger.info(f"  ✅ 抢宝藏成功! ({grabbed_count}次)")
            else:
                missed_button_count += 1
                logger.warning(f"  ⚠️ 未找到抢宝藏按钮 (可能已被抢或已过期)")

            # 两次点击之间短暂间隔
            time.sleep(0.3)

        # ── 本轮总结 ──────────────────────────────
        logger.debug(f"  本轮: 发现{len(icon_positions)}个 | "
                     f"成功{grabbed_count} | 按钮未找到{missed_button_count}")

        # 等待下一轮
        if round_num < rounds and automator._running:
            _interruptible_sleep(interval, automator)

    # ── 最终统计 ──────────────────────────────────
    logger.info(f"抢宝藏: 完成")
    logger.info(f"  总计: 发现图标 {found_icon_count} 次 | "
                f"成功抢夺 {grabbed_count} 次 | "
                f"按钮未找到 {missed_button_count} 次")


def run_treasure_continuous(automator, config: dict):
    """
    连续监听模式 - 不限轮数，持续监控直到手动停止

    与 run_treasure 相同的两步识别流程，但不限轮数。
    适合宝藏在特定时间段高频出现的场景。
    """
    finder = automator.finder
    if not finder:
        logger.error("抢宝藏: 图像识别器未初始化")
        return

    icon_template = config.get("treasure_icon", "./images/ready.png")
    button_template = config.get("treasure_button", "./images/click.png")
    interval = config.get("interval", 2)
    threshold = config.get("threshold", 0.7)
    wait_for_dialog = config.get("wait_for_dialog", 0.8)
    wait_after_grab = config.get("wait_after_grab", 1.0)
    duration = config.get("duration", 0)  # 0 = 无限

    icon_name = _basename(icon_template)
    button_name = _basename(button_template)

    logger.info(f"抢宝藏: 连续监听模式启动 (两步)")
    logger.info(f"  可抢图标: {icon_name} | 按钮: {button_name}")

    start_time = time.time()
    found_icon_count = 0
    grabbed_count = 0

    while automator._running:
        # 检查运行时长
        if duration > 0 and time.time() - start_time > duration:
            logger.info(f"抢宝藏: 达到预设时长 {duration}s，停止监听")
            break

        # 第一步：查找可抢图标
        icon_positions = finder.find_all(icon_name, threshold=threshold)

        if icon_positions:
            found_icon_count += len(icon_positions)
            logger.info(f"抢宝藏: 发现 {len(icon_positions)} 个可抢宝藏")

            for x, y in icon_positions:
                if not automator._running:
                    break

                automator.click(x, y)
                time.sleep(wait_for_dialog)

                clicked = finder.find_and_click(
                    button_name,
                    threshold=threshold,
                    timeout=2.0,
                    wait_after=wait_after_grab
                )
                if clicked:
                    grabbed_count += 1
                    logger.info(f"  ✅ 抢宝藏成功! ({grabbed_count}次)")
                else:
                    logger.debug("  ⚠️ 按钮未找到")

                time.sleep(0.3)

        _interruptible_sleep(interval, automator)

    logger.info(f"抢宝藏: 监听结束 → 发现{found_icon_count}次 | 成功{grabbed_count}次")


# ============================================================
# 辅助函数
# ============================================================

def _basename(path: str) -> str:
    """从路径中提取文件名 (兼容 Windows/Unix 路径分隔符)"""
    return path.replace("\\", "/").split("/")[-1]


def _interruptible_sleep(seconds: float, automator):
    """
    可中断的 sleep，每 0.1 秒检查一次运行状态。
    这样用户按下停止按钮后，最长只需等待 0.1 秒。
    """
    for _ in range(int(seconds * 10)):
        if not automator._running:
            break
        time.sleep(0.1)
