"""
屏幕捕获模块
提供两种捕获模式:
  1. 区域框选 - 拖拽框选屏幕区域，保存为模板图片
  2. 坐标捕获 - 点击屏幕任意位置，记录坐标

覆盖层复用主窗口的 root, 确保与 StringVar/日志队列在同一事件循环中联动。
"""
import os
import tkinter as tk
from typing import Optional, Tuple
from datetime import datetime
from PIL import Image, ImageGrab, ImageTk


class ScreenCapture:
    """屏幕捕获工具，封装区域选择和坐标捕获的覆盖窗口"""

    @staticmethod
    def capture_region(parent: tk.Tk, image_dir: str = "./images") -> Optional[str]:
        """
        打开全屏覆盖窗口，用户拖拽框选区域后保存为模板图片。

        Args:
            parent:    主窗口 root (用于复用事件循环)
            image_dir: 模板图片保存目录

        Returns:
            保存的图片文件路径，用户取消则返回 None
        """
        overlay = _RegionCaptureOverlay(parent, image_dir)
        return overlay.run()

    @staticmethod
    def capture_point(parent: tk.Tk) -> Optional[Tuple[int, int]]:
        """
        打开透明覆盖窗口，用户点击屏幕任意位置捕获坐标。

        Args:
            parent: 主窗口 root (用于复用事件循环, 确保日志联动)

        Returns:
            (x, y) 坐标，用户取消则返回 None
        """
        overlay = _PointCaptureOverlay(parent)
        return overlay.run()


class _RegionCaptureOverlay:
    """区域框选覆盖窗口"""

    def __init__(self, parent: tk.Tk, image_dir: str):
        self.image_dir = image_dir
        self.result: Optional[str] = None

        # 截取全屏
        self.screenshot = ImageGrab.grab()
        self.sw = self.screenshot.width
        self.sh = self.screenshot.height

        # 转换为 tk PhotoImage (使用 parent 的 Tk 实例)
        self.photo = ImageTk.PhotoImage(self.screenshot)

        # 全屏覆盖窗口 (复用 parent)
        self.top = tk.Toplevel(parent)
        self.top.attributes('-fullscreen', True)
        self.top.attributes('-topmost', True)
        self.top.configure(cursor='cross')

        self.canvas = tk.Canvas(
            self.top, width=self.sw, height=self.sh,
            highlightthickness=0, bg='black'
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # 显示截图
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo)

        # 选择状态
        self.start_x: int = 0
        self.start_y: int = 0
        self.rect_id = None

        # 提示文字
        self.hint_id = self.canvas.create_text(
            self.sw // 2, self.sh - 40,
            text="拖拽鼠标框选目标区域 | 右键取消 | 框选后按 Enter 确认保存",
            fill='#00ff00', font=('Microsoft YaHei', 14),
            anchor=tk.CENTER
        )
        hint_bbox = self.canvas.bbox(self.hint_id)
        if hint_bbox:
            self.hint_bg = self.canvas.create_rectangle(
                hint_bbox, fill='black', outline='', stipple='gray50'
            )
            self.canvas.tag_lower(self.hint_bg, self.hint_id)

        # 预览标签
        self.preview_label = tk.Label(
            self.top, text='', bg='black', fg='#00ff00',
            font=('Consolas', 11), justify=tk.LEFT
        )

        self._bind_events()

    def _bind_events(self):
        self.canvas.bind('<ButtonPress-1>', self._on_press)
        self.canvas.bind('<B1-Motion>', self._on_drag)
        self.canvas.bind('<ButtonRelease-1>', self._on_release)
        self.canvas.bind('<Button-3>', self._on_cancel)
        self.top.bind('<Escape>', self._on_cancel)
        self.top.bind('<Return>', self._on_confirm)
        self.top.bind('<Key-space>', self._on_confirm)

    def _on_press(self, event):
        self.start_x, self.start_y = event.x, event.y
        if self.rect_id:
            self.canvas.delete(self.rect_id)
            self.preview_label.place_forget()

    def _on_drag(self, event):
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(
            self.start_x, self.start_y, event.x, event.y,
            outline='#00ff00', width=2, dash=(5, 3)
        )

    def _on_release(self, event):
        if self.rect_id:
            self.canvas.delete(self.rect_id)
        self.rect_id = self.canvas.create_rectangle(
            self.start_x, self.start_y, event.x, event.y,
            outline='#00ff00', width=2
        )
        x1, y1 = min(self.start_x, event.x), min(self.start_y, event.y)
        x2, y2 = max(self.start_x, event.x), max(self.start_y, event.y)
        self.preview_label.configure(
            text=f"  区域: ({x1}, {y1})  尺寸: {x2-x1}x{y2-y1}")
        self.preview_label.place(x=10, y=10)

    def _on_confirm(self, event=None):
        if not self.rect_id:
            return
        coords = self.canvas.coords(self.rect_id)
        if len(coords) < 4:
            return
        x1, y1, x2, y2 = [int(c) for c in coords]
        x1, x2 = min(x1, x2), max(x1, x2)
        y1, y2 = min(y1, y2), max(y1, y2)
        if x2 - x1 < 5 or y2 - y1 < 5:
            return
        os.makedirs(self.image_dir, exist_ok=True)
        crop = self.screenshot.crop((x1, y1, x2, y2))
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"capture_{timestamp}.png"
        filepath = os.path.join(self.image_dir, filename)
        crop.save(filepath)
        self.result = filepath
        self._close()

    def _on_cancel(self, event=None):
        self._close()

    def _close(self):
        self.top.destroy()

    def run(self) -> Optional[str]:
        self.top.lift()
        self.top.focus_force()
        self.top.grab_set()       # 模态：拦截所有事件到此窗口
        self.top.wait_window()    # 阻塞直到窗口关闭 (同一事件循环)
        return self.result


