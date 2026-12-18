"""Train only on DEV. Read test PDFs for final scoring, never for fitting."""
import sys
import json
from pathlib import Path
import cv2 as cv
import numpy as np
import pymupdf
from fetch_scores import FOLDER, DEV, TEST
from vector_score import read_page, layout
from page_image import features, predict, MODEL

def images(page,seed):
    pix=page.get_pixmap(matrix=pymupdf.Matrix(3,3),colorspace=pymupdf.csGRAY)
    gray=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width)
    yield 'scan',gray,np.eye(3)
    h,w=gray.shape
    rng=np.random.default_rng(seed)
    src=np.float32([[0,0],[w,0],[w,h],[0,h]])
    dst=np.float32([[.09,.04],[.92,.08],[.98,.96],[.04,.92]]+rng.uniform(-.02,.02,(4,2)))*[w,h]
    transform=cv.getPerspectiveTransform(src,dst.astype('float32'))
    image=cv.warpPerspective(gray,transform,(w,h),borderValue=42)
    image=cv.GaussianBlur(image,(5,5),.95)
    image=np.clip(image*np.linspace(.65,1,w)+rng.normal(0,4,image.shape),0,255).astype('uint8')
    yield 'photo',cv.imdecode(cv.imencode('.jpg',image,[cv.IMWRITE_JPEG_QUALITY,65])[1],0),transform

def match(info,notes,matrix):
    # Back-project detected positions for scoring only, in units of staff spaces.
    ref=np.array([[n['x'],n['y']] for n in notes])
    gap=np.array([n['gap'] for n in notes])
    points=cv.perspectiveTransform(info[:,:2].copy().reshape(-1,1,2),np.linalg.inv(matrix)).reshape(-1,2)/3
    dist=np.linalg.norm(points[:,None,:]-ref[None,:,:],axis=2)/gap
    nearest=dist.argmin(axis=1)
    offset=dist.min(axis=1)
    nearest[offset>.38]=-1
    return nearest,offset

def pages(ids):
    for i in ids:
        with pymupdf.open(str(FOLDER/f"{i}.pdf")) as doc:
            for page in doc:
                notes=read_page(page)
                count=len(layout(page)[0])
                for name,gray,H in images(page,i*100+page.number):
                    cache=FOLDER/f"v4-{i}-{page.number}-{name}.npz"
                    if cache.exists():
                        with np.load(cache) as data:
                            x,info,num=data['X'],data['info'],int(data['num'])
                    else:
                        try:
                            x,info,num=features(gray)
                        except ValueError as exc:
                            print(i,page.number,name,exc)
                            x,info,num=np.empty((0,260)),np.empty((0,5)),0
                        np.savez_compressed(cache,X=x,info=info,num=num)
                    indices,offset=match(info,notes,H) if len(info) else (np.array([],int),np.array([]))
                    labels=np.array([int(notes[j]['head'][1])+1 if j>=0 else 0 for j in indices],int)
                    yield i,page.number,name,x,indices,labels,notes,num,count,offset,info

def fit():
    train=[]
    for i,page,kind,x,indices,labels,notes,num,count,*_ in pages(DEV):
        print(i,page,kind,len(set(indices)-{-1}),len(notes),num,count,flush=True)
        train.append((x,labels))
    X=np.concatenate([x for x,y in train]).astype('float32')
    Y=np.eye(4,dtype='float32')[np.concatenate([y for x,y in train])]
    rng=np.random.default_rng(42)
    w=dict(W=rng.normal(0,.1,(X.shape[1],64)).astype('float32'),b=np.zeros(64,'f'),
           V=rng.normal(0,.1,(64,4)).astype('float32'),c=np.zeros(4,'f'))
    m={k:0 for k in w}
    v=m.copy()
    for epoch in range(16):
        for batch in np.array_split(rng.permutation(len(X)),max(1,len(X)//256)):
            a=X[batch]
            h=np.maximum(0,(a-.3)@w['W']+w['b'])
            e=(predict(a,w)-Y[batch])/len(batch)
            g=(e@w['V'].T)*(h>0)
            grad=dict(W=(a-.3).T@g,b=g.sum(axis=0),V=h.T@e,c=e.sum(axis=0))
            for k,d in grad.items():
                m[k]=.9*m[k]+.1*d
                v[k]=.999*v[k]+.001*d*d
                w[k]-=.001*m[k]/(np.sqrt(v[k])+1e-7)
    np.savez(MODEL,**w)

def evaluate(ids):
    report=[]
    with np.load(MODEL) as model:
        for i,page,kind,x,idx,y,notes,num,count,offset,info in pages(ids):
            prob=predict(x,model) if len(x) else np.empty((0,4))
            selected=np.where(prob[:,0]<.5)[0]
            match_ids={}
            for j in sorted(selected,key=lambda j:offset[j]):
                if idx[j]>=0: match_ids.setdefault(idx[j],j)
            row=dict(id=i,page=page+1,kind=kind,expected=len(notes),detected=len(selected),correct=len(match_ids),
                     correct_type=sum(int(1+prob[j,1:].argmax()==y[j]) for j in match_ids.values()),
                     staves=num,expected_staves=count)
            report.append(row)
    for i in ids+['all']:
        for kind in ('scan','photo'):
            rows=[r for r in report if (i=='all' or r['id']==i) and r['kind']==kind]
            print(i,kind,*[sum(r[k] for r in rows) for k in ['expected','detected','correct','correct_type','staves','expected_staves']])
    return report

if __name__=='__main__':
    if '--fit' in sys.argv: fit()
    test='--test' in sys.argv
    results=evaluate(TEST if test else DEV)
    (FOLDER/('test.json' if test else 'dev-v3.json')).write_text(json.dumps(results,indent=2))
