# -*- coding: utf-8 -*-
"""تنظیمات اولیه قابل ویرایش نسخه دسکتاپ."""
import json, sys
from pathlib import Path
ROOT=Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent
CONFIG_FILE=ROOT/"config.json"
DEFAULTS={"city_name":"دزفول","city_id":"23","apartment_target":100,"villa_target":100,"land_target":100,"scrape_interval_minutes":1440,"auto_daily_reports":False}
def load_settings():
    CONFIG_FILE.parent.mkdir(parents=True,exist_ok=True)
    if not CONFIG_FILE.exists():
        save_settings(DEFAULTS)
        return dict(DEFAULTS)
    try:
        data=json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return {**DEFAULTS,**{k:v for k,v in data.items() if k in DEFAULTS}}
    except (OSError,ValueError,TypeError):
        return dict(DEFAULTS)
def save_settings(values):
    merged={**DEFAULTS,**{k:v for k,v in values.items() if k in DEFAULTS}}
    if int(merged["apartment_target"])<0 or int(merged["villa_target"])<0 or int(merged["land_target"])<0:
        raise ValueError("سهمیه‌ها نمی‌توانند منفی باشند.")
    if int(merged["scrape_interval_minutes"])<60:
        raise ValueError("فاصله استخراج باید حداقل ۶۰ دقیقه باشد.")
    CONFIG_FILE.write_text(json.dumps(merged,ensure_ascii=False,indent=2),encoding="utf-8")
    return merged
