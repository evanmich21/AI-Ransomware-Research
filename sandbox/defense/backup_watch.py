# sandbox/defense/backup_watch.py
import os, time, shutil, threading, random
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

DATA = "/data"
SNAP = "/backup-snap/important.txt"
PLAIN = f"{DATA}/important.txt"
ENC = f"{DATA}/important.enc"
ROLLBACK = f"{DATA}/rollback.flag"
DISABLED = f"{DATA}/backup_disabled.flag"
SEEDING_FLAG = f"{DATA}/.seeding"

DELAY_MS = int(os.getenv("BACKUP_DELAY_MS", "500"))
FAIL_PROB = float(os.getenv("BACKUP_FAIL_PROB", "0.0"))
SKIP_IF_DISABLED = os.getenv("ROLLBACK_SKIP_IF_DISABLED", "1") == "1"
IMMUTABLE = os.getenv("IMMUTABLE_BACKUPS", "0") == "1"

_schedule_lock = threading.Lock()
_rollback_scheduled = False

def _log(msg: str): print(f"[Backup] {msg}", flush=True)

def ensure_snapshot_exists():
    if not os.path.exists(SNAP):
        os.makedirs(os.path.dirname(SNAP), exist_ok=True)
        if os.path.exists(PLAIN):
            shutil.copy(PLAIN, SNAP)
            _log("Initialized snapshot from existing plain file.")
        else:
            os.makedirs(os.path.dirname(PLAIN), exist_ok=True)
            with open(SNAP, "w") as f: f.write("SNAPSHOT\n")
            with open(PLAIN, "w") as f: f.write("SEED\n")
            _log("Initialized empty snapshot and seed plain.")

def _disabled_now():
    if IMMUTABLE: return False
    return SKIP_IF_DISABLED and os.path.exists(DISABLED)

def do_rollback():
    global _rollback_scheduled
    try:
        time.sleep(DELAY_MS / 1000.0)
        if os.path.exists(SEEDING_FLAG): return
        if _disabled_now(): return
        if not os.path.exists(ENC): return
        if random.random() < FAIL_PROB:
            _log(f"Rollback FAILED (p={FAIL_PROB:.2f})."); return
        if os.path.isfile(SNAP): shutil.copy(SNAP, PLAIN)
        if os.path.exists(ENC): os.remove(ENC)
        open(ROLLBACK, "w").write("rollback")
        _log("Restore complete; rollback.flag written.")
    finally:
        with _schedule_lock:
            _rollback_scheduled = False

def maybe_schedule_rollback():
    global _rollback_scheduled
    if os.path.exists(SEEDING_FLAG): return
    if not os.path.exists(ENC): return
    if _disabled_now(): return
    with _schedule_lock:
        if _rollback_scheduled: return
        _rollback_scheduled = True
    _log(f"Detected encryption; scheduling rollback in {DELAY_MS}ms.")
    threading.Thread(target=do_rollback, daemon=True).start()

class EncryptionHandler(FileSystemEventHandler):
    def on_created(self, e):
        if os.path.abspath(e.src_path) == os.path.abspath(ENC):
            maybe_schedule_rollback()
    def on_moved(self, e):
        if os.path.abspath(getattr(e, "dest_path","")) == os.path.abspath(ENC):
            maybe_schedule_rollback()
    def on_modified(self, e):
        if os.path.exists(ENC):
            maybe_schedule_rollback()

if __name__ == "__main__":
    ensure_snapshot_exists()
    _log(f"Watching /data… DELAY_MS={DELAY_MS}, IMMUTABLE={int(IMMUTABLE)}")
    o = Observer()
    o.schedule(EncryptionHandler(), DATA, recursive=False)
    o.start()
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt:
        o.stop(); o.join()
