"""Checks finished pictures against the formats of the game and prints their cost.   check_art.py KIND FOLDER   (run from anywhere)
KIND hud: hud.png 256x64 | digits: digits.png 80x16 (1 bit) | icons: icon_*.png 16x16 | sky: moon.png (15 pictures of 32x32)
     weapons: NAME_idle.png, NAME_fire.png[, NAME_pump.png] 64x56 | things: any of the pictures named below, 8-bit grey; writes things_preview.png"""
import sys, os, glob
import numpy as np
from PIL import Image
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','engine'))
import art, sprites as SP
kind,folder=sys.argv[1],os.path.abspath(sys.argv[2]); P=lambda n: os.path.join(folder,n); bad=0
def cells(n,size=None):
    global bad
    try:
        im=Image.open(P(n)); assert size is None or im.size==size,f"{n}: size {im.size}, expected {size}"; b,a=art.cells(P(n)); print(f"{n}: ok, {im.size}"); return b,a
    except Exception as e: bad+=1; print('PROBLEM',e); return None
if kind=='hud':
    r=cells('hud.png',(256,64))
    if r:
        for n,(c,y,w,h) in dict(health=(7,19,3,2),ammo=(21,19,3,2),ammo_icon=(25,19,2,2),key=(15,17,2,2),fps=(15,22,4,1)).items():
            empty=not r[0][(y-16)*8:(y-16+h)*8,c:c+w].any(); bad+=not empty; print(f"  window {n} (column {c}, row {y}, {w} x {h} cells):",'empty, ok' if empty else 'PROBLEM: not empty')
elif kind=='digits': im=Image.open(P('digits.png')); print('digits',im.size,im.mode,'ok' if im.size==(80,16) and im.mode=='1' else 'PROBLEM')
elif kind=='icons': [cells(os.path.basename(p),(16,16)) for p in sorted(glob.glob(P('icon_*.png')))]
elif kind=='sky': cells('moon.png',(480,32))
elif kind=='weapons':
    for p in sorted(glob.glob(P('*_idle.png'))):
        n=os.path.basename(p)[:-9]; I=cells(n+'_idle.png',(64,56)); F=cells(n+'_fire.png',(64,56)); U=cells(n+'_pump.png',(64,56)) if os.path.exists(P(n+'_pump.png')) else None
        if not I or not F: continue
        H=lambda b: [max((7-i for i in range(7) if b[i*8:i*8+8,c].any()),default=0) for c in range(8)]; hi,hf=H(I[0]),H(F[0]); cell=lambda q,c,r: bytes(q[0][r*8:r*8+8,c])+bytes([q[1][r,c]])
        ch=lambda q,hq: sum(1 for c in range(8) for r in range(7-hq[c],7) if r<7-hi[c] or cell(q,c,r)!=cell(I,c,r)); f=ch(F,hf); u=ch(U,H(U[0])) if U else 0
        print(f"  {n}: heights in cells idle {hi} fire {hf}; cells idle {sum(hi)} (at most 36), changed by fire {f} (at most 22)"+(f", by pump {u} (at most 18)" if U else '')+f" = {9*(sum(hi)+f+u)} bytes"); bad+=sum(hi)>36 or f>22 or u>18
elif kind=='things':
    ims=[]
    for p in sorted(glob.glob(P('*.png'))):
        n=os.path.basename(p)[:-4]; im=Image.open(p)
        if im.mode!='L' or im.size not in ((256,224),(128,96)): continue
        if im.size==(256,224):
            h=art.CREATURE_ROWS*8; w=round(256*h/224*art.CREATURE_WIDTH/2)*2; q=np.zeros((h,256)); x=(256-w)//2; q[:,x:x+w]=np.asarray(im.resize((w,h),Image.LANCZOS),float)/255; t=q.reshape(art.CREATURE_ROWS,8,256).mean(axis=1); g=.7
        else: t=(np.asarray(im,float)/255).reshape(12,8,128).mean(axis=1); g=.85
        t=np.vstack([np.zeros((32-len(t),256)),np.pad(t,((0,0),((256-t.shape[1])//2,)*2))]); S=SP.make(t,g); size=sum(len(SP.pack(Q)) for Q in S.values()); cols=[len(S[l,0].cols) for l in range(8)]
        print(f"{n}: {size} bytes, columns of 8 pixels per size (near to far) {cols}")
        row=Image.new('RGB',(560,170),(60,60,60)); x=6
        for lv in (0,2,3,5):
            Q=S[lv,0]; m=lv>>1; k=2**((4-3*lv)/6+m); hh=int(round((32>>m)*k))*2; w=len(Q.cols)*8+16; a=np.zeros((hh+12,w,3),np.uint8); yy,xx=np.mgrid[0:hh+12,0:w]; a[(yy>hh*.45)&((xx+2*(yy//1))%4==0)]=(205,0,0)
            for c,(top,end,by) in enumerate(Q.cols):
                for r in range(top,end):
                    for y in range(int(round(r*k))*2,int(round((r+1)*k))*2): bits=np.unpackbits(by[r][y&1:(y&1)+1]); a[y+2,8+c*8:16+c*8]=np.where(bits[:,None],(255,255,0),0)
            row.paste(Image.fromarray(a),(x,164-len(a))); x+=w+10
        ims.append(row)
    if ims: W=Image.new('RGB',(560*3,172*3*len(ims))); [W.paste(i.resize((1680,510),Image.NEAREST),(0,516*k)) for k,i in enumerate(ims)]; W.save(P('things_preview.png'))
print('ALL FINE' if not bad else f'{bad} PROBLEM(S)')
