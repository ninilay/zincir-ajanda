"""Zincir · Ajanda — akşam hatırlatıcısı.

Windows Görev Zamanlayıcı bunu her akşam ayarlanan saatte çalıştırır.
  - Bugün tüm halkalar takılı ve gün sonu defteri doluysa hiçbir şey göstermez.
  - Değilse ekranın sağ altında, uygulamanın renklerinde küçük bir pencere açar.
  - Bilgisayar o saatte kapalıysa, aynı gün gece yarısına kadar açıldığında gösterir; ertesi gün göstermez.

Deneme için:  pythonw hatirlatici.pyw --test   (saat ve durum kontrolü yapmadan gösterir)
"""

import json
import subprocess
import sys
import tkinter as tk
import winsound
from datetime import datetime
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
DATA_FILE = APP_DIR / "veri" / "veri.json"
LAUNCHER = APP_DIR / "zincir_ajanda.pyw"
TEST = "--test" in sys.argv
SNOOZE_MIN = 30

BG, CARD, TEXT, MUTED = "#1d1929", "#26213a", "#f3ecff", "#9a92ad"
CORAL, AMBER, LILAC = "#ff7a59", "#ffb547", "#b69cff"


def load():
    try:
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def has_journal(j):
    if not j:
        return False
    return bool(j.get("items") or j.get("emotions") or j.get("golden") or j.get("mood")
                or (j.get("best") or "").strip() or (j.get("tomorrow") or "").strip())


def today_status(data):
    t = datetime.now().strftime("%Y-%m-%d")
    habits = data.get("habits") or []
    missing = [h for h in habits if not (h.get("days") or {}).get(t)]
    journal_done = has_journal((data.get("journal") or {}).get(t))
    tasks_left = [x for x in (data.get("tasks") or []) if x.get("date") == t and not x.get("done")]
    return missing, journal_done, tasks_left


def reminder_settings(data):
    r = (data.get("settings") or {}).get("reminder") or {}
    return r.get("enabled", True), r.get("time", "21:00")


def should_show():
    data = load()
    if TEST:
        return True
    enabled, at = reminder_settings(data)
    if not enabled:
        return False
    hh, mm = (int(x) for x in at.split(":"))
    now = datetime.now()
    if (now.hour, now.minute) < (hh, mm):  # ertesi sabah açılan bilgisayarda eski hatırlatmayı gösterme
        return False
    missing, journal_done, _ = today_status(data)
    return bool(missing) or not journal_done


def message():
    missing, journal_done, tasks_left = today_status(load())
    lines = []
    if missing:
        names = ", ".join(f"{h.get('name', '')}" for h in missing[:3]) + ("…" if len(missing) > 3 else "")
        lines.append(f"⛓  {len(missing)} halka bekliyor: {names}")
    else:
        lines.append("⛓  Bugünün tüm halkaları takılı, harikasın!")
    lines.append("📝  Gün sonu defterin henüz boş." if not journal_done else "📝  Gün sonu defterin dolu.")
    if tasks_left:
        lines.append(f"☀  {len(tasks_left)} görev açık; istersen yarına ertele.")
    title = "Günü kapatma zamanı" if missing or not journal_done else "Bugün kusursuzdu"
    sub = "Zinciri kırma, küçük bir adım yeter." if missing else "Duygularını seç, anı küren kavanoza düşsün."
    return title, sub, lines


class Popup:
    W, H = 400, 214

    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=LILAC)  # ince çerçeve rengi
        self.win = None
        self.build()
        self.show()

    def build(self):
        title, sub, lines = message()
        for w in self.root.winfo_children():
            w.destroy()
        body = tk.Frame(self.root, bg=BG, padx=20, pady=16)
        body.pack(fill="both", expand=True, padx=1, pady=1)

        head = tk.Frame(body, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text="🌙", font=("Segoe UI Emoji", 20), bg=BG, fg=AMBER).pack(side="left")
        tbox = tk.Frame(head, bg=BG)
        tbox.pack(side="left", padx=(10, 0))
        tk.Label(tbox, text=title, font=("Georgia", 15, "bold"), bg=BG, fg=TEXT, anchor="w").pack(anchor="w")
        tk.Label(tbox, text=sub, font=("Segoe UI", 9), bg=BG, fg=MUTED, anchor="w").pack(anchor="w")
        x = tk.Label(head, text="✕", font=("Segoe UI", 11), bg=BG, fg=MUTED, cursor="hand2")
        x.pack(side="right", anchor="n")
        x.bind("<Button-1>", lambda e: self.root.destroy())

        box = tk.Frame(body, bg=CARD, padx=12, pady=8)
        box.pack(fill="x", pady=(12, 12))
        for ln in lines:
            tk.Label(box, text=ln, font=("Segoe UI", 10), bg=CARD, fg=TEXT, anchor="w", justify="left").pack(anchor="w", pady=1)

        btns = tk.Frame(body, bg=BG)
        btns.pack(fill="x")
        self.button(btns, "Uygulamayı aç", CORAL, "#1a1220", self.open_app).pack(side="left")
        self.button(btns, f"{SNOOZE_MIN} dk sonra", CARD, TEXT, self.snooze).pack(side="left", padx=8)

    def button(self, parent, text, bg, fg, cmd):
        b = tk.Label(parent, text=text, font=("Segoe UI", 10, "bold"), bg=bg, fg=fg, padx=14, pady=7, cursor="hand2")
        b.bind("<Button-1>", lambda e: cmd())
        return b

    def show(self):
        self.root.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        self.x, self.y_end = sw - self.W - 24, sh - self.H - 64
        self.y = sh
        self.root.geometry(f"{self.W}x{self.H}+{self.x}+{self.y}")
        self.root.deiconify()
        self.root.attributes("-alpha", 0.0)
        try:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
        except Exception:
            pass
        self.slide(0)

    def slide(self, step):  # aşağıdan yukarı kayarak belirsin
        steps = 18
        t = min(1, step / steps)
        ease = 1 - (1 - t) ** 3
        sh = self.root.winfo_screenheight()
        y = int(sh + (self.y_end - sh) * ease)
        self.root.geometry(f"{self.W}x{self.H}+{self.x}+{y}")
        self.root.attributes("-alpha", min(1.0, t * 1.2))
        if step < steps:
            self.root.after(14, self.slide, step + 1)

    def open_app(self):
        pyw = Path(sys.executable).with_name("pythonw.exe")
        exe = str(pyw if pyw.exists() else sys.executable)
        subprocess.Popen([exe, str(LAUNCHER)], cwd=str(APP_DIR))
        self.root.destroy()

    def snooze(self):
        self.root.withdraw()
        self.root.after(SNOOZE_MIN * 60 * 1000, self.recheck)

    def recheck(self):
        if not TEST and not should_show():
            self.root.destroy()
            return
        self.build()
        self.show()


def main():
    if not should_show():
        return
    p = Popup()
    if "--auto-close" in sys.argv:  # otomatik testler için
        p.root.after(4000, p.root.destroy)
    p.root.mainloop()


if __name__ == "__main__":
    main()
