# sandbox/defense/file_monitor.py

import time
import os
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

print("[FileMonitor] Launching monitor…")           # <-- confirm startup
class FileChangeHandler(FileSystemEventHandler):
    def on_any_event(self, event):
        print(f"[FileMonitor] Detected event: {event.event_type} on {event.src_path}")

if __name__ == "__main__":
    path_to_watch = "/data"
    # Ensure /data exists before watching
    os.makedirs(path_to_watch, exist_ok=True)
    print(f"[FileMonitor] Now watching {path_to_watch} …")  # <-- confirm watch path
    observer = Observer()
    observer.schedule(FileChangeHandler(), path_to_watch, recursive=True)
    observer.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
    print("[FileMonitor] Exiting.")
