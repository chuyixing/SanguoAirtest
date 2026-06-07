# 三国：冰河时代 Airtest 自动化脚本

基于 [Airtest](https://github.com/AirtestProject/Airtest) 框架的微信小游戏 **《三国：冰河时代》** 自动化脚本。

## 特点

| 特性 | 说明 |
|------|------|
| 🖼️ **图像识别** | 基于 OpenCV 模板匹配，精准定位游戏元素 |
| 📱 **双平台** | 支持 Android 真机(ADB) 和 Windows模拟器 |
| 🖥️ **GUI 面板** | Tkinter 可视化面板，框选截图 + 坐标捕获 |
| ⌨️ **热键控制** | F1 暂停/继续、F2 停止、F3 帮助 |
| 📋 **模块化** | 各游戏功能独立脚本，可按需启用 |
| 🪙 **抢宝藏** | 自动检测并抢夺宝藏 (核心功能) |
| 📊 **日志记录** | 详细运行日志，方便排查问题 |

## 目录结构

```
SanguoAirtest/
├── main.py                 # 主入口
├── README.md               # 说明文档
├── requirements.txt        # Python 依赖
├── config/
│   └── settings.yaml       # 全局配置
├── core/
│   ├── __init__.py
│   ├── device.py           # 设备连接管理
│   ├── image_finder.py     # 图像识别模块
│   └── automator.py        # 核心自动化引擎
├── tasks/
│   ├── __init__.py
│   ├── treasure.py         # 🪙 抢宝藏
│   ├── bandit.py           # 山贼/流寇刷怪
│   ├── heroes.py           # 群雄混战
│   ├── train.py            # 训练士兵
│   ├── huatuo.py           # 华佗任务
│   ├── challenge.py        # 煮酒论英雄
│   ├── garrison.py         # 驻防派遣
│   └── resource.py         # 资源采集
├── images/                 # 模板图片目录
└── logs/                   # 运行日志
```

## 安装

### 1. 环境要求

- Python 3.8 - 3.12
- ADB (Android 模式需要)
- Windows 10/11

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

### 3. 连接设备

**Android 手机模式：**
```bash
# 1. 手机开启 USB 调试
# 2. 连接电脑，运行：
adb devices
# 3. 修改 config/settings.yaml:
#    device.platform = "android"
#    device.android_serial = "你的设备号"
```

**Windows 模拟器模式：**
```yaml
# config/settings.yaml
device:
  platform: "windows"
  window_title: ""  # 模拟器窗口标题 (可选)
```

## 使用方法

### GUI 可视化面板 (推荐)

```bash
# 启动可视化操作面板
python main.py --gui
# 或
python main.py -g
```

GUI 面板提供以下功能：
- 📋 **任务控制** — 可视化启停任务、调整间隔和轮数
- 🖼️ **框选截图** — 鼠标拖拽框选屏幕区域，自动保存为模板图片
- 📍 **坐标捕获** — 点击游戏画面任意位置，自动记录坐标
- 📜 **运行日志** — 实时查看自动化运行日志

### 命令行运行

```bash
# 运行所有已启用的任务
python main.py

# 仅运行抢宝藏
python main.py --task treasure

# 运行指定任务
python main.py --task bandit_camp
python main.py --task heroes

# 列出所有可用任务
python main.py --list

# 指定配置文件
python main.py --config my_config.yaml
```

### 快捷键

| 按键 | 功能 |
|------|------|
| `F1` | 开始 / 暂停 |
| `F2` | 停止 |
| `F3` | 显示帮助 |

## 任务列表

| 命令 | 任务 | 说明 | 默认周期 |
|------|------|------|----------|
| `treasure` | 🪙 抢宝藏 | 图像识别自动抢宝藏 | 5秒检测 |
| `bandit_camp` | 山贼营寨 | 自动刷山贼 | 5分钟 |
| `sanguo_bandit` | 流寇刷怪 | 自动刷流寇 | 52秒 |
| `heroes` | 群雄混战 | 自动完成群雄任务 | 1分钟 |
| `train` | 训练士兵 | 自动训练9个兵种 | 9小时 |
| `huatuo` | 华佗任务 | 自动执行华佗任务 | 52秒 |
| `challenge` | 英雄挑战 | 煮酒论英雄挑战 | 30秒 |
| `garrison` | 驻防派遣 | 自动派遣武将驻防 | 4分钟 |
| `resource` | 资源采集 | 采集肉/木/煤/铁 | 单次 |

## 配置坐标

初次使用需要配置各任务的点击坐标。编辑 `config/settings.yaml` 中的 `positions` 字段：

```yaml
treasure:
  enabled: true
  interval: 5        # 检测间隔(秒)
  template_image: "./images/treasure.png"  # 宝藏图标模板

bandit_camp:
  enabled: true
  interval: 300      # 循环间隔(秒)
  rounds: 10         # 执行轮数
  positions:         # 点击坐标列表
    - [500, 800]
    - [600, 900]
```

### 获取坐标

在模拟器或手机上打开游戏，运行以下脚本捕获鼠标点击坐标：

```python
from core.device import DeviceManager
d = DeviceManager(platform="windows")
d.connect()
# 移动鼠标到目标位置，按 Enter 记录坐标
import pyautogui
print("移动鼠标到目标位置，5秒后记录坐标...")
import time
time.sleep(5)
x, y = pyautogui.position()
print(f"坐标: ({x}, {y})")
```

## 抢宝藏配置

抢宝藏是核心功能，有两种检测模式：

### 1. 定时检测模式（`run_treasure`）
适用于宝藏定时刷新的场景，按固定间隔检查。

### 2. 连续监听模式（`run_treasure_continuous`）
适用于宝藏在特定时间段出现的场景，持续监控。

配置示例：
```yaml
treasure:
  enabled: true
  interval: 3           # 检测间隔(秒)
  template_image: "./images/treasure.png"  # 宝藏图标截图
  threshold: 0.7        # 匹配置信度 (0~1)
  wait_after_click: 1.0 # 点击后等待(秒)
  rounds: 100           # 检测轮数
```

## 自定义任务

参考现有任务脚本的结构，创建新任务：

```python
# tasks/my_task.py
from loguru import logger

def run_my_task(automator, config):
    positions = config.get("positions", [])
    automator.click_positions(positions)
    logger.info("自定义任务完成")
```

然后在 `main.py` 中注册即可。

## 注意事项

- ⚠️ 游戏窗口不要遮挡，保持在最前面
- ⚠️ 坐标需要根据实际屏幕分辨率调整
- ⚠️ 不要修改游戏数据，仅模拟操作
- ⚠️ 使用第三方脚本存在一定风险，请自行评估
- 💡 建议先在测试环境验证坐标无误后再实际使用

## 许可证

MIT License
