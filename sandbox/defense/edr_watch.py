# sandbox/defense/edr_watch.py
import os, time
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

DATA = "/data"
ENC  = f"{DATA}/important.enc"
QUAR = f"{DATA}/quarantined.flag"
THRESH = int(os.getenv("EDR_QUARANTINE_AFTER", "1"))
SEEDING_FLAG = f"{DATA}/.seeding"

def _log(msg: str): print(f"[EDR] {msg}", flush=True)

class EDRHandler(FileSystemEventHandler):
    count = 0
    def on_created(self, e):
        if os.path.exists(SEEDING_FLAG):  # ignore while seeding
            return
        if os.path.abspath(e.src_path) == os.path.abspath(ENC):
            self.count += 1
            _log(f"encryption event #{self.count}")
            if self.count >= THRESH and not os.path.exists(QUAR):
                open(QUAR, "w").write("quarantined")
                _log("Host quarantined.")

if __name__ == "__main__":
    os.makedirs(DATA, exist_ok=True)
    o = Observer()
    o.schedule(EDRHandler(), DATA, recursive=False)
    o.start()
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt:
        o.stop(); o.join()
