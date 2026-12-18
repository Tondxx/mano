"""Run from repository root with Python 3.11. All inputs are synthetic."""
from pathlib import Path
import base64
import json
import os
import shutil
import subprocess
import sys

out=Path(".local/phase1")
node=shutil.which("node")
if not node or not Path("lab/score.mjs").is_file():
    sys.exit("Node und Projektordner prüfen.")
def run(*args):
    subprocess.run(args,check=True)
for args in ([],["--second"]):
    run(node,"lab/score.mjs",*args)
    run(sys.executable,"lab/recognition.py",*args)
env=dict(os.environ,PYTHONPATH=str(Path("packages/fingering-engine").resolve()))
subprocess.run([sys.executable,"-m","unittest","discover","-s","tests/unit"],env=env,check=True)
run(sys.executable,"lab/benchmark.py","--engine")
reports=json.loads((out/"suggest.json").read_text())
panels=[]
for index,folder in enumerate((out,out/"second")):
    run(node,"lab/score.mjs","--engine","--preview",*(["--second"] if index else []))
    panels.append(f'<section><h2>Übung {index+1}</h2>')
    for mode,label in [("source","Original"),("minimal","Wichtige Stellen"),("full","Alle Fingersätze")]:
        count=0
        if mode!="source":
            count=sum(v is not None for hand in reports[index*2:index*2+2] for event in hand[mode] for v in event["fingers"])
            assert (folder/(mode+".svg")).read_text(encoding="utf8").count('class="fing"')==count
        data=base64.b64encode((folder/(mode+".png")).read_bytes()).decode()
        panels.append(f'<figure class="{mode}"><figcaption>{label} · {count} Ziffern</figcaption><img alt="Übung {index+1} – {label}" src="data:image/png;base64,{data}"></figure>')
    panels.append("</section>")
template=Path("lab/preview.html").read_text(encoding="utf8")
(out/"Vorschau.html").write_text(template.replace("<!-- scores -->","".join(panels)),encoding="utf8")
