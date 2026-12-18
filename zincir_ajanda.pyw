"""Zincir · Ajanda — masaüstü başlatıcısı.

Çift tıklayınca:
  1) Sadece bu bilgisayardan erişilebilen küçük bir yerel sunucu açar (127.0.0.1),
  2) Uygulamayı Microsoft Edge'in "uygulama penceresi" modunda (adres çubuğu olmadan) açar,
  3) Verileri bu klasördeki veri/veri.json dosyasına yazar, her gün bir yedek alır,
  4) Pencere kapanınca kendini kapatır.

Yalnızca Python'un kendi kütüphanelerini kullanır; ek kurulum gerekmez.
"""

import base64
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 51791
APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "veri"
DATA_FILE = DATA_DIR / "veri.json"
BACKUP_DIR = DATA_DIR / "yedekler"
KEEP_BACKUPS = 30
PROFILE_DIR = Path(os.environ.get("LOCALAPPDATA", APP_DIR)) / "ZincirAjanda" / "pencere-profili"
URL = f"http://127.0.0.1:{PORT}/"

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/simge.png": ("simge.png", "image/png"),
}

REMINDER_SCRIPT = APP_DIR / "hatirlatici.pyw"
TASK_NAME = "ZincirAjanda Hatirlatici"

write_lock = threading.Lock()


def pythonw():
    p = Path(sys.executable).with_name("pythonw.exe")
    return str(p if p.exists() else sys.executable)


def set_reminder_task(enabled: bool, at: str = "21:00"):
    """Windows Görev Zamanlayıcı'da her akşamki hatırlatma görevini kurar ya da kaldırır."""
    if enabled:
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at):
            raise ValueError("saat")
        ps = (
            f"$a = New-ScheduledTaskAction -Execute '{pythonw()}' -Argument '\"{REMINDER_SCRIPT}\"' -WorkingDirectory '{APP_DIR}';"
            f"$t = New-ScheduledTaskTrigger -Daily -At '{at}';"
            "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries;"
            f"Register-ScheduledTask -TaskName '{TASK_NAME}' -Description 'Zincir Ajanda aksam hatirlaticisi' "
            "-Action $a -Trigger $t -Settings $s -Force | Out-Null"
        )
    else:
        ps = f"Unregister-ScheduledTask -TaskName '{TASK_NAME}' -Confirm:$false -ErrorAction SilentlyContinue"
    enc = base64.b64encode(ps.encode("utf-16-le")).decode()
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                       capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="ignore"))


def create_shortcuts():
    """Masaüstüne ve Başlat menüsüne "Zincir Ajanda" kısayolu ekler."""
    ps = (
        "$w = New-Object -ComObject WScript.Shell;"
        "foreach ($d in @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))) {"
        " $l = $w.CreateShortcut((Join-Path $d 'Zincir Ajanda.lnk'));"
        f" $l.TargetPath = '{pythonw()}'; $l.Arguments = '\"{APP_DIR / 'zincir_ajanda.pyw'}\"';"
        f" $l.WorkingDirectory = '{APP_DIR}'; $l.IconLocation = '{APP_DIR / 'simge.ico'}';"
        " $l.Description = 'Zincir Ajanda'; $l.Save() }"
    )
    enc = base64.b64encode(ps.encode("utf-16-le")).decode()
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc], check=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


last_ping = time.time()


def backup_today():
    """Günün ilk kaydından önce mevcut dosyanın bir kopyasını al, eski yedekleri temizle."""
    if not DATA_FILE.exists():
        return
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    target = BACKUP_DIR / f"veri-{date.today().isoformat()}.json"
    if not target.exists():
        shutil.copy2(DATA_FILE, target)
        for old in sorted(BACKUP_DIR.glob("veri-*.json"))[:-KEEP_BACKUPS]:
            old.unlink(missing_ok=True)


def _valid(raw: bytes) -> bool:
    try:
        data = json.loads(raw.decode("utf-8"))
        return isinstance(data, dict) and isinstance(data.get("habits"), list)
    except Exception:
        return False


def read_data() -> bytes:
    """veri.json'u okur. Bozuksa kenara ayırır ve en yeni sağlam yedeği geri yükler."""
    with write_lock:
        if not DATA_FILE.exists():
            return b"null"
        raw = DATA_FILE.read_bytes()
        if _valid(raw):
            return raw
        stamp = time.strftime("%Y%m%d-%H%M%S")
        DATA_FILE.replace(DATA_DIR / f"veri.bozuk-{stamp}.json")  # silinmez, incelenebilir
        for b in sorted(BACKUP_DIR.glob("veri-*.json"), reverse=True):
            braw = b.read_bytes()
            if _valid(braw):
                DATA_FILE.write_bytes(braw)
                return braw
        return b"null"


def write_data(raw: bytes):
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("habits"), list):
        raise ValueError("geçersiz veri")
    with write_lock:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        backup_today()
        tmp = DATA_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(tmp, DATA_FILE)  # yarım yazılmış dosya asla oluşmaz


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # pythonw'da konsol yok
        pass

    def _send(self, code, body=b"", ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/api/data":
            try:
                return self._send(200, read_data())
            except Exception:
                return self._send(500, b"{}")
        if path in STATIC:
            name, ctype = STATIC[path]
            f = APP_DIR / name
            if f.exists():
                return self._send(200, f.read_bytes(), ctype)
        self._send(404, b"{}")

    def do_POST(self):
        global last_ping
        path = self.path.split("?")[0]
        last_ping = time.time()
        if path == "/api/ping":
            return self._send(204)
        if path == "/api/reminder":
            try:
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                set_reminder_task(bool(body.get("enabled")), str(body.get("time", "21:00")))
                return self._send(200, b'{"ok":true}')
            except Exception:
                return self._send(500, b'{"ok":false}')
        if path == "/api/data":
            try:
                length = int(self.headers.get("Content-Length", 0))
                write_data(self.rfile.read(length))
                return self._send(200, b'{"ok":true}')
            except Exception:
                return self._send(400, b'{"ok":false}')
        self._send(404, b"{}")


def find_edge():
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            p = Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if p.exists():
                return str(p)
    return None


def open_window():
    edge = find_edge()
    if not edge:
        webbrowser.open(URL)
        return None
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    return subprocess.Popen([
        edge, f"--app={URL}", f"--user-data-dir={PROFILE_DIR}",
        "--window-size=1320,880", "--no-first-run", "--no-default-browser-check",
    ])


def main():
    if "--kisayol" in sys.argv:  # ör: python zincir_ajanda.pyw --kisayol
        create_shortcuts()
        print("Kısayollar oluşturuldu: Masaüstü ve Başlat menüsü: Zincir Ajanda")
        return
    if "--hatirlatici" in sys.argv:  # ör: pythonw zincir_ajanda.pyw --hatirlatici 21:00  (ya da: kapat)
        val = sys.argv[sys.argv.index("--hatirlatici") + 1]
        set_reminder_task(val != "kapat", val if val != "kapat" else "21:00")
        return
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        # Uygulama zaten açık: sadece yeni bir pencere aç.
        open_window()
        return

    threading.Thread(target=server.serve_forever, daemon=True).start()
    proc = open_window()
    started = time.time()

    if proc is not None:
        proc.wait()
        # Edge pencereyi başka bir sürece devrettiyse hemen döner; o zaman sinyale göre bekle.
        if time.time() - started > 15:
            server.shutdown()
            return

    # Yedek yöntem: 3 dakika boyunca sayfadan sinyal gelmezse kapat.
    while time.time() - last_ping < 180:
        time.sleep(5)
    server.shutdown()


if __name__ == "__main__":
    main()