class _PointCaptureOverlay:
    """坐标捕获覆盖窗口 (复用主窗口 root, 确保日志联动)"""

    def __init__(self, parent: tk.Tk):
        self.result: Optional[Tuple[int, int]] = None
        self.parent = parent

        # 使用 parent 获取屏幕尺寸
        self.sw = parent.winfo_screenwidth()
        self.sh = parent.winfo_screenheight()

        # 全屏透明覆盖窗口 (Toplevel of parent)
        self.top = tk.Toplevel(parent)
        self.top.attributes('-fullscreen', True)
        self.top.attributes('-topmost', True)
        self.top.attributes('-alpha', 0.01)
        self.top.configure(cursor='crosshair')

        self.canvas = tk.Canvas(
            self.top, width=self.sw, height=self.sh,
            highlightthickness=0, bg='black'
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # 十字准线
        self.h_line = self.canvas.create_line(
            0, 0, self.sw, 0, fill='#ff0000', width=1, dash=(4, 4))
        self.v_line = self.canvas.create_line(
            0, 0, 0, self.sh, fill='#ff0000', width=1, dash=(4, 4))

        # 坐标提示标签
        self.coord_label = tk.Label(
            self.top, text='', bg='#333333', fg='#00ff00',
            font=('Consolas', 13), padx=8, pady=3)

        # 底部提示
        self.hint_label = tk.Label(
            self.top,
            text='移动鼠标到目标位置，点击左键捕获坐标 | 右键或 ESC 取消',
            bg='#222222', fg='#ffcc00',
            font=('Microsoft YaHei', 13), padx=16, pady=8)
        self.hint_label.pack(side=tk.BOTTOM, pady=20)

        self._bind_events()

    def _bind_events(self):
        self.canvas.bind('<Motion>', self._on_motion)
        self.canvas.bind('<Button-1>', self._on_click)
        self.canvas.bind('<Button-3>', self._on_cancel)
        self.top.bind('<Escape>', self._on_cancel)

    def _on_motion(self, event):
        self.canvas.coords(self.h_line, 0, event.y, self.sw, event.y)
        self.canvas.coords(self.v_line, event.x, 0, event.x, self.sh)
        self.coord_label.configure(text=f' X: {event.x:5d}  Y: {event.y:5d} ')
        lx = event.x + 20
        ly = event.y + 20
        if lx + 150 > self.sw:
            lx = event.x - 160
        if ly + 30 > self.sh:
            ly = event.y - 50
        self.coord_label.place(x=lx, y=ly)

    def _on_click(self, event):
        self.result = (event.x, event.y)
        # 使用 loguru 输出捕获日志 (与右侧日志面板共享)
        try:
            from loguru import logger
            logger.info(f"鼠标捕获坐标: X={event.x}, Y={event.y}")
        except Exception:
            print(f"[坐标捕获] X={event.x}, Y={event.y}")
        self._close()

    def _on_cancel(self, event=None):
        self._close()

    def _close(self):
        self.top.destroy()

    def run(self) -> Optional[Tuple[int, int]]:
        self.top.lift()
        self.top.focus_force()
        self.top.grab_set()       # 模态
        self.top.wait_window()    # 阻塞直到关闭 (同一事件循环, 联动正常)
        return self.result
