"""One local background command per batch of Claude Dev assignments. No model calls."""
import re
import time
from pathlib import Path


def pending(folder):
    """Alle bereiten, noch unbeantworteten Aufträge: auftrag-<id>.md oder alt auftrag.md."""
    found=[]
    for task in sorted(folder.glob("auftrag*.md")):
        if not re.fullmatch(r"auftrag(-\d+)?\.md",task.name) or task.is_symlink() or not task.is_file():
            continue
        try:
            body=task.read_text(encoding="utf-8-sig")
            name=re.search(r"\.local/(antwort-\d+-\d+\.json)",body.splitlines()[0])[1]
            if body.rstrip().endswith("}") and not (folder/name).exists():
                found.append((task.name,name))
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            continue
    return found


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
                found=pending(folder)
                if found:
                    time.sleep(3)  # weitere gleichzeitig angelegte Aufträge einsammeln
                    found=pending(folder)
                    print("NOTEN_DEV bereit:",len(found),"Auftrag/Aufträge.",flush=True)
                    for task,target in found:
                        print(f"  .local/{task} -> .local/{target}",flush=True)
                    print("Jeden Auftrag mit einem eigenen Subagenten parallel bearbeiten.",flush=True)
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
