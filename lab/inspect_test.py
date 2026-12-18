"""Make a local, self-contained visual error report for the five holdout scores."""
import json
import base64
import cv2 as cv
import numpy as np
import pymupdf
from fetch_scores import FOLDER, TEST
from vector_score import read_page
from evaluate_pages import images, match
from raster_pitch import read_image

SOURCES={
687:('Schumann · Pauvre orpheline','Philippe Hézaine','2.5'),
691:('Schumann · Chanson du chasseur','Philippe Hézaine','3.0'),
39:('Satie · Gymnopédie Nr. 3','Evin Robertson',''),
214:('Burgmüller · Innocence','Bas Wassink',''),
218:('Burgmüller · La Pastorale','Bas Wassink','')}


def pitch(midi):
    if midi is None: return '?'
    return ('C','C♯','D','D♯','E','F','F♯','G','G♯','A','B','H')[midi%12]+str(midi//12-1)


def panel(gray,H,ref):
    notes,num=read_image(gray)
    coords=np.array([[n['x'],n['y']] for n in notes])
    idx,offset=match(coords,ref,H)
    labels=[]
    seen=set()
    for j in np.argsort(offset):
        n=notes[j]
        k=idx[j]
        name=pitch(n['pitch'])
        if k<0 or k in seen: kind='extra'
        else:
            seen.add(k)
            kind='hit' if n['pitch']==ref[k]['pitch'] else 'diff'
            if kind=='diff': name+=' · PDF '+pitch(ref[k]['pitch'])
        labels.append((n['x'],n['y'],kind,name))
    for k,n in enumerate(ref):
        if k in seen: continue
        a,b,z=H@[3*n['x'],3*n['y'],1]
        labels.append((a/z,b/z,'miss','PDF '+pitch(n['pitch'])))
    h,w=gray.shape
    image=base64.b64encode(cv.imencode('.jpg',gray,[cv.IMWRITE_JPEG_QUALITY,83])[1]).decode()
    tags=[]
    for x,y,kind,name in labels:
        radius=10 if kind=='hit' else 17
        tags.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" class="{kind}"><title>{name}</title></circle>')
    hits=sum(k=='hit' for _,_,k,_ in labels)
    extra=sum(k=='extra' for _,_,k,_ in labels)
    return f"""<p>{hits} von {len(ref)} Positionen mit gleicher Tonhöhe · {extra} zusätzliche Treffer</p>
    <svg viewBox="0 0 {w} {h}"><image href="data:image/jpeg;base64,{image}" width="{w}" height="{h}"/>{''.join(tags)}</svg>"""


def build():
    options=[]
    pages=[]
    for i in TEST:
        title,credit,license=SOURCES[i]
        rights=f'<a href="https://creativecommons.org/licenses/by-sa/{license}/">CC BY-SA {license}</a>' if license else 'Public Domain'
        with pymupdf.open(str(FOLDER/f"{i}.pdf")) as doc:
            for page in doc:
                options.append(f'<option>{title} · Seite {page.number+1}</option>')
                refs=read_page(page)
                pages.append(f'<section hidden><small><a href="https://www.mutopiaproject.org/cgibin/piece-info.cgi?id={i}">Mutopia</a> · {credit} · {rights} · Rasterung, Fotosimulation und Prüfmarkierungen ergänzt</small>')
                for name,gray,H in images(page,i*100+page.number):
                    pages.append(f'<div class="{name}">{panel(gray,H,refs)}</div>')
                pages.append('</section>')
    template=__import__('pathlib').Path('lab/inspect_test.html').read_text(encoding='utf8')
    dest=FOLDER/'Notenpruefung.html'
    dest.write_text(template.replace('<!-- options -->',''.join(options)).replace('<!-- pages -->',''.join(pages)),encoding='utf8')

if __name__=='__main__': build()
