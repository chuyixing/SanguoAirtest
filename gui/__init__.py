"""
GUI 可视化操作面板
提供模板截图框选、坐标捕获、任务管理等功能
"""
from .main_window import MainWindow
from .capture import ScreenCapture

__all__ = ["MainWindow", "ScreenCapture"]
