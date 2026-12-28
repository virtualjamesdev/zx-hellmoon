"""Templates for the two gate demonesses: 32 x 128 real pixels, flat areas in the colour that their 8 x 8 cell will have on the Spectrum.
template.py -> tpl_sword.png, tpl_flame.png (32 x 128), tpl_*_16.png (x 16) and a sheet"""
import numpy as np
from PIL import Image, ImageDraw
W,H=32,128; S=8
K=(0,0,0); C=dict(w=(255,255,255),m=(255,0,255),r=(255,0,0),y=(255,255,0))
SWORD="wwww wwww mwwm mwwm wwww wwww mwwm mwwm mwwm mRRm mRRm mRRm rRRr rRRr rRRr rRRr".split()      # colour of every cell; R = red paper, white ink
FLAME="wwww wwww wwww mwwm wwww wyyw myym mwwm mwwm mrrm mrrm mrrm rrrr rrrr rrrr rrrr".split()
def shape(pts,wd=None,both=True):
    """polygon (or line of width wd) in pixels -> mask, mirrored"""
    im=Image.new('L',(W*S,H*S)); d=ImageDraw.Draw(im); q=[(x*S,y*S) for x,y in pts]
    if wd is None: d.polygon(q,fill=255)
    else:
        for i in range(len(q)-1):
            (x0,y0),(x1,y1)=q[i],q[i+1]; w0,w1=(wd[i],wd[i+1]) if isinstance(wd,(list,tuple)) else (wd,wd); n=24
            for k in range(n+1): t=k/n; x,y,r=x0+(x1-x0)*t,y0+(y1-y0)*t,(w0+(w1-w0)*t)*S/2; d.ellipse([x-r,y-r,x+r,y+r],fill=255)
    a=np.asarray(im.resize((W,H),Image.BOX))>127
    return a|a[:,::-1] if both else a
def figure(kind):
    cells=SWORD if kind=='sword' else FLAME; m=np.zeros((H,W),bool); part=[]
    def add(a,gap=True):                                    # a new part in front: one black pixel around it
        nonlocal m
        if gap: g=a.copy(); g[1:]|=a[:-1]; g[:-1]|=a[1:]; g[:,1:]|=a[:,:-1]; g[:,:-1]|=a[:,1:]; m&=~g
        m|=a
    def cut(a): nonlocal m; m&=~a
    # wings: arch above the shoulder, membrane down to the points
    wing=shape([(0,24),(2,17),(4,20),(6.8,27),(6.8,60),(6.4,80),(5,92),(4,84),(3,95),(1.6,85),(0,90)])
    wing[32:48]=False; add(wing,False)                         # behind the shoulder armour, whose cells are white
    # gown
    if kind=='sword': add(shape([(8,72),(16,72),(16,128),(0,128),(0,126),(3,112),(6,100),(8,92)]))
    else: add(shape([(9.5,66),(16,66),(16,128),(0,128),(0,126),(3,112),(6,100),(8,90)]))
    # body: breastplate, waist, belt
    add(shape([(12,37),(16,35),(16,64),(12,64),(12.6,58),(13,53),(12,46)]))
    # hair behind the face
    add(shape([(11,16),(8.2,22),(8,34),(8.6,42),(10.4,42),(11,34),(12,20)]))
    # shoulder armour with spikes
    add(shape([(11,37),(8,34.4),(4.5,35),(2,39),(1.4,45),(4,44),(6,47.6),(8,45),(11,44)])); add(shape([(3.6,36),(2.2,32.2),(5.8,35)]),False)
    # arms
    if kind=='sword': add(shape([(9.2,46),(9.4,53),(13,58)],[3,3,3.4])); 
    else: add(shape([(9.2,46),(9.6,56),(13,60)],[3,3,3.4]))
    # neck and collar
    add(shape([(14,30),(18,30),(18,36),(14,36)])); add(shape([(10.4,31),(13.4,37),(16,39),(16,37),(14,35),(12,31.6)]))
    # face
    add(shape([(16,16.5),(13,17),(11,20),(11,26),(13,30),(16,32)]))
    # horns
    if kind=='sword': h=shape([(8.5,1.5),(6.2,6),(5.4,10),(7.2,13.6),(12,16.4)],[1,2,3,4,4.2]); h[16:,:8]=False; h[16:,24:]=False; add(h)
    else: h=shape([(12.6,15.4),(11,10),(7,7),(3,9.4),(2.4,14),(4.6,17.6),(6.8,16.2)],[4,4,3.6,3.2,2.8,2.2,1.4]); add(h)
    # eyes and mouth
    cut(shape([(11.6,22),(14.8,24),(14.8,25.4),(12.6,25)])); cut(shape([(14.8,28.4),(16,28.4),(16,29.4),(14.8,29.4)]))
    out=np.zeros((H,W,3),np.uint8); white=np.zeros((H,W),bool)
    if kind=='sword':
        blade=shape([(14,67),(16,67),(16,127),(14,122)]); guard=shape([(8,64),(16,64),(16,67),(9,67)]); hands=shape([(11.6,57),(16,56),(16,63),(12,63)]); pom=shape([(14.6,52.6),(16,52),(16,55),(14.6,55)]); grip=shape([(15,55),(16,55),(16,64),(15,64)])
        add(grip); add(hands); add(pom); add(guard); white=blade
    else:
        flame=shape([(16,39),(14.6,43),(12.4,46),(12.2,52),(13.6,55.4),(16,55.6)]); bowl=shape([(10.6,57),(16,57),(16,60),(13,61)]); hands=shape([(12,62),(16,61.4),(16,67),(12.6,67)]); shaft=shape([(15,67),(16,67),(16,71.6),(15,71.6)])
        add(flame); add(bowl); add(hands); add(shaft)
    for r in range(16):
        for c in range(4):
            k=cells[r][c]; ys,xs=slice(r*8,r*8+8),slice(c*8,c*8+8)
            if k=='R': out[ys,xs]=C['r']; out[ys,xs][white[ys,xs]]=C['w']
            else: out[ys,xs][m[ys,xs]]=C[k]
    if kind=='sword': out[67:72,14:18]=C['w']
    return out
if __name__=="__main__":
    ims=[]
    for k in ('sword','flame'):
        a=figure(k); Image.fromarray(a).save(f'tpl_{k}.png'); Image.fromarray(a).resize((512,2048),Image.NEAREST).save(f'tpl_{k}_16.png',optimize=True); ims.append(Image.fromarray(a).resize((384,1536),Image.NEAREST))
    W2=Image.new('RGB',(800,1540),(60,60,60)); [W2.paste(im,(i*400,0)) for i,im in enumerate(ims)]; W2.save('tpl_sheet.png')
