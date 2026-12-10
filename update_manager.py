# -*- coding: utf-8 -*-
"""بررسی نسخه‌های منتشرشده؛ نصب فقط با تأیید کاربر."""
from __future__ import annotations
import json, urllib.request
OWNER="mydsoftware"; REPO="amlak-divar"; CURRENT_VERSION="1.0.0"
def _version_key(value: str) -> tuple:
    try: return tuple(int(x.split("-")[0]) for x in value.lstrip("vV").split(".")[:4])
    except ValueError: return (0,)
def check_latest_release(timeout: int=8) -> dict:
    url=f"https://api.github.com/repos/{OWNER}/{REPO}/releases/latest"
    req=urllib.request.Request(url,headers={"Accept":"application/vnd.github+json","User-Agent":"AmlakDivar-Desktop"})
    with urllib.request.urlopen(req,timeout=timeout) as response: payload=json.loads(response.read().decode("utf-8"))
    tag=payload.get("tag_name","")
    return {"tag":tag,"name":payload.get("name",""),"url":payload.get("html_url",f"https://github.com/{OWNER}/{REPO}/releases"),
            "assets":[{"name":x.get("name"),"url":x.get("browser_download_url"),"size":x.get("size")} for x in payload.get("assets",[])],
            "current":CURRENT_VERSION,"update_available":_version_key(tag)>_version_key(CURRENT_VERSION)}
if __name__=="__main__":
    try: print(json.dumps(check_latest_release(),ensure_ascii=False,indent=2))
    except Exception as exc: print(f"بررسی به‌روزرسانی انجام نشد: {exc}")
