"""Evaluate the public raster API against positions and inferred pitches in vector PDFs."""
import json
import sys
import pymupdf
import numpy as np
from evaluate_pages import images, match
from raster_pitch import read_image
from vector_score import read_page,layout
from fetch_scores import TEST,DEV,FOLDER


def audit(ids):
    report=[]
    for i in ids:
        with pymupdf.open(str(FOLDER/f"{i}.pdf")) as doc:
            for page in doc:
                refs=read_page(page)
                for variant,gray,H in images(page,i*100+page.number):
                    try:
                        notes,num=read_image(gray)
                    except ValueError as exc:
                        print(i,page.number,variant,exc)
                        notes,num=[],0
                    unique={}
                    if notes:
                        coords=np.array([[n['x'],n['y']] for n in notes])
                        matches,offset=match(coords,refs,H)
                        for j in np.argsort(offset):
                            k=matches[j]
                            if k>=0: unique.setdefault(k,notes[j])
                    pitch=sum(n['pitch'] is not None and n['pitch']==refs[k]['pitch'] for k,n in unique.items())
                    shape=sum(n['head']==refs[k]['head'] for k,n in unique.items())
                    report.append(dict(id=i,page=page.number+1,source=variant,expected=len(refs),
                        found=len(notes),positions=len(unique),shape=shape,pitch=pitch,staves=num,
                        expected_staves=len(layout(page)[0])))
        print(i,[(r['source'],r['expected'],r['found'],r['positions'],r['pitch']) for r in report if r['id']==i],flush=True)
    for variant in ('scan','photo'):
        print(variant,{k:sum(r[k] for r in report if r['source']==variant) for k in list(report[0])[3:]})
    return report


if __name__=="__main__":
    test='--test' in sys.argv
    rows=audit(TEST if test else DEV)
    (FOLDER/('audit-test.json' if test else 'audit-dev.json')).write_text(json.dumps(rows,indent=2))
