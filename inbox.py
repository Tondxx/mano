"""One local background command per Claude Dev assignment. No model calls."""
import re
import time
from pathlib import Path


def pending(folder):
    task=folder/"auftrag.md"
    if not task.is_file() or task.is_symlink():
        return None
    try:
        body=task.read_text(encoding="utf-8-sig")
        name=re.search(r"\.local/(antwort-\d+-\d+\.json)",body.splitlines()[0])[1]
        if not body.rstrip().endswith("}") or (folder/name).exists():
            return None
        return name
    except (OSError,ValueError,TypeError,KeyError,IndexError):
        return None


def listen(folder):
    folder.mkdir(exist_ok=True)
    if folder.resolve()!=folder.absolute():
        raise ValueError("Unerwarteter Ordner")
    # Windows releases this lock automatically when the session stops.
    import msvcrt
    with (folder/"inbox.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:
            print("Empfang bereits aktiv. Keine zweite Instanz starten.")
            return
        stamp=folder/"inbox.ready"
        try:
            while True:
                target=pending(folder)
                if target:
                    print("NOTEN_DEV bereit:",target,"– jetzt .local/auftrag.md bearbeiten.",flush=True)
                    return
                stamp.touch()
                time.sleep(2)
        finally:
            stamp.unlink(missing_ok=True)


if __name__=="__main__":
    root=Path(__file__).resolve().parent
    if root.name!="noten-dev":
        raise SystemExit("Nur im Arbeitsbereich noten-dev starten.")
    listen(root/".local")
