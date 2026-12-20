#!/bin/bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

if [[ "$(uname -s)" != "Darwin" || "$(uname -m)" != "arm64" ]]; then
  echo "Bo cai nay danh cho Mac Apple Silicon (M1/M2/M3/M4/M5)."
  read -r -p "Nhan Enter de dong..."
  exit 1
fi

if ! command -v brew >/dev/null 2>&1; then
  echo "Chua co Homebrew. Dang mo trang huong dan cai Homebrew..."
  open "https://brew.sh/"
  echo "Hay cai Homebrew theo huong dan, sau do chay lai file nay."
  read -r -p "Nhan Enter de dong..."
  exit 1
fi

echo "[1/4] Cai Python 3.12 va FFmpeg..."
brew install python@3.12 ffmpeg

PYTHON_BIN="$(brew --prefix python@3.12)/bin/python3.12"
echo "[2/4] Tao moi truong rieng..."
"$PYTHON_BIN" -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip wheel
python -m pip install -r requirements-mac.txt

echo "[3/4] Cai trinh duyet noi bo de ve the chu..."
python -m playwright install chromium

echo "[4/4] Hoan tat..."
mkdir -p output temp
chmod +x "$ROOT_DIR/Cai-dat-Mac.command" "$ROOT_DIR/Mo-Review-Nhanh-Studio.command"
echo
echo "Da cai xong. Tu lan sau chi can bam Mo-Review-Nhanh-Studio.command"
read -r -p "Nhan Enter de dong..."
