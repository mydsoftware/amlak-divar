#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [[ -z "${PREFIX:-}" || "$PREFIX" != *com.termux* ]]; then
  echo "In installer bayad dakhele Termux ejra shavad."
  exit 1
fi

echo "[1/5] beroozresani makhazan Termux"
pkg update -y
pkg upgrade -y
pkg install -y tur-repo
pkg update -y

echo "[2/5] nasbe vabastegi haye native Android"
pkg install -y python git python-numpy python-pandas python-requests

echo "[3/5] nasbe vabastegi haye Python az mirror ghabele dastres"
python -m pip install -r requirements-termux.txt -i https://mirror-pypi.runflare.com/simple

echo "[4/5] sakht pooshe haye dade"
mkdir -p data/backup output

echo "[5/5] barresi nasb"
python termux_healthcheck.py

chmod +x run_termux.sh run_dashboard_termux.sh install_termux.sh
echo
echo "nasb kamel shod."
echo "baraye menoye ejra: ./run_termux.sh"
echo "baraye barresi salamate badi: python termux_healthcheck.py"
echo "baraye dashboard mobile: ./run_dashboard_termux.sh"
