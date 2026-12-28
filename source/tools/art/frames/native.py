"""Native pixel art from the image model -> exact Spectrum picture.  No scaling: the picture already has one block per pixel.
native.py IN.png OUT.png MAP [flip]     IN: 32 x 128 real pixels, enlarged by a whole factor;  MAP: sword | flame | auto
Every cell keeps one colour on black (or, for R, white on red); a pixel is set if it is nearer to that colour than to black."""
import sys, numpy as np
from PIL import Image
PAL=dict(k=(0,0,0),b=(0,0,255),r=(255,0,0),m=(255,0,255),g=(0,255,0),c=(0,255,255),y=(255,255,0),w=(255,255,255))
MAPS=dict(sword="wwww wwww mwwm mwwm wwww wwww mwwm mwwm mwwm mRRm mRRm mRRm rRRr rRRr rRRr rRRr".split(),
          flame="wwww wwww wwww mwwm wwww wyyw myym mwwm mwwm mrrm mrrm mrrm rrrr rrrr rrrr rrrr".split())
def read(path,w=32,h=128):
    im=Image.open(path).convert('RGB'); a=np.asarray(im).astype(float); bx,by=im.width/w,im.height/h
    return np.array([[np.median(a[int((y+.3)*by):int((y+.7)*by)+1,int((x+.3)*bx):int((x+.7)*bx)+1].reshape(-1,3),axis=0) for x in range(w)] for y in range(h)])
def convert(a,cells,cols='rmyw'):
    h,w,_=a.shape; out=np.zeros((h,w,3),np.uint8); lum=a.max(2)
    for r in range(h//8):
        for c in range(w//8):
            q=a[r*8:r*8+8,c*8:c*8+8]; on=lum[r*8:r*8+8,c*8:c*8+8]>110; k=cells[r][c] if cells else None
            if k is None:
                P=np.array([PAL[x] for x in cols],float); n=np.bincount(np.argmin(((q[:,:,None]-P)**2).sum(3),axis=2)[on],minlength=len(cols)); k=cols[int(n.argmax())]
            if k=='R': wh=q[...,1]>128; t=np.where(wh[...,None],PAL['w'],PAL['r'])
            else: t=np.where(on[...,None],PAL[k],0)
            out[r*8:r*8+8,c*8:c*8+8]=t
    return out
if __name__=="__main__":
    a=read(sys.argv[1]); o=convert(a,MAPS.get(sys.argv[3])); o=o[:,::-1] if 'flip' in sys.argv else o; Image.fromarray(o).save(sys.argv[2])
