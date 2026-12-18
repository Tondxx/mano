"""Infer written pitches from pixel positions. No MIDI or PDF access at inference."""
from pathlib import Path
import cv2 as cv
import numpy as np
from page_image import normalize, detect

SYMBOLS=Path(".local/corpus/symbols.npz")
# Approximate bounding boxes, in pixels at 12 pixels per staff space.
BOX={'G':(-2,-56,31,34),'F':(-2,-14,33,32),
     'G_change':(-1,-39,22,24),'F_change':(-1,-10,24,24),
     'sharp':(-1,-16,13,16),'natural':(-1,-16,9,16),'flat':(-1,-22,10,9)}


def train_symbols():
    from collections import defaultdict
    import pymupdf
    from fetch_scores import FOLDER, DEV
    from vector_score import glyphs
    from evaluate_pages import images
    patches=defaultdict(list)
    for i in DEV:
        with pymupdf.open(str(FOLDER/f"{i}.pdf")) as doc:
            for page in doc:
                gray=next(images(page,0))[1]
                ink,matrix,staves=normalize(gray)
                for x,y,glyph,size in glyphs(page):
                    if not glyph.startswith(('accidentals.','clefs.')): continue
                    name=glyph.split('.')[-1]
                    name={'2':'sharp','0':'natural'}.get(name,name)
                    if name not in BOX: continue
                    a,b,z=matrix@[3*x,3*y,1]
                    cx,cy=round(a/z),round(b/z)
                    l,t,r,d=BOX[name]
                    patch=ink[cy+t:cy+d,cx+l:cx+r]
                    if patch.shape==(d-t,r-l):
                        patches[name].append(patch)
    np.savez(SYMBOLS,**{name:np.mean(group,axis=0).astype('uint8') for name,group in patches.items()})


def symbols(ink,center,gap,templates):
    top=max(0,round(center-7*gap))
    band=ink[top:round(center+7*gap)]
    found=[]
    for name,template in templates.items():
        l,t,r,d=BOX[name]
        corr=cv.matchTemplate(band,template,cv.TM_CCOEFF_NORMED)
        threshold=.67 if name in ('G','F','G_change','F_change') else .7
        y,x=np.where((corr>threshold)&(cv.dilate(corr,np.ones((13,9),'uint8'))==corr))
        for a,b in zip(x,y):
            step=round((center-(top+b-t))*2/gap)
            if name[0] in 'GF':
                if step!=(-2 if name.startswith('G') else 2): continue
            elif abs(step)>10: continue
            found.append((int(a-l),step,name,float(corr[b,a])))
    return sorted(found)


def read_image(gray):
    norm=normalize(gray)
    ink,matrix,staves=norm
    notes=detect(gray,normalized=norm)
    with np.load(SYMBOLS) as data:
        templates=dict(data)
    for i,(center,gap) in enumerate(staves):
        events=symbols(ink,center,gap,templates)
        first_clef=max((s for s in events if s[2] in ('G','F') and s[0]<ink.shape[1]*.25),
                       key=lambda s:s[3],default=None)
        events=[s for s in events if s[2] not in ('G','F') or s==first_clef]
        # Bar lines span all four spaces; short stems are excluded.
        strip=ink[round(center-2*gap):round(center+2*gap)]
        bars=np.where((strip>100).mean(axis=0)>.94)[0]
        for n in notes:
            if n['staff']==i:
                a,b,z=matrix@[n['x'],n['y'],1]
                events.append((a/z,n['step'],'note',n))
        clef=None
        key={}
        changes={}
        prev=0
        start=None
        first=True
        for x,step,name,value in sorted(events,key=lambda e:e[0]):
            if name[0] in 'GF':
                if start is not None and x-start<gap*2: continue
                clef=34 if name[0]=='G' else 22
                if start is None: start=x
                continue
            if clef is None:
                if name=='note': value['pitch']=None
                continue
            if np.any((bars>prev+3)&(bars<x-3)): changes.clear()
            prev=x
            pos=clef+step
            if name!='note':
                alter={'natural':0,'sharp':1,'flat':-1}[name]
                if first and x-start<(3.9+1.2*len(key))*gap and alter:
                    key[pos%7]=alter
                else:
                    changes[pos]=alter
                continue
            first=False
            value['pitch']=12*(pos//7+1)+(0,2,4,5,7,9,11)[pos%7]+changes.get(pos,key.get(pos%7,0))
    return notes,len(staves)


if __name__=="__main__":
    train_symbols()
