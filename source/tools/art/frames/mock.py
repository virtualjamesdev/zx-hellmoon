from cellfit import *
def forced(a,cells,shift=0):
    """cells: 16 words of 4 letters; '.' = by majority; R = white on red"""
    f={(r,c):cells[r][c] for r in range(16) for c in range(4) if cells[r][c] not in '.R'}; o,col=fit(a,force=f,shift=shift)
    for r in range(16):
        for c in range(4):
            if cells[r][c]=='R': q=a[r*8:r*8+8,c*8:c*8+8]; wh=q[...,1]>90; o[r*8:r*8+8,c*8:c*8+8]=np.where(wh[...,None],PAL['w'],PAL['r'])
    return o
def blade(o,y0=72,y1=126):
    """clean blade, four pixels wide, white on red"""
    for y in range(y0,y1):
        for x in (12,13,18,19): o[y,x]=PAL['r']
        for x in (14,15,16,17): o[y,x]=PAL['w'] if x!=16 or y>y1-8 else PAL['r']
    for x in (14,17): o[y1-3:y1,x]=PAL['r']
    o[y1:y1+2,8:24]=PAL['r']; return o
t0,t1,t2,t3=[read(f'dl/t{i}.png') for i in range(4)]
SW="wwww wwww mwwm mwwm mwwm wwww wwww mwwm mwwm mRRm mRRm rRRr rRRr rRRr rRRr rRRr".split()
S1="wwww wwww mwwm mwwm wwww wwww wwww wwww mwwm mRRm mRRm rRRr rRRr rRRr rRRr rRRr".split()
A0=blade(forced(t0,SW)); A1=blade(forced(t1,S1))
G="wwww wwww mwwm mwwm wwww wwww wwww wwww mwwm mrrm mrrm rrrr rrrr rrrr rrrr rrrr".split()
B1=forced(t1,G); B3=forced(t3,"wwww wwww wwww mwwm wwww wwww wwww mwwm mwwm mrrm mrrm rrrr rrrr rrrr rrrr rrrr".split()); B2=forced(t2,"wwww wwww mwwm mwwm mwwm wwww wwww mwwm mwwm mrrm mrrm rrrr rrrr rrrr rrrr rrrr".split())
B1[64:]=B3[64:]
sheet([A0,A1,B1,B2,B3],'fit2.png',z=10)
for n,o in (('A0',A0),('A1',A1),('B1',B1),('B2',B2),('B3',B3)): Image.fromarray(o).save(f'fig_{n}.png')
