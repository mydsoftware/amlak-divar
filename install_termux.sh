#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ -z "${PREFIX:-}" || "$PREFIX" != *com.termux* ]]; then
  echo "این نصب‌کننده باید داخل برنامه Termux اجرا شود."
  exit 1
fi

echo "[1/5] به‌روزرسانی مخازن Termux"
pkg update -y
pkg upgrade -y
pkg install -y tur-repo
pkg update -y

echo "[2/5] نصب وابستگی‌های بومی اندروید"
pkg install -y python git python-numpy python-pandas python-requests

echo "[3/5] نصب وابستگی‌های Python از آینه قابل دسترس"
python -m pip install -r requirements-termux.txt -i https://mirror-pypi.runflare.com/simple

echo "[4/5] ساخت پوشه‌های داده"
mkdir -p data/backup output

echo "[5/5] بررسی نصب"
python termux_healthcheck.py

chmod +x run_termux.sh run_dashboard_termux.sh install_termux.sh
echo
echo "نصب کامل شد."
echo "برای منوی اجرا: ./run_termux.sh"
echo "برای بررسی سلامت بعدی: python termux_healthcheck.py"
echo "برای داشبورد موبایل: ./run_dashboard_termux.sh"
