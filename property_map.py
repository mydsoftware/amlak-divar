#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""نقشه تعاملی فایل‌های املاک با داده‌های محلی."""
from __future__ import annotations
import json
from typing import Any

def build_map_html(listings: list[dict[str, Any]], boundaries: dict | None = None) -> str:
    points=[]
    for row in listings:
        try: lat,lon=float(row.get("latitude")),float(row.get("longitude"))
        except (TypeError,ValueError): continue
        if not (-90<=lat<=90 and -180<=lon<=180): continue
        approx=str(row.get("approximate") or "").strip().casefold() not in {"خیر","false","0","no","exact","دقیق"}
        points.append({"token":str(row.get("token") or ""),"title":str(row.get("title") or "بدون عنوان"),
          "category":str(row.get("category") or "نامشخص"),"neighborhood":str(row.get("neighborhood") or "نامشخص"),
          "area":row.get("area"),"total_price":row.get("total_price"),"price_per_meter":row.get("price_per_meter"),
          "url":str(row.get("url") or ""),"lat":lat,"lon":lon,"approximate":approx})
    data=json.dumps(points,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    geo=json.dumps(boundaries or {"type":"FeatureCollection","features":[]},ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    cats=sorted({p["category"] for p in points})
    districts=sorted({p["neighborhood"] for p in points if p["neighborhood"]!="نامشخص"})
    cat_options="".join('<option value="'+_esc(x)+'">'+_esc(x)+'</option>' for x in cats)
    district_options="".join('<option value="'+_esc(x)+'">'+_esc(x)+'</option>' for x in districts)
    template="""<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>نقشه هوشمند املاک دزفول</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<style>*{box-sizing:border-box}body{margin:0;background:#f4f6f8;color:#18212b;font-family:Tahoma,Arial,sans-serif}
header{padding:12px 16px;background:#fff;display:flex;gap:12px;align-items:center;flex-wrap:wrap}h1{font-size:18px;margin:0}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin-right:auto}select,button{padding:9px;border:1px solid #ccd5dd;border-radius:8px;background:#fff;font:inherit}
#map{height:calc(100vh - 126px);min-height:420px}.note{padding:8px 14px;font-size:12px;color:#596674;background:#fff}</style></head><body>
<header><h1>نقشه هوشمند املاک دزفول</h1><div class="filters">
<select id="category"><option value="">همه انواع ملک</option>__CATS__</select>
<select id="district"><option value="">همه محله‌ها</option>__DISTRICTS__</select>
<select id="accuracy"><option value="">همه موقعیت‌ها</option><option value="exact">موقعیت دقیق اعلام‌شده</option><option value="approx">موقعیت تقریبی</option></select>
<button id="density">نمایش تراکم</button></div></header><div id="map"></div>
<div class="note">نشانگر نارنجی موقعیت تقریبی و نشانگر آبی موقعیت اعلام‌شده دقیق را نشان می‌دهد. دقت مختصات را دیوار تضمین نمی‌کند. نقشه پایه به اینترنت نیاز دارد.</div>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script><script src="https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js"></script><script>
const listings=__DATA__;const boundaries=__GEO__;
const map=L.map('map').setView([32.383,48.405],13);
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap contributors'}).addTo(map);
const markers=L.layerGroup().addTo(map),density=L.layerGroup();const heat=typeof L.heatLayer==='function'?L.heatLayer([],{radius:32,blur:24,maxZoom:16}):null;
if(boundaries&&boundaries.features&&boundaries.features.length)L.geoJSON(boundaries,{style:{color:'#64748b',weight:1,fillOpacity:.04}}).addTo(map);
function fmt(v){return v===null||v===undefined||v===''?'—':Number(v).toLocaleString('fa-IR');}
function safe(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
let densityOn=false;
function draw(){
 markers.clearLayers();density.clearLayers();
 const cat=document.getElementById('category').value,dist=document.getElementById('district').value,acc=document.getElementById('accuracy').value;
 const rows=listings.filter(x=>(!cat||x.category===cat)&&(!dist||x.neighborhood===dist)&&(!acc||(acc==='approx'&&x.approximate)||(acc==='exact'&&!x.approximate)));
 const clusters=new Map();
 rows.forEach(x=>{
  const key=x.lat.toFixed(3)+','+x.lon.toFixed(3);clusters.set(key,(clusters.get(key)||0)+1);
  const color=x.approximate?'#d97706':'#2563eb';
  const html='<b>'+safe(x.title)+'</b><br>'+safe(x.category)+' | '+safe(x.neighborhood)+'<br>متراژ: '+fmt(x.area)+' متر<br>قیمت کل: '+fmt(x.total_price)+'<br>قیمت هر متر: '+fmt(x.price_per_meter)+' تومان'+(x.url.startsWith('https://divar.ir/')?'<br><a target="_blank" rel="noopener" href="'+safe(x.url)+'">مشاهده آگهی</a>':'');
  L.circleMarker([x.lat,x.lon],{radius:x.approximate?7:6,color:color,fillColor:color,fillOpacity:.8,weight:2}).bindPopup(html).addTo(markers);
 });
 clusters.forEach((count,key)=>{const [lat,lon]=key.split(',').map(Number);L.circle([lat,lon],{radius:Math.min(180,35+Math.sqrt(count)*30),color:'#dc6b37',weight:1,fillColor:'#f59e0b',fillOpacity:.16}).bindTooltip('تراکم تقریبی: '+fmt(count)+' فایل').addTo(density);});
 document.getElementById('density').textContent=densityOn?'پنهان کردن تراکم':'نمایش تراکم';if(densityOn){if(heat){heat.setLatLngs(rows.map(x=>[x.lat,x.lon,0.65]));heat.addTo(map);}else density.addTo(map);}
}
document.getElementById('density').addEventListener('click',()=>{densityOn=!densityOn;draw();});
['category','district','accuracy'].forEach(id=>document.getElementById(id).addEventListener('change',draw));draw();
</script></body></html>"""
    return (template.replace("__CATS__",cat_options).replace("__DISTRICTS__",district_options)
            .replace("__DATA__",data).replace("__GEO__",geo))

def _esc(value: str) -> str:
    return str(value).replace("&","&amp;").replace('"',"&quot;").replace("<","&lt;").replace(">","&gt;")
