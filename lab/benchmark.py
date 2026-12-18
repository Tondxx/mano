"""Independent reference for the narrow Phase 1 contract, not production fingering."""
import json
from itertools import combinations
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/".local/phase1"


def reference(events,hand,max_span,comfortable_span,mode="all"):
    """Baseline: enumerate ordered finger sets and minimize changes of hand position."""
    if (hand not in ("R","L") or mode not in ("all","minimal") or
        any(type(s)!=int for s in (max_span,comfortable_span)) or
        not 0<=comfortable_span<=max_span<=24 or not isinstance(events,list)):
        raise ValueError("Profil")
    result=[]
    path={None:(0,[])}
    previous=None
    def flush():
        for fingers,show in min(path.values())[1]:
            result.append(dict(fingers=list(fingers) if show or mode=="all" else [None]*len(fingers),issue=None))
    for chord in events:
        if (not isinstance(chord,list) or not chord or
            any(type(n)!=int or not 0<=n<=127 for n in chord) or sorted(set(chord))!=chord):
            raise ValueError("Töne")
        issue="count" if len(chord)>5 else "span" if chord[-1]-chord[0]>max_span else None
        if issue:
            flush()
            result.append(dict(fingers=[None]*len(chord),issue=issue))
            path={None:(0,[])}
            previous=None
            continue
        states={}
        offsets=(0,2,4,5,7)
        direction=1 if hand=="R" else -1
        for combo in combinations(range(1,6),len(chord)):
            fingers=combo[::direction]
            anchors=[p-direction*offsets[f-1] for p,f in zip(chord,fingers)]
            anchor=sum(anchors)/len(anchors)
            strain=max(anchors)-min(anchors)
            if chord[-1]-chord[0]>comfortable_span:
                strain+=5-(combo[-1]-combo[0]+1)
            options=[]
            for old,(cost,seq) in path.items():
                motion=abs(anchor-old) if old is not None else 0
                repeat=previous is not None and previous!=chord and seq[-1][0]==fingers
                show=old is None or motion>1 or len(chord)>1 or len(previous)>1
                options.append((cost+strain+motion+3*repeat,seq+[(fingers,show)]))
            states[anchor]=min(options+[states[anchor]] if anchor in states else options)
        path=states
        previous=chord
    flush()
    return result


def group(notes,staff):
    events={}
    for system,beat,name,duration in notes:
        if system==staff:
            pitch=(int(name[1])+1)*12+"C D EF G A B".index(name[0])
            events.setdefault(beat,[]).append(pitch)
    return [sorted(events[t]) for t in sorted(events)]


def verify(suggest):
    for hand in ("R","L"):
        for span in (7,10,12,14):
            for interval in range(1,17):
                events=[[60],[60+interval],[60,60+interval],[60,61,62,63,64,65]]
                got=suggest(events,hand,span,min(9,span))
                assert [e["issue"] for e in got]==[None,None,"span" if interval>span else None,"count"]
                for item,notes in zip(got,events):
                    f=item["fingers"]
                    if item["issue"]:
                        assert f==[None]*len(notes)
                    else:
                        assert len(f)==len(notes) and f==sorted(set(f),reverse=hand=="L")
                        assert all(type(v)==int and 1<=v<=5 for v in f)
    reports=[]
    for folder in (OUT,OUT/"second"):
        notes=json.loads((folder/"Entzerrt.json").read_text())
        for staff,hand in enumerate(("R","L"),1):
            events=group(notes,staff)
            full=suggest(events,hand,12,9)
            minimal=suggest(events,hand,12,9,"minimal")
            assert len(full)==len(minimal)==len(events)
            assert all(v is not None for v in minimal[0]["fingers"])
            for chord,a,b in zip(events,full,minimal):
                assert a["issue"]==b["issue"]==None
                assert len(a["fingers"])==len(b["fingers"])==len(chord)
                assert all(isinstance(v,int) and 1<=v<=5 for v in a["fingers"])
                assert all(y in (None,x) for x,y in zip(a["fingers"],b["fingers"]))
            reports.append(dict(hand=hand,events=events,full=full,minimal=minimal))
    return reports


if __name__=="__main__":
    suggest=reference
    if "--engine" in sys.argv:
        sys.path.insert(0,str(ROOT/"packages/fingering-engine"))
        from fingering import suggest
    report=verify(suggest)
    (OUT/(suggest.__name__+".json")).write_text(json.dumps(report,indent=2))
    print("128 kombinierte Grenzfälle und vier Handstimmen geprüft")
    for item in report:
        print(item["hand"],*[sum(v is not None for x in item[m] for v in x["fingers"]) for m in ("full","minimal")])
