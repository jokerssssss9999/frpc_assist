# -*- coding: utf-8 -*-
"""
frpc 内网穿透管理器
- 启动 / 停止 frpc
- 实时查看日志
- 开机启动（计划任务，操作时自动申请管理员权限）
- 悬停程序路径显示 frpc 版本号
运行：python frpc_manager.py   或 pyinstaller -F -w frpc_manager.py
"""

import os
import re
import sys
import queue
import ctypes
from ctypes import wintypes
import threading
import subprocess
import tkinter as tk
from tkinter import messagebox
from tkinter.scrolledtext import ScrolledText
from datetime import datetime

# ==================== 常量 ====================
TASK_NAME = "内网穿透"
CREATE_NO_WINDOW = 0x08000000
SYS_ENC = "mbcs"
CONFIG_NAMES = ["frpc.toml", "frpc.ini", "frpc.yaml", "frpc.yml", "frpc.json"]

# 配色（Slate 系）
COLOR_BG          = "#eef2f7"
COLOR_CARD        = "#ffffff"
COLOR_BORDER      = "#dbe2ea"
COLOR_TEXT        = "#0f172a"
COLOR_SUBTLE      = "#64748b"
COLOR_PRIMARY     = "#3b82f6"
COLOR_PRIMARY_HV  = "#2563eb"
COLOR_DANGER      = "#ef4444"
COLOR_DANGER_HV   = "#dc2626"
COLOR_NEUTRAL     = "#94a3b8"
COLOR_NEUTRAL_HV  = "#64748b"
COLOR_LOG_BG      = "#0f172a"
COLOR_LOG_FG      = "#e2e8f0"
COLOR_DISABLED    = "#e2e8f0"

FONT = "Microsoft YaHei UI"
MONO = "Consolas"

# Windows API
SEE_MASK_NOCLOSEPROCESS = 0x00000040
SW_HIDE          = 0
INFINITE         = 0xFFFFFFFF
ERROR_CANCELLED  = 1223


# ==================== 工具 ====================
def now_str():
    return datetime.now().strftime("%H:%M:%S")


