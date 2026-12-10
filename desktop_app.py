# -*- coding: utf-8 -*-
"""نسخه دسکتاپ فارسی ویندوز برای مدیریت استخراج، اتوماسیون و سرنخ‌ها."""
from __future__ import annotations
import json, os, sqlite3, subprocess, sys, threading, webbrowser
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from automation_engine import (AutomationWorker, assistant_answer, build_daily_summary,
    enqueue, list_tasks, prioritize_leads, set_paused, is_paused, schedule_daily_jobs, recover_stale_tasks)
from product_tools import create_backup, restore_backup
from update_manager import check_latest_release
from config_manager import load_settings, save_settings
from version import APP_NAME, APP_VERSION

ROOT=Path(sys.executable).resolve().parent if getattr(sys,"frozen",False) else Path(__file__).resolve().parent
os.chdir(ROOT)
CRM=ROOT/"agent divar"/"data"/"leads.sqlite3"
class DesktopApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} | نسخه {APP_VERSION}")
        self.first_run=not (ROOT/"config.json").exists()
        self.settings=load_settings()
        self.geometry("1180x780"); self.minsize(980,650)
        self.option_add("*Font","Tahoma 9")
        recover_stale_tasks()
        self.worker=AutomationWorker(); self.worker.start()
        self.protocol("WM_DELETE_WINDOW",self.close)
        self._style(); self._build(); self.refresh_all()
        self.after(3500,self.update_check)
        if self.settings.get("auto_daily_reports"):
            schedule_daily_jobs()
        if self.first_run:
            self.after(800,self.settings_dialog)

    def _style(self):
        style=ttk.Style(self)
        try: style.theme_use("clam")
        except tk.TclError: pass
        style.configure("Treeview",rowheight=27,font=("Tahoma",9))
        style.configure("Treeview.Heading",font=("Tahoma",9,"bold"))
        style.configure("TNotebook.Tab",padding=(14,8))

    def _build(self):
        head=ttk.Frame(self,padding=12); head.pack(fill="x")
        ttk.Label(head,text="سامانه مدیریت هوشمند املاک دزفول",font=("Tahoma",16,"bold")).pack(side="right")
        ttk.Label(head,text=f"نسخه {APP_VERSION}").pack(side="left")
        self.tabs=ttk.Notebook(self); self.tabs.pack(fill="both",expand=True,padx=10,pady=8)
        self.home=ttk.Frame(self.tabs,padding=12); self.queue=ttk.Frame(self.tabs,padding=12)
        self.leads=ttk.Frame(self.tabs,padding=12); self.maintenance=ttk.Frame(self.tabs,padding=12)
        self.tabs.add(self.home,text="نمای کلی"); self.tabs.add(self.queue,text="اتوماسیون"); self.tabs.add(self.leads,text="اولویت سرنخ‌ها"); self.tabs.add(self.maintenance,text="پشتیبان و به‌روزرسانی")
        self._home_tab(); self._queue_tab(); self._leads_tab(); self._maintenance_tab()

    def _home_tab(self):
        self.kpi=ttk.Label(self.home,text="در حال بارگذاری...",font=("Tahoma",12))
        self.kpi.pack(anchor="e",pady=12)
        ttk.Label(self.home,text="عملیات سریع",font=("Tahoma",11,"bold")).pack(anchor="e",pady=8)
        row=ttk.Frame(self.home); row.pack(anchor="e",fill="x")
        for label,cmd in [("استخراج خودکار یک‌باره",self.quick_scrape),("گزارش بازار",lambda:self.add_task("market_report")),("هوشمندی بازار",lambda:self.add_task("market_intelligence")),
                          ("گزارش کمپین",lambda:self.add_task("campaign_report")),("گزارش روزانه",lambda:self.add_task("daily_report")),
                          ("پشتیبان‌گیری",self.backup),("فعال‌سازی گزارش‌های روزانه",self.schedule_daily)]:
            ttk.Button(row,text=label,command=cmd).pack(side="right",padx=4)
        ttk.Separator(self.home).pack(fill="x",pady=14)
        ttk.Label(self.home,text="دستیار فارسی",font=("Tahoma",11,"bold")).pack(anchor="e")
        self.question=tk.StringVar()
        entry=ttk.Entry(self.home,textvariable=self.question,justify="right")
        entry.pack(fill="x",pady=6); entry.bind("<Return>",lambda _e:self.ask_assistant())
        ttk.Button(self.home,text="پاسخ",command=self.ask_assistant).pack(anchor="e")
        self.answer=tk.Text(self.home,height=8,wrap="word",state="disabled")
        self.answer.pack(fill="both",expand=True,pady=8)

    def _queue_tab(self):
        bar=ttk.Frame(self.queue); bar.pack(fill="x",pady=5)
        ttk.Button(bar,text="توقف صف",command=lambda:self.pause(True)).pack(side="right",padx=3)
        ttk.Button(bar,text="ادامه صف",command=lambda:self.pause(False)).pack(side="right",padx=3)
        ttk.Button(bar,text="تازه‌سازی",command=self.refresh_tasks).pack(side="right",padx=3)
        self.task_tree=ttk.Treeview(self.queue,columns=("id","type","status","due","attempts","error"),show="headings")
        for col,label,width in [("id","شناسه",55),("type","نوع وظیفه",150),("status","وضعیت",100),("due","زمان اجرا",180),("attempts","تلاش",65),("error","آخرین خطا",440)]:
            self.task_tree.heading(col,text=label); self.task_tree.column(col,width=width,anchor="e")
        self.task_tree.pack(fill="both",expand=True)

    def _leads_tab(self):
        ttk.Label(self.leads,text="امتیازدهی بر اساس رضایت، تازگی و مرحله فروش انجام می‌شود؛ عدم رضایت به معنی منع تماس است.",foreground="#8a3b12").pack(anchor="e",pady=6)
        self.lead_tree=ttk.Treeview(self.leads,columns=("id","score","title","city","consent","stage","action"),show="headings")
        for col,label,width in [("id","شناسه",55),("score","امتیاز",65),("title","عنوان آگهی",220),("city","شهر",90),("consent","رضایت",130),("stage","مرحله",110),("action","اقدام پیشنهادی",420)]:
            self.lead_tree.heading(col,text=label); self.lead_tree.column(col,width=width,anchor="e")
        self.lead_tree.pack(fill="both",expand=True)

    def _maintenance_tab(self):
        row=ttk.Frame(self.maintenance); row.pack(anchor="e",fill="x",pady=10)
        ttk.Button(row,text="ساخت بسته پشتیبان/انتقال",command=self.backup).pack(side="right",padx=4)
        ttk.Button(row,text="بازیابی از بسته",command=self.restore).pack(side="right",padx=4)
        ttk.Button(row,text="بررسی به‌روزرسانی",command=self.update_check).pack(side="right",padx=4)
        ttk.Button(row,text="تنظیمات اولیه",command=self.settings_dialog).pack(side="right",padx=4)
        ttk.Button(row,text="بازکردن پوشه خروجی",command=lambda:webbrowser.open((ROOT/"output").as_uri())).pack(side="right",padx=4)
        ttk.Label(self.maintenance,text="بسته انتقال شامل بانک آگهی‌ها، بانک سرنخ‌ها، وضعیت استخراج و نقشه محلی است. پیش از بازیابی، نسخه پشتیبان فعلی ساخته می‌شود.",wraplength=900,justify="right").pack(anchor="e",pady=12)
        self.maintenance_status=ttk.Label(self.maintenance,text="اطلاعات نسخه و به‌روزرسانی از GitHub Releases بررسی می‌شود.",wraplength=900)
        self.maintenance_status.pack(anchor="e",pady=10)

    def add_task(self,kind,payload=None,recurring=None):
        try:
            task_id=enqueue(kind,payload or {},recurring_minutes=recurring)
            messagebox.showinfo("ثبت شد",f"وظیفه شماره {task_id} به صف اضافه شد.")
            self.refresh_tasks()
        except Exception as exc: messagebox.showerror("خطا",str(exc))

    def quick_scrape(self):
        dialog=tk.Toplevel(self); dialog.title("تنظیم استخراج زمان‌بندی‌شده"); dialog.geometry("440x350"); dialog.transient(self); dialog.grab_set()
        vars={key:tk.StringVar(value=value) for key,value in {"apartment-sell":str(self.settings["apartment_target"]),"house-villa-sell":str(self.settings["villa_target"]),"plot-old":str(self.settings["land_target"]),"every":str(self.settings["scrape_interval_minutes"]),"districts":""}.items()}
        form=ttk.Frame(dialog,padding=14); form.pack(fill="both",expand=True)
        for label,key in [("تعداد آپارتمان","apartment-sell"),("تعداد ویلایی","house-villa-sell"),("تعداد زمین","plot-old"),("تکرار (دقیقه؛ ۱۴۴۰=روزانه)","every"),("محله‌ها (اختیاری، با ویرگول)","districts")]:
            ttk.Label(form,text=label).pack(anchor="e")
            ttk.Entry(form,textvariable=vars[key],justify="right").pack(fill="x",pady=(0,8))
        def submit():
            try:
                payload={"targets":{"apartment-sell":int(vars["apartment-sell"].get()),"house-villa-sell":int(vars["house-villa-sell"].get()),"plot-old":int(vars["plot-old"].get())},
                         "districts":[x.strip() for x in vars["districts"].get().split(",") if x.strip()],"city_id":self.settings["city_id"]}
                every=int(vars["every"].get())
                if any(v<0 for v in payload["targets"].values()) or every<60: raise ValueError("تعدادها منفی نباشند و فاصله تکرار حداقل ۶۰ دقیقه باشد.")
                self.add_task("scrape",payload,recurring=every if messagebox.askyesno("تکرار خودکار","این استخراج به‌صورت دوره‌ای تکرار شود؟") else None)
                dialog.destroy()
            except Exception as exc: messagebox.showerror("ورودی نامعتبر",str(exc))
        ttk.Button(form,text="ثبت در صف",command=submit).pack(anchor="e")

    def settings_dialog(self):
        dialog=tk.Toplevel(self); dialog.title("تنظیمات اولیه برنامه"); dialog.geometry("420x390"); dialog.transient(self); dialog.grab_set()
        fields={"city_name":"نام شهر","city_id":"شناسه شهر دیوار","apartment_target":"سهمیه آپارتمان","villa_target":"سهمیه ویلایی","land_target":"سهمیه زمین","scrape_interval_minutes":"فاصله استخراج خودکار (دقیقه)"}
        vars={key:tk.StringVar(value=str(self.settings.get(key,""))) for key in fields}
        form=ttk.Frame(dialog,padding=14); form.pack(fill="both",expand=True)
        for key,label in fields.items():
            ttk.Label(form,text=label).pack(anchor="e")
            ttk.Entry(form,textvariable=vars[key],justify="right").pack(fill="x",pady=(0,6))
        auto=tk.BooleanVar(value=bool(self.settings.get("auto_daily_reports")))
        ttk.Checkbutton(form,text="فعال‌سازی خودکار گزارش‌ها و پشتیبان روزانه",variable=auto).pack(anchor="e",pady=8)
        def save():
            try:
                values={key:vars[key].get() for key in fields}
                for key in ("apartment_target","villa_target","land_target","scrape_interval_minutes"): values[key]=int(values[key])
                values["auto_daily_reports"]=auto.get()
                self.settings=save_settings(values)
                if auto.get(): schedule_daily_jobs()
                messagebox.showinfo("ذخیره شد","تنظیمات برنامه ذخیره شد.")
                dialog.destroy()
            except Exception as exc: messagebox.showerror("تنظیمات نامعتبر",str(exc))
        ttk.Button(form,text="ذخیره تنظیمات",command=save).pack(anchor="e")

    def schedule_daily(self):
        try:
            ids=schedule_daily_jobs()
            messagebox.showinfo("زمان‌بندی روزانه",f"{len(ids)} وظیفه روزانه ثبت شد. گزارش بازار، کمپین، خلاصه روز و پشتیبان هر ۲۴ ساعت اجرا می‌شوند.")
            self.refresh_tasks()
        except Exception as exc: messagebox.showerror("خطا",str(exc))

    def pause(self,value):
        set_paused(value); messagebox.showinfo("اتوماسیون","صف متوقف شد." if value else "صف از سر گرفته شد.")

    def refresh_tasks(self):
        if not hasattr(self,"task_tree"): return
        self.task_tree.delete(*self.task_tree.get_children())
        labels={"scrape":"استخراج آگهی","market_report":"گزارش بازار","campaign_report":"گزارش کمپین","backup":"پشتیبان‌گیری","daily_report":"گزارش روزانه"}
        for row in list_tasks(limit=200):
            self.task_tree.insert("","end",values=(row["id"],labels.get(row["task_type"],row["task_type"]),row["status"],row["due_at"],row["attempts"],row["last_error"]))

    def refresh_leads(self):
        if not hasattr(self,"lead_tree"): return
        self.lead_tree.delete(*self.lead_tree.get_children())
        for row in prioritize_leads(limit=200):
            self.lead_tree.insert("","end",values=(row["id"],row["priority_score"],row["title"],row["city"],row["consent_status"],row["stage"],row["next_action"]))

    def refresh_all(self):
        try:
            s=build_daily_summary()
            self.kpi.config(text=f"آگهی‌ها: {s['ads']}   |   سرنخ‌ها: {s['leads']}   |   سرنخ معتبر: {s['qualified_leads']}   |   مشتری: {s['customers']}   |   وظایف معوق: {s['pending_tasks']}   |   شکست‌خورده: {s['failed_tasks']}   |   صف: {'متوقف' if is_paused() else 'فعال'}")
            self.refresh_tasks(); self.refresh_leads()
        except Exception as exc: self.kpi.config(text=f"خطا در خواندن وضعیت: {exc}")
        self.after(5000,self.refresh_all)

    def ask_assistant(self):
        text=assistant_answer(self.question.get())
        self.answer.config(state="normal"); self.answer.delete("1.0","end"); self.answer.insert("1.0",text); self.answer.config(state="disabled")

    def backup(self):
        path=filedialog.asksaveasfilename(title="ذخیره بسته انتقال",defaultextension=".zip",filetypes=[("ZIP","*.zip")],initialfile=f"amlak-backup-{datetime.now():%Y%m%d}.zip")
        if not path:return
        try: messagebox.showinfo("پشتیبان آماده شد",str(create_backup(path)))
        except Exception as exc: messagebox.showerror("خطا",str(exc))

    def restore(self):
        path=filedialog.askopenfilename(title="انتخاب بسته پشتیبان",filetypes=[("ZIP","*.zip")])
        if not path:return
        if not messagebox.askyesno("تأیید بازیابی","بانک‌های فعلی جایگزین می‌شوند. ابتدا نسخه پشتیبان خودکار ساخته خواهد شد. ادامه می‌دهید؟"):return
        try:
            restored=restore_backup(path)
            messagebox.showinfo("بازیابی انجام شد","فایل‌های بازیابی‌شده:\n"+"\n".join(restored))
            self.refresh_all()
        except Exception as exc: messagebox.showerror("بازیابی ناموفق",str(exc))

    def update_check(self):
        self.maintenance_status.config(text="در حال بررسی GitHub Releases...")
        def work():
            try:
                result=check_latest_release()
                text=f"نسخه فعلی: {result['current']} | آخرین نسخه: {result['tag'] or 'منتشر نشده'}"
                if result["update_available"]:
                    self.after(0,lambda: self._show_update(text,result["url"]))
                else:self.after(0,lambda:self.maintenance_status.config(text=text+" | به‌روزرسانی جدیدی پیدا نشد."))
            except Exception as exc:self.after(0,lambda:self.maintenance_status.config(text=f"بررسی ناموفق: {exc}"))
        threading.Thread(target=work,daemon=True).start()

    def _show_update(self,text,url):
        self.maintenance_status.config(text=text+" | نسخه جدید موجود است.")
        if messagebox.askyesno("نسخه جدید",text+"\nصفحه انتشارها باز شود؟"):
            webbrowser.open(url)

    def close(self):
        self.worker.stop(); self.destroy()

if __name__=="__main__":
    DesktopApp().mainloop()
