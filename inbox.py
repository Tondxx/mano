"""Empfang und Statusmeldung für Claude 2 (noten-dev). Keine Modellaufrufe.

  python -X utf8 inbox.py                  wartet im Hintergrund auf Aufträge (Herzschlag: bereit)
  python -X utf8 inbox.py arbeit 11 12     Bestätigung: Arbeit an diesen Aufträgen hat begonnen
  python -X utf8 inbox.py puls "Text"      Lebenszeichen mit Kurznotiz (alle ~10 Min bei langer Arbeit)
  python -X utf8 inbox.py fertig 11 12     alle Antworten abgegeben
Claude 1 sieht den Zustand in `python team.py status` (Datei .local/status.json).
"""
import json
import re
import sys
import time
from pathlib import Path


def mark(folder,state,jobs=None,text=""):
    """Zustand sichtbar machen: bereit, empfangen, arbeitet, fertig. Atomar geschrieben."""
    folder.mkdir(exist_ok=True)
    path=folder/"status.json"
    try:
        old=json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError,ValueError):
        old={}
    now=time.time()
    new=dict(zustand=state,seit=now if old.get("zustand")!=state else old.get("seit",now),puls=now,
             auftraege=jobs if jobs is not None else old.get("auftraege",[]),text=text[:200])
    tmp=folder/"status.json.tmp"
    tmp.write_text(json.dumps(new,ensure_ascii=False),encoding="utf8")
    for _ in range(5):
        try:
            tmp.replace(path)
            return new
        except PermissionError:
            time.sleep(.2)
    return new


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
            mark(folder,"bereit")
            while True:
                found=pending(folder)
                if found:
                    time.sleep(3)  # weitere gleichzeitig angelegte Aufträge einsammeln
                    found=pending(folder)
                    mark(folder,"empfangen",[int(re.search(r"\d+",t)[0]) if re.search(r"\d",t) else 0 for t,_ in found])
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
    box=root/".local"
    cmd,rest=(sys.argv[1] if len(sys.argv)>1 else "warten"),sys.argv[2:]
    nums=[int(x) for x in rest if x.isdigit()]
    text=" ".join(x for x in rest if not x.isdigit())
    if cmd=="warten": listen(box)
    elif cmd in ("arbeit","puls","fertig"):
        state=dict(arbeit="arbeitet",puls="arbeitet",fertig="fertig")[cmd]
        mark(box,state,nums or None,text)
        print("Status:",state,*nums)
    else:
        raise SystemExit(__doc__)
