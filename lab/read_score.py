"""Local command line reader for independent scans and PDF pages."""
import argparse
import base64
from html import escape
import json
from pathlib import Path
import cv2 as cv
import numpy as np
import pymupdf
from raster_pitch import read_image
from vector_score import read_page,layout


def read(path,force_pixels=False):
    if path.suffix.lower()=='.pdf':
        with pymupdf.open(str(path)) as doc:
            for page in doc:
                pix=page.get_pixmap(matrix=pymupdf.Matrix(3,3),colorspace=pymupdf.csGRAY)
                gray=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
                if not force_pixels:
                    try:
                        notes=read_page(page)
                        for n in notes:
                            n.update(x=3*n['x'],y=3*n['y'],gap=3*n['gap'])
                        yield gray,notes,len(layout(page)[0]),'PDF-Symbole'
                        continue
                    except ValueError:
                        pass
                yield raster(gray)
    else:
        gray=cv.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv.IMREAD_GRAYSCALE)
        if gray is None: raise ValueError('Unlesbares Bild')
        if gray.shape[1]>2000:
            gray=cv.resize(gray,(1800,round(gray.shape[0]*1800/gray.shape[1])),interpolation=cv.INTER_AREA)
        yield raster(gray)


def raster(gray):
    try:
        notes,num=read_image(gray)
    except ValueError as exc:
        return gray,[],0,str(exc)
    return gray,sorted(notes,key=lambda n:(n['staff'],n['x'],n['y'])),num,'Bildanalyse'


def page_html(gray,notes,staff_count,method,index):
    h,w=gray.shape
    image=base64.b64encode(cv.imencode('.jpg',gray,[cv.IMWRITE_JPEG_QUALITY,88])[1]).decode()
    tags=[]
    for note in notes:
        midi=note['pitch']
        uncertain=midi is None or note.get('confidence',1)<.9
        color='#ca4527' if uncertain else '#00826e'
        label='Unklar' if midi is None else f'{("C","C♯","D","D♯","E","F","F♯","G","G♯","A","B","H")[midi%12]}{midi//12-1} · MIDI {midi}'
        tags.append(f"""<circle cx="{note['x']:.2f}" cy="{note['y']:.2f}" r="{w*.006:.2f}" fill="{color}" fill-opacity=".12" stroke="{color}" stroke-width="2.5"><title>{label}</title></circle>""")
    warning=" · Zeilen prüfen" if not staff_count or staff_count%2 else ""
    return f"""<h2>Seite {index} · {len(notes)} Köpfe · {staff_count} Systeme{warning}</h2><p>{escape(method)}</p>
    <svg viewBox="0 0 {w} {h}"><image href="data:image/jpeg;base64,{image}" width="{w}" height="{h}"/><g>{''.join(tags)}</g></svg>"""


def render(path,output,force_pixels=False):
    output.mkdir(exist_ok=True,parents=True)
    records=[]
    parts=[]
    for index,(gray,notes,num,method) in enumerate(read(path,force_pixels),1):
        parts.append(page_html(gray,notes,num,method,index))
        records.append(dict(page=index,method=method,staves=num,notes=notes))
    html="""<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Notenköpfe prüfen</title><style>body{background:#f4f1ea;color:#183d38;margin:auto;padding:3%;max-width:1080px;font:16px/1.5 system-ui}
    h1{font:40px Georgia} h2{font-size:18px;margin:2em 0 0}svg{width:100%;border:1px solid #dcd7ca}
    input:checked~svg g{display:none}label{cursor:pointer;padding:14px 6px}circle:hover{fill-opacity:.6;stroke:#e07b2e}</style>"""
    html+=f"""<h1>{escape(path.stem)}</h1><p>Bewege die Maus über einen Kreis, um die geschätzte Tonhöhe zu sehen.
    Grün markiert einen Fund, Orange eine unsichere Zuordnung. Auch grüne Markierungen können falsch sein.</p>
    <input type="checkbox" id="hide"><label for="hide">Markierungen ausblenden</label>"""
    (output/(path.stem+'.html')).write_text(html+''.join(parts)+'</html>',encoding='utf8')
    (output/(path.stem+'.json')).write_text(json.dumps(records,indent=2),encoding='utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('path',type=Path)
    parser.add_argument('--pixels',action='store_true')
    args=parser.parse_args()
    render(args.path,Path('.local/auswertung'),args.pixels)
