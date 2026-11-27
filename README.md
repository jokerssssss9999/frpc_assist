# 🌐 frpc Manager — frpc 内网穿透可视化管理器

![Python](https://img.shields.io/badge/Python-3.8%2B-blue?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)
![UI](https://img.shields.io/badge/UI-Tkinter-3776AB)

一个基于 **Python + Tkinter** 的 [frpc](https://github.com/fatedier/frp) 图形化管理工具，将原本需要手动执行 `.bat`、看日志、配开机启动的繁琐流程，整合成一个简洁直观的桌面 GUI。

> 适用于 Windows 上使用 frp 客户端（frpc）进行内网穿透的场景。

---


```
┌──────────────────────────────────────────────┐
│ 🌐 frpc 内网穿透管理器          ● 运行中      │
├──────────────────────────────────────────────┤
│ [▶ 启动]  [■ 停止]        [打开日志] [清空]  │
├──────────────────────────────────────────────┤
│ 📁 程序    C:\frpc\frpc.exe                   │
│ ⚙ 配置    C:\frpc\frpc.toml                   │
│ 📄 日志    C:\frpc\frpc.log                   │
├──────────────────────────────────────────────┤
│ ☑ 开机自动启动（系统启动时以 SYSTEM 权限…）  │
├──────────────────────────────────────────────┤
│ 实时日志                                      │
│ ┌──────────────────────────────────────────┐ │
│ │ [10:23:41] login to server success       │ │
│ │ [10:23:41] proxy added: ssh              │ │
│ └──────────────────────────────────────────┘ │
└──────────────────────────────────────────────┘
```

---

## ✨ 功能特性

| 功能                 | 说明                                                         |
| -------------------- | ------------------------------------------------------------ |
| **一键启动**         | 点击「启动」即可后台拉起 `frpc.exe -c frpc.toml`，无需命令行 |
| **一键停止**         | 强制终止所有 `frpc.exe` 进程，与 `taskkill /f /im frpc.exe` 等效 |
| **实时日志**         | frpc 的标准输出实时显示在深色终端风格面板中，同时写入 `frpc.log` |
| **日志分类着色**     | 正常/成功/警告/错误信息自动着色，一眼识别状态                |
| **自动加载历史日志** | 启动时自动读取最近 300 行历史日志                            |
| **开机自动启动**     | 一键注册系统计划任务，开机时以 `SYSTEM + HIGHEST` 权限运行 frpc |
| **UAC 自动提权**     | 操作计划任务时自动弹出管理员授权，无需手动以管理员身份运行程序 |
| **版本号悬停提示**   | 鼠标悬停在程序路径上，气泡显示 `frpc -v` 版本号              |
| **自动识别配置**     | 自动查找 `frpc.toml` / `frpc.ini` / `frpc.yaml` / `frpc.yml` / `frpc.json` |
| **状态实时刷新**     | 每 2 秒自动检测运行状态，颜色徽章显示「运行中/已停止」       |
| **退出防误杀**       | 关闭窗口时若 frpc 仍在运行，会询问是否停止后再退出           |

---

## 📋 环境要求

- **操作系统**：Windows 10 / 11（依赖 Windows 计划任务与 UAC）
- **Python**：3.8 及以上（仅标准库，**无需 pip 安装任何依赖**）
- **frpc**：需自行从 [fatedier/frp Releases](https://github.com/fatedier/frp/releases) 下载 Windows 版本

---

## 🚀 快速开始

### 1. 准备目录结构

将工具与 frpc 相关文件放在**同一个目录**下：

```
C:\frpc\
├── frpc_manager.py       ← 本工具
├── frpc.exe              ← frpc 客户端程序
├── frpc.toml             ← 你的配置文件（也支持 .ini / .yaml / .yml / .json）
└── frpc.log              ← 首次运行后自动生成
```

### 2. 启动工具

**方式一：直接运行源码**

```bat
python frpc_manager.py
```

或使用 `pythonw` 隐藏控制台窗口：

```bat
pythonw frpc_manager.py
```

**方式二：打包成独立 exe（推荐分发给非开发者）**

```bat
pip install pyinstaller
pyinstaller -F -w -n frpc_manager frpc_manager.py
```

生成的 `dist\frpc_manager.exe` 即可**双击运行**，无需 Python 环境。

> ⚠️ **注意**：打包后的 exe 必须与 `frpc.exe`、配置文件放在同一目录下，工具会自动从所在目录查找资源。

---

## 📖 使用说明

### ▶ 启动 / ■ 停止

- 点击「启动」后，工具会以子进程方式执行：

  ```bat
  frpc.exe -c <自动识别的配置文件>
  ```

- frpc 的输出会被捕获：**同时**写入 `frpc.log` 并实时推送到 GUI 日志面板。

- 点击「停止」会执行 `taskkill /f /im frpc.exe`，终止所有 frpc 进程（**与你的 `停止.bat` 行为一致**）。

- 若 frpc 已由外部（例如 `启动.bat` / `启动.vbs` / 开机任务）拉起，工具也能识别并显示为「运行中」。

### 📄 日志

- **实时显示**：日志面板深色主题，自动滚动到最新一行。
- **历史加载**：每次启动工具会加载 `frpc.log` 最近的 300 行，灰色显示以区分新旧。
- **自动截断**：界面保留最近 5000 行，防止长时间运行占用内存。
- **打开日志文件**：点击右上角按钮，用系统默认编辑器打开 `frpc.log`。
- **清空日志**：仅清空界面显示，不删除磁盘文件。

### ☑ 开机自动启动

勾选该选项后，工具会**自动请求管理员权限**并执行等效于以下命令的操作：

```bat
schtasks /create /tn "内网穿透" ^
         /tr "\"C:\frpc\frpc.exe\" -c \"C:\frpc\frpc.toml\"" ^
         /sc onstart /ru SYSTEM /rl HIGHEST /f
```

取消勾选会删除该计划任务：

```bat
schtasks /delete /tn "内网穿透" /f
```

**提权流程说明：**

```
勾选/取消勾选
      │
      ▼
是否管理员？ ── 是 ──────────────────► 直接执行 schtasks
      │
      否
      ▼
弹窗：「操作需要管理员权限，是否申请？」
      │
   ┌──┴──┐
  是      否
  │       │
  ▼       ▼
 UAC     还原勾选框状态
  │
┌─┴─┐
是   否
│    │
▼    ▼
执行  弹「已取消」+ 还原勾选框
```

**无论选择哪条路径，勾选框状态始终与系统实际状态保持一致**（已修复此前"取消授权后状态不同步"的 bug）。

### 🖱 版本号悬停提示

- 鼠标悬停在「📁 程序」这一行的 `frpc.exe` 路径上约 0.4 秒，会弹出气泡：

  ```
  📌 frpc 版本：0.52.0
  
  frpc version 0.52.0
  ```

- 版本号通过后台线程执行 `frpc -v` 获取（**超时 5s**，不阻塞界面）。

- 启动时自动获取一次，日志区也会打印一行记录。

---

## ❓ 常见问题（FAQ）

### Q1：为什么勾选开机启动后，重启没有生效？

请检查：

1. 计划任务是否创建成功——可在 cmd 中执行：

   ```bat
   schtasks /query /tn "内网穿透"
   ```

2. 任务属性中「使用最高权限运行」应已勾选、用户为 `SYSTEM`、触发器为「系统启动时」。

3. 若 frpc 依赖当前用户的网络环境（如 VPN），SYSTEM 用户下可能无法连通。可改为 `/ru <用户名> /rp <密码>` 指定用户身份，或在代码中将 `/ru SYSTEM` 调整为你的登录账户。

### Q2：为什么非管理员运行时，勾选框显示「未勾选」，但任务实际存在？

Windows 对 SYSTEM 级别任务的查询有权限限制，非管理员调用 `schtasks /query` 可能被拒绝。工具已经做了**注册表兜底读取**（读取 `HKLM\...\TaskCache\Tree\内网穿透`），大多数情况下可以正确显示。若仍不准确，可右键 → **以管理员身份运行** 本工具。

### Q3：如何修改开机任务名？

打开源码，修改顶部常量：

```python
TASK_NAME = "内网穿透"   # 改为你想要的名字
```

⚠️ 修改后需先删除旧任务，或使用新任务名重新创建。

### Q4：日志显示乱码？

工具默认以 **UTF-8** 读取 frpc 输出。若你的 frpc 版本输出 GBK 编码，可修改 `start_frpc` 中的：

```python
self.proc = subprocess.Popen(
    cmd, cwd=self.app_dir,
    ...
    encoding="utf-8",         # ← 改为 "gbk" 或 SYS_ENC
    errors="replace",
)
```

### Q5：双击 exe 报 `SyntaxError: Non-UTF-8 code ...`

**不要**用 `python main.exe` 运行 exe。exe 是独立可执行文件，直接双击即可；源码文件请用 `python main.py`。

### Q6：可以同时运行多个 frpc 实例吗？

**不可以**。工具的「停止」逻辑与你的 `停止.bat` 一致（`taskkill /f /im frpc.exe`），会终止所有 frpc.exe。如需管理多实例，请为每个实例配置不同的 `-c` 配置文件与任务名，并相应修改源码。

---

## 🗂 目录结构

```
frpc_assist/
├── frpc_assist.py      # 主程序（单文件）
├── README.md             # 本文件
├── LICENSE               # MIT
└── screenshot.png        # 界面截图（可选）
```

### 运行时目录（与 frpc 放在一起）

```
frpc-manager/
├── frpc_manager.py       # 或 frpc_manager.exe
├── frpc.exe
├── frpc.toml             # 自动查找
├── frpc.log              # 自动创建
└── ...                   # 其他 frp 相关文件
```

---

## 🧱 技术实现简述

| 模块     | 说明                                                         |
| -------- | ------------------------------------------------------------ |
| GUI      | `tkinter` + `ttk.ScrolledText` + 自定义卡片/按钮/Tooltip     |
| 进程管理 | `subprocess.Popen` + 独立读取线程 + `queue` 队列回传 UI      |
| 日志着色 | `Text.tag_config` 五类标签（info/ok/warn/err/old）           |
| 提权     | `ShellExecuteExW(verb="runas")` + `WaitForSingleObject` 等待退出码 |
| 计划任务 | `schtasks /create` / `schtasks /delete`                      |
| 权限判断 | `shell32.IsUserAnAdmin` + 注册表兜底                         |
| 状态检查 | `tasklist /FI "IMAGENAME eq frpc.exe"` 每 2s 轮询            |

**为什么不用 `runas` 重启整个程序？**

直接重启会让用户丢失当前 UI 状态。本项目采用**局部提权**：只把 `schtasks` 子命令以管理员身份执行，程序本身仍在原权限下运行，UI 无感。

---

## 🤝 贡献与反馈

- 欢迎提 [Issue](../../issues) 报告 bug 或提出功能建议
- 欢迎提 PR 改进代码
- 如果这个工具帮到了你，点个 ⭐ Star 支持一下～

---

## 📄 License

本项目采用 [MIT License](LICENSE) 开源。

> 本项目与 [fatedier/frp](https://github.com/fatedier/frp) 项目无直接关联，仅为客户端管理工具。
