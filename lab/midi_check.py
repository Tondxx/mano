"""Cross-check ordered chord pitches. The performer file can repeat sections or merge ties."""
from collections import defaultdict
import sys
import json
import pymupdf
from fetch_scores import FOLDER, DEV, TEST
from vector_score import read_page
sys.path.insert(0,'.local/music')
import mido


def midi_groups(path):
    clock=0
    by_time=defaultdict(list)
    for msg in mido.merge_tracks(mido.MidiFile(path).tracks):
        clock+=msg.time
        if msg.type=='note_on' and msg.velocity:
            by_time[clock].append(msg.note)
    return [tuple(sorted(chord)) for chord in by_time.values()]


def pdf_groups(doc):
    for page in doc:
        by_pair=defaultdict(list)
        for n in read_page(page):
            by_pair[n['staff']//2].append(n)
        for pair in sorted(by_pair):
            column=[]
            for n in sorted(by_pair[pair],key=lambda n:n['x']):
                if column and n['x']-column[0]['x']>.52*n['gap']:
                    yield tuple(sorted(p['pitch'] if p['pitch'] is not None else -1 for p in column))
                    column=[]
                column.append(n)
            if column:
                yield tuple(sorted(p['pitch'] if p['pitch'] is not None else -1 for p in column))


def ordered_matches(a,b):
    # Longest common subsequence of identical onset pitch sets, including duplicates.
    row=[0]*(len(b)+1)
    for x in a:
        prev=row
        row=[0]
        for j,y in enumerate(b):
            row.append(prev[j]+1 if x==y else max(row[-1],prev[j+1]))
    return row[-1]


def verify(i):
    path=FOLDER/f"{i}.mid"
    if not path.exists(): return None
    with pymupdf.open(str(FOLDER/f"{i}.pdf")) as doc:
        pdf=list(pdf_groups(doc))
    midi=midi_groups(path)
    return dict(id=i,pdf=len(pdf),midi=len(midi),aligned=ordered_matches(pdf,midi))


if __name__=="__main__":
    result=[verify(i) for i in (TEST if '--test' in sys.argv else DEV)]
    print(result)
    (FOLDER/('test-midi.json' if '--test' in sys.argv else 'dev-midi.json')).write_text(json.dumps(result,indent=2))
