"""macOS 分支：用假的 Quartz / AppKit 模块测前台窗口检测，用假的 subprocess 测通知和输入框。"""

from __future__ import annotations

import sys
import types

import pytest

from app import notify, screenshot, tray


def _install_fakes(monkeypatch, *, locked=False, app="Safari", pid=42, windows=None):
    quartz = types.ModuleType("Quartz")
    quartz.kCGWindowListOptionOnScreenOnly = 1
    quartz.kCGWindowListExcludeDesktopElements = 16
    quartz.kCGNullWindowID = 0
    quartz.CGSessionCopyCurrentDictionary = lambda: {"CGSSessionScreenIsLocked": locked}
    quartz.CGWindowListCopyWindowInfo = lambda opts, wid: windows or []

    class FakeApp:
        def localizedName(self):
            return app

        def processIdentifier(self):
            return pid

    class FakeWorkspace:
        @staticmethod
        def sharedWorkspace():
            return FakeWorkspace()

        def frontmostApplication(self):
            return FakeApp()

    appkit = types.ModuleType("AppKit")
    appkit.NSWorkspace = FakeWorkspace
    monkeypatch.setitem(sys.modules, "Quartz", quartz)
    monkeypatch.setitem(sys.modules, "AppKit", appkit)


def test_mac_locked(monkeypatch):
    _install_fakes(monkeypatch, locked=True)
    assert screenshot._foreground_window_mac() == ("", "")


def test_mac_screensaver_counts_as_locked(monkeypatch):
    _install_fakes(monkeypatch, app="ScreenSaverEngine")
    assert screenshot._foreground_window_mac() == ("", "")


def test_mac_title_includes_app_and_window(monkeypatch):
    windows = [
        {"kCGWindowOwnerPID": 7, "kCGWindowLayer": 0, "kCGWindowName": "别的应用"},
        {"kCGWindowOwnerPID": 42, "kCGWindowLayer": 25, "kCGWindowName": "菜单"},
        {"kCGWindowOwnerPID": 42, "kCGWindowLayer": 0, "kCGWindowName": "网银登录"},
    ]
    _install_fakes(monkeypatch, app="Safari", windows=windows)
    assert screenshot._foreground_window_mac() == ("Safari - 网银登录", "Safari")


def test_mac_without_window_title_uses_app_name(monkeypatch):
    _install_fakes(monkeypatch, app="微信")
    assert screenshot._foreground_window_mac() == ("微信", "微信")


def test_mac_missing_pyobjc_is_unknown(monkeypatch):
    monkeypatch.setitem(sys.modules, "Quartz", None)  # import 会抛 ImportError
    assert screenshot._foreground_window_mac() is None


def test_mac_dispatch(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(screenshot, "_foreground_window_mac", lambda: ("A - b", "A"))
    assert screenshot._foreground_window() == ("A - b", "A")


def test_applescript_escaping():
    assert notify._applescript_str('a "b" \\c') == '"a \\"b\\" \\\\c"'


def test_notify_mac_osascript(monkeypatch):
    calls = []
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(notify.shutil, "which", lambda name: None)
    monkeypatch.setattr(notify.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    assert notify.notify("标题", "内容") is True
    assert calls[0][0] == "osascript"
    assert 'with title "标题"' in calls[0][2]


def test_notify_mac_terminal_notifier_opens_url(monkeypatch):
    calls = []
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(notify.shutil, "which", lambda name: "/opt/homebrew/bin/terminal-notifier")
    monkeypatch.setattr(notify.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    assert notify.notify("t", "b", url="http://127.0.0.1:8765/") is True
    assert calls[0][-2:] == ["-open", "http://127.0.0.1:8765/"]


def test_notify_mac_failure_falls_back_to_log(monkeypatch):
    def boom(cmd, **kw):
        raise OSError("no osascript")

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(notify.shutil, "which", lambda name: None)
    monkeypatch.setattr(notify.subprocess, "run", boom)
    assert notify.notify("t", "b") is False


@pytest.mark.parametrize("code,out,expected", [(0, "写论文\n", "写论文"), (1, "", None)])
def test_ask_mac(monkeypatch, code, out, expected):
    result = types.SimpleNamespace(returncode=code, stdout=out)
    monkeypatch.setattr(tray.subprocess, "run", lambda *a, **kw: result)
    assert tray._ask_mac("今天三件事", "上班打卡") == expected
