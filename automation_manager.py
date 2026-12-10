# -*- coding: utf-8 -*-
"""منوی فارسی مدیریت اتوماسیون در Termux و خط فرمان."""
from automation_engine import (TASK_TYPES, assistant_answer, enqueue, list_tasks,
    prioritize_leads, schedule_daily_jobs, set_paused, build_daily_summary)

def main():
    while True:
        print("\n=== اتوماسیون هوشمند املاک ===")
        print("1) نمایش صف وظایف")
        print("2) زمان‌بندی استخراج دوره‌ای")
        print("3) زمان‌بندی گزارش‌ها، هوشمندی بازار و پشتیبان روزانه")
        print("4) توقف صف")
        print("5) ادامه صف")
        print("6) اولویت‌بندی سرنخ‌ها")
        print("7) دستیار فارسی")
        print("8) خلاصه روز")
        print("9) اجرای Worker (برای خروج Ctrl+C)")
        print("0) خروج")
        choice=input("انتخاب: ").strip()
        try:
            if choice=="0": return
            elif choice=="1":
                for x in list_tasks(): print(f"#{x['id']} | {x['task_type']} | {x['status']} | {x['due_at']} | {x['last_error']}")
            elif choice=="2":
                a=int(input("سهمیه آپارتمان: ") or "100"); v=int(input("سهمیه ویلایی: ") or "100"); l=int(input("سهمیه زمین: ") or "100")
                interval=int(input("فاصله تکرار به دقیقه (حداقل ۶۰): ") or "1440")
                payload={"targets":{"apartment-sell":a,"house-villa-sell":v,"plot-old":l},"districts":[]}
                print("وظیفه:",enqueue("scrape",payload,recurring_minutes=interval))
            elif choice=="3": print("وظایف روزانه:",schedule_daily_jobs())
            elif choice=="4": set_paused(True); print("صف متوقف شد.")
            elif choice=="5": set_paused(False); print("صف ادامه یافت.")
            elif choice=="6":
                for x in prioritize_leads(): print(f"#{x['id']} | امتیاز {x['priority_score']} | {x['title']} | {x['next_action']}")
            elif choice=="7": print(assistant_answer(input("سوال: ")))
            elif choice=="8": print(build_daily_summary())
            elif choice=="9":
                import automation_engine
                automation_engine.main_worker_loop()
        except KeyboardInterrupt: print("\nبه منوی اصلی بازگشتید.")
        except Exception as exc: print("خطا:",exc)

if __name__=="__main__": main()
