"""Raster input only. Output locations, staff and head class, not durations."""
from pathlib import Path
import cv2 as cv
import numpy as np

MODEL=Path(".local/corpus/heads-v4.npz")


def flatten(gray):
    h,w=gray.shape
    # Look for paper on a dark background. Do not crop white flatbed scans.
    if np.median(gray[[0,-1]])>120: return gray,np.eye(3)
    mask=cv.threshold(cv.GaussianBlur(gray,(11,11),3),95,255,cv.THRESH_BINARY)[1]
    shapes=cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]
    if not shapes: raise ValueError("Kein Blatt")
    box=max(shapes,key=cv.contourArea)
    points=cv.approxPolyDP(box,.02*cv.arcLength(box,True),True).reshape(-1,2)
    if len(points)!=4 or cv.contourArea(box)<.45*w*h: raise ValueError("Ränder unklar")
    x,y=points.T
    ordered=points[[(x+y).argmin(),(x-y).argmax(),(x+y).argmax(),(x-y).argmin()]]
    dest=np.float32([[0,0],[w-1,0],[w-1,h-1],[0,h-1]])
    matrix=cv.getPerspectiveTransform(ordered.astype('float32'),dest)
    return cv.warpPerspective(gray,matrix,(w,h)),matrix


def find_staves(gray):
    h,w=gray.shape
    dark=cv.adaptiveThreshold(gray,255,cv.ADAPTIVE_THRESH_MEAN_C,cv.THRESH_BINARY_INV,31,34)
    # Estimate rotation using long edges, including broken lines.
    seg=cv.createLineSegmentDetector(cv.LSD_REFINE_NONE).detect(gray)[0]
    if seg is None: raise ValueError("Keine Notenlinien")
    angles=[np.arctan((b-y)/(a-x)) for x,y,a,b in seg.reshape(-1,4)
            if abs(a-x)>.045*w and abs(b-y)<abs(a-x)*.18]
    if not angles: raise ValueError("Schieflage unklar")
    m=cv.getRotationMatrix2D((w/2,h/2),np.degrees(np.median(angles)),1)
    dark=cv.warpAffine(dark,m,(w,h))
    profile=(dark/255).mean(axis=1)
    rows=np.flatnonzero(profile>.35)
    peaks=[np.average(g,weights=profile[g]) for g in np.split(rows,np.where(np.diff(rows)>1)[0]+1) if len(g)]
    candidates=[]
    # A row of beamed notes can resemble a sixth line. Consider skipping
    # one interloper and prefer groups spanning the entire page width.
    groups=[peaks[i:i+5] for i in range(len(peaks)-4)]
    groups.extend(peaks[i:i+j]+peaks[i+j+1:i+6] for i in range(len(peaks)-5) for j in range(1,5))
    for lines in groups:
        gap=(lines[-1]-lines[0])/4
        if gap>5 and gap<w*.015 and max(abs(np.diff(lines)-gap))<.17*gap:
            # A row of beamed notes can resemble a sixth line. Reward continuity
            # across the page, including both rows of an antialiased thin line.
            quality=sum((dark[round(y)-1:round(y)+2].max(axis=0)>80).mean() for y in lines)
            candidates.append((quality,lines[2],gap))
    staves=[]
    for _,center,gap in sorted(candidates,reverse=True):
        if all(abs(center-c)>4.1*gap for c,g in staves):
            staves.append((center,gap))
    # A dense beam or chord may merge adjacent peaks. For an incomplete
    # piano pair, test a regular grid at the page's observed staff spacing.
    if len(staves)%2:
        spacing=np.median([s for _,s in staves])
        options=[]
        for center in np.flatnonzero(profile>.55):
            if any(abs(center-c)<5*spacing for c,_ in staves): continue
            grid=center+np.arange(-2,3)*spacing
            if grid[0]<3 or grid[-1]>=len(profile)-3: continue
            strength=[profile[round(y)-2:round(y)+3].max() for y in grid]
            if min(strength)>.52:
                options.append((sum(strength),int(center)))
        if options:
            staves.append((max(options)[1],spacing))
    staves.sort()
    if not staves: raise ValueError("Keine Fünfergruppen")
    return staves,np.vstack((m,[0,0,1]))


def normalize(source):
    gray,transform=flatten(source)
    staves,turn=find_staves(gray)
    gap=np.median([s for c,s in staves])
    scale=12/gap
    transform=np.diag([scale,scale,1])@turn@transform
    img=cv.warpPerspective(source,transform,(round(gray.shape[1]*scale),round(gray.shape[0]*scale)),borderValue=255)
    ink=cv.adaptiveThreshold(img,255,cv.ADAPTIVE_THRESH_GAUSSIAN_C,cv.THRESH_BINARY_INV,33,22)
    return ink,transform,[(c*scale,g*scale) for c,g in staves]


def features(source,normalized=None):
    ink,transform,staves=normalized if normalized is not None else normalize(source)
    y,x=np.mgrid[-10:11,-10:11]/12
    u,v=.866*x-.5*y,.5*x+.866*y
    outer=(u/.68)**2+(v/.44)**2<=1
    inner=(u/.55)**2+(v/.23)**2<=1
    whole=((x/.9)**2+(y/.49)**2<=1)&((v/.38)**2+(u/.25)**2>=1)
    scores=np.stack([cv.matchTemplate(ink,a.astype('uint8')*255,cv.TM_CCOEFF_NORMED)
                     for a in [outer,outer&~inner,whole]])
    peak=scores.max(axis=0)
    ys,xs=np.where((peak==cv.dilate(peak,np.ones((7,7),'uint8')))&(peak>.24))
    occupied=np.zeros_like(peak,bool)
    centers=np.array([c for c,g in staves])
    inverse=np.linalg.inv(transform)
    patches=[]
    info=[]
    for k in np.argsort(-peak[ys,xs]):
        y,x=int(ys[k]),int(xs[k])
        if occupied[y,x]: continue
        occupied[max(0,y-3):y+4,max(0,x-3):x+4]=True
        cx,cy=int(x+10),int(y+10)
        staff=int(abs(centers-cy).argmin())
        step=2*(centers[staff]-cy)/staves[staff][1]
        if abs(step)>13 or min(cx,cy,ink.shape[1]-cx,ink.shape[0]-cy)<17: continue
        patch=ink[cy-16:cy+16,cx-16:cx+16]
        small=cv.resize(patch,(16,16),interpolation=cv.INTER_AREA)
        patches.append(np.r_[small.ravel()/255,scores[:,y,x],abs(step-round(step))])
        a,b,z=inverse@[cx,cy,1]
        info.append((a/z,b/z,staff,round(step),peak[y,x]))
    return np.array(patches,dtype='float32'),np.array(info),len(staves)


def predict(X,weights):
    logits=np.maximum(0,(X-.3)@weights['W']+weights['b'])@weights['V']+weights['c']
    exp=np.exp(logits-logits.max(axis=1,keepdims=True))
    return exp/exp.sum(axis=1,keepdims=True)


def detect(gray,model=MODEL,normalized=None):
    X,info,staff_count=features(gray,normalized)
    if not len(info): return []
    with np.load(model) as weights:
        p=predict(X,weights)
    return [dict(x=float(x),y=float(y),staff=int(s),step=int(step),
                 head='s'+str(int(prob[1:].argmax())),confidence=float(1-prob[0]))
            for (x,y,s,step,_),prob in zip(info,p) if prob[0]<.5]
