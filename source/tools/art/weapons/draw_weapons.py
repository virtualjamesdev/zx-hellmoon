"""Draws all pictures of the weapons and the sheet.   python3 draw_weapons.py   (from anywhere)
The pictures themselves are text maps in w_blade.py, w_pistol.py, w_shotgun.py, w_ripper.py, w_mortar.py, w_soul.py; '#' is the first colour of a cell, '.' its second one (black).
Every firing or pumping picture is made out of the idle picture, so all cells that do not move are the same bytes."""
import os, sys, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE); sys.path.insert(0, HERE)
from kit import *
NAMES = ['blade', 'pistol', 'shotgun', 'ripper', 'mortar', 'soul']; GROUND = (128, 128, 128)

def on_ground(a, z=4):
    """the picture as the program draws it: every column opaque from its first used cell down, the ground everywhere else"""
    q = np.full((H, W, 3), 128, np.uint8); u = used(heights(a)); q[u] = a[u]; return Image.fromarray(q).resize((W * z, H * z), Image.NEAREST)
def sheet(P):
    gap, rh = 16, 384 + 34; w = gap + 3 * (256 + gap) + 2 * (576 + gap); im = Image.new('RGB', (w, gap + rh * len(P)), GROUND); d = ImageDraw.Draw(im)
    for r, (n, pics) in enumerate(P.items()):
        y = gap + r * rh
        for c, k in enumerate(k for k in ('idle', 'fire', 'pump') if k in pics):
            x = gap + c * (256 + gap); im.paste(on_ground(pics[k]), (x, y + 160)); d.text((x, y + 160 + 226), f'{n}_{k}.png  4x', fill=(0, 0, 0))
        for c, k in enumerate(('idle', 'fire')):
            x = gap + 3 * (256 + gap) + c * (576 + gap); im.paste(Image.fromarray(scene(pics[k])).resize((576, 384), Image.NEAREST), (x, y)); d.text((x, y + 386), f'{n} {k} in a view of 192 x 128, 3x', fill=(0, 0, 0))
    im.save('sheet.png', optimize=True)

if __name__ == '__main__':
    P = {}
    for n in NAMES:
        P[n] = importlib.import_module('w_' + n).pictures()
        for k, a in P[n].items(): assert cellcheck(a, f'{n} {k}'); report(f'{n} {k}', a, None if k == 'idle' else P[n]['idle']); save(a, f'{n}_{k}.png')
    sheet(P)
