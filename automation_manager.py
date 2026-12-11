# -*- coding: utf-8 -*-
"""منوی فارسی مدیریت اتوماسیون در Termux و خط فرمان."""
from automation_engine import (TASK_TYPES, assistant_answer, enqueue, list_tasks,
    prioritize_leads, schedule_daily_jobs, set_paused, build_daily_summary)

def main():
    while True:
        print("\n=== Automation hooshmande amlak ===")
        print("1) namayeshe safe vazayef")
        print("2) zamanbandi estekhraj doreyi")
        print("3) zamanbandi gozaresh ha, hooshmandi bazar va backup roozane")
        print("4) tavaqof safe")
        print("5) edame safe")
        print("6) olaviyat bandi sarnakh ha")
        print("7) dastyar")
        print("8) kholase rooz")
        print("9) ejraye Worker (baraye khorooj Ctrl+C)")
        print("10) zamanbandi payesh agahi va etela resani har 6 saat")
        print("0) khorooj")
        choice=input("entekhab: ").strip()
        try:
            if choice=="0": return
            elif choice=="1":
                for x in list_tasks(): print(f"#{x['id']} | {x['task_type']} | {x['status']} | {x['due_at']} | {x['last_error']}")
            elif choice=="2":
                a=int(input("sahmiye apartment: ") or "100"); v=int(input("sahmiye villa: ") or "100"); l=int(input("sahmiye zamin: ") or "100")
                interval=int(input("fasele tekrar be daghighe (hadaghal 60): ") or "1440")
                payload={"targets":{"apartment-sell":a,"house-villa-sell":v,"plot-old":l},"districts":[]}
                print("vazife:",enqueue("scrape",payload,recurring_minutes=interval))
            elif choice=="3": print("vazayefe roozane:",schedule_daily_jobs())
            elif choice=="4": set_paused(True); print("safe motavaqef shod.")
            elif choice=="5": set_paused(False); print("safe edame yaft.")
            elif choice=="6":
                for x in prioritize_leads(): print(f"#{x['id']} | emtiyaz {x['priority_score']} | sarnakh dar CRM")
            elif choice=="7": print(assistant_answer(input("soal: ")))
            elif choice=="8": print(build_daily_summary())
            elif choice=="9":
                import automation_engine
                automation_engine.main_worker_loop()
            elif choice=="10":
                pending = any(x["task_type"] == "monitor_listings" and x["recurring_minutes"] == 360
                              and x["status"] in {"queued", "running"} for x in list_tasks(limit=500))
                if pending:
                    print("zamanbandi payesh ghablan sabt shode ast.")
                else:
                    payload={"targets":{"apartment-sell":50,"house-villa-sell":50,"plot-old":50},"districts":[]}
                    print("vazife payesh:",enqueue("monitor_listings",payload,recurring_minutes=360,priority=20,max_attempts=2))
        except KeyboardInterrupt: print("\nBe menoye asli bargashtid.")
        except Exception as exc: print("khata:",exc)

if __name__=="__main__": main()
