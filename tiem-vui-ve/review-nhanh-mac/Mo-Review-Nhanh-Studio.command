#!/bin/bash
set -e

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

if [[ ! -x ".venv/bin/python" ]]; then
  echo "Chua cai dat. Hay chay Cai-dat-Mac.command truoc."
  read -r -p "Nhan Enter de dong..."
  exit 1
fi

export RN_ENABLE_HW_ACCEL=1
export RN_X264_PRESET=faster
source .venv/bin/activate
python review-nhanh-studio/app.py
