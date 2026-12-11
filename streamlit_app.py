#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""داشبورد محلی بازار املاک دزفول."""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

from dashboard_data import load_dashboard_data
from dashboard_insights import build_dashboard_insights
from property_map import build_map_html
from listing_monitor import list_alerts

st.set_page_config(page_title="داشبورد بازار املاک دزفول", page_icon="🏠",
                   layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
html, body, [class*="css"] { direction: rtl; }
[data-testid="stAppViewContainer"] { direction: rtl; }
[data-testid="stMetric"] { text-align: right; }
</style>
""", unsafe_allow_html=True)

st.title("🏠 داشبورد هوشمند بازار املاک دزفول")
st.caption("تحلیل قیمت‌های پیشنهادی آگهی‌ها؛ نه قیمت قطعی معاملات")

db_path = Path(st.sidebar.text_input("مسیر پایگاه داده", "data/amlak.sqlite3"))
refresh = st.sidebar.button("بازخوانی اطلاعات")
if refresh:
    st.cache_data.clear()

@st.cache_data(ttl=30, show_spinner="در حال خواندن بانک اطلاعاتی...")
def read_data(path: str):
    return load_dashboard_data(path)

try:
    listings, snapshots = read_data(str(db_path))
except Exception as exc:
    st.error(f"خواندن پایگاه داده ناموفق بود: {type(exc).__name__}: {exc}")
    st.stop()

if not listings:
    st.warning("هنوز آگهی قابل نمایشی در پایگاه داده پیدا نشد.")
    st.info("ابتدا scrape_dezful.py را اجرا کنید و آگهی‌ها را جمع‌آوری کنید.")
    st.stop()

df = pd.DataFrame(listings)
df["price_per_meter"] = pd.to_numeric(df["price_per_meter"], errors="coerce")
df["total_price"] = pd.to_numeric(df["total_price"], errors="coerce")
df["area"] = pd.to_numeric(df["area"], errors="coerce")

categories = sorted(df["category"].dropna().unique().tolist())
neighborhoods = sorted(df["neighborhood"].dropna().unique().tolist())
selected_categories = st.sidebar.multiselect("نوع ملک", categories, default=categories)
selected_neighborhoods = st.sidebar.multiselect("محله", neighborhoods, default=neighborhoods)
seller_types = sorted(df["seller_type"].dropna().unique().tolist())
selected_sellers = st.sidebar.multiselect("نوع آگهی‌دهنده", seller_types, default=seller_types)
filtered = df[
    df["category"].isin(selected_categories)
    & df["neighborhood"].isin(selected_neighborhoods)
    & df["seller_type"].isin(selected_sellers)
].copy()
priced = filtered[filtered["price_per_meter"].notna() & (filtered["price_per_meter"] > 0)]
filtered_snapshots = [
    row for row in snapshots
    if row.get("category") in selected_categories
    and row.get("neighborhood") in selected_neighborhoods
]
insights = build_dashboard_insights(filtered.to_dict(orient="records"), filtered_snapshots)

c1, c2, c3, c4 = st.columns(4)
c1.metric("تعداد آگهی‌ها", f"{len(filtered):,}")
c2.metric("دارای قیمت متری", f"{len(priced):,}")
c3.metric("میانه قیمت هر متر", f"{priced['price_per_meter'].median():,.0f}" if not priced.empty else "—", "تومان")
c4.metric("تعداد محله‌ها", f"{filtered['neighborhood'].nunique():,}")


st.divider()
st.header("تحلیل هوشمند بازار")
st.caption(insights["methodology"])
a1, a2, a3 = st.columns(3)
a1.metric("گروه‌های محله و نوع ملک", f"{insights['group_count']:,}")
a2.metric("فرصت‌های نیازمند بررسی", f"{len(insights['opportunities']):,}")
a3.metric("تغییرات تاریخی قابل محاسبه", f"{len(insights['trends']):,}")

with st.expander("جدول میانه قیمت و اعتبار نمونه", expanded=True):
    if insights["groups"]:
        st.dataframe(pd.DataFrame(insights["groups"]), use_container_width=True, hide_index=True)
    else:
        st.info("داده قیمت متری برای تحلیل وجود ندارد.")

st.subheader("فایل‌های دارای اختلاف قیمت با مرجع")
if insights["opportunities"]:
    opp_df = pd.DataFrame(insights["opportunities"][:100])
    st.dataframe(
        opp_df,
        use_container_width=True,
        hide_index=True,
        column_config={"url": st.column_config.LinkColumn("لینک آگهی", display_text="مشاهده")},
    )
else:
    st.info("با حداقل ۵ نمونه مرجع در محله یا نوع ملک و اختلاف حداقل ۱۰ درصد، فرصتی شناسایی نشد.")

q = insights["data_quality"]
st.caption(
    f"کیفیت داده: فاقد قیمت متری {q['missing_price_per_meter']:,} | "
    f"فاقد متراژ {q['missing_area']:,} | محله نامشخص {q['unknown_neighborhood']:,} | "
    f"فاقد مرجع کافی {q['insufficient_reference_count']:,}"
)
if insights["trends"]:
    st.subheader("تغییرات تاریخی میانه قیمت")
    trend_df = pd.DataFrame(insights["trends"])
    fig = px.bar(
        trend_df, x="change_percent", y="neighborhood", color="category",
        orientation="h", hover_data=["previous_date", "latest_date", "sample_size"],
        labels={"change_percent": "تغییر میانه (%)", "neighborhood": "محله", "category": "نوع ملک"},
    )
    st.plotly_chart(fig, use_container_width=True)

st.divider()
left, right = st.columns([1.2, 1])
with left:
    st.subheader("مقایسه قیمت پیشنهادی محله‌ها")
    if priced.empty:
        st.info("برای مقایسه، داده قیمت متری کافی نیست.")
    else:
        chart = priced.groupby("neighborhood", as_index=False).agg(
            median_price=("price_per_meter", "median"), sample_size=("token", "count")
        ).sort_values("median_price", ascending=True)
        fig = px.bar(chart, x="median_price", y="neighborhood", orientation="h",
                     color="sample_size", labels={
                         "median_price": "میانه قیمت هر متر (تومان)",
                         "neighborhood": "محله", "sample_size": "تعداد نمونه"
                     })
        fig.update_layout(height=max(380, 28 * len(chart)), yaxis_title="")
        st.plotly_chart(fig, use_container_width=True)
with right:
    st.subheader("ترکیب آگهی‌ها")
    category_counts = filtered.groupby("category", as_index=False).size()
    if not category_counts.empty:
        fig = px.pie(category_counts, names="category", values="size", hole=.48)
        fig.update_layout(height=420, legend_title_text="دسته")
        st.plotly_chart(fig, use_container_width=True)

st.subheader("نقشه تعاملی املاک")
boundary_path = Path(__file__).resolve().parent / "data" / "neighborhoods_dezful.geojson"
try:
    import json
    boundaries = json.loads(boundary_path.read_text(encoding="utf-8")) if boundary_path.exists() else None
except (OSError, ValueError):
    boundaries = None
components.html(
    build_map_html(filtered.to_dict(orient="records"), boundaries),
    height=650, scrolling=False,
)

st.subheader("روند تغییر میانه قیمت")
if snapshots:
    hist = pd.DataFrame(snapshots)
    hist = hist[
        hist["category"].isin(selected_categories)
        & hist["neighborhood"].isin(selected_neighborhoods)
    ]
    if not hist.empty:
        fig = px.line(hist, x="date", y="median", color="neighborhood",
                      line_dash="category", markers=True,
                      labels={"date": "تاریخ snapshot", "median": "میانه قیمت هر متر (تومان)",
                              "neighborhood": "محله", "category": "نوع ملک"})
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("برای فیلترهای انتخاب‌شده هنوز snapshot تاریخی وجود ندارد.")
else:
    st.info("با اجرای روزانه python market_report.py، روند تاریخی به‌تدریج شکل می‌گیرد.")

st.subheader("آخرین آگهی‌های بانک")
display = filtered[["title", "category", "neighborhood", "area", "total_price",
                    "price_per_meter", "seller_type", "published_at", "url"]].head(500)
st.dataframe(display, use_container_width=True, hide_index=True,
             column_config={"url": st.column_config.LinkColumn("لینک آگهی", display_text="مشاهده")})
csv = display.to_csv(index=False).encode("utf-8-sig")
st.download_button("دریافت فهرست فیلترشده CSV", csv, "dezful_listings.csv", "text/csv")
st.caption("منبع: پایگاه داده محلی استخراج‌شده از آگهی‌های دیوار. اعداد صرفاً شاخص آگهی‌های ثبت‌شده هستند.")


st.subheader("هشدارهای پایش خودکار")
alerts = list_alerts(db_path, 100)
if alerts:
    alert_frame = pd.DataFrame(alerts)
    st.dataframe(
        alert_frame[["created_at", "alert_type", "title", "message", "old_value", "new_value", "token"]],
        use_container_width=True, hide_index=True,
    )
else:
    st.info("هشداری ثبت نشده است. ابتدا چرخه پایش خودکار را از مدیریت اتوماسیون زمان‌بندی و اجرا کنید.")
