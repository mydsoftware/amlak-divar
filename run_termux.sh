#!/data/data/com.termux/files/usr/bin/bash
set -Eeuo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

while true; do
  echo
  echo "===== Amlak Divar | Termux ====="
  echo "1) estekhraj agahi haye Dezful"
  echo "2) sakht gozaresh bazar"
  echo "3) ejraye dashboard mobile"
  echo "4) ejraye test ha"
  echo "5) modiriat campaign ha"
  echo "6) gozaresh Excel va PDF campaign ha"
  echo "7) modiriat automation va dastyar"
  echo "8) ejraye background worker"
  echo "9) tahlile hooshmandi bazar va forsat ha"
  echo "10) tatbigh file ha ba niaz kharidar"
  echo "11) barresi salamate nasbe Termux"
  echo "0) khorooj"
  read -r -p "entekhab: " choice
  case "$choice" in
    1) python scrape_dezful.py ;;
    2) python market_report.py ;;
    3) python mobile_dashboard.py ;;
    4) python -m unittest discover -s tests -v ;;
    5) python campaign_manager.py ;;
    6) python campaign_reports.py ;;
    7) python automation_manager.py ;;
    8) python automation_engine.py worker ;;
    9) python market_intelligence.py ;;
    10)
      read -r -p "masire file niaz kharidar [buyer_need.json]: " need_file
      need_file="${need_file:-buyer_need.json}"
      if [[ -f "$need_file" ]]; then
        python market_intelligence.py --need "$need_file" --limit 50
      else
        echo "file peyda nashod: $need_file"
        echo 'Yek file JSON ba field haye category, neighborhoods, budget_max, area_min, area_max, rooms, year_min besazid.'
      fi
      ;;
    11) python termux_healthcheck.py ;;
    0) exit 0 ;;
    *) echo "gozine namotabar ast." ;;
  esac
done
