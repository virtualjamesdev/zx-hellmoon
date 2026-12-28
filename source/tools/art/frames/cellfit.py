"""Fits native pixel art to the colour cells: every cell gets the colour that most of its lit pixels have; pixels of other colours become black (thick black edges) """
from native import *
from PIL import ImageDraw
def fit(a,force=None,shift=0,keep=()):
    """force: {(row,col): colour};  shift: move right;  keep: cells in which pixels of other colours take the cell's colour instead of turning black"""
    a=np.roll(a,shift,axis=1); 
    if shift>0: a[:,:shift]=0
    if shift<0: a[:,shift:]=0
    h,w,_=a.shape; P=np.array([PAL[x] for x in 'krmyw'],float); n=np.argmin(((a[:,:,None]-P)**2).sum(3),axis=2); out=np.zeros((h,w,3),np.uint8); force=force or {}; col=[]
    grey=(a.max(2)-a.min(2)<40)&(a.max(2)>70)&(a.max(2)<190); n[grey]=0
    for r in range(h//8):
        row=''
        for c in range(w//8):
            q=n[r*8:r*8+8,c*8:c*8+8]; cnt=np.bincount(q.ravel(),minlength=5); cnt[0]=0; k='krmyw'.index(force[r,c]) if (r,c) in force else int(cnt.argmax()) or 4
            on=(q>0) if (r,c) in keep else (q==k); out[r*8:r*8+8,c*8:c*8+8]=np.where(on[...,None],PAL['krmyw'[k]],0); row+='krmyw'[k]
        col.append(row)
    return out,col
def sheet(ims,path,z=12):
    W=Image.new('RGB',(len(ims)*(32*z+16),128*z+4),(60,60,60))
    for i,a in enumerate(ims):
        im=Image.fromarray(a).resize((32*z,128*z),Image.NEAREST); d=ImageDraw.Draw(im)
        for y in range(16): d.text((1,y*8*z+1),str(y),fill=(0,255,0)); d.line([(0,y*8*z),(6,y*8*z)],fill=(0,200,255))
        W.paste(im,(i*(32*z+16),0))
    W.save(path)
if __name__=="__main__":
    L=[]
    for i,s in ((0,2),(1,2),(2,0),(3,0)): o,c=fit(read(f'dl/t{i}.png'),shift=s); L.append(o); print(i,' '.join(c))
    sheet(L,'fit1.png',z=10)
