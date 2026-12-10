#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

while true; do
  echo
  echo "===== سامانه املاک دیوار | Termux ====="
  echo "1) استخراج آگهی‌های دزفول"
  echo "2) ساخت گزارش بازار"
  echo "3) اجرای داشبورد موبایل"
  echo "4) اجرای آزمون‌ها"
  echo "5) مدیریت کمپین‌ها"
  echo "6) گزارش Excel و PDF کمپین‌ها"
  echo "7) مدیریت اتوماسیون و دستیار فارسی"
  echo "8) اجرای Worker پس‌زمینه"
  echo "0) خروج"
  read -r -p "انتخاب: " choice
  case "$choice" in
    1) python scrape_dezful.py ;;
    2) python market_report.py ;;
    3) python mobile_dashboard.py ;;
    4) python -m unittest discover -s tests -v ;;
    5) python campaign_manager.py ;;
    6) python campaign_reports.py ;;
    7) python automation_manager.py ;;
    8) python automation_engine.py worker ;;
    0) exit 0 ;;
    *) echo "گزینه نامعتبر است." ;;
  esac
done
