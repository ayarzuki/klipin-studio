"""Original kinetic editorial motion. Graph scales depend on explicit transcript values."""
import math
import re
from .motion_scene import comparison_scale, percentage_value

def cinematic_graphics(card,w,h,accent,rect,line,polygon):
    short=min(w,h);panel=min(w*.86,h*1.43);x=(w-panel)/2
    bg="&H201812&";tile="&H352B20&";track="&H615246&";muted="&HC7B7A7&";white="&HF3F3F9&";grid="&H30261D&"
    wide=w/h>1.2
    def r(z,xx,yy,ww,hh,c,animate=False,delay=0,slide=0):
        rect(z,round(xx),round(yy),round(ww),round(hh),c,animate,delay=delay,slide=round(slide))
    def t(z,text,xx,yy,fs,c=white,limit=32,delay=0,slide=0):
        line(z,text,round(xx),round(yy),max(12,round(fs)),c,limit,5,delay=delay,slide=round(slide))
    def p(z,points,c,delay=0):
        polygon(z,[(round(a),round(b)) for a,b in points],c,delay=delay)
    def f(text,scale,available):return max(short*.026,min(short*scale,available*1.60/max(4,len(text))))
    r(1,0,0,w,h,bg)
    for i in range(-1,6):
        xx=w*(i*.27)
        p(1,[(xx,0),(xx+w*.028,0),(xx+w*.028+h*.21,h),(xx+h*.21,h)],grid)
    r(2,x,h*.218,panel,h*.495,tile)
    r(2,x,h*.218,panel*.006,h*.495,accent,False,.04)
    r(3,x+panel*.05,h*.268,panel*.09,max(2,h*.004),accent,True,.04)
    t(3,card.label.upper(),w/2,h*.255,short*.030,muted,40,.08,short*.015)
    val=card.value.strip()
    if card.kind=="comparison" and card.secondary:
        scales=comparison_scale(val,card.secondary)
        for j,v in enumerate([val,card.secondary]):
            if wide:bw=panel*.425;xx=x+panel*(.055+j*.465);yy=h*.34;hh=h*.255
            else:bw=panel*.88;xx=x+panel*.06;yy=h*(.305+j*.181);hh=h*.143
            delay=.10+j*.14
            r(3,xx,yy,bw,hh,bg,False,delay,short*.025)
            t(4,v,xx+bw*.5,yy+hh*(.40 if scales else .5),f(v,.103,bw*.86),white if j==0 else accent,25,delay+.05,short*.015)
            if scales:
                bx=xx+bw*.09;by=yy+hh*.78;bar=bw*.82
                r(3,bx,by,bar,max(3,h*.011),track,False,delay)
                r(4,bx,by,bar*scales[j],max(3,h*.011),accent,True,delay+.12)
        t(4,"VS",w/2,h*.465,short*.034,muted,8,.14)
        if scales:t(4,"SKALA RELATIF",w/2,h*.673,short*.027,muted,25,.30)
    elif card.kind=="percentage":
        ratio=percentage_value(val);cx=w/2;cy=h*.464;outer=min(panel*.24,h*.155);inner=outer*.83
        def ring(k,portion,c,z,delay):
            a=-math.pi/2+k*math.tau/36;b=a+max(.002,portion*math.tau/36-.023)
            angles=[a+(b-a)*i/4 for i in range(5)]
            pts=[(cx+outer*math.cos(q),cy+outer*math.sin(q)) for q in angles]+[(cx+inner*math.cos(q),cy+inner*math.sin(q)) for q in reversed(angles)]
            p(z,pts,c,delay)
        if ratio is not None:
            for k in range(36):ring(k,1,track,3,.04)
            total=ratio*36
            for k in range(math.ceil(total)):ring(k,min(1,total-k),accent,4,.10+.5*k/36)
            display=re.sub(r"\s*(?:persen|%)$","%",val,flags=re.I)
            t(4,display,cx,cy,f(display,.14,inner*1.7),white,24,.13,short*.025)
            t(4,"0 — 100%",cx,h*.671,short*.029,muted,15,.25)
        else:
            t(4,val,w/2,h*.46,f(val,.17,panel*.85),accent,24,.14,short*.03)
            t(4,"ANGKA DALAM TRANSKRIP",w/2,h*.613,short*.027,muted,32,.22)
    elif card.kind=="steps":
        t(4,val,w/2,h*.374,f(val,.13,panel*.85),white,24,.10,short*.025)
        m=re.fullmatch(r"\s*(\d+)\s*(langkah|tips|ide)\s*",val,re.I);n=int(m[1]) if m else 0
        if 1<=n<=10:
            cols=min(n,5);cell=min(panel*.145,h*.085);gap=cell*.20
            for k in range(n):
                row,col=divmod(k,cols);total=min(cols,n-row*cols);xx=(w-total*cell-(total-1)*gap)/2+col*(cell+gap);yy=h*.464+row*(cell+gap);delay=.14+k*.047
                r(3,xx,yy,cell,cell,bg,False,delay,short*.022)
                r(4,xx,yy,cell,cell*.075,accent,True,delay)
                t(4,str(k+1),xx+cell*.5,yy+cell*.54,min(short*.065,cell*.45),accent,10,delay+.05)
    elif card.kind=="concept":
        cx=w/2;cy=h*.453;s=min(panel*.37,h*.23)
        p(3,[(cx,cy-s*.62),(cx+s*.65,cy),(cx,cy+s*.62),(cx-s*.65,cy)],bg,.07)
        if card.motif=="document":
            r(3,cx-s*.31,cy-s*.43,s*.62,s*.86,muted,False,.12,short*.025)
            p(4,[(cx+s*.13,cy-s*.43),(cx+s*.31,cy-s*.25),(cx+s*.13,cy-s*.25)],accent,.21)
            r(4,cx-s*.22,cy-s*.27,s*.36,s*.08,accent,True,.18)
            for k in range(3):r(4,cx-s*.22,cy-s*.06+k*s*.17,s*(.42-k*.045),s*.045,tile,True,.24+k*.06)
        elif card.motif=="risk":
            p(4,[(cx,cy-s*.49),(cx+s*.47,cy+s*.37),(cx-s*.47,cy+s*.37)],accent,.13)
            r(4,cx-s*.035,cy-s*.18,s*.07,s*.30,bg,False,.24)
            r(4,cx-s*.035,cy+s*.19,s*.07,s*.07,bg,False,.26)
        elif card.motif=="market":
            for k in range(4):r(3,cx-s*.48+k*s*.25,cy-s*.28,s*.17,s*.57,accent if k in (1,2) else muted,False,.12+k*.055,short*.02)
            r(4,cx-s*.5,cy+s*.34,s,s*.055,muted,True,.30)
        else:p(4,[(cx,cy-s*.48),(cx+s*.10,cy-s*.10),(cx+s*.48,cy),(cx+s*.10,cy+s*.10),(cx,cy+s*.48),(cx-s*.10,cy+s*.10),(cx-s*.48,cy),(cx-s*.10,cy-s*.10)],accent,.14)
        t(4,val.upper(),w/2,h*.654,f(val,.078,panel*.86),white,26,.26,short*.02)
    elif card.kind=="quote":
        t(4,"“",w/2,h*.351,short*.18,accent,10,.06)
        t(4,val,w/2,h*.505,min(short*.068,panel*1.6/max(12,min(38,len(val)))),white,25,.15,short*.025)
    else:
        t(4,val,w/2,h*.44,f(val,.18,panel*.85),accent,24,.14,short*.035)
        r(4,x+panel*.23,h*.56,panel*.54,max(2,h*.006),accent,True,.23)
        t(4,"ANGKA DALAM TRANSKRIP",w/2,h*.64,short*.028,muted,32,.30)
    r(3,x+panel*.06,h*.7,panel*.88,max(1,h*.002),track,False,.08)
