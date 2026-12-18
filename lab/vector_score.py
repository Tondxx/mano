"""Read labelled LilyPond glyphs from born-digital PDF pages. No MIDI input."""
from collections import defaultdict
from io import BytesIO
from statistics import median
from fontTools.cffLib import CFFFontSet

ALTER = {'natural':0, 'flat':-1, 'sharp':1, '0':0, '2':1, 'M2':-1, 'flatflat':-2, 'doublesharp':2}


def glyphs(page):
    fonts = {}
    for ref,kind,_,name,*_ in page.get_fonts():
        if kind!='cff' or 'Emmentaler-' not in name:
            continue
        font=CFFFontSet()
        font.decompile(BytesIO(page.parent.extract_font(ref)[3]),None)
        fonts[name.split('+')[-1]]=font[0].charset
    for span in page.get_texttrace():
        names=fonts.get(span['font'])
        if names:
            for _,index,(x,y),_ in span['chars']:
                if 0<=index<len(names):
                    yield x,y,names[index],span['size']/4


def layout(page):
    paths=[item['rect'] for item in page.get_drawings()]
    rows=sorted({round(r.y0,2):r for r in paths if r.width>page.rect.width*.4 and r.height<1}.items())
    staffs=[]
    for i in range(len(rows)-4):
        lines=rows[i:i+5]
        gap=(lines[-1][0]-lines[0][0])/4
        if 2<gap<10 and all(abs(y-lines[0][0]-j*gap)<.12*gap for j,(y,_) in enumerate(lines)):
            r=lines[0][1]
            staffs.append((lines[0][0]+2*gap,gap,r.x0,r.x1))
    if not staffs: raise ValueError("Keine Vektor-Notenlinien")
    return staffs,paths


def read_page(page):
    staffs,paths=layout(page)
    content=defaultdict(list)
    for x,y,name,size in glyphs(page):
        if not name.startswith(('noteheads.','clefs.','accidentals.','timesig.','rests.')): continue
        i=min(range(len(staffs)),key=lambda j: abs(y-staffs[j][0]))
        content[i].append((x,y,name,size))
    result=[]
    for i,(center,gap,left,right) in enumerate(staffs):
        events=sorted(content[i])
        bars=sorted({round((r.x0+r.x1)/2,1) for r in paths if r.width<.32*gap and
                     abs(r.y0-(center-2*gap))<.2*gap and abs(r.height-4*gap)<.3*gap})
        if not bars:
            bars=sorted({round((r.x0+r.x1)/2,1) for r in paths if r.width<.32*gap and
                         r.y0<=center-1.9*gap and r.y1>=center+1.9*gap})
        key={}
        changes={}
        clef=None
        bar=0
        prefix=True
        for x,y,name,size in events:
            while bar<len(bars) and x>bars[bar]:
                bar+=1
                changes.clear()
            if name.startswith('clefs.'):
                clef={'G':34,'F':22}.get(name.split('.')[1][0])  # B4 or D3
                continue
            if name.startswith(('timesig.','rests.')):
                prefix=False
                continue
            if clef is None:
                raise ValueError(f'Schlüssel fehlt in System {i+1}')
            step=clef+round(2*(center-y)/gap)
            if name.startswith('accidentals.'):
                alter=ALTER.get(name.split('.')[1])
                if prefix and x-left<gap*(4.7+1.2*len(key)) and alter:
                    key[step%7]=alter
                else:
                    changes[step]=alter
                continue
            prefix=False
            alter=changes.get(step,key.get(step%7,0))
            pitch=None if alter is None else 12*(step//7+1)+(0,2,4,5,7,9,11)[step%7]+alter
            result.append(dict(staff=i,x=x+(.94 if name.endswith('s0') else .65)*size,
                               y=y,gap=gap,pitch=pitch,head=name.split('.')[-1]))
    if not result: raise ValueError("Keine lesbaren Notenglyphen")
    # Two independent voices sometimes paint the identical head at the same
    # position. Count that ink once, retaining the number of source glyphs.
    printed={}
    for n in result:
        key=(round(n['x'],1),round(n['y'],1),n['head'])
        if key in printed:
            printed[key]['glyphs']+=1
        else:
            printed[key]=dict(n,glyphs=1)
    return list(printed.values())
