"""
主 GUI 窗口
提供任务管理、模板截图、坐标捕获、运行日志等功能
"""
import os
import sys
import time
import queue
import threading
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
from PIL import Image, ImageTk
import yaml
from loguru import logger

from .capture import ScreenCapture


# ============================================================
# 任务配置描述
# ============================================================

TASK_META = {
    "treasure": {
        "name": "抢宝藏",
        "config_key": "treasure",
        "has_positions": False,
        "description": "两步图像识别: 检测可抢图标→点击→检测抢按钮→确认",
        "fields": [
            ("threshold",       "识别阈值 (0~1)",       "float",  "0.7"),
            ("treasure_icon",   "可抢图标模板",          "file",   "./images/ready.png"),
            ("treasure_button", "抢按钮模板",            "file",   "./images/click.png"),
            ("wait_for_dialog", "弹窗等待(秒)",          "float",  "0.8"),
            ("wait_after_grab", "抢后等待(秒)",          "float",  "1.0"),
        ],
    },
    "bandit_camp": {
        "name": "山贼营寨",
        "config_key": "bandit_camp",
        "has_positions": True,
        "description": "8步: 搜索→滑动→类型确认→搜索确认→攻击→集结→队伍确认→出征",
        "fields": [],
        "named_positions": [
            ("search_pos",          "① 搜索",           "search_delay"),
            ("swipe_start_pos",     "② 滑动起点",        None),
            ("swipe_end_pos",       "② 滑动终点",        "swipe_delay"),
            ("type_confirm_pos",    "③ 类型确认(山贼)",   "type_confirm_delay"),
            ("search_confirm_pos",  "④ 搜索确认",        "search_confirm_delay"),
            ("attack_pos",          "⑤ 攻击",           "attack_delay"),
            ("rally_pos",           "⑥ 发起集结",        "rally_delay"),
            ("team_confirm_pos",    "⑦ 队伍确认",        "team_confirm_delay"),
            ("dispatch_pos",        "⑧ 出征",           None),
        ],
    },
    "sanguo_bandit": {
        "name": "流寇刷怪",
        "config_key": "sanguo_bandit",
        "has_positions": True,
        "description": "7步: 搜索→滑动→类型确认→搜索确认→攻击→队伍确认→出征",
        "fields": [],
        "named_positions": [
            ("search_pos",          "① 搜索",           "search_delay"),
            ("swipe_start_pos",     "② 滑动起点",        None),
            ("swipe_end_pos",       "② 滑动终点",        "swipe_delay"),
            ("type_confirm_pos",    "③ 类型确认",        "type_confirm_delay"),
            ("search_confirm_pos",  "④ 搜索确认",        "search_confirm_delay"),
            ("attack_pos",          "⑤ 攻击",           "attack_delay"),
            ("team_confirm_pos",    "⑥ 队伍确认",        "team_confirm_delay"),
            ("dispatch_pos",        "⑦ 出征",           None),
        ],
    },
    "heroes": {
        "name": "群雄混战",
        "config_key": "heroes",
        "has_positions": True,
        "description": "点击坐标→等40s战斗→确认结果→循环",
        "fields": [
            ("battle_wait",  "战斗等待(秒)",   "int",  "40"),
            ("confirm_pos",  "确认结果坐标",    "str",  "[1080, 570]"),
        ],
    },
    "train": {
        "name": "训练士兵",
        "config_key": "train_soldiers",
        "has_positions": True,
        "description": "点击9个兵种→返回初始→9h后重复",
        "fields": [
            ("return_pos",   "返回初始坐标",    "str",  "[1230, 790]"),
        ],
    },
    "huatuo": {
        "name": "华佗任务",
        "config_key": "huatuo",
        "has_positions": True,
        "description": "自动执行华佗任务",
        "fields": [],
    },
    "challenge": {
        "name": "英雄挑战",
        "config_key": "hero_challenge",
        "has_positions": True,
        "description": "每隔N秒执行一次点击序列 (第2个位置后多等1s处理弹窗)",
        "fields": [
            ("popup_extra_wait", "弹窗额外等待(秒)", "float", "1"),
        ],
    },
    "garrison": {
        "name": "驻防派遣",
        "config_key": "garrison",
        "has_positions": True,
        "description": "自动派遣武将驻防",
        "fields": [
            ("first_launch", "首次启动(HH:MM)",  "str",   ""),
            ("delay",        "延迟(秒)",          "float", "1.0"),
            ("troop_count",  "派遣队数",          "int",   "2"),
        ],
    },
    "resource": {
        "name": "资源采集",
        "config_key": "resource_collection",
        "has_positions": True,
        "description": "采集肉/木/煤/铁 (4个子项)",
        "fields": [],
    },
    "custom": {
        "name": "自定义",
        "config_key": "custom",
        "has_positions": False,
        "description": "自由组合点击和滑动动作，自定义每步延迟",
        "fields": [],
        "is_custom": True,
    },
}


# ============================================================
# 主窗口
# ============================================================