def hidden_run(args):
    try:
        return subprocess.run(
            args, capture_output=True, text=True,
            encoding=SYS_ENC, errors="replace",
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception as e:
        return subprocess.CompletedProcess(args, 1, "", str(e))


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def schtasks_path():
    root = os.environ.get("SystemRoot", r"C:\Windows")
    return os.path.join(root, "System32", "schtasks.exe")


class _SHELLEXECUTEINFOW(ctypes.Structure):
    _fields_ = [
        ("cbSize",       wintypes.DWORD),
        ("fMask",        wintypes.DWORD),
        ("hwnd",         wintypes.HWND),
        ("lpVerb",       wintypes.LPCWSTR),
        ("lpFile",       wintypes.LPCWSTR),
        ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory",  wintypes.LPCWSTR),
        ("nShow",        ctypes.c_int),
        ("hInstApp",     wintypes.HINSTANCE),
        ("lpIDList",     ctypes.c_void_p),
        ("lpClass",      wintypes.LPCWSTR),
        ("hkeyClass",    wintypes.HKEY),
        ("dwHotKey",     wintypes.DWORD),
        ("hIcon",        wintypes.HANDLE),
        ("hProcess",     wintypes.HANDLE),
    ]


def run_elevated(file, params):
    """以管理员身份执行并等待，返回 (success: bool, code: int)"""
    shell32  = ctypes.WinDLL("shell32",  use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ole32    = ctypes.WinDLL("ole32",    use_last_error=True)

    shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(_SHELLEXECUTEINFOW)]
    shell32.ShellExecuteExW.restype  = wintypes.BOOL

    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype  = wintypes.DWORD

    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.GetExitCodeProcess.restype  = wintypes.BOOL

    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype  = wintypes.BOOL

    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    ole32.CoInitializeEx.restype  = ctypes.c_long
    ole32.CoUninitialize.argtypes = []
    ole32.CoUninitialize.restype  = None

    com_ok = False
    try:
        hr = ole32.CoInitializeEx(None, 0x2)
        com_ok = hr in (0, 1)
    except Exception:
        pass

    try:
        sei = _SHELLEXECUTEINFOW()
        sei.cbSize = ctypes.sizeof(sei)
        sei.fMask = SEE_MASK_NOCLOSEPROCESS
        sei.lpVerb = "runas"
        sei.lpFile = file
        sei.lpParameters = params
        sei.nShow = SW_HIDE

        ctypes.set_last_error(0)
        if not shell32.ShellExecuteExW(ctypes.byref(sei)):
            return False, ctypes.get_last_error()

        if not sei.hProcess:
            return False, -1
        try:
            kernel32.WaitForSingleObject(sei.hProcess, INFINITE)
            code = wintypes.DWORD()
            if not kernel32.GetExitCodeProcess(sei.hProcess, ctypes.byref(code)):
                return False, -2
            return True, code.value
        finally:
            kernel32.CloseHandle(sei.hProcess)
    finally:
        if com_ok:
            try:
                ole32.CoUninitialize()
            except Exception:
                pass


# ==================== Tooltip ====================
class Tooltip:
    """鼠标悬停气泡提示（tkinter 原生没有，自己实现）"""

    def __init__(self, widget, text_func, delay=400):
        self.widget = widget
        self.text_func = text_func
        self.delay = delay
        self.tip = None
        self.after_id = None
        widget.bind("<Enter>",  self._schedule, add="+")
        widget.bind("<Leave>",  self._hide,     add="+")
        widget.bind("<Button>", self._hide,     add="+")

    def _schedule(self, _event=None):
        self._cancel()
        self.after_id = self.widget.after(self.delay, self._show)

    def _cancel(self):
        if self.after_id:
            try:
                self.widget.after_cancel(self.after_id)
            except Exception:
                pass
            self.after_id = None

    def _show(self):
        if self.tip is not None:
            return
        try:
            text = self.text_func() if callable(self.text_func) else (self.text_func or "")
        except Exception:
            text = ""
        if not text:
            return
        x = self.widget.winfo_rootx() + 15
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        try:
            self.tip.attributes("-topmost", True)
        except Exception:
            pass
        tk.Label(
            self.tip, text=text,
            background="#0f172a", foreground="#e2e8f0",
            relief="solid", borderwidth=1,
            font=(FONT, 9), padx=12, pady=6,
            wraplength=520, justify="left",
        ).pack()

    def _hide(self, _event=None):
        self._cancel()
        if self.tip is not None:
            try:
                self.tip.destroy()
            except Exception:
                pass
            self.tip = None


# ==================== 主程序 ====================
class FrpcManager:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("frpc_assist v1.0")
        self.root.geometry("940x700")
        self.root.minsize(780, 560)
        self.root.configure(bg=COLOR_BG)

        self.app_dir     = self._get_app_dir()
        self.frpc_exe    = os.path.join(self.app_dir, "frpc.exe")
        self.log_file    = os.path.join(self.app_dir, "frpc.log")
        self.config_file = self._find_config()

        self.proc        = None
        self.queue       = queue.Queue()
        self._closing    = False
        self._task_busy  = False

        # tooltip 内容（子线程写、主线程读，字符串赋值是原子操作）
        self.tooltip_version = "正在获取 frpc 版本…"

        self._build_ui()
        self._load_existing_log()
        self._update_task_state()
        self._refresh_status()

        # 异步获取版本号
        threading.Thread(target=self._fetch_version, daemon=True).start()

        self.root.after(150, self._poll_queue)
        self.root.after(2000, self._auto_refresh)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- 路径 ----------
    @staticmethod
    def _get_app_dir():
        if getattr(sys, "frozen", False):
            return os.path.dirname(sys.executable)
        return os.path.dirname(os.path.abspath(__file__))

    def _find_config(self):
        for n in CONFIG_NAMES:
            p = os.path.join(self.app_dir, n)
            if os.path.exists(p):
                return p
        return None

    # ---------- 版本号 ----------
    def _fetch_version(self):
        """在后台线程调用 frpc -v，结果写到 self.tooltip_version"""
        if not os.path.exists(self.frpc_exe):
            self.tooltip_version = "frpc.exe 不存在，无法获取版本号"
            return
        try:
            r = subprocess.run(
                [self.frpc_exe, "-v"],
                capture_output=True, text=True,
                encoding="utf-8", errors="replace",
                timeout=5,
                creationflags=CREATE_NO_WINDOW,
            )
        except subprocess.TimeoutExpired:
            self.tooltip_version = "frpc -v 执行超时（>5s）"
            return
        except Exception as e:
            self.tooltip_version = f"frpc 版本获取失败：{e}"
            return

        out = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()
        first = next((ln.strip() for ln in out.splitlines() if ln.strip()), "")

        if not first:
            self.tooltip_version = f"frpc 版本获取失败（退出码 {r.returncode}）"
            return

        m = re.search(r"(\d+\.\d+(?:\.\d+)?(?:[-+][\w.]+)?)", first)
        if m:
            self.tooltip_version = f"📌 frpc 版本：{m.group(1)}\n\n{first}"
        else:
            self.tooltip_version = f"📌 frpc 版本信息：\n{first}"

        # 也在日志里记一笔，便于确认
        self.queue.put(("log", f"[{now_str()}] frpc 版本：{first}\n", "info"))

    # ---------- 组件工厂 ----------
    def _make_card(self, parent):
        return tk.Frame(parent, bg=COLOR_CARD,
                        highlightbackground=COLOR_BORDER, highlightthickness=1)

    def _make_button(self, parent, text, cmd, bg, hover, fg="white"):
        btn = tk.Button(
            parent, text=text, command=cmd,
            bg=bg, fg=fg, activebackground=hover, activeforeground=fg,
            relief="flat", bd=0, cursor="hand2",
            font=(FONT, 10, "bold"), padx=18, pady=7, highlightthickness=0,
        )
        btn._normal_bg = bg
        btn._hover_bg  = hover
        btn._fg        = fg

        def on_enter(e):
            if btn.cget("state") != "disabled":
                btn.config(bg=btn._hover_bg)

        def on_leave(e):
            if btn.cget("state") != "disabled":
                btn.config(bg=btn._normal_bg)

        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        return btn

    def _set_btn_enabled(self, btn, enabled):
        if enabled:
            btn.config(state="normal", bg=btn._normal_bg, fg=btn._fg, cursor="hand2")
        else:
            btn.config(state="disabled", bg=COLOR_DISABLED, fg="#94a3b8", cursor="arrow")

    def _info_row(self, parent, label, value, color=COLOR_TEXT):
        """返回 (row, value_label)，方便外部对 value 绑定 tooltip 等事件"""
        row = tk.Frame(parent, bg=COLOR_CARD)
        row.pack(fill="x", pady=3)
        tk.Label(row, text=label, bg=COLOR_CARD, fg=COLOR_SUBTLE,
                 font=(FONT, 10), width=9, anchor="w").pack(side="left")
        value_label = tk.Label(
            row, text=value, bg=COLOR_CARD, fg=color,
            font=(MONO, 10), anchor="w", justify="left",
            wraplength=680, cursor="hand2",
        )
        value_label.pack(side="left", fill="x", expand=True)
        return row, value_label

    # ---------- UI ----------
    def _build_ui(self):
        container = tk.Frame(self.root, bg=COLOR_BG)
        container.pack(fill="both", expand=True, padx=14, pady=12)

        # 顶部标题
        header = tk.Frame(container, bg=COLOR_BG)
        header.pack(fill="x", pady=(0, 10))
        tk.Label(header, text="🌐  frpc 内网穿透辅助启动器", bg=COLOR_BG, fg=COLOR_TEXT,
                 font=(FONT, 16, "bold")).pack(side="left")
        self.status_badge = tk.Label(
            header, text="○  已停止", bg="#e2e8f0", fg=COLOR_SUBTLE,
            font=(FONT, 10, "bold"), padx=14, pady=5,
        )
        self.status_badge.pack(side="right")

        # 工具栏
        tb_card = self._make_card(container)
        tb_card.pack(fill="x", pady=(0, 10))
        tb = tk.Frame(tb_card, bg=COLOR_CARD)
        tb.pack(fill="x", padx=14, pady=12)

        self.btn_start = self._make_button(tb, "▶  启动", self.start_frpc,
                                           COLOR_PRIMARY, COLOR_PRIMARY_HV)
        self.btn_start.pack(side="left", padx=(0, 8))

        self.btn_stop = self._make_button(tb, "■  停止", self.stop_frpc,
                                          COLOR_DANGER, COLOR_DANGER_HV)
        self.btn_stop.pack(side="left", padx=(0, 18))

        self._make_button(tb, "清空日志", self.clear_log,
                          COLOR_NEUTRAL, COLOR_NEUTRAL_HV).pack(side="right", padx=(8, 0))
        self._make_button(tb, "打开日志文件", self.open_log,
                          COLOR_NEUTRAL, COLOR_NEUTRAL_HV).pack(side="right")

        # 信息卡片
        info_card = self._make_card(container)
        info_card.pack(fill="x", pady=(0, 10))
        info = tk.Frame(info_card, bg=COLOR_CARD)
        info.pack(fill="x", padx=14, pady=12)

        # 程序路径行：绑定 tooltip，显示版本号
        _, self.prog_label = self._info_row(info, "📁 程序", self.frpc_exe, COLOR_TEXT)
        Tooltip(self.prog_label, lambda: self.tooltip_version, delay=400)

        cfg_val = self.config_file if self.config_file else "⚠ 未找到配置文件（frpc.toml / frpc.ini）"
        self._info_row(info, "⚙ 配置", cfg_val,
                       COLOR_TEXT if self.config_file else COLOR_DANGER)
        self._info_row(info, "📄 日志", self.log_file, COLOR_TEXT)

        # 开机自启
        boot_card = self._make_card(container)
        boot_card.pack(fill="x", pady=(0, 10))
        boot = tk.Frame(boot_card, bg=COLOR_CARD)
        boot.pack(fill="x", padx=14, pady=12)

        self.boot_var = tk.BooleanVar(value=False)
        self.chk_boot = tk.Checkbutton(
            boot,
            text="开机自动启动（系统启动时以 SYSTEM 权限运行 frpc）",
            variable=self.boot_var, command=self.toggle_boot,
            bg=COLOR_CARD, fg=COLOR_TEXT,
            activebackground=COLOR_CARD, activeforeground=COLOR_TEXT,
            selectcolor="white", font=(FONT, 10), cursor="hand2",
            bd=0, highlightthickness=0,
        )
        self.chk_boot.pack(side="left")

        admin_text = "🔓 已具备管理员权限" if is_admin() else "🔒 需要管理员权限（操作时自动申请）"
        tk.Label(boot, text=admin_text, bg=COLOR_CARD, fg=COLOR_SUBTLE,
                 font=(FONT, 9)).pack(side="right")

        # 日志卡片
        log_card = self._make_card(container)
        log_card.pack(fill="both", expand=True)

        log_head = tk.Frame(log_card, bg=COLOR_CARD)
        log_head.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(log_head, text="实时日志", bg=COLOR_CARD, fg=COLOR_TEXT,
                 font=(FONT, 11, "bold")).pack(side="left")

        log_body = tk.Frame(log_card, bg=COLOR_CARD)
        log_body.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        self.log_text = ScrolledText(
            log_body, wrap="word", state="disabled",
            font=(MONO, 10),
            background=COLOR_LOG_BG, foreground=COLOR_LOG_FG,
            insertbackground="white", borderwidth=0, relief="flat",
            padx=10, pady=8, height=12,
        )
        self.log_text.pack(fill="both", expand=True)

        self.log_text.tag_config("info", foreground="#60a5fa")
        self.log_text.tag_config("ok",   foreground="#34d399")
        self.log_text.tag_config("warn", foreground="#fbbf24")
        self.log_text.tag_config("err",  foreground="#f87171")
        self.log_text.tag_config("old",  foreground="#94a3b8")

    # ---------- 日志 ----------
    def append_log(self, text, tag=None):
        self.log_text.configure(state="normal")
        if tag:
            self.log_text.insert("end", text, tag)
        else:
            self.log_text.insert("end", text)
        try:
            lines = int(self.log_text.index("end-1c").split(".")[0])
            if lines > 5000:
                self.log_text.delete("1.0", "1000.0")
        except Exception:
            pass
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def open_log(self):
        if os.path.exists(self.log_file):
            try:
                os.startfile(self.log_file)
            except Exception as e:
                messagebox.showerror("错误", f"打开日志失败：{e}")
        else:
            messagebox.showinfo("提示", "日志文件还不存在。")

    def _load_existing_log(self, max_lines=300):
        if not os.path.exists(self.log_file):
            return
        try:
            with open(self.log_file, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()[-max_lines:]
        except Exception:
            return
        if lines:
            self.append_log(f"--- 历史日志（{self.log_file}） ---\n", "info")
            self.append_log("".join(lines), "old")

    # ---------- 状态 ----------
    def _is_running(self):
        if self.proc is not None and self.proc.poll() is None:
            return True
        try:
            out = hidden_run(["tasklist", "/FI", "IMAGENAME eq frpc.exe", "/NH"]).stdout
            return "frpc.exe" in out.lower()
        except Exception:
            return False

    def _refresh_status(self):
        running = self._is_running()
        if running:
            self.status_badge.config(text="●  运行中", bg="#d1fae5", fg="#059669")
            self._set_btn_enabled(self.btn_start, False)
            self._set_btn_enabled(self.btn_stop, True)
        else:
            self.status_badge.config(text="○  已停止", bg="#e2e8f0", fg=COLOR_SUBTLE)
            self._set_btn_enabled(self.btn_start, True)
            self._set_btn_enabled(self.btn_stop, False)

    def _auto_refresh(self):
        if self._closing:
            return
        self._refresh_status()
        self.root.after(2000, self._auto_refresh)

    # ---------- 启动 / 停止 ----------
    def start_frpc(self):
        if self._is_running():
            messagebox.showinfo("提示", "frpc 已经在运行中了。")
            return
        if not os.path.exists(self.frpc_exe):
            messagebox.showerror("错误", f"未找到 frpc.exe：\n{self.frpc_exe}")
            return
        if not self.config_file:
            messagebox.showerror("错误", "未找到配置文件（frpc.toml / frpc.ini 等）。")
            return

        cmd = [self.frpc_exe, "-c", self.config_file]
        self.append_log(f"[{now_str()}] 启动：{' '.join(cmd)}\n", "info")
        try:
            self.proc = subprocess.Popen(
                cmd, cwd=self.app_dir,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
                bufsize=1, creationflags=CREATE_NO_WINDOW,
            )
        except Exception as e:
            self.append_log(f"[{now_str()}] 启动失败：{e}\n", "err")
            messagebox.showerror("启动失败", str(e))
            return

        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()
        self.root.after(400, self._refresh_status)

    def _reader(self, proc):
        try:
            with open(self.log_file, "a", encoding="utf-8", errors="replace") as f:
                for line in iter(proc.stdout.readline, ""):
                    f.write(line)
                    f.flush()
                    self.queue.put(("log", line, None))
        except Exception as e:
            self.queue.put(("log", f"[读取输出异常] {e}\n", "err"))
        finally:
            self.queue.put(None)

    def stop_frpc(self):
        if not self._is_running():
            self.append_log(f"[{now_str()}] 当前没有运行中的 frpc 进程。\n", "warn")
            self._refresh_status()
            return
        self.append_log(f"[{now_str()}] 正在停止 frpc ...\n", "warn")
        try:
            hidden_run(["taskkill", "/f", "/im", "frpc.exe"])
        except Exception as e:
            self.append_log(f"[{now_str()}] 停止失败：{e}\n", "err")
        if self.proc is not None:
            try:
                self.proc.wait(timeout=5)
            except Exception:
                pass
            self.proc = None
        self.append_log(f"[{now_str()}] frpc 已停止。\n", "ok")
        self.root.after(300, self._refresh_status)

    # ---------- 队列轮询 ----------
    def _poll_queue(self):
        if self._closing:
            return
        try:
            while True:
                item = self.queue.get_nowait()
                if item is None:
                    self.append_log(f"[{now_str()}] ---- frpc 进程已退出 ----\n", "warn")
                    self.proc = None
                    self._refresh_status()
                elif item[0] == "log":
                    self.append_log(item[1], item[2])
                elif item[0] == "task":
                    self._handle_task_result(item[1], item[2], item[3])
        except queue.Empty:
            pass
        self.root.after(150, self._poll_queue)

    # ---------- 开机自启 ----------
    def _task_exists(self):
        try:
            r = hidden_run([schtasks_path(), "/query", "/tn", TASK_NAME])
            if r.returncode == 0:
                return True
        except Exception:
            pass

        try:
            import winreg
            sub = (r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
                   r"\Schedule\TaskCache\Tree\\" + TASK_NAME)
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, sub, 0, winreg.KEY_READ):
                return True
        except FileNotFoundError:
            return False
        except OSError:
            pass
        return False

    def _update_task_state(self):
        self.boot_var.set(self._task_exists())

    def _revert_boot_var(self, value: bool):
        """延迟还原勾选状态：避免与 Checkbutton 自身的点击刷新冲突"""
        try:
            self.root.after_idle(lambda: self.boot_var.set(value))
        except tk.TclError:
            pass

    def toggle_boot(self):
        if self._task_busy:
            return
        if self.boot_var.get():
            self._enable_boot()
        else:
            self._disable_boot()

    def _enable_boot(self):
        if not os.path.exists(self.frpc_exe):
            messagebox.showerror("错误", f"未找到 frpc.exe：\n{self.frpc_exe}")
            self._revert_boot_var(False)
            return
        if not self.config_file:
            messagebox.showerror("错误", "未找到配置文件。")
            self._revert_boot_var(False)
            return

        if not is_admin():
            if not messagebox.askyesno(
                "需要管理员权限",
                "添加开机启动项需要管理员权限。\n\n"
                "点击「是」后系统将弹出 UAC 授权窗口，请选择「是」以继续。"
            ):
                self._revert_boot_var(False)
                return

        self._task_busy = True
        self.append_log(f"[{now_str()}] 正在创建开机自启计划任务「{TASK_NAME}」…\n", "info")
        threading.Thread(target=self._do_create, daemon=True).start()

    def _disable_boot(self):
        if not is_admin():
            if not messagebox.askyesno(
                "需要管理员权限",
                "删除开机启动项需要管理员权限。\n\n"
                "点击「是」后系统将弹出 UAC 授权窗口，请选择「是」以继续。"
            ):
                self._revert_boot_var(True)
                return

        self._task_busy = True
        self.append_log(f"[{now_str()}] 正在删除开机自启计划任务「{TASK_NAME}」…\n", "info")
        threading.Thread(target=self._do_delete, daemon=True).start()

    def _do_create(self):
        tr = f'\\"{self.frpc_exe}\\" -c \\"{self.config_file}\\"'
        params = (f'/create /tn "{TASK_NAME}" /tr "{tr}" '
                  f'/sc onstart /ru SYSTEM /rl HIGHEST /f')
        ok, code = run_elevated(schtasks_path(), params)
        self.queue.put(("task", ok, code, "create"))

    def _do_delete(self):
        params = f'/delete /tn "{TASK_NAME}" /f'
        ok, code = run_elevated(schtasks_path(), params)
        self.queue.put(("task", ok, code, "delete"))

    def _handle_task_result(self, ok, code, action):
        self._task_busy = False
        verb = "创建" if action == "create" else "删除"

        if ok and code == 0:
            if action == "create":
                self.append_log(f"[{now_str()}] ✓ 已添加开机自启\n", "ok")
                messagebox.showinfo("成功",
                    f"已添加开机自动启动计划任务。\n\n任务名称：{TASK_NAME}")
                self._revert_boot_var(True)
            else:
                self.append_log(f"[{now_str()}] ✓ 已删除开机自启\n", "ok")
                messagebox.showinfo("成功", "已删除开机自启计划任务。")
                self._revert_boot_var(False)
            return

        if not ok and code == ERROR_CANCELLED:
            self.append_log(f"[{now_str()}] 已取消 UAC 授权\n", "warn")
            messagebox.showinfo("已取消", "您取消了管理员授权，操作未执行。")
        elif not ok:
            self.append_log(f"[{now_str()}] ✗ 提权失败（错误码 {code}）\n", "err")
            messagebox.showerror("提权失败",
                f"无法启动提权进程。\n\n错误码：{code}")
        else:
            self.append_log(f"[{now_str()}] ✗ {verb}计划任务失败（错误码 {code}）\n", "err")
            messagebox.showerror("失败",
                f"{verb}计划任务失败。\n\n错误码：{code}\n\n"
                f"可尝试手动执行：\nschtasks /"
                f"{'create' if action == 'create' else 'delete'} ...")

        self._revert_boot_var(False if action == "create" else True)

    # ---------- 关闭 ----------
    def _on_close(self):
        self._closing = True
        if self._is_running():
            if messagebox.askyesno("退出", "frpc 正在运行，是否停止后再退出？"):
                try:
                    hidden_run(["taskkill", "/f", "/im", "frpc.exe"])
                except Exception:
                    pass
        self.root.destroy()


# ==================== 入口 ====================
def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    FrpcManager(root)
    root.mainloop()


if __name__ == "__main__":
    main()
