"""系统通知：Windows 用 win11toast，macOS 用 terminal-notifier / osascript，其他平台退化为日志。

原则：任何异常都吞掉，绝不能让调度器因为通知失败而崩。
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
from typing import Any

log = logging.getLogger(__name__)


def notify(title: str, body: str, url: str | None = None, app_id: str = "Personal OS") -> bool:
    """弹一条系统通知；返回是否真的发出去（False 表示已退化为日志）。"""
    if sys.platform == "win32":
        try:
            from win11toast import notify as win_notify

            kwargs: dict[str, Any] = {"app_id": app_id}
            if url:
                kwargs["on_click"] = url  # 点通知打开面板
            win_notify(title, body, **kwargs)
            return True
        except Exception:
            log.exception("Windows 通知发送失败，退化为日志")

    if sys.platform == "darwin":
        try:
            if _notify_mac(title, body, url):
                return True
        except Exception:
            log.exception("macOS 通知发送失败，退化为日志")

    log.info("【提醒】%s —— %s", title, body.replace("\n", " / "))
    return False


def _applescript_str(text: str) -> str:
    """转成 AppleScript 字符串字面量（转义反斜杠和双引号）。"""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _notify_mac(title: str, body: str, url: str | None = None) -> bool:
    """macOS 通知。装了 terminal-notifier 就用它（点通知能打开面板），否则用系统自带 osascript。"""
    notifier = shutil.which("terminal-notifier")
    if notifier:
        cmd = [notifier, "-title", title, "-message", body, "-group", "personal-os"]
        if url:
            cmd += ["-open", url]
        subprocess.run(cmd, check=True, timeout=10, capture_output=True)
        return True
    script = f"display notification {_applescript_str(body)} with title {_applescript_str(title)}"
    subprocess.run(["osascript", "-e", script], check=True, timeout=10, capture_output=True)
    return True
