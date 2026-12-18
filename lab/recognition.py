"""Restricted benchmark. Run from repository root after node lab/score.mjs."""
from collections import Counter
import json
import sys
from pathlib import Path
import cv2 as cv
import numpy as np
import pymupdf

OUT = Path(".local/phase1")
if "--second" in sys.argv:
    OUT /= "second"


def variants():
    with pymupdf.open() as pdf:
        height,width=cv.imread(str(OUT/"source.png"),0).shape
        page = pdf.new_page(width=800, height=800*height/width)
        page.insert_image(page.rect, filename=str(OUT/"source.png"))
        pdf.save(str(OUT/"etude.pdf"))
    with pymupdf.open(str(OUT/"etude.pdf")) as pdf:
        pix = pdf[0].get_pixmap(matrix=pymupdf.Matrix(3,3), colorspace=pymupdf.csGRAY)
        clean = np.frombuffer(pix.samples, np.uint8).reshape(pix.height,pix.width)
    yield "PDF",clean
    h,w = clean.shape
    rng = np.random.default_rng(42)
    for name,tilt,shrink in [("Foto",2.4,0),("Perspektive",-3,0.07)]:
        corners=np.float32([[0,0],[w,0],[w,h],[0,h]])
        dest=np.float32([[w*shrink,0],[w*(1-shrink),h*shrink],[w,h],[0,h]])
        image=cv.warpPerspective(clean,cv.getPerspectiveTransform(corners,dest),(w,h),borderValue=255)
        image=cv.warpAffine(image,cv.getRotationMatrix2D((w/2,h/2),tilt,0.92),(w,h),borderValue=255)
        image=cv.GaussianBlur(image,(9,9),1.9)
        image=np.clip(image*np.linspace(.62,1,w)+rng.normal(0,6,image.shape),0,255).astype('uint8')
        cv.imwrite(str(OUT/(name+'.jpg')),image,[cv.IMWRITE_JPEG_QUALITY,65])
        photo=cv.imread(str(OUT/(name+'.jpg')),0)
        yield name,photo
        if shrink:
            yield "Entzerrt",rectify(photo)


def rectify(gray):
    """Estimate the outer staff rectangle from long lines, without reference notes."""
    h,w=gray.shape
    ink=cv.adaptiveThreshold(cv.GaussianBlur(gray,(5,5),1),255,cv.ADAPTIVE_THRESH_GAUSSIAN_C,cv.THRESH_BINARY_INV,61,24)
    segments=cv.HoughLinesP(cv.resize(ink,None,fx=.5,fy=.5),1,np.pi/1800,90,minLineLength=155,maxLineGap=8)
    if segments is None: raise ValueError("Keine Umrandung")
    across,down=[],[]
    for x,y,a,b in segments.reshape(-1,4)*2:
        line=np.cross([float(x),float(y),1.],[float(a),float(b),1.])
        if a-x>.55*w: across.append((-(line[0]*w/2+line[2])/line[1],line))
        if abs(b-y)>.4*h: down.append((-(line[1]*h/2+line[2])/line[0],line))
    if len(across)<2 or len(down)<2: raise ValueError("Zu wenige Ränder")
    def extremes(lines):
        order=sorted(lines,key=lambda item:item[0])
        return order[0][1],order[-1][1]
    top,bottom=extremes(across)
    left,right=extremes(down)
    def point(a,b):
        p=np.cross(a,b)
        return p[:2]/p[2]
    src=np.float32([point(y,x) for y in (top,bottom) for x in (left,right)])
    target=np.float32([[.06*w,.24*h],[.94*w,.24*h],[.06*w,.76*h],[.94*w,.76*h]])
    result=cv.warpPerspective(gray,cv.getPerspectiveTransform(src,target),(w,h),borderValue=255)
    cv.imwrite(str(OUT/"Entzerrt.png"),result)
    return result


def deskew(gray):
    h,w=gray.shape
    ink=cv.adaptiveThreshold(cv.GaussianBlur(gray,(5,5),1),255,cv.ADAPTIVE_THRESH_GAUSSIAN_C,cv.THRESH_BINARY_INV,61,24)
    segments=cv.HoughLinesP(cv.resize(ink,None,fx=.5,fy=.5),1,np.pi/1800,100,minLineLength=w*.15,maxLineGap=12)
    if segments is None: raise ValueError("Keine langen Linien")
    angles=[np.degrees(np.arctan2(b-y,a-x)) for x,y,a,b in segments.reshape(-1,4) if a-x>w*.15]
    if not angles: raise ValueError("Neigung unklar")
    return cv.warpAffine(ink,cv.getRotationMatrix2D((w/2,h/2),np.median(angles),1),(w,h))


def heads(ink,lines):
    gap=np.median(np.diff(lines))
    left=np.where(ink[int(lines[0])]>0)[0][0]
    size=round(.77*gap)
    yy,xx=np.mgrid[-size:size+1,-size:size+1]/gap
    u,v=.866*xx-.5*yy,.5*xx+.866*yy
    outer=(u/.68)**2+(v/.44)**2<=1
    inner=(u/.58)**2+(v/.235)**2<=1
    candidates=[]
    for duration,mask in [(1,outer),(2,outer & ~inner)]:
        match=cv.matchTemplate(ink,mask.astype('uint8')*255,cv.TM_CCOEFF_NORMED)
        peaks=(match==cv.dilate(match,np.ones((13,13),'uint8')))&(match>.48)
        for y,x in zip(*np.where(peaks)):
            score=match[y,x]
            x,y=int(x+size),int(y+size)
            if x>left+6.0*gap and lines[0]-1.15*gap<y<lines[-1]+1.15*gap:
                candidates.append((score,x,y,duration))
    found=[]
    for score,x,y,d in sorted(candidates,reverse=True):
        if all(abs(x-a)>.7*gap or abs(y-b)>.7*gap for a,b,_ in found):
            found.append((x,y,d))
    return sorted(found),gap


def recognize(gray):
    ink=deskew(gray)
    rows=np.where((ink>100).mean(axis=1)>.55)[0]
    lines=[np.mean(g) for g in np.split(rows,np.where(np.diff(rows)>1)[0]+1) if g.size]
    if len(lines)!=10: raise ValueError("Notenlinien unsicher")
    notes=[]
    for staff,base in [(1,30),(2,18)]:  # C0=0, E4=30, G2=18
        system=lines[(staff-1)*5:staff*5]
        found,gap=heads(ink,system)
        time=0
        previous=-100
        for x,y,d in found:
            if x-previous>.5*gap:
                start=time
                time+=d
            pitch=base+round(2*(system[-1]-y)/gap)
            notes.append((staff,start,"CDEFGAB"[pitch%7]+str(pitch//7),d))
            previous=x
    return notes


if __name__=="__main__":
    truth=Counter(map(tuple,json.loads((OUT/"truth.json").read_text())))
    errors=[]
    report={}
    for name,image in variants():
        try:
            got=Counter(recognize(image))
        except ValueError as exc:
            report[name]={"rejected":str(exc)}
            if name!="Perspektive": errors.append(name)
            continue
        report[name]=dict(correct=(got&truth).total(),expected=truth.total(),found=got.total(),
                          missing=list((truth-got).elements()),extra=list((got-truth).elements()))
        if got!=truth: errors.append(name)
        (OUT/(name+".json")).write_text(json.dumps(sorted(got.elements())))
    print(json.dumps(report,ensure_ascii=False))
    (OUT/"report.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    if errors: sys.exit("Abweichung: "+", ".join(errors))