class MainWindow:
    """三国：冰河时代 Airtest 自动化 - GUI 主窗口"""

    def __init__(self, config_path: str = "config/settings.yaml"):
        self.config_path = config_path
        self.config: dict = {}
        self.automator = None
        self._log_queue = queue.Queue()
        self._automator_thread = None

        # 架设 loguru → GUI 日志桥接 (让所有 logger.info 都显示在右侧面板)
        self._loguru_handler = logger.add(
            self._loguru_to_queue,
            format="{level.name}|{time:HH:mm:ss}|{message}",
            level="DEBUG",
        )

        # 加载配置
        self._load_config()

        # 创建主窗口
        self.root = tk.Tk()
        self.root.title("三国：冰河时代 Airtest 自动化")
        self.root.geometry("980x680")
        self.root.minsize(860, 600)

        # 持久化变量（必须在 _load_tasks 之前创建）
        self._last_capture_var = tk.StringVar(value="(尚未捕获)")
        self._single_task_key = None

        # 设置图标 (可选)
        try:
            self.root.iconbitmap(default='')
        except Exception:
            pass

        # 样式
        self._setup_style()

        # 构建界面
        self._build_ui()

        # 加载数据
        self._load_tasks()
        self._load_templates()

        # 启动日志轮询
        self._poll_log_queue()

        # 绑定关闭事件
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _loguru_to_queue(self, formatted: str):
        """loguru sink: 将格式化日志投入 GUI 队列"""
        try:
            parts = formatted.split("|", 2)
            level = parts[0] if len(parts) > 0 else "INFO"
            message = parts[2] if len(parts) > 2 else formatted
            self._log_queue.put((message, level, datetime.now()))
        except Exception:
            pass

    # ============================================================
    # 配置管理
    # ============================================================

    def _load_config(self):
        """加载 YAML 配置"""
        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as f:
                self.config = yaml.safe_load(f) or {}
        else:
            self.config = {}

    def save_config(self):
        """保存配置到 YAML 文件"""
        # 先将 GUI 中的设置同步到 config dict
        self._sync_ui_to_config()
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                yaml.dump(self.config, f, allow_unicode=True, default_flow_style=False, sort_keys=False)
            self._log_to_gui(f"配置已保存到 {self.config_path}", "INFO")
            return True
        except Exception as e:
            messagebox.showerror("保存失败", f"无法保存配置文件:\n{e}")
            return False

    def _sync_ui_to_config(self):
        """将 GUI 控件中的值同步回 config dict"""
        # 先保存当前显示的任务设置
        self._sync_settings_to_config()

        # 再保存其他所有任务
        for task_key in TASK_META:
            meta = TASK_META[task_key]
            cfg_key = meta["config_key"]
            if cfg_key not in self.config:
                self.config[cfg_key] = {}

            if task_key in self._settings_widgets:
                self._save_settings_for_task(task_key)
            else:
                # 未被选中过的任务，从 _task_vars 同步 enabled
                if task_key in self._task_vars:
                    self.config[cfg_key]["enabled"] = self._task_vars[task_key].get()

    def _sync_config_to_ui(self):
        """将 config dict 中的值同步到 GUI 控件"""
        for task_key, meta in TASK_META.items():
            cfg_key = meta["config_key"]
            cfg = self.config.get(cfg_key, {})

            if task_key in self._task_vars:
                self._task_vars[task_key].set(cfg.get("enabled", True))

        self._refresh_task_list_display()
        self._on_task_select()

    # ============================================================
    # 样式
    # ============================================================

    def _setup_style(self):
        style = ttk.Style()
        style.theme_use('clam')

        # 颜色方案
        self.colors = {
            'bg': '#2b2b2b',
            'fg': '#e0e0e0',
            'select_bg': '#3c6e47',
            'btn_bg': '#3a3a3a',
            'btn_active': '#4a7a55',
            'danger': '#b33a3a',
            'warn': '#cc8800',
            'accent': '#3c6e47',
        }

        self.root.configure(bg=self.colors['bg'])

        style.configure('TNotebook', background=self.colors['bg'], borderwidth=0)
        style.configure('TNotebook.Tab', padding=[12, 6], font=('Microsoft YaHei', 10))
        style.map('TNotebook.Tab', selected=[('background', self.colors['select_bg'])])
        style.configure('TFrame', background=self.colors['bg'])
        style.configure('TLabelframe', background=self.colors['bg'], foreground=self.colors['fg'])
        style.configure('TLabelframe.Label', background=self.colors['bg'], foreground=self.colors['fg'],
                        font=('Microsoft YaHei', 10, 'bold'))
        style.configure('TCheckbutton', background=self.colors['bg'], foreground=self.colors['fg'],
                        font=('Microsoft YaHei', 10))
        style.configure('TButton', font=('Microsoft YaHei', 10), padding=[10, 4])
        style.configure('TLabel', background=self.colors['bg'], foreground=self.colors['fg'],
                        font=('Microsoft YaHei', 10))
        style.configure('TEntry', font=('Microsoft YaHei', 10))
        style.configure('TCombobox', font=('Microsoft YaHei', 10))

        # 大按钮样式
        style.configure('Big.TButton', font=('Microsoft YaHei', 12, 'bold'), padding=[16, 8])
        style.configure('Success.TButton', background=self.colors['accent'])
        style.configure('Danger.TButton', background=self.colors['danger'])

    # ============================================================
    # 界面构建
    # ============================================================

    def _build_ui(self):
        """构建主界面"""
        # 顶部标题栏
        self._build_header()

        # ── 主区域: 左侧 Notebook + 右侧日志 ──
        main_pane = tk.PanedWindow(self.root, orient=tk.HORIZONTAL,
                                   bg=self.colors['bg'], sashwidth=3)
        main_pane.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 4))

        # 左侧: Notebook (3 个 Tab)
        self.notebook = ttk.Notebook(main_pane)
        self.tab_tasks = ttk.Frame(self.notebook)
        self.tab_templates = ttk.Frame(self.notebook)

        self.notebook.add(self.tab_tasks, text="  📋 任务控制  ")
        self.notebook.add(self.tab_templates, text="  🖼️ 模板管理  ")

        self._build_tasks_tab()
        self._build_templates_tab()

        # 右侧: 日志面板 (始终可见)
        log_panel = tk.Frame(main_pane, bg=self.colors['bg'])
        self._build_log_panel(log_panel)

        main_pane.add(self.notebook, width=700, minsize=500)
        main_pane.add(log_panel, width=240, minsize=180)

        # 底部状态栏
        self._build_statusbar()

    def _build_header(self):
        """顶部标题栏"""
        header = tk.Frame(self.root, bg=self.colors['select_bg'], height=46)
        header.pack(fill=tk.X, padx=8, pady=(8, 0))
        header.pack_propagate(False)

        title = tk.Label(
            header,
            text="🎮 三国：冰河时代 Airtest 自动化",
            font=('Microsoft YaHei', 16, 'bold'),
            fg='white', bg=self.colors['select_bg']
        )
        title.pack(side=tk.LEFT, padx=16, pady=8)

        # 设备状态指示
        self.device_label = tk.Label(
            header,
            text="⚫ 未连接",
            font=('Microsoft YaHei', 10),
            fg='#ff9999', bg=self.colors['select_bg']
        )
        self.device_label.pack(side=tk.RIGHT, padx=16, pady=8)

    def _build_tasks_tab(self):
        """构建任务控制 Tab (左侧任务列表 + 右侧设置面板)"""
        # ── 主容器：左右分栏 ──
        paned = tk.PanedWindow(self.tab_tasks, orient=tk.HORIZONTAL,
                               bg=self.colors['bg'], sashwidth=3)
        paned.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        # ═══ 左侧：任务列表 ═══
        left_frame = ttk.Labelframe(paned, text="任务列表")
        left_frame.pack_propagate(False)  # will be set by paned

        # 工具栏
        list_toolbar = tk.Frame(left_frame, bg=self.colors['bg'])
        list_toolbar.pack(fill=tk.X, padx=4, pady=(4, 2))

        self._select_all_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(list_toolbar, text="全选", variable=self._select_all_var,
                        command=self._toggle_all_tasks).pack(side=tk.LEFT)

        self.task_listbox = tk.Listbox(
            left_frame,
            bg=self.colors['btn_bg'], fg=self.colors['fg'],
            font=('Microsoft YaHei', 10),
            selectbackground=self.colors['select_bg'],
            activestyle='none',
            borderwidth=0, highlightthickness=0,
            exportselection=False,
        )
        self.task_listbox.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))
        self.task_listbox.bind('<<ListboxSelect>>', self._on_task_select)
        # 双击切换启用状态
        self.task_listbox.bind('<Double-Button-1>', self._on_task_double_click)

        paned.add(left_frame, width=150, minsize=130)

        # ═══ 右侧：设置面板 ═══
        right_outer = tk.Frame(paned, bg=self.colors['bg'])
        right_outer.pack_propagate(False)

        # 设置面板（可滚动）
        settings_frame = ttk.Labelframe(right_outer, text="任务设置")
        settings_frame.pack(fill=tk.BOTH, expand=True, padx=(4, 0))

        self._settings_canvas = tk.Canvas(settings_frame, bg=self.colors['bg'], highlightthickness=0)
        self._settings_scrollbar = ttk.Scrollbar(settings_frame, orient=tk.VERTICAL,
                                                  command=self._settings_canvas.yview)
        self._settings_inner = tk.Frame(self._settings_canvas, bg=self.colors['bg'])

        self._settings_inner.bind("<Configure>",
            lambda e: self._settings_canvas.configure(scrollregion=self._settings_canvas.bbox("all")))

        self._settings_canvas.create_window((0, 0), window=self._settings_inner, anchor=tk.NW,
                                            tags=["settings_window"])
        self._settings_canvas.configure(yscrollcommand=self._settings_scrollbar.set)

        self._settings_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._settings_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # 设置面板鼠标滚轮
        def _on_settings_mousewheel(event):
            self._settings_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self._settings_canvas.bind("<Enter>",
            lambda e: self._settings_canvas.bind_all("<MouseWheel>", _on_settings_mousewheel))
        self._settings_canvas.bind("<Leave>",
            lambda e: self._settings_canvas.unbind_all("<MouseWheel>"))

        # 设置面板内的操作按钮
        settings_btns = tk.Frame(right_outer, bg=self.colors['bg'])
        settings_btns.pack(fill=tk.X, padx=(4, 0), pady=(6, 0))

        self.btn_start = ttk.Button(settings_btns, text="▶ 启动", style='Success.TButton',
                                    command=self._on_start)
        self.btn_start.pack(side=tk.LEFT, padx=2)

        self.btn_pause = ttk.Button(settings_btns, text="⏸ 暂停", command=self._on_pause, state=tk.DISABLED)
        self.btn_pause.pack(side=tk.LEFT, padx=2)

        self.btn_stop = ttk.Button(settings_btns, text="⏹ 停止", style='Danger.TButton',
                                   command=self._on_stop, state=tk.DISABLED)
        self.btn_stop.pack(side=tk.LEFT, padx=2)

        ttk.Button(settings_btns, text="💾 保存配置", command=self.save_config).pack(side=tk.RIGHT, padx=2)

        paned.add(right_outer, width=530, minsize=400)

        # 存储设置控件的 dict
        self._settings_widgets: Dict[str, dict] = {}

    def _build_templates_tab(self):
        """构建模板管理 Tab"""
        # 左侧：模板列表
        left_frame = ttk.Labelframe(self.tab_templates, text="模板列表")
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=6, pady=6)

        self.template_listbox = tk.Listbox(
            left_frame, bg=self.colors['btn_bg'], fg=self.colors['fg'],
            font=('Consolas', 10), selectbackground=self.colors['select_bg'],
            activestyle='none', borderwidth=0, highlightthickness=0
        )
        self.template_listbox.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.template_listbox.bind('<<ListboxSelect>>', self._on_template_select)

        # 右侧：预览和操作
        right_frame = tk.Frame(self.tab_templates, bg=self.colors['bg'])
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(0, 6), pady=6, ipadx=8)

        # 预览
        preview_frame = ttk.Labelframe(right_frame, text="预览")
        preview_frame.pack(fill=tk.X, padx=0, pady=(0, 10))

        self.template_preview = tk.Label(
            preview_frame, text="(选择模板预览)", bg=self.colors['btn_bg'],
            fg='#666', font=('Microsoft YaHei', 10), width=30, height=10
        )
        self.template_preview.pack(padx=10, pady=10)

        # 模板信息
        info_frame = ttk.Labelframe(right_frame, text="模板信息")
        info_frame.pack(fill=tk.X, padx=0, pady=(0, 10))

        self.template_info = tk.Label(
            info_frame, text="文件名: -\n尺寸: -\n路径: -",
            font=('Consolas', 10), fg=self.colors['fg'], bg=self.colors['bg'],
            justify=tk.LEFT, anchor=tk.W
        )
        self.template_info.pack(fill=tk.X, padx=10, pady=8)

        # 操作按钮
        op_frame = tk.Frame(right_frame, bg=self.colors['bg'])
        op_frame.pack(fill=tk.X, padx=0, pady=0)

        self.btn_capture = ttk.Button(
            op_frame, text="📷 框选截图",
            command=self._on_capture_region
        )
        self.btn_capture.pack(fill=tk.X, pady=3)

        self.btn_delete_template = ttk.Button(
            op_frame, text="🗑️ 删除模板",
            command=self._on_delete_template
        )
        self.btn_delete_template.pack(fill=tk.X, pady=3)

        ttk.Button(
            op_frame, text="🔄 刷新列表",
            command=self._load_templates
        ).pack(fill=tk.X, pady=3)

    def _build_log_panel(self, parent: tk.Frame):
        """构建右侧日志面板 (始终可见)"""
        # 日志工具栏
        toolbar = tk.Frame(parent, bg=self.colors['bg'])
        toolbar.pack(fill=tk.X, padx=4, pady=(4, 2))

        ttk.Button(toolbar, text="清空", command=self._clear_log, width=5).pack(side=tk.LEFT, padx=1)
        ttk.Button(toolbar, text="复制", command=self._copy_log, width=5).pack(side=tk.LEFT, padx=1)

        # 自动滚动
        self._auto_scroll = tk.BooleanVar(value=True)
        ttk.Checkbutton(toolbar, text="滚动", variable=self._auto_scroll).pack(side=tk.RIGHT, padx=2)

        # 级别过滤
        self._log_level_var = tk.StringVar(value="DEBUG")
        log_combo = ttk.Combobox(
            toolbar, textvariable=self._log_level_var, state='readonly',
            values=["DEBUG", "INFO", "WARNING", "ERROR"], width=7
        )
        log_combo.pack(side=tk.RIGHT, padx=(4, 2))
        tk.Label(toolbar, text="级别", font=('Microsoft YaHei', 8),
                 fg='#888', bg=self.colors['bg']).pack(side=tk.RIGHT)

        # 日志文本框
        self.log_text = scrolledtext.ScrolledText(
            parent,
            font=('Consolas', 9),
            bg='#1a1a1a', fg='#d4d4d4',
            insertbackground='white',
            selectbackground=self.colors['select_bg'],
            borderwidth=0, highlightthickness=0,
            wrap=tk.WORD,
            state=tk.DISABLED
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))

        # 配置日志颜色标签
        self.log_text.tag_config("DEBUG", foreground="#888888")
        self.log_text.tag_config("INFO", foreground="#4ec94e")
        self.log_text.tag_config("WARNING", foreground="#cc8800")
        self.log_text.tag_config("ERROR", foreground="#e05555")
        self.log_text.tag_config("SUCCESS", foreground="#00ccff")
        self.log_text.tag_config("TIMESTAMP", foreground="#666666")

    def _build_statusbar(self):
        """底部状态栏"""
        self.statusbar = tk.Frame(self.root, bg=self.colors['btn_bg'], height=30)
        self.statusbar.pack(fill=tk.X, side=tk.BOTTOM, padx=8, pady=(0, 8))
        self.statusbar.pack_propagate(False)

        self.status_label = tk.Label(
            self.statusbar, text="就绪",
            font=('Microsoft YaHei', 9), fg='#aaa', bg=self.colors['btn_bg'],
            anchor=tk.W
        )
        self.status_label.pack(side=tk.LEFT, padx=12, pady=4)

        self.time_label = tk.Label(
            self.statusbar, text="",
            font=('Consolas', 9), fg='#888', bg=self.colors['btn_bg']
        )
        self.time_label.pack(side=tk.RIGHT, padx=12, pady=4)

    # ============================================================
    # 数据加载
    # ============================================================

    def _load_tasks(self):
        """加载任务列表 (Listbox 模式)"""
        self.task_listbox.delete(0, tk.END)
        self._task_vars = {}
        self._interval_vars = {}
        self._rounds_vars = {}
        self._task_enabled_indicators = {}

        for task_key, meta in TASK_META.items():
            cfg_key = meta["config_key"]
            cfg = self.config.get(cfg_key, {})

            enabled = cfg.get("enabled", True)
            self._task_vars[task_key] = tk.BooleanVar(value=enabled)

            # 格式化显示: 状态图标 + 名称 + 间隔/轮数摘要
            interval = cfg.get("interval", 60)
            rounds = cfg.get("rounds", 10)
            status = "✓" if enabled else "✗"
            label = f"  [{status}] {meta['name']}"
            self.task_listbox.insert(tk.END, label)

            # 存储摘要信息（用于恢复显示）
            self._task_enabled_indicators[task_key] = {
                "interval": interval,
                "rounds": rounds,
            }

        # 默认选中第一个
        if TASK_META:
            self.task_listbox.selection_set(0)
            self._on_task_select()

    def _refresh_task_list_display(self):
        """刷新任务列表的启用状态显示"""
        for i, (task_key, meta) in enumerate(TASK_META.items()):
            enabled = self._task_vars[task_key].get()
            status = "✓" if enabled else "✗"
            label = f"  [{status}] {meta['name']}"
            self.task_listbox.delete(i)
            self.task_listbox.insert(i, label)

        # 保持选中
        sel = self.task_listbox.curselection()
        if sel:
            self.task_listbox.selection_set(sel[0])

    def _get_selected_task_key(self) -> Optional[str]:
        """获取当前选中的任务 key"""
        sel = self.task_listbox.curselection()
        if not sel:
            return None
        idx = sel[0]
        keys = list(TASK_META.keys())
        if 0 <= idx < len(keys):
            return keys[idx]
        return None

    # ============================================================
    # 任务选择 & 设置面板
    # ============================================================

    def _on_task_select(self, event=None):
        """选中任务时更新右侧设置面板"""
        task_key = self._get_selected_task_key()
        if not task_key:
            return
        self._build_settings_panel(task_key)

    def _on_task_double_click(self, event=None):
        """双击切换启用状态"""
        task_key = self._get_selected_task_key()
        if not task_key:
            return
        var = self._task_vars[task_key]
        var.set(not var.get())
        self._refresh_task_list_display()
        # 刷新设置面板中的启用复选框
        self._on_task_select()

    def _build_settings_panel(self, task_key: str):
        """为指定任务构建设置面板"""
        # 保存当前设置到 config
        self._sync_settings_to_config()

        # 重置自定义步骤控件引用
        self._custom_widgets = []

        # 清空设置面板
        for w in self._settings_inner.winfo_children():
            w.destroy()

        meta = TASK_META[task_key]
        cfg_key = meta["config_key"]
        cfg = self.config.get(cfg_key, {})

        widgets = {}
        row = 0

        # ── 标题行 ──
        title = tk.Label(self._settings_inner,
                         text=f"⚙ {meta['name']}",
                         font=('Microsoft YaHei', 13, 'bold'),
                         fg=self.colors['fg'], bg=self.colors['bg'])
        title.grid(row=row, column=0, columnspan=3, sticky=tk.W, padx=12, pady=(10, 0))
        row += 1

        # ── 间隔 + 轮数 (同行) ──
        ctrl_frame = tk.Frame(self._settings_inner, bg=self.colors['bg'])
        ctrl_frame.grid(row=row, column=0, columnspan=3, sticky=tk.EW, padx=12, pady=(4, 6))
        row += 1

        tk.Label(ctrl_frame, text="间隔", font=('Microsoft YaHei', 9),
                 fg='#888', bg=self.colors['bg']).pack(side=tk.LEFT)
        var_interval = tk.StringVar(value=str(cfg.get("interval", 60)))
        tk.Entry(ctrl_frame, textvariable=var_interval, font=('Consolas', 10),
                 width=5, justify=tk.CENTER, bg=self.colors['btn_bg'],
                 fg=self.colors['fg'], insertbackground='white', relief=tk.FLAT,
                 ).pack(side=tk.LEFT, padx=2, ipady=2)
        tk.Label(ctrl_frame, text="秒", font=('Microsoft YaHei', 9),
                 fg='#888', bg=self.colors['bg']).pack(side=tk.LEFT)
        tk.Label(ctrl_frame, text="  |  ", font=('Microsoft YaHei', 9),
                 fg='#555', bg=self.colors['bg']).pack(side=tk.LEFT)
        tk.Label(ctrl_frame, text="轮数", font=('Microsoft YaHei', 9),
                 fg='#888', bg=self.colors['bg']).pack(side=tk.LEFT)
        var_rounds = tk.StringVar(value=str(cfg.get("rounds", 10)))
        tk.Entry(ctrl_frame, textvariable=var_rounds, font=('Consolas', 10),
                 width=5, justify=tk.CENTER, bg=self.colors['btn_bg'],
                 fg=self.colors['fg'], insertbackground='white', relief=tk.FLAT,
                 ).pack(side=tk.LEFT, padx=2, ipady=2)
        tk.Label(ctrl_frame, text="轮", font=('Microsoft YaHei', 9),
                 fg='#888', bg=self.colors['bg']).pack(side=tk.LEFT)

        widgets["interval"] = var_interval
        widgets["rounds"] = var_rounds

        sep1 = tk.Frame(self._settings_inner, bg='#444', height=1)
        sep1.grid(row=row, column=0, columnspan=3, sticky=tk.EW, padx=12, pady=(4, 4))
        row += 1

        # ── 专属设置 ──
        fields = meta.get("fields", [])
        if fields:
            sep2 = tk.Frame(self._settings_inner, bg='#444', height=1)
            sep2.grid(row=row, column=0, columnspan=2, sticky=tk.EW, padx=12, pady=(10, 4))
            row += 1

            sec2 = tk.Label(self._settings_inner, text="▸ 专属设置",
                            font=('Microsoft YaHei', 10, 'bold'),
                            fg=self.colors['accent'], bg=self.colors['bg'])
            sec2.grid(row=row, column=0, columnspan=2, sticky=tk.W, padx=12, pady=(4, 6))
            row += 1

            for fkey, flabel, ftype, fdefault in fields:
                tk.Label(self._settings_inner, text=f"{flabel}:",
                         font=('Microsoft YaHei', 10), fg=self.colors['fg'], bg=self.colors['bg']
                         ).grid(row=row, column=0, sticky=tk.W, padx=(20, 4), pady=3)

                if ftype == "file":
                    # 文件路径 + 浏览按钮
                    file_frame = tk.Frame(self._settings_inner, bg=self.colors['bg'])
                    file_frame.grid(row=row, column=1, sticky=tk.EW, padx=4, pady=3)

                    val = cfg.get(fkey, fdefault)
                    var_file = tk.StringVar(value=str(val))
                    fe = tk.Entry(file_frame, textvariable=var_file,
                                  font=('Consolas', 9), width=28,
                                  bg=self.colors['btn_bg'], fg=self.colors['fg'],
                                  insertbackground='white', relief=tk.FLAT)
                    fe.pack(side=tk.LEFT, ipady=2)

                    # 从模板列表中选择
                    def _pick_template(v=var_file):
                        image_dir = self.config.get("global", {}).get("screenshot_dir", "./images")
                        if os.path.isdir(image_dir):
                            pngs = [f for f in os.listdir(image_dir) if f.lower().endswith('.png')]
                            if pngs:
                                # 简单选择菜单
                                menu = tk.Menu(self.root, tearoff=0,
                                               bg=self.colors['btn_bg'], fg=self.colors['fg'])
                                for p in pngs:
                                    menu.add_command(
                                        label=p,
                                        command=lambda pp=p: v.set(f"./images/{pp}")
                                    )
                                menu.post(fe.winfo_rootx(), fe.winfo_rooty() + fe.winfo_height())
                            else:
                                messagebox.showinfo("提示", "images 目录中暂无 PNG 文件")

                    ttk.Button(file_frame, text="📁", width=3,
                               command=_pick_template).pack(side=tk.LEFT, padx=(4, 0))
                    widgets[fkey] = var_file

                elif ftype in ("float", "int", "str"):
                    val = cfg.get(fkey, fdefault)
                    var = tk.StringVar(value=str(val))
                    ent = tk.Entry(self._settings_inner, textvariable=var,
                                   font=('Consolas', 11), width=22, justify=tk.CENTER,
                                   bg=self.colors['btn_bg'], fg=self.colors['fg'],
                                   insertbackground='white', relief=tk.FLAT)
                    ent.grid(row=row, column=1, sticky=tk.W, padx=4, pady=3, ipady=2)
                    widgets[fkey] = var

                row += 1

        # ── 自定义步骤构建器 ──
        if meta.get("is_custom"):
            sep_cust = tk.Frame(self._settings_inner, bg='#444', height=1)
            sep_cust.grid(row=row, column=0, columnspan=3, sticky=tk.EW, padx=12, pady=(10, 4))
            row += 1

            sec_cust = tk.Label(self._settings_inner, text="▸ 自定义步骤序列",
                               font=('Microsoft YaHei', 10, 'bold'),
                               fg=self.colors['accent'], bg=self.colors['bg'])
            sec_cust.grid(row=row, column=0, columnspan=3, sticky=tk.W, padx=12, pady=(4, 2))
            row += 1

            # ── 配置存档管理 ──
            profile_frame = tk.Frame(self._settings_inner, bg=self.colors['bg'])
            profile_frame.grid(row=row, column=0, columnspan=3, sticky=tk.EW, padx=12, pady=2)
            row += 1

            tk.Label(profile_frame, text="配置名称:",
                     font=('Microsoft YaHei', 9), fg=self.colors['fg'],
                     bg=self.colors['bg']).pack(side=tk.LEFT)
            self._profile_name_var = tk.StringVar()
            tk.Entry(profile_frame, textvariable=self._profile_name_var,
                     font=('Microsoft YaHei', 10), width=14,
                     bg=self.colors['btn_bg'], fg=self.colors['fg'],
                     insertbackground='white', relief=tk.FLAT,
                     ).pack(side=tk.LEFT, padx=4, ipady=2)
            ttk.Button(profile_frame, text="💾 保存为配置",
                       command=lambda: self._custom_save_profile(task_key)
                       ).pack(side=tk.LEFT, padx=2)

            # 已存配置列表
            profiles = cfg.get("profiles", {})
            if profiles:
                profile_list_frame = tk.Frame(self._settings_inner, bg=self.colors['bg'])
                profile_list_frame.grid(row=row, column=0, columnspan=3,
                                        sticky=tk.EW, padx=12, pady=2)
                row += 1

                tk.Label(profile_list_frame, text="已存配置:",
                         font=('Microsoft YaHei', 9), fg='#888',
                         bg=self.colors['bg']).pack(side=tk.LEFT)
                profile_names = list(profiles.keys())
                self._profile_combo_var = tk.StringVar()
                combo = ttk.Combobox(profile_list_frame,
                                     textvariable=self._profile_combo_var,
                                     values=profile_names, state='readonly',
                                     font=('Microsoft YaHei', 9), width=14)
                combo.pack(side=tk.LEFT, padx=4)
                if profile_names:
                    combo.current(0)
                ttk.Button(profile_list_frame, text="📂 加载",
                           command=lambda: self._custom_load_profile(task_key)
                           ).pack(side=tk.LEFT, padx=2)
                ttk.Button(profile_list_frame, text="🗑 删除",
                           command=lambda: self._custom_delete_profile(task_key)
                           ).pack(side=tk.LEFT, padx=2)
            else:
                hint_p = tk.Label(self._settings_inner,
                                  text="  暂无存档，配置好步骤后可保存",
                                  font=('Microsoft YaHei', 8), fg='#666',
                                  bg=self.colors['bg'])
                hint_p.grid(row=row, column=0, columnspan=3, sticky=tk.W,
                            padx=12, pady=2)
                row += 1

            # ── 步骤编辑 ──
            sep_edit = tk.Frame(self._settings_inner, bg='#555', height=1)
            sep_edit.grid(row=row, column=0, columnspan=3, sticky=tk.EW,
                          padx=12, pady=(6, 2))
            row += 1

            add_frame = tk.Frame(self._settings_inner, bg=self.colors['bg'])
            add_frame.grid(row=row, column=0, columnspan=3, sticky=tk.EW, padx=12, pady=4)
            ttk.Button(add_frame, text="＋ 添加点击",
                       command=lambda: self._custom_add_step(task_key, "click")
                       ).pack(side=tk.LEFT, padx=2)
            ttk.Button(add_frame, text="＋ 添加滑动",
                       command=lambda: self._custom_add_step(task_key, "swipe")
                       ).pack(side=tk.LEFT, padx=2)
            ttk.Button(add_frame, text="清空",
                       command=lambda: self._custom_clear_steps(task_key)
                       ).pack(side=tk.RIGHT, padx=2)
            row += 1

            # 步骤列表容器
            steps_frame = tk.Frame(self._settings_inner, bg=self.colors['bg'])
            steps_frame.grid(row=row, column=0, columnspan=3, sticky=tk.EW, padx=8, pady=2)
            row += 1

            steps = cfg.get("steps", [])
            if not steps:
                hint = tk.Label(steps_frame,
                                text="  暂无步骤，点击上方按钮添加",
                                font=('Microsoft YaHei', 9), fg='#666', bg=self.colors['bg'])
                hint.pack(pady=8)

            self._custom_step_rows = []
            for i, step in enumerate(steps):
                self._custom_render_step(task_key, i, step, steps_frame)

            widgets["__custom_steps_frame__"] = steps_frame

        # ── 命名坐标 (每项带独立捕获按钮) ──
        named_positions = meta.get("named_positions", [])
        if named_positions:
            sep3 = tk.Frame(self._settings_inner, bg='#444', height=1)
            sep3.grid(row=row, column=0, columnspan=3, sticky=tk.EW, padx=12, pady=(10, 4))
            row += 1

            sec3 = tk.Label(self._settings_inner, text="▸ 步骤坐标 (每步点击一次)",
                           font=('Microsoft YaHei', 10, 'bold'),
                           fg=self.colors['accent'], bg=self.colors['bg'])
            sec3.grid(row=row, column=0, columnspan=3, sticky=tk.W, padx=12, pady=(4, 4))
            row += 1

            for entry in named_positions:
                # 支持 3 元组格式: (pos_key, label, delay_key or None)
                pos_key, pos_label = entry[0], entry[1]
                delay_key = entry[2] if len(entry) > 2 else None

                val = cfg.get(pos_key, [])
                x_str = str(val[0]) if len(val) >= 1 else ""
                y_str = str(val[1]) if len(val) >= 2 else ""

                # 标签 (宽度缩小)
                label_w = 10 if delay_key else 14
                tk.Label(self._settings_inner, text=f"{pos_label}:",
                         font=('Microsoft YaHei', 9), fg=self.colors['fg'],
                         bg=self.colors['bg'], width=label_w, anchor=tk.E
                         ).grid(row=row, column=0, sticky=tk.E, padx=(6, 2), pady=2)

                # X / Y 输入
                pos_frame = tk.Frame(self._settings_inner, bg=self.colors['bg'])
                pos_frame.grid(row=row, column=1, sticky=tk.W, padx=0, pady=2)

                x_var = tk.StringVar(value=x_str)
                tk.Entry(pos_frame, textvariable=x_var, font=('Consolas', 9),
                         width=5, justify=tk.CENTER,
                         bg=self.colors['btn_bg'], fg=self.colors['fg'],
                         insertbackground='white', relief=tk.FLAT
                         ).pack(side=tk.LEFT, ipady=1)
                tk.Label(pos_frame, text=",", font=('Consolas', 9),
                         fg='#888', bg=self.colors['bg']).pack(side=tk.LEFT)
                y_var = tk.StringVar(value=y_str)
                tk.Entry(pos_frame, textvariable=y_var, font=('Consolas', 9),
                         width=5, justify=tk.CENTER,
                         bg=self.colors['btn_bg'], fg=self.colors['fg'],
                         insertbackground='white', relief=tk.FLAT
                         ).pack(side=tk.LEFT, ipady=1)

                if delay_key:
                    # 延迟输入
                    tk.Label(pos_frame, text=" ↓", font=('Consolas', 8),
                             fg='#888', bg=self.colors['bg']).pack(side=tk.LEFT)
                    delay_val = cfg.get(delay_key, 1000)
                    delay_var = tk.StringVar(value=str(delay_val))
                    tk.Entry(pos_frame, textvariable=delay_var, font=('Consolas', 8),
                             width=5, justify=tk.CENTER,
                             bg=self.colors['btn_bg'], fg='#cc8800',
                             insertbackground='white', relief=tk.FLAT
                             ).pack(side=tk.LEFT, ipady=1)
                    tk.Label(pos_frame, text="ms", font=('Consolas', 7),
                             fg='#666', bg=self.colors['bg']).pack(side=tk.LEFT)
                    widgets[delay_key] = delay_var
                    widgets[pos_key] = (x_var, y_var)
                else:
                    widgets[pos_key] = (x_var, y_var)

                # 捕获按钮
                ttk.Button(self._settings_inner, text="📍", width=3,
                           command=lambda tk=task_key, pk=pos_key,
                                          xv=x_var, yv=y_var:
                           self._capture_for_named_pos(tk, pk, xv, yv)
                           ).grid(row=row, column=2, sticky=tk.W, padx=4, pady=2)

                row += 1

        # ── 坐标提示 (仅普通坐标任务) ──
        if meta.get("has_positions") and not named_positions:
            sep3 = tk.Frame(self._settings_inner, bg='#444', height=1)
            sep3.grid(row=row, column=0, columnspan=2, sticky=tk.EW, padx=12, pady=(10, 4))
            row += 1

            coord_hint = tk.Label(self._settings_inner,
                                  text="📍 点击坐标请在「坐标管理」Tab 中配置",
                                  font=('Microsoft YaHei', 9), fg='#cc8800', bg=self.colors['bg'])
            coord_hint.grid(row=row, column=0, columnspan=2, sticky=tk.W, padx=12, pady=4)
            row += 1

            if task_key == "resource":
                sub_hint = tk.Label(self._settings_inner,
                                    text="   资源采集含 4 个子项: 肉/木/煤/铁",
                                    font=('Microsoft YaHei', 8), fg='#888', bg=self.colors['bg'])
                sub_hint.grid(row=row, column=0, columnspan=2, sticky=tk.W, padx=12, pady=(0, 4))
                row += 1

        # ── 操作按钮 ──
        sep4 = tk.Frame(self._settings_inner, bg='#444', height=1)
        sep4.grid(row=row, column=0, columnspan=3, sticky=tk.EW, padx=12, pady=(8, 4))
        row += 1

        btn_row = tk.Frame(self._settings_inner, bg=self.colors['bg'])
        btn_row.grid(row=row, column=0, columnspan=3, sticky=tk.EW, padx=12, pady=4)

        ttk.Button(btn_row, text="💾 保存此任务配置",
                   command=self.save_config).pack(side=tk.LEFT, padx=2)

        # 每任务独立的启动/停止按钮
        is_single_running = getattr(self, '_single_task_key', None) == task_key
        single_btn_text = "⏹ 停止此任务" if is_single_running else "▶ 单独运行此任务"
        single_btn = ttk.Button(btn_row, text=single_btn_text,
                                command=lambda tk=task_key: self._toggle_single_task(tk))
        single_btn.pack(side=tk.LEFT, padx=2)
        widgets["__single_btn__"] = single_btn  # 存储以便更新状态

        if task_key == "treasure":
            ttk.Button(btn_row, text="📷 截取 ready.png",
                       command=lambda: self._capture_for_treasure("ready.png")).pack(side=tk.LEFT, padx=2)
            ttk.Button(btn_row, text="📷 截取 click.png",
                       command=lambda: self._capture_for_treasure("click.png")).pack(side=tk.LEFT, padx=2)

        row += 1

        # 存储
        self._settings_widgets[task_key] = widgets
        self._settings_canvas.yview_moveto(0)

    def _toggle_single_task(self, task_key: str):
        """切换单个任务的启动/停止"""
        if getattr(self, '_single_task_key', None) == task_key:
            self._stop_single_task()
        else:
            self._start_single_task(task_key)

    def _start_single_task(self, task_key: str):
        """单独运行指定任务"""
        self._sync_settings_to_config()
        self.save_config()

        # 如果全局自动化在运行，先停止
        if self.automator and self.automator.is_running:
            self.automator.stop()
            if self._automator_thread and self._automator_thread.is_alive():
                self._automator_thread.join(timeout=2)

        # 连接设备（如果未连接）
        if not self.automator:
            from core.automator import SanguoAutomator
            try:
                self.automator = SanguoAutomator(config_path=self.config_path)
                if not self.automator.connect():
                    messagebox.showerror("连接失败", "无法连接设备，请检查配置后重试。")
                    self.automator = None
                    return
            except Exception as e:
                messagebox.showerror("启动失败", str(e))
                return

            # 更新设备状态
            device_config = self.config.get("device", {})
            if self.automator.device._game_window_title:
                self.device_label.config(
                    text=f"🟢 微信小游戏 ({self.automator.device._game_window_title})",
                    fg='#99ff99')
            else:
                self.device_label.config(text=f"🟡 已连接 - 未检测到微信窗口", fg='#ffcc00')

        # 获取任务函数
        from tasks import (
            run_bandit_camp, run_sanguo_bandit,
            run_heroes, run_train_soldiers,
            run_huatuo, run_hero_challenge,
            run_garrison, run_resource_collection,
            run_treasure, run_custom,
        )
        TASK_FUNC_MAP = {
            "treasure": run_treasure, "bandit_camp": run_bandit_camp,
            "sanguo_bandit": run_sanguo_bandit, "heroes": run_heroes,
            "train": run_train_soldiers, "huatuo": run_huatuo,
            "challenge": run_hero_challenge, "garrison": run_garrison,
            "resource": run_resource_collection,
            "custom": run_custom,
        }

        func = TASK_FUNC_MAP.get(task_key)
        if not func:
            messagebox.showerror("错误", f"未知任务: {task_key}")
            return

        meta = TASK_META[task_key]
        cfg_key = meta["config_key"]
        cfg = self.config.get(cfg_key, {})

        # 启动
        self.automator._running = True
        self.automator._paused = False
        self._single_task_key = task_key
        self._automator_thread = threading.Thread(
            target=self._run_single_task_thread,
            args=(task_key, meta["name"], func, cfg),
            daemon=True
        )
        self._automator_thread.start()

        # 更新 UI
        self._log_to_gui(f"开始单独执行【{meta['name']}】", "SUCCESS")
        self.status_label.config(text=f"▶ {meta['name']} 运行中")
        self.btn_start.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.NORMAL)
        # 刷新设置面板按钮状态
        self._on_task_select()

    def _run_single_task_thread(self, task_key: str, name: str, func, cfg):
        """后台线程：执行单个任务 (轮次由 run_task_loop 内部控制)"""
        self.automator.ensure_game_foreground()
        try:
            self.automator.run_task_loop(name, func, cfg)
        except Exception as e:
            self._log_to_gui(f"任务 {name} 异常: {e}", "ERROR")
        self.root.after(0, self._on_single_task_stopped)

    def _stop_single_task(self):
        """停止单独运行的任务"""
        if self.automator:
            self.automator.stop()
        self._log_to_gui("任务已停止", "INFO")

    def _on_single_task_stopped(self):
        """单独任务停止后的清理"""
        self._single_task_key = None
        if self.automator:
            try:
                self.automator.disconnect()
            except Exception:
                pass
            self.automator = None
        self._automator_thread = None
        self.btn_start.config(state=tk.NORMAL)
        self.btn_pause.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.DISABLED)
        self.status_label.config(text="就绪")
        self.device_label.config(text="⚫ 未连接 (微信未检测)", fg='#ff9999')
        self._log_to_gui("任务已结束", "INFO")
        self._on_task_select()

    # ============================================================
    # 自定义步骤管理
    # ============================================================

    def _custom_add_step(self, task_key: str, step_type: str):
        """添加一个自定义步骤"""
        cfg = self.config.get("custom", {})
        steps = list(cfg.get("steps", []))
        new_step = {
            "type": step_type,
            "name": "点击" if step_type == "click" else "滑动",
            "delay_ms": 1000,
        }
        if step_type == "click":
            new_step["pos"] = [0, 0]
        else:
            new_step["start"] = [0, 0]
            new_step["end"] = [0, 0]
        steps.append(new_step)
        self.config["custom"]["steps"] = steps
        self._on_task_select()  # 重建面板

    def _custom_delete_step(self, task_key: str, index: int):
        """删除指定步骤"""
        cfg = self.config.get("custom", {})
        steps = list(cfg.get("steps", []))
        if 0 <= index < len(steps):
            steps.pop(index)
            self.config["custom"]["steps"] = steps
            self._on_task_select()

    def _custom_save_profile(self, task_key: str):
        """保存当前步骤为命名配置"""
        name = self._profile_name_var.get().strip()
        if not name:
            messagebox.showwarning("提示", "请输入配置名称")
            return
        self._sync_settings_to_config()
        self._save_settings_for_task(task_key)
        cfg = self.config.get("custom", {})
        steps = cfg.get("steps", [])
        if not steps:
            messagebox.showwarning("提示", "没有步骤可保存")
            return
        if "profiles" not in cfg:
            cfg["profiles"] = {}
        interval = cfg.get("interval", 60)
        rounds = cfg.get("rounds", 1)
        cfg["profiles"][name] = {
            "interval": interval,
            "rounds": rounds,
            "steps": steps,
        }
        self._profile_name_var.set("")
        self._log_to_gui(f"自定义配置已保存: {name}", "SUCCESS")
        self.save_config()
        self._on_task_select()

    def _custom_load_profile(self, task_key: str):
        """加载已存配置"""
        name = self._profile_combo_var.get()
        if not name:
            return
        cfg = self.config.get("custom", {})
        profiles = cfg.get("profiles", {})
        profile = profiles.get(name, {})
        if not profile:
            return
        cfg["steps"] = list(profile.get("steps", []))
        cfg["interval"] = profile.get("interval", 60)
        cfg["rounds"] = profile.get("rounds", 1)
        self._log_to_gui(f"已加载配置: {name} ({len(cfg['steps'])} 步)", "SUCCESS")
        self.save_config()
        self._on_task_select()

    def _custom_delete_profile(self, task_key: str):
        """删除已存配置"""
        name = self._profile_combo_var.get()
        if not name:
            return
        if not messagebox.askyesno("确认删除", f"确定要删除配置「{name}」吗？"):
            return
        cfg = self.config.get("custom", {})
        if "profiles" in cfg:
            cfg["profiles"].pop(name, None)
        self._log_to_gui(f"已删除配置: {name}", "INFO")
        self.save_config()
        self._on_task_select()

    def _custom_clear_steps(self, task_key: str):
        """清空所有步骤"""
        if not messagebox.askyesno("确认", "确定要清空所有自定义步骤吗？"):
            return
        self.config["custom"]["steps"] = []
        self._on_task_select()

    def _custom_move_step(self, task_key: str, index: int, direction: int):
        """移动步骤 (+1 下移, -1 上移)"""
        cfg = self.config.get("custom", {})
        steps = list(cfg.get("steps", []))
        new_idx = index + direction
        if 0 <= index < len(steps) and 0 <= new_idx < len(steps):
            steps[index], steps[new_idx] = steps[new_idx], steps[index]
            self.config["custom"]["steps"] = steps
            self._on_task_select()

    def _custom_render_step(self, task_key: str, index: int, step: dict,
                            parent: tk.Frame):
        """渲染单个自定义步骤行"""
        step_type = step.get("type", "click")
        row_bg = self.colors['bg'] if index % 2 == 0 else '#2e2e2e'
        row_frame = tk.Frame(parent, bg=row_bg)
        row_frame.pack(fill=tk.X, pady=1)

        # 序号 + 类型图标
        icon = "👆" if step_type == "click" else "↔"
        tk.Label(row_frame, text=f" {index+1}.{icon}",
                 font=('Microsoft YaHei', 9), fg=self.colors['fg'],
                 bg=row_bg, width=5).pack(side=tk.LEFT)

        # 名称
        name_var = tk.StringVar(value=step.get("name", ""))
        tk.Entry(row_frame, textvariable=name_var, font=('Microsoft YaHei', 9),
                 width=8, bg=self.colors['btn_bg'], fg=self.colors['fg'],
                 insertbackground='white', relief=tk.FLAT,
                 ).pack(side=tk.LEFT, padx=2, ipady=1)

        if step_type == "click":
            pos = step.get("pos", [0, 0])
            x_var = tk.StringVar(value=str(pos[0]) if len(pos) > 0 else "0")
            y_var = tk.StringVar(value=str(pos[1]) if len(pos) > 1 else "0")
            tk.Entry(row_frame, textvariable=x_var, font=('Consolas', 8),
                     width=5, justify=tk.CENTER, bg=self.colors['btn_bg'],
                     fg=self.colors['fg'], relief=tk.FLAT,
                     ).pack(side=tk.LEFT, padx=1, ipady=1)
            tk.Label(row_frame, text=",", font=('Consolas', 8),
                     fg='#888', bg=row_bg).pack(side=tk.LEFT)
            tk.Entry(row_frame, textvariable=y_var, font=('Consolas', 8),
                     width=5, justify=tk.CENTER, bg=self.colors['btn_bg'],
                     fg=self.colors['fg'], relief=tk.FLAT,
                     ).pack(side=tk.LEFT, padx=1, ipady=1)
            # 捕获按钮
            ttk.Button(row_frame, text="📍", width=2,
                       command=lambda i=index: self._custom_capture_pos(i)
                       ).pack(side=tk.LEFT, padx=2)
        else:
            start = step.get("start", [0, 0])
            end = step.get("end", [0, 0])
            sx_var = tk.StringVar(value=str(start[0]) if len(start) > 0 else "0")
            sy_var = tk.StringVar(value=str(start[1]) if len(start) > 1 else "0")
            ex_var = tk.StringVar(value=str(end[0]) if len(end) > 0 else "0")
            ey_var = tk.StringVar(value=str(end[1]) if len(end) > 1 else "0")
            # 起点
            tk.Label(row_frame, text="起:", font=('Consolas', 7),
                     fg='#888', bg=row_bg).pack(side=tk.LEFT)
            tk.Entry(row_frame, textvariable=sx_var, font=('Consolas', 8),
                     width=5, justify=tk.CENTER, bg=self.colors['btn_bg'],
                     fg=self.colors['fg'], relief=tk.FLAT,
                     ).pack(side=tk.LEFT, padx=1, ipady=1)
            tk.Label(row_frame, text=",", font=('Consolas', 8),
                     fg='#888', bg=row_bg).pack(side=tk.LEFT)
            tk.Entry(row_frame, textvariable=sy_var, font=('Consolas', 8),
                     width=5, justify=tk.CENTER, bg=self.colors['btn_bg'],
                     fg=self.colors['fg'], relief=tk.FLAT,
                     ).pack(side=tk.LEFT, padx=1, ipady=1)
            # 终点
            tk.Label(row_frame, text="→", font=('Consolas', 8),
                     fg='#888', bg=row_bg).pack(side=tk.LEFT, padx=2)
            tk.Entry(row_frame, textvariable=ex_var, font=('Consolas', 8),
                     width=5, justify=tk.CENTER, bg=self.colors['btn_bg'],
                     fg=self.colors['fg'], relief=tk.FLAT,
                     ).pack(side=tk.LEFT, padx=1, ipady=1)
            tk.Label(row_frame, text=",", font=('Consolas', 8),
                     fg='#888', bg=row_bg).pack(side=tk.LEFT)
            tk.Entry(row_frame, textvariable=ey_var, font=('Consolas', 8),
                     width=5, justify=tk.CENTER, bg=self.colors['btn_bg'],
                     fg=self.colors['fg'], relief=tk.FLAT,
                     ).pack(side=tk.LEFT, padx=1, ipady=1)

        # 延迟
        delay_var = tk.StringVar(value=str(step.get("delay_ms", 1000)))
        tk.Label(row_frame, text="↓", font=('Consolas', 7),
                 fg='#888', bg=row_bg).pack(side=tk.LEFT, padx=(4, 0))
        tk.Entry(row_frame, textvariable=delay_var, font=('Consolas', 8),
                 width=5, justify=tk.CENTER, bg=self.colors['btn_bg'],
                 fg='#cc8800', relief=tk.FLAT,
                 ).pack(side=tk.LEFT, padx=1, ipady=1)
        tk.Label(row_frame, text="ms", font=('Consolas', 7),
                 fg='#666', bg=row_bg).pack(side=tk.LEFT)

        # 操作按钮
        ttk.Button(row_frame, text="✕", width=2,
                   command=lambda i=index: self._custom_delete_step(task_key, i)
                   ).pack(side=tk.RIGHT, padx=1)
        ttk.Button(row_frame, text="↓", width=2,
                   command=lambda i=index: self._custom_move_step(task_key, i, 1)
                   ).pack(side=tk.RIGHT, padx=1)
        ttk.Button(row_frame, text="↑", width=2,
                   command=lambda i=index: self._custom_move_step(task_key, i, -1)
                   ).pack(side=tk.RIGHT, padx=1)

        # 存储 widget 引用以便保存时读取
        if not hasattr(self, '_custom_widgets'):
            self._custom_widgets = []
        self._custom_widgets.append({
            "type": step_type,
            "name_var": name_var,
            "delay_var": delay_var,
            "x_var": x_var if step_type == "click" else None,
            "y_var": y_var if step_type == "click" else None,
            "sx_var": sx_var if step_type == "swipe" else None,
            "sy_var": sy_var if step_type == "swipe" else None,
            "ex_var": ex_var if step_type == "swipe" else None,
            "ey_var": ey_var if step_type == "swipe" else None,
        })

    def _custom_capture_pos(self, index: int):
        """为自定义点击步骤捕获坐标"""
        try:
            result = ScreenCapture.capture_point(self.root)
            if result:
                x, y = result
                self._last_capture_var.set(f"[{x}, {y}]  ← 步骤{index+1}")
                self.root.update_idletasks()
                # 更新 config
                cfg = self.config.get("custom", {})
                steps = cfg.get("steps", [])
                if index < len(steps) and steps[index]["type"] == "click":
                    steps[index]["pos"] = [x, y]
                    self.config["custom"]["steps"] = steps
                    self._on_task_select()
        except Exception as e:
            self._log_to_gui(f"捕获失败: {e}", "ERROR")

    def _capture_for_named_pos(self, task_key: str, pos_key: str,
                                 x_var: tk.StringVar, y_var: tk.StringVar):
        """为命名坐标字段触发鼠标捕获（主窗口不最小化）"""
        self.status_label.config(text=f"🎯 捕获 {pos_key} - 在游戏画面上点击目标位置, ESC取消")

        try:
            result = ScreenCapture.capture_point(self.root)
            if result:
                x, y = result
                x_var.set(str(x))
                y_var.set(str(y))
                self._last_capture_var.set(f"[{x}, {y}]  ← {pos_key}")
                self._log_to_gui(f"坐标捕获: {pos_key} = [{x}, {y}]", "SUCCESS")
                self.status_label.config(text=f"已捕获: {pos_key} = [{x}, {y}]")
                self._save_settings_for_task(task_key)
            else:
                self.status_label.config(text="捕获已取消")
        except Exception as e:
            self._log_to_gui(f"坐标捕获异常: {e}", "ERROR")

    def _copy_last_capture(self):
        """复制最近捕获的坐标到剪贴板"""
        text = self._last_capture_var.get()
        if text and text != "(尚未捕获)":
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.status_label.config(text=f"📋 已复制: {text}")
        else:
            self.status_label.config(text="暂无捕获坐标可复制")

    def _on_setting_changed(self, task_key: str):
        """设置变更回调 (预留)"""
        pass

    def _capture_for_treasure(self, filename: str):
        """为抢宝藏任务截取指定模板"""
        image_dir = self.config.get("global", {}).get("screenshot_dir", "./images")
        os.makedirs(image_dir, exist_ok=True)

        # 如果文件已存在，询问
        target_path = os.path.join(image_dir, filename)
        if os.path.exists(target_path):
            if not messagebox.askyesno("确认覆盖", f"{filename} 已存在，是否覆盖？"):
                return

        self.status_label.config(text=f"📷 框选截图 → {filename} (Enter确认，ESC取消)")
        self.root.iconify()
        self.root.update()
        time.sleep(0.3)

        try:
            result = ScreenCapture.capture_region(self.root, image_dir)
            if result:
                # 重命名为目标文件名
                if os.path.basename(result) != filename:
                    new_path = os.path.join(image_dir, filename)
                    if os.path.exists(new_path):
                        os.remove(new_path)
                    os.rename(result, new_path)
                    result = new_path
                self._log_to_gui(f"模板已保存: {filename}", "SUCCESS")
                self._load_templates()
                messagebox.showinfo("截取成功", f"模板已保存:\n{filename}")
            else:
                self._log_to_gui("框选截图已取消", "DEBUG")
        except Exception as e:
            messagebox.showerror("截取失败", str(e))
            self._log_to_gui(f"截取异常: {e}", "ERROR")
        finally:
            self.root.deiconify()
            self.root.lift()
            self.root.focus_force()
            self.status_label.config(text="就绪")

    def _sync_settings_to_config(self):
        """将当前设置面板的值同步到 config"""
        sel = self.task_listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        keys = list(TASK_META.keys())
        if idx >= len(keys):
            return
        task_key = keys[idx]
        self._save_settings_for_task(task_key)

    def _save_settings_for_task(self, task_key: str):
        """保存指定任务的设置到 config dict"""
        if task_key not in self._settings_widgets:
            return
        meta = TASK_META[task_key]
        cfg_key = meta["config_key"]
        if cfg_key not in self.config:
            self.config[cfg_key] = {}

        w = self._settings_widgets[task_key]
        cfg = self.config[cfg_key]

        # 通用字段
        if "enabled" in w:
            cfg["enabled"] = w["enabled"].get()
        if "interval" in w:
            try:
                cfg["interval"] = int(w["interval"].get())
            except ValueError:
                pass
        if "rounds" in w:
            try:
                cfg["rounds"] = int(w["rounds"].get())
            except ValueError:
                pass

        # 专属字段
        for fkey, flabel, ftype, fdefault in meta.get("fields", []):
            if fkey in w:
                val = w[fkey].get()
                if ftype == "int":
                    try:
                        cfg[fkey] = int(val)
                    except ValueError:
                        cfg[fkey] = int(fdefault)
                elif ftype == "float":
                    try:
                        cfg[fkey] = float(val)
                    except ValueError:
                        cfg[fkey] = float(fdefault)
                else:
                    cfg[fkey] = val

        # 命名坐标字段 (存储为 [x, y] 列表, 含 delay)
        for entry in meta.get("named_positions", []):
            pos_key = entry[0]
            delay_key = entry[2] if len(entry) > 2 else None

            # 坐标
            if pos_key in w:
                x_var, y_var = w[pos_key]
                try:
                    x = int(x_var.get())
                    y = int(y_var.get())
                    cfg[pos_key] = [x, y]
                except ValueError:
                    pass

            # 延迟 (ms)
            if delay_key and delay_key in w:
                try:
                    cfg[delay_key] = int(w[delay_key].get())
                except ValueError:
                    pass

        # 自定义步骤 (从 _custom_widgets 收集)
        if meta.get("is_custom") and hasattr(self, '_custom_widgets') and self._custom_widgets:
            saved_steps = []
            for cw in self._custom_widgets:
                step = {"type": cw["type"]}
                try:
                    step["name"] = cw["name_var"].get()
                    step["delay_ms"] = int(cw["delay_var"].get())
                except ValueError:
                    pass
                if cw["type"] == "click":
                    try:
                        step["pos"] = [int(cw["x_var"].get()), int(cw["y_var"].get())]
                    except ValueError:
                        step["pos"] = [0, 0]
                else:
                    try:
                        step["start"] = [int(cw["sx_var"].get()), int(cw["sy_var"].get())]
                        step["end"]   = [int(cw["ex_var"].get()), int(cw["ey_var"].get())]
                    except ValueError:
                        step["start"] = [0, 0]
                        step["end"]   = [0, 0]
                saved_steps.append(step)
            cfg["steps"] = saved_steps

    def _load_templates(self):
        """加载模板图片列表到 Tab2"""
        self.template_listbox.delete(0, tk.END)

        image_dir = self.config.get("global", {}).get("screenshot_dir", "./images")
        if os.path.isdir(image_dir):
            for fname in sorted(os.listdir(image_dir)):
                if fname.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp')):
                    self.template_listbox.insert(tk.END, fname)

    # ============================================================
    # 事件处理 - 任务控制
    # ============================================================

    def _toggle_all_tasks(self):
        """全选/全不选任务"""
        val = self._select_all_var.get()
        for tk_key, var in self._task_vars.items():
            var.set(val)
        self._refresh_task_list_display()
        # 同步当前设置面板中的启用复选框
        task_key = self._get_selected_task_key()
        if task_key and task_key in self._settings_widgets:
            if "enabled" in self._settings_widgets[task_key]:
                self._settings_widgets[task_key]["enabled"].set(val)

    def _on_start(self):
        """启动自动化"""
        if not self.automator:
            # 延迟导入以避免循环依赖
            from core.automator import SanguoAutomator

            # 先保存当前配置
            self.save_config()

            try:
                self.automator = SanguoAutomator(config_path=self.config_path)
                if not self.automator.connect():
                    messagebox.showerror("连接失败", "无法连接设备，请检查配置后重试。")
                    self.automator = None
                    return
            except Exception as e:
                messagebox.showerror("启动失败", f"创建自动化引擎失败:\n{e}")
                return

            # 更新设备状态（含微信窗口检测信息）
            device_config = self.config.get("device", {})
            platform = device_config.get("platform", "windows")
            if self.automator.device._game_window_title:
                self.device_label.config(
                    text=f"🟢 微信小游戏 ({self.automator.device._game_window_title})",
                    fg='#99ff99')
            else:
                self.device_label.config(
                    text=f"🟡 已连接 - 未检测到微信窗口",
                    fg='#ffcc00')
                if not messagebox.askyesno(
                    "微信未检测到",
                    "未检测到微信窗口。\n\n"
                    "请确保:\n"
                    "1. 微信已打开\n"
                    "2. 小游戏已在运行中\n\n"
                    "是否仍然继续？（坐标会按全屏桌面计算）"):
                    self.automator.stop()
                    self.automator.disconnect()
                    self.automator = None
                    self.device_label.config(text="⚫ 未连接 (微信未检测)", fg='#ff9999')
                    self.btn_start.config(state=tk.NORMAL)
                    self.btn_pause.config(state=tk.DISABLED)
                    self.btn_stop.config(state=tk.DISABLED)
                    return

        # 注册要运行的任务
        enabled_tasks = []
        for task_key, var in self._task_vars.items():
            if var.get():
                cfg_key = TASK_META[task_key]["config_key"]
                cfg = self.config.get(cfg_key, {})
                enabled_tasks.append((task_key, cfg_key, cfg))

        if not enabled_tasks:
            messagebox.showwarning("提示", "请至少启用一个任务。")
            return

        # 清除单任务状态
        self._single_task_key = None

        # 在后台线程运行
        self.automator._running = True
        self.automator._paused = False
        self._automator_thread = threading.Thread(
            target=self._run_automation, args=(enabled_tasks,), daemon=True
        )
        self._automator_thread.start()

        # 更新按钮状态
        self.btn_start.config(state=tk.DISABLED)
        self.btn_pause.config(state=tk.NORMAL)
        self.btn_stop.config(state=tk.NORMAL)
        self.status_label.config(text="▶ 运行中 (全部)")
        self._log_to_gui("=" * 50, "INFO")
        self._log_to_gui("开始执行全部已启用任务", "INFO")

    def _run_automation(self, enabled_tasks):
        """后台线程：循环执行任务"""
        from tasks import (
            run_bandit_camp, run_sanguo_bandit,
            run_heroes, run_train_soldiers,
            run_huatuo, run_hero_challenge,
            run_garrison, run_resource_collection,
            run_treasure,
        )

        TASK_FUNC_MAP = {
            "treasure": run_treasure,
            "bandit_camp": run_bandit_camp,
            "sanguo_bandit": run_sanguo_bandit,
            "heroes": run_heroes,
            "train": run_train_soldiers,
            "huatuo": run_huatuo,
            "challenge": run_hero_challenge,
            "garrison": run_garrison,
            "resource": run_resource_collection,
            "custom": run_custom,
        }

        while self.automator and self.automator._running:
            for task_key, cfg_key, cfg in enabled_tasks:
                if not self.automator._running:
                    break
                while self.automator._paused:
                    time.sleep(0.2)

                func = TASK_FUNC_MAP.get(task_key)
                if func:
                    name = TASK_META[task_key]["name"]
                    try:
                        self.automator.run_task_loop(name, func, cfg)
                    except Exception as e:
                        self._log_to_gui(f"任务 {name} 异常: {e}", "ERROR")
            time.sleep(1)

        # 运行结束
        self.root.after(0, self._on_automation_stopped)

    def _on_pause(self):
        """暂停/继续"""
        if not self.automator:
            return
        if self.automator.is_paused:
            self.automator.resume()
            self.btn_pause.config(text="⏸  暂停")
            self.status_label.config(text="▶ 运行中")
            self._log_to_gui("自动化已继续", "INFO")
        else:
            self.automator.pause()
            self.btn_pause.config(text="▶  继续")
            self.status_label.config(text="⏸ 已暂停")
            self._log_to_gui("自动化已暂停", "INFO")

    def _on_stop(self):
        """停止自动化"""
        if self.automator:
            self.automator.stop()
            self._log_to_gui("正在停止自动化...", "INFO")

    def _on_automation_stopped(self):
        """自动化停止后的 GUI 更新（在主线程调用）"""
        self._single_task_key = None
        self.btn_start.config(state=tk.NORMAL)
        self.btn_pause.config(state=tk.DISABLED, text="⏸  暂停")
        self.btn_stop.config(state=tk.DISABLED)
        self.status_label.config(text="⏹ 已停止")
        self.device_label.config(text="⚫ 未连接 (微信未检测)", fg='#ff9999')

        if self.automator:
            try:
                self.automator.disconnect()
            except Exception:
                pass
            self.automator = None
        self._automator_thread = None
        self._log_to_gui("全部任务已停止", "INFO")
        self._log_to_gui("=" * 50, "INFO")

    # ============================================================
    # 事件处理 - 模板管理
    # ============================================================

    def _on_template_select(self, event=None):
        """选中模板时预览"""
        selection = self.template_listbox.curselection()
        if not selection:
            return
        fname = self.template_listbox.get(selection[0])
        image_dir = self.config.get("global", {}).get("screenshot_dir", "./images")
        filepath = os.path.join(image_dir, fname)

        try:
            img = Image.open(filepath)
            # 缩放预览
            img.thumbnail((260, 200), Image.LANCZOS)
            self._preview_photo = ImageTk.PhotoImage(img)
            self.template_preview.config(image=self._preview_photo, text='', compound=tk.CENTER)

            # 信息
            w, h = img.size
            orig = Image.open(filepath)
            ow, oh = orig.size
            self.template_info.config(
                text=f"文件名: {fname}\n尺寸: {ow}×{oh}\n路径: {filepath}"
            )
        except Exception as e:
            self.template_preview.config(image='', text=f"(无法加载)\n{e}")
            self.template_info.config(text=f"文件名: {fname}\n尺寸: -\n路径: {filepath}")

    def _on_capture_region(self):
        """打开框选截图覆盖窗口"""
        image_dir = self.config.get("global", {}).get("screenshot_dir", "./images")
        os.makedirs(image_dir, exist_ok=True)

        self.status_label.config(text="📷 框选截图模式 - 拖拽框选目标区域，Enter 确认，ESC 取消")
        self.root.iconify()  # 最小化主窗口
        self.root.update()
        time.sleep(0.3)  # 等待窗口最小化

        try:
            result = ScreenCapture.capture_region(self.root, image_dir)
            if result:
                fname = os.path.basename(result)
                self._log_to_gui(f"模板已保存: {fname}", "SUCCESS")
                self._load_templates()
                # 自动选中新模板
                items = self.template_listbox.get(0, tk.END)
                for i, item in enumerate(items):
                    if item == fname:
                        self.template_listbox.selection_clear(0, tk.END)
                        self.template_listbox.selection_set(i)
                        self.template_listbox.see(i)
                        self._on_template_select()
                        break
                messagebox.showinfo("截图成功", f"模板已保存:\n{result}")
            else:
                self._log_to_gui("框选截图已取消", "DEBUG")
        except Exception as e:
            messagebox.showerror("截图失败", f"发生错误:\n{e}")
            self._log_to_gui(f"截图异常: {e}", "ERROR")
        finally:
            self.root.deiconify()  # 恢复主窗口
            self.root.lift()
            self.root.focus_force()
            self.status_label.config(text="就绪")

    def _on_delete_template(self):
        """删除选中的模板"""
        selection = self.template_listbox.curselection()
        if not selection:
            messagebox.showinfo("提示", "请先选择要删除的模板")
            return
        fname = self.template_listbox.get(selection[0])
        image_dir = self.config.get("global", {}).get("screenshot_dir", "./images")
        filepath = os.path.join(image_dir, fname)

        if not messagebox.askyesno("确认删除", f"确定要删除模板:\n{fname}\n\n此操作不可恢复。"):
            return

        try:
            os.remove(filepath)
            self._log_to_gui(f"模板已删除: {fname}", "INFO")
            self._load_templates()
            self.template_preview.config(image='', text="(选择模板预览)")
            self.template_info.config(text="文件名: -\n尺寸: -\n路径: -")
        except Exception as e:
            messagebox.showerror("删除失败", str(e))

    # ============================================================
    # ============================================================
    # 日志
    # ============================================================

    def _log_to_gui(self, message: str, level: str = "INFO"):
        """向 GUI 日志队列发送消息（线程安全）"""
        self._log_queue.put((message, level, datetime.now()))

    def _poll_log_queue(self):
        """定期轮询日志队列，更新 GUI 日志文本框"""
        while not self._log_queue.empty():
            try:
                msg, level, ts = self._log_queue.get_nowait()
                self._append_log(msg, level, ts)
            except queue.Empty:
                break

        # 更新时间
        self.time_label.config(text=datetime.now().strftime("%H:%M:%S"))

        self.root.after(100, self._poll_log_queue)

    def _append_log(self, message: str, level: str, ts: datetime):
        """追加日志到文本框"""
        # 级别过滤
        filter_level = self._log_level_var.get()
        level_order = {"DEBUG": 0, "INFO": 1, "WARNING": 2, "ERROR": 3, "SUCCESS": 1}
        if level_order.get(level, 0) < level_order.get(filter_level, 0):
            return

        self.log_text.config(state=tk.NORMAL)

        # 时间戳
        ts_str = ts.strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{ts_str}] ", "TIMESTAMP")
        self.log_text.insert(tk.END, f"[{level:7s}] ", level)
        self.log_text.insert(tk.END, f"{message}\n")

        if self._auto_scroll.get():
            self.log_text.see(tk.END)

        self.log_text.config(state=tk.DISABLED)

    def _clear_log(self):
        """清空日志"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _copy_log(self):
        """复制日志到剪贴板"""
        text = self.log_text.get(1.0, tk.END)
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.status_label.config(text="📋 日志已复制到剪贴板")

    # ============================================================
    # 生命周期
    # ============================================================

    def _on_close(self):
        """关闭窗口 - 确保程序完全退出"""
        if getattr(self, '_closing', False):
            return  # 防止重复关闭
        self._closing = True

        # 移除 loguru 桥接
        if hasattr(self, '_loguru_handler'):
            try:
                logger.remove(self._loguru_handler)
            except Exception:
                pass

        # 停止自动化
        if self.automator:
            if self.automator.is_running:
                if not messagebox.askyesno("确认退出", "自动化正在运行中，确定要退出吗？"):
                    self._closing = False
                    return
                self.automator.stop()
                # 等待后台线程结束（最多 2 秒）
                if self._automator_thread and self._automator_thread.is_alive():
                    self._automator_thread.join(timeout=2)
            try:
                self.automator.disconnect()
            except Exception:
                pass
            self.automator = None

        # 保存配置
        try:
            self.save_config()
        except Exception:
            pass

        # 停止日志轮询，关闭主循环
        self.root.quit()
        self.root.destroy()

    def run(self):
        """启动 GUI 主循环"""
        # 初始化日志
        self._log_to_gui("三国：冰河时代 Airtest 自动化 GUI 已启动", "SUCCESS")
        self._log_to_gui(f"配置文件: {os.path.abspath(self.config_path)}", "INFO")
        self._log_to_gui("请确认微信小游戏已打开，然后点击「启动自动化」", "INFO")
        self._log_to_gui("=" * 50, "INFO")

        try:
            self.root.mainloop()
        except KeyboardInterrupt:
            self._on_close()
        except SystemExit:
            pass


# ============================================================
# 独立运行入口
# ============================================================

def run_gui(config_path: str = "config/settings.yaml"):
    """启动 GUI 应用"""
    app = MainWindow(config_path)
    app.run()
