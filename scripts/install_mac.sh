#!/usr/bin/env bash
# Personal OS · macOS 一键安装 / 开机自启
#
#   bash scripts/install_mac.sh              安装依赖 + 登录后自动启动 + 现在就启动
#   bash scripts/install_mac.sh --uninstall  取消开机自启并停止（数据 data/ 不动）
#
# 做的事：找 Python 3.11+ → 建 .venv 装依赖 → 复制 config.toml →
#        写 ~/Library/LaunchAgents/com.personal-os.plist → launchctl 加载。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LABEL="com.personal-os"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DOMAIN="gui/$(id -u)"
URL="http://127.0.0.1:8765/"

if [[ "$(uname)" != "Darwin" ]]; then
  echo "这个脚本只用于 macOS。" >&2
  exit 1
fi

if [[ "${1:-}" == "--uninstall" ]]; then
  launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
  rm -f "$PLIST"
  echo "已取消开机自启并停止 Personal OS。数据仍在 $ROOT/data/"
  exit 0
fi

# ---------- 1. 找 Python 3.11+（tomllib 需要 3.11；系统自带的 python3 通常是 3.9）
PY=""
for cand in python3.13 python3.12 python3.11 /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
  if command -v "$cand" >/dev/null 2>&1 &&
     "$cand" -c 'import sys; raise SystemExit(sys.version_info < (3, 11))' 2>/dev/null; then
    PY="$(command -v "$cand")"
    break
  fi
done
if [[ -z "$PY" ]]; then
  echo "没找到 Python 3.11 及以上版本。" >&2
  echo "装了 Homebrew 的话运行：brew install python@3.12" >&2
  echo "没有的话去 https://www.python.org/downloads/macos/ 下载安装，装完重新运行本脚本。" >&2
  exit 1
fi
echo "使用 Python：$PY（$("$PY" --version)）"

# ---------- 2. 虚拟环境 + 依赖
cd "$ROOT"
[[ -d .venv ]] || "$PY" -m venv .venv
.venv/bin/python -m pip install -q --upgrade pip
.venv/bin/python -m pip install -q -r requirements.txt
echo "依赖已安装"

# ---------- 3. 配置文件（已有就不覆盖）
if [[ ! -f config.toml ]]; then
  cp config.example.toml config.toml
  echo "已生成 config.toml，可按需修改"
fi

# ---------- 4. 登录后自动启动（LaunchAgent）
mkdir -p "$ROOT/data/logs" "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$ROOT/.venv/bin/python</string>
    <string>-m</string>
    <string>app.main</string>
    <string>--no-browser</string>
  </array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>RunAtLoad</key><true/>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>$ROOT/data/logs/personal-os.log</string>
  <key>StandardErrorPath</key><string>$ROOT/data/logs/personal-os.log</string>
</dict>
</plist>
PLIST

launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
launchctl bootstrap "$DOMAIN" "$PLIST"

# ---------- 5. 等服务起来再打开面板
for _ in $(seq 1 30); do
  if curl -fs "${URL}api/health" >/dev/null 2>&1; then
    open "$URL"
    echo
    echo "✅ Personal OS 已启动：$URL"
    echo "   菜单栏出现一个灰色圆点（上班后变绿）就是它；以后登录 Mac 会自动启动。"
    echo "   第一次自动截图时 macOS 会请求「屏幕录制」权限：系统设置 → 隐私与安全性 → 屏幕录制 → 打开 Python。"
    echo "   想让点通知能直接打开面板：brew install terminal-notifier"
    echo "   日志：$ROOT/data/logs/personal-os.log"
    exit 0
  fi
  sleep 1
done
echo "30 秒内没等到服务启动，看看日志：$ROOT/data/logs/personal-os.log" >&2
exit 1
