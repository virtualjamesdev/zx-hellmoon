"""Everything of the screen around the view on one sheet: title, panel, side figures with numbers, moon, numerals, icons -> tmp/sheet.png"""
from zx import *
import fire, hud, scene
from hud import A
ICONS = ('blade', 'bullet', 'shell', 'bomb', 'soul')
def digits():
    m = np.asarray(Image.open(A + 'digits.png')); return np.where(m[..., None], 255, 0).repeat(3, 2).astype(np.uint8)
def window(name, n):
    """the ammunition window of the panel with a number and an icon"""
    s = hud.mock(load(A + 'hud.png')); D = digits()
    for i, d in enumerate(f'{n:03d}'): s[152:168, 168 + i * 8:176 + i * 8] = D[:, int(d) * 8:int(d) * 8 + 8]
    s[152:168, 200:216] = load(A + f'icons/{name}.png'); return s[144:184, 160:224]
if __name__ == "__main__":
    W = Image.new('RGB', (1840, 1072), (48, 48, 48)); put = lambda a, k, x, y: W.paste(big(a, k), (x, y)); b, m, c = scene.scene(np.array(fire.frames()))
    put(scene.paint8x2(b, scene.inks(m, c)), 4, 16, 16); put(load(A + 'hud.png'), 4, 16, 800); put(hud.mock(load(A + 'hud.png')), 3, 1056, 16)
    put(load(A + 'moon.png')[:, :256], 3, 1056, 608); put(digits(), 4, 1264 - 208, 720)
    for i, n in enumerate(ICONS): put(load(A + f'icons/{n}.png'), 4, 1408 + i * 80, 720)
    for i, (n, v) in enumerate(zip(ICONS, (0, 85, 24, 7, 160))): put(window(n, v), 3, 1056 + (i % 3) * 208, 800 + (i // 3) * 132)
    W.save(os.path.join(HERE, 'tmp', 'sheet.png'), optimize=True); print(W.size)
