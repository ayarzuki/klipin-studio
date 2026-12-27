"""Original procedural motion graphics. Values are sourced from caption cards."""
from __future__ import annotations
import re
import math

SCALES={'ribu':1e3,'juta':1e6,'miliar':1e9,'triliun':1e12}

def comparison_scale(a,b):
    """Only compare explicit magnitude values with unambiguous units."""
    def parse(s):
        m=re.fullmatch(r'\s*(Rp\.?\s*)?(\d+(?:[.,]\d{1,2})?)\s*(ribu|juta|miliar|triliun)?\s*(rupiah)?\s*',s,re.I)
        if not m:return None
        number=float(m[2].replace(',','.')); unit=(m[3] or '').lower()
        if not math.isfinite(number) or number<0:return None
        return number*SCALES.get(unit,1),bool(m[1] or m[4]),bool(unit)
    a,b=parse(a),parse(b)
    if not a or not b or a[1:]!=b[1:] or max(a[0],b[0])<=0:return None
    return a[0]/max(a[0],b[0]),b[0]/max(a[0],b[0])


def percentage_value(value):
    m=re.fullmatch(r'\s*(\d+(?:[.,]\d{1,2})?)\s*(%|persen)\s*',value,re.I)
    if not m:return None
    n=float(m[1].replace(',','.'))/100
    return n if 0<=n<=1 else None


def editorial_graphics(card,width,height,accent,rect,line,polygon):
    """Shared editorial layout contract with Canvas twin; scale from output frame."""
    w,h=width,height; short=min(w,h)
    panel=min(w*.83,h*1.38); x=(w-panel)/2
    bg='&H2A2015&'; grid='&H382D21&'; panel_bg='&H403225&'; track='&H625348&'
    white='&HFFFFFF&'; soft='&HC8D0DC&'
    def r(z,xx,yy,ww,hh,c,anim=False):rect(z,round(xx),round(yy),round(ww),round(hh),c,anim)
    def t(z,s,xx,yy,fs,c=white,chars=32,align=5):line(z,s,round(xx),round(yy),max(12,round(fs)),c,chars,align)
    def p(z,pts,c):polygon(z,[(round(xx),round(yy)) for xx,yy in pts],c)
    def font(text,base,maxw):return max(short*.032,min(short*base,maxw*1.65/max(4,len(text))))
    r(1,0,0,w,h,bg)
    # Subtle ruled grid evokes a data editorial without representing data.
    for i in range(1,9):r(1,w*i/9,0,1,h,grid)
    for i in range(1,13):r(1,0,h*i/13,w,1,grid)
    r(2,x,h*.215,panel,h*.505,panel_bg)
    r(3,x,h*.215,panel,h*.005,accent,True)
    t(3,card.label.upper(),w/2,h*.25,short*.034,soft,38)
    val=card.value.strip()
    if card.kind=='comparison' and card.secondary:
        scale=comparison_scale(val,card.secondary)
        for j,text in enumerate((val,card.secondary)):
            yy=h*(.31+j*.19)
            r(3,x+panel*.065,yy,panel*.87,h*.145,bg)
            label_y=yy+h*(.058 if scale else .072)
            t(3,text,w/2,label_y,font(text,.105,panel*.79),white if j==0 else accent,25)
            if scale:
                bx=x+panel*.12; bw=panel*.76; by=yy+h*.109
                r(3,bx,by,bw,h*.012,track)
                r(3,bx,by,bw*scale[j],h*.012,accent,True)
        t(3,'VS',w/2,h*.477,short*.041,soft)
        if scale:t(3,'SKALA RELATIF ANGKA',w/2,h*.675,short*.026,soft)
    elif card.kind=='percentage':
        t(3,val,w/2,h*.408,font(val,.20,panel*.80),accent,25)
        ratio=percentage_value(val)
        if ratio is not None:
            bx=x+panel*.12; bw=panel*.76; by=h*.54
            r(3,bx,by,bw,h*.035,track)
            r(3,bx,by,bw*ratio,h*.035,accent,True)
            for k in range(11):r(3,bx+bw*k/10,by+h*.045,max(1,short*.002),h*.012,soft)
            t(3,'0%',bx,h*.625,short*.035,soft,10,5)
            t(3,'100%',bx+bw,h*.625,short*.035,soft,10,5)
        else:t(3,'ANGKA DALAM TRANSKRIP',w/2,h*.59,short*.03,soft)
    elif card.kind=='steps':
        t(3,val,w/2,h*.37,font(val,.12,panel*.86),accent,25)
        m=re.match(r'^\s*(\d+)\s*(?:langkah|tips|ide)\s*$',val,re.I); n=int(m[1]) if m else 0
        if 1<=n<=10:
            cols=min(5,n);rows=math.ceil(n/cols); cell=min(panel*.145,h*.095)
            for k in range(n):
                rr=k//cols; cc=k%cols; total=min(cols,n-rr*cols)
                xx=(w-total*cell*1.16)/2+cc*cell*1.16; yy=h*.47+rr*cell*1.13
                r(3,xx,yy,cell,cell,bg);r(3,xx,yy,cell,cell*.07,accent,True)
                t(3,str(k+1),xx+cell*.5,yy+cell*.54,min(short*.055,cell*.43),accent,10)
    elif card.kind=='concept':
        # Original vector motifs: not stock assets or simulated financial data.
        size=min(panel*.42,h*.21); cx=w/2;cy=h*.455
        r(3,cx-size*.65,cy-size*.58,size*1.3,size*1.16,bg)
        if card.motif=='document':
            r(3,cx-size*.30,cy-size*.44,size*.60,size*.86,soft)
            r(3,cx-size*.23,cy-size*.31,size*.46,size*.08,accent)
            for k in range(3):r(3,cx-size*.23,cy-size*(.10-k*.16),size*(.37-k*.04),size*.035,panel_bg)
            p(3,[(cx+size*.14,cy-size*.44),(cx+size*.30,cy-size*.28),(cx+size*.14,cy-size*.28)],accent)
        elif card.motif=='risk':
            p(3,[(cx,cy-size*.45),(cx+size*.46,cy+size*.35),(cx-size*.46,cy+size*.35)],accent)
            r(3,cx-size*.035,cy-size*.17,size*.07,size*.30,bg);r(3,cx-size*.035,cy+size*.18,size*.07,size*.07,bg)
        elif card.motif=='market':
            r(3,cx-size*.42,cy+size*.35,size*.84,size*.06,soft)
            r(3,cx-size*.42,cy-size*.40,size*.84,size*.06,soft)
            for k in range(4):r(3,cx-size*.36+k*size*.20,cy-size*.29,size*.12,size*.57,accent if k==2 else soft)
        else:
            p(3,[(cx,cy-size*.48),(cx+size*.10,cy-size*.10),(cx+size*.48,cy),(cx+size*.10,cy+size*.10),(cx,cy+size*.48),(cx-size*.10,cy+size*.10),(cx-size*.48,cy),(cx-size*.10,cy-size*.10)],accent)
        t(3,val.upper(),w/2,h*.65,font(val,.082,panel*.82),white,26)
    elif card.kind=='quote':
        t(3,'“',w/2,h*.34,short*.15,accent,10)
        t(3,val,w/2,h*.50,short*.054,white,26)
    else:
        t(3,val,w/2,h*.43,font(val,.155,panel*.85),accent,25)
        r(3,x+panel*.24,h*.57,panel*.52,h*.006,accent,True)
        t(3,'ANGKA DALAM TRANSKRIP',w/2,h*.625,short*.03,soft)
