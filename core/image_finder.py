"""
图像识别模块
基于 Airtest/OpenCV 实现模板匹配和图像查找
"""
import os
import time
from typing import List, Optional, Tuple
import cv2
import numpy as np
from loguru import logger
from airtest.core.api import exists, Template, touch, wait, snapshot


class ImageFinder:
    """图像识别器，封装 Airtest 模板匹配功能"""

    def __init__(self, image_dir: str = "./images", threshold: float = 0.7):
        """
        初始化图像识别器

        Args:
            image_dir: 模板图片目录
            threshold: 匹配置信度阈值 (0~1)，越高越严格
        """
        self.image_dir = image_dir
        self.threshold = threshold

    def find_and_click(self, template_name: str, threshold: Optional[float] = None,
                       timeout: float = 10, wait_after: float = 1.0) -> bool:
        """
        查找模板图片并点击

        Args:
            template_name: 模板图片文件名
            threshold: 匹配置信度
            timeout: 超时时间(秒)
            wait_after: 点击后等待时间(秒)

        Returns:
            bool: 是否找到并点击成功
        """
        if threshold is None:
            threshold = self.threshold

        template_path = os.path.join(self.image_dir, template_name)
        if not os.path.exists(template_path):
            logger.error(f"模板文件不存在: {template_path}")
            return False

        template = Template(template_path, threshold=threshold)
        try:
            pos = wait(template, timeout=timeout)
            if pos:
                touch(pos)
                logger.info(f"识别并点击: {template_name} @ {pos}")
                time.sleep(wait_after)
                return True
        except Exception as e:
            logger.warning(f"未找到模板 {template_name}: {e}")

        return False

    def exists(self, template_name: str, threshold: Optional[float] = None) -> bool:
        """
        检查模板图片是否存在于当前屏幕

        Args:
            template_name: 模板图片文件名
            threshold: 匹配置信度

        Returns:
            bool: 是否存在
        """
        if threshold is None:
            threshold = self.threshold

        template_path = os.path.join(self.image_dir, template_name)
        if not os.path.exists(template_path):
            logger.error(f"模板文件不存在: {template_path}")
            return False

        template = Template(template_path, threshold=threshold)
        pos = exists(template)
        return pos is not None

    def find_all(self, template_name: str, threshold: Optional[float] = None) -> List[Tuple[int, int]]:
        """
        查找模板图片的所有匹配位置

        Args:
            template_name: 模板图片文件名
            threshold: 匹配置信度

        Returns:
            List[(x, y)]: 所有匹配位置的中心坐标列表
        """
        if threshold is None:
            threshold = self.threshold

        template_path = os.path.join(self.image_dir, template_name)
        if not os.path.exists(template_path):
            logger.error(f"模板文件不存在: {template_path}")
            return []

        # 使用 OpenCV 直接做多目标模板匹配
        screen = cv2.imread(snapshot())
        template = cv2.imread(template_path)

        if screen is None or template is None:
            return []

        h, w = template.shape[:2]
        result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
        locations = np.where(result >= threshold)

        # 使用非极大值抑制避免重复
        positions = []
        mask = np.zeros(result.shape, dtype=np.uint8)
        for pt in zip(*locations[::-1]):
            if mask[pt[1], pt[0]]:
                continue
            center = (pt[0] + w // 2, pt[1] + h // 2)
            positions.append(center)
            # 覆盖已匹配区域
            cv2.rectangle(mask, pt, (pt[0] + w, pt[1] + h), 255, -1)

        logger.info(f"找到 {len(positions)} 个 {template_name} 匹配")
        return positions

    def wait_until_gone(self, template_name: str, timeout: float = 30,
                        interval: float = 1.0) -> bool:
        """
        等待模板图片从屏幕上消失

        Args:
            template_name: 模板图片文件名
            timeout: 超时时间(秒)
            interval: 检查间隔(秒)

        Returns:
            bool: 是否已消失
        """
        start = time.time()
        while time.time() - start < timeout:
            if not self.exists(template_name):
                logger.info(f"模板 {template_name} 已消失")
                return True
            time.sleep(interval)

        logger.warning(f"超时({timeout}s): {template_name} 仍未消失")
        return False

    def ocr_region(self, region: Tuple[int, int, int, int]) -> Optional[str]:
        """
        对指定区域进行OCR文字识别

        Args:
            region: (x, y, w, h) 识别区域

        Returns:
            str: 识别到的文字，失败返回None
        """
        try:
            from airtest.ocr import ocr
            result = ocr(region)
            if result:
                text = result.get("text", "")
                logger.debug(f"OCR识别结果: {text}")
                return text
        except ImportError:
            logger.warning("OCR模块未安装，请执行: pip install pytesseract")
        except Exception as e:
            logger.error(f"OCR识别失败: {e}")
        return None

    def capture_template(self, name: str, region: Optional[Tuple[int, int, int, int]] = None):
        """
        截取模板图片 (用于创建新模板)

        Args:
            name: 保存的模板名称
            region: 截图区域 (x, y, w, h)，不指定则全屏
        """
        screenshot_path = snapshot()
        img = cv2.imread(screenshot_path)

        if region:
            x, y, w, h = region
            img = img[y:y+h, x:x+w]

        save_path = os.path.join(self.image_dir, name)
        cv2.imwrite(save_path, img)
        logger.info(f"模板已保存: {save_path}")
