#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
[ -d .venv ] || { echo "Chay Cai-dat-Mac.command truoc"; read -r -p "Enter"; exit 1; }
source .venv/bin/activate
echo "Dang cai giong VieNeu Truc Ly (lan dau tai mo hinh, mat vai phut)..."
python -m pip install vieneu && python -c "from vieneu import Vieneu; Vieneu(); print('OK - giong Truc Ly da san sang')" || echo "Khong cai duoc VieNeu - app se dung giong Edge HoaiMy thay the."
read -r -p "Nhan Enter de dong"
