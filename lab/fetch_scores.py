"""Download only explicitly selected public Mutopia editions, for local testing."""
import re
from pathlib import Path
import subprocess
from concurrent.futures import ThreadPoolExecutor

FOLDER = Path(".local/corpus")
INITIAL = [647,653,650,5,37,202,804]
FIRST_CHECK = [651,782,38,931,203]
DEV = INITIAL + FIRST_CHECK
TEST = [687,691,39,214,218]
BASE = "https://www.mutopiaproject.org/"

def get(url):
    return subprocess.check_output(["curl.exe","--proto","=https","-fsSL","--max-time","45","--retry","1",url])

def fetch(i):
    url = BASE+"cgibin/piece-info.cgi?id="+str(i)
    html = get(url).decode("utf8","replace")
    links = re.findall(r'href="(https://www.mutopiaproject.org/ftp/[^"]+)"',html)
    for suffix in ("-a4.pdf",".mid"):
        link = next((s for s in links if s.endswith(suffix)),None)
        if not link:
            print(i,"missing",suffix)
            continue
        dest=FOLDER/(str(i)+Path(link).suffix)
        if not dest.exists():
            data=get(link)
            if not data.startswith((b"%PDF",b"MThd")): raise ValueError(link)
            dest.write_bytes(data)
        print(i,link.split("/")[-1])

if __name__=="__main__":
    FOLDER.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(fetch,DEV+TEST))
