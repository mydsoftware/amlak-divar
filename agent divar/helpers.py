# -*- coding: utf-8 -*-
"""اعتبارسنجی و ساخت نشانی‌های دیوار."""
from urllib.parse import quote_plus, urlsplit

CITY_SLUGS = {
    "دزفول": "dezful", "تهران": "tehran", "مشهد": "mashhad",
    "اصفهان": "isfahan", "شیراز": "shiraz", "اهواز": "ahvaz",
    "تبریز": "tabriz", "کرج": "karaj", "قم": "qom", "رشت": "rasht",
    "کرمانشاه": "kermanshah", "اراک": "arak", "یزد": "yazd",
    "بندرعباس": "bandar-abbas", "خرم‌آباد": "khorramabad",
}

def build_divar_search_url(city: str, keywords: str = "") -> str:
    """شهر فارسی ناشناخته را بی‌صدا به ایران تبدیل نمی‌کند."""
    city = (city or "").strip()
    if not city:
        slug = "dezful"
    elif city.isascii():
        slug = city.lower().replace(" ", "-")
    else:
        slug = CITY_SLUGS.get(city)
        if not slug:
            raise ValueError("برای این شهر معادل انگلیسی مسیر دیوار مشخص نشده است.")
    url = f"https://divar.ir/s/{quote_plus(slug)}"
    if keywords and keywords.strip():
        url += f"?q={quote_plus(keywords.strip())}"
    return url

def is_valid_divar_ad_url(value: str) -> bool:
    """فقط لینک HTTPS آگهی روی دامنه واقعی دیوار را می‌پذیرد."""
    try:
        parsed = urlsplit((value or "").strip())
        return (
            parsed.scheme == "https"
            and parsed.hostname in {"divar.ir", "www.divar.ir"}
            and parsed.username is None
            and parsed.password is None
            and parsed.port in (None, 443)
            and parsed.path.startswith("/v/")
            and bool(parsed.path.removeprefix("/v/").strip("/"))
        )
    except ValueError:
        return False
