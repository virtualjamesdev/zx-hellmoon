"""Draw original SIETCH pictures in the formats the Hellmoon engine expects.
Every file lands in sietch/assets and can be replaced by hand. Nothing here copies film art."""
import json, os, math
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")
GAME = json.load(open(os.path.join(ROOT, "game.json")))

# Spectrum RGB used by the engine loader
PAL = [(0, 0, 0), (0, 0, 205), (205, 0, 0), (205, 0, 205), (0, 205, 0), (0, 205, 205), (205, 205, 0), (205, 205, 205),
       (0, 0, 0), (0, 0, 255), (255, 0, 0), (255, 0, 255), (0, 255, 0), (0, 255, 255), (255, 255, 0), (255, 255, 255)]

def save_l(path, arr):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "L").save(path)

def save_rgb(path, arr):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(arr.astype(np.uint8), "RGB").save(path)

def save_1(path, arr):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(np.where(arr > 0, 255, 0).astype(np.uint8), "L").convert("1").save(path)

def wall_tile():
    """Carved sandstone: vertical pillars. Every row is equal, which the engine stores cheaply."""
    im = np.zeros((32, 128), np.uint8)
    for x in range(128):
        u = x % 32
        if u < 3 or u > 28:
            v = 210
        elif 12 <= u <= 19:
            v = 150
        else:
            v = 90 + (u % 3) * 8
        im[:, x] = v
    return im

def wall_brick():
    """Rust rock with vertical ribs. Every row is equal."""
    im = np.zeros((32, 128), np.uint8)
    for x in range(128):
        u = x % 16
        im[:, x] = 190 if u < 3 else 60 + (u * 7)
    return im

def wall_glass():
    """Water seals: tall slots with a pointed top, spice light behind."""
    im = np.full((32, 128), 40, np.uint8)
    for x0 in range(4, 128, 16):
        for y in range(32):
            # pointed arch: opening narrows toward the top
            half = 2 + (y * 4) // 32
            cx = x0 + 6
            for x in range(cx - half, cx + half + 1):
                if 0 <= x < 128:
                    im[y, x] = 200 if abs(x - cx) < half else 90
        im[:, x0:x0 + 2] = 160
    return im

def wall_roots():
    """Sand drifts and hanging roots of rock. Detail runs upward."""
    im = np.zeros((32, 128), np.uint8)
    for x in range(128):
        for y in range(32):
            drift = 80 + 50 * math.sin((x + y * 0.4) * 0.2)
            fang = 200 if (x % 10 < 2 and (y < 10 or y > 22)) else 0
            im[y, x] = max(int(drift), fang)
    return im

def wall_door():
    """Sealed sietch door: vertical bronze bars."""
    im = np.full((32, 128), 50, np.uint8)
    for x in range(128):
        if x % 8 < 2:
            im[:, x] = 190
        elif x % 32 < 4:
            im[:, x] = 140
    return im

def creature(kind, pose):
    """256x224 greyscale figure, feet on the bottom, middle at x 128."""
    im = np.zeros((224, 256), np.uint8)
    cx = 128
    if kind == "ghoul":
        # sand ghoul: low, wide, ridged back
        body = 170 if pose != "dead" else 90
        top = 70 if pose != "dead" else 150
        im[top:210, cx - 36:cx + 36] = body
        im[top:top + 28, cx - 22:cx + 22] = body + 40
        # eyes
        if pose != "dead":
            im[top + 10:top + 16, cx - 14:cx - 6] = 255
            im[top + 10:top + 16, cx + 6:cx + 14] = 255
        # arms
        if pose == "attack":
            im[top + 40:top + 70, cx - 70:cx - 30] = body
            im[top + 40:top + 70, cx + 30:cx + 70] = body
        elif pose == "walk":
            im[top + 50:top + 110, cx - 50:cx - 34] = body
            im[top + 50:top + 110, cx + 34:cx + 50] = body
        else:
            im[190:210, cx - 50:cx + 50] = body
        # legs
        if pose != "dead":
            im[170:220, cx - 28:cx - 10] = body - 20
            im[170:220, cx + 10:cx + 28] = body - 20
    else:
        # sardaukar style deserter: tall helm, narrow body
        body = 200 if pose != "dead" else 100
        top = 36 if pose != "dead" else 140
        im[top:200, cx - 22:cx + 22] = body
        im[top:top + 36, cx - 26:cx + 26] = 240
        if pose != "dead":
            im[top + 14:top + 22, cx - 16:cx - 6] = 40
            im[top + 14:top + 22, cx + 6:cx + 16] = 40
            im[top + 40:top + 150, cx - 8:cx + 8] = 160
        if pose == "attack":
            im[top + 48:top + 64, cx + 22:cx + 78] = 230
            im[top + 52:top + 60, cx + 70:cx + 96] = 255
        elif pose == "walk":
            im[top + 60:top + 130, cx - 40:cx - 22] = body
            im[top + 60:top + 130, cx + 22:cx + 40] = body
        if pose != "dead":
            im[160:222, cx - 18:cx - 4] = body - 30
            im[160:222, cx + 4:cx + 18] = body - 30
        else:
            im[180:210, cx - 60:cx + 60] = body
    return im

def item(kind):
    im = np.zeros((96, 128), np.uint8)
    if kind == "box":
        im[40:88, 36:92] = 180
        im[48:56, 44:84] = 80
    elif kind == "vial":
        im[28:84, 52:76] = 220
        im[20:32, 56:72] = 160
    elif kind == "key":
        im[30:50, 40:88] = 230
        im[46:80, 58:70] = 230
        im[70:82, 50:78] = 230
    else:
        im[36:70, 30:98] = 200
        im[44:62, 70:110] = 240
    return im

def cell_ok_image(w, h, painter):
    """Paint RGB and force each 8x8 cell to at most two Spectrum colours, both bright or both normal."""
    im = np.zeros((h, w, 3), np.uint8)
    painter(im)
    out = im.copy()
    for r in range(0, h, 8):
        for c in range(0, w, 8):
            cell = out[r:r + 8, c:c + 8]
            cols = {}
            for y in range(8):
                for x in range(8):
                    cols[tuple(cell[y, x])] = cols.get(tuple(cell[y, x]), 0) + 1
            ranked = sorted(cols, key=lambda k: -cols[k])
            keep = ranked[:2]
            # if mixed bright and normal, drop the rarer brightness
            def bright(col):
                return max(col) >= 255
            if len(keep) == 2 and bright(keep[0]) != bright(keep[1]) and keep[0] != (0, 0, 0) and keep[1] != (0, 0, 0):
                keep = [keep[0], (0, 0, 0)]
            for y in range(8):
                for x in range(8):
                    p = tuple(cell[y, x])
                    if p not in keep:
                        cell[y, x] = keep[0]
    return out

def weapon(name, fire=False, pump=False):
    ink = {
        "blade": PAL[15],
        "pistol": PAL[14],
        "shotgun": PAL[13],
        "ripper": PAL[12],
        "mortar": PAL[10],
        "soul": PAL[11],
    }[name]
    def paint(im):
        im[:, :] = (0, 0, 0)
        # every column stays filled down to the bottom edge, as the weapon drawer expects
        im[40:56, 0:64] = PAL[6]
        im[48:56, 0:64] = PAL[14]
        if name == "blade":
            im[4:42, 28:36] = ink
            im[2:8, 26:38] = PAL[7]
            if fire:
                im[0:8, 20:44] = PAL[15]
                im[8:16, 24:40] = PAL[14]
        elif name == "pistol":
            im[18:36, 22:50] = ink
            im[28:44, 30:40] = PAL[6]
            if fire:
                im[16:22, 48:60] = PAL[15]
        elif name == "shotgun":
            im[16:34, 8:56] = ink
            im[30:46, 24:40] = PAL[6]
            if fire or pump:
                im[14:20, 52:63] = PAL[15]
        elif name == "ripper":
            im[10:40, 18:28] = ink
            im[10:40, 36:46] = ink
            if fire:
                im[6:14, 16:48] = PAL[15]
        elif name == "mortar":
            im[12:40, 20:44] = ink
            im[8:16, 24:40] = PAL[14]
            if fire:
                im[2:12, 22:42] = PAL[15]
        else:
            im[8:40, 24:40] = ink
            im[4:12, 20:44] = PAL[13]
            if fire:
                im[0:10, 16:48] = PAL[15]
    return cell_ok_image(64, 56, paint)

def icon(name):
    ink = {"blade": PAL[15], "bullet": PAL[14], "shell": PAL[13], "bomb": PAL[10], "soul": PAL[11]}[name]
    def paint(im):
        im[:, :] = (0, 0, 0)
        im[4:12, 4:12] = ink
        im[6:10, 2:14] = ink
    return cell_ok_image(16, 16, paint)

def hud():
    """HUD picture covers screen rows 16..23. Digit windows match the engine fields."""
    def paint(im):
        im[:, :] = PAL[6]
        im[2:62, 2:254] = PAL[0]
        # cell windows, HUD image row 0 is screen row 16
        windows = (
            (7, 3, 3, 2),    # health
            (21, 3, 3, 2),   # ammo
            (25, 3, 2, 2),   # icon
            (15, 1, 2, 2),   # key
            (16, 6, 4, 1),   # fps
            (13, 4, 6, 1),   # weapons
            (4, 7, 24, 1),   # text
        )
        for c, r, w, h in windows:
            im[r * 8:(r + h) * 8, c * 8:(c + w) * 8] = PAL[0]
        def label(text, x, y, col):
            for i, ch in enumerate(text):
                im[y:y + 5, x + i * 5:x + i * 5 + 3] = col
        label("LIFE", 16, 41, PAL[14])
        label("FPS", 104, 41, PAL[14])
        label("AMMO", 188, 41, PAL[14])
        im[8:40, 8:40] = PAL[2]
        im[8:40, 216:248] = PAL[2]
        im[12:20, 16:32] = PAL[14]
        im[12:20, 224:240] = PAL[14]
    return cell_ok_image(256, 64, paint)

def frame(side):
    def paint(im):
        im[:, :] = (0, 0, 0)
        im[:, 4:28] = PAL[2]
        im[8:120, 8:24] = PAL[6]
        # hooded watcher
        im[16:48, 6:26] = PAL[14]
        im[24:32, 10:14] = PAL[0]
        im[24:32, 18:22] = PAL[0]
        im[48:100, 10:22] = PAL[4]
        im[100:124, 8:14] = PAL[2]
        im[100:124, 18:24] = PAL[2]
        if side == "right":
            im[:] = im[:, ::-1]
    return cell_ok_image(32, 128, paint)

def digits():
    im = np.zeros((16, 80), np.uint8)
    glyphs = {
        0: ["0110", "1001", "1001", "1001", "1001", "1001", "0110"],
        1: ["0010", "0110", "0010", "0010", "0010", "0010", "0111"],
        2: ["0110", "1001", "0001", "0010", "0100", "1000", "1111"],
        3: ["1110", "0001", "0001", "0110", "0001", "0001", "1110"],
        4: ["1001", "1001", "1001", "1111", "0001", "0001", "0001"],
        5: ["1111", "1000", "1110", "0001", "0001", "1001", "0110"],
        6: ["0110", "1000", "1110", "1001", "1001", "1001", "0110"],
        7: ["1111", "0001", "0010", "0010", "0100", "0100", "0100"],
        8: ["0110", "1001", "1001", "0110", "1001", "1001", "0110"],
        9: ["0110", "1001", "1001", "0111", "0001", "0001", "0110"],
    }
    for n, rows in glyphs.items():
        for y, row in enumerate(rows):
            for x, bit in enumerate(row):
                if bit == "1":
                    im[2 + y * 2:4 + y * 2, n * 8 + 1 + x:n * 8 + 3 + x] = 255
    return im

def worm_strip():
    """15 frames, 32x32. The sandworm stays in the dunes at the bottom of the sky picture.
    It rises and sinks, and the maw opens in the same place the moon's eye opened.
    Yellow is allowed only in rows 8..23, and the outer columns of the top and bottom cells stay empty."""
    names = "burn0 burn1 burn2 burn3 wax1 wax2 wax3 wax4 wax5 asleep slit half awake left right".split()
    strip = np.zeros((32, 32 * len(names), 3), np.uint8)
    red, yel = (205, 0, 0), (205, 205, 0)
    # How far the head climbs above the dune line. The body always stays joined to the sand.
    rise = {
        "burn0": 2, "burn1": 4, "burn2": 2, "burn3": 4,
        "wax1": 6, "wax2": 6, "wax3": 10, "wax4": 10, "wax5": 10,
        "asleep": 10, "slit": 16, "half": 16, "awake": 16, "left": 16, "right": 16,
    }
    for i, name in enumerate(names):
        fr = np.zeros((32, 32, 3), np.uint8)
        # dune ridge along the horizon, inside the columns the sky engine can draw
        for x in range(4, 28):
            crest = 27 + (1 if (x // 3) % 2 == 0 else 0)
            fr[crest:31, x] = red
        top = 26 - rise[name]
        open_maw = name in ("slit", "half", "awake", "left", "right")
        # Body stays joined to the dune line. Layer 2 reads this picture only
        # as the worm's mood: how far it has risen, and whether the maw is open.
        for y in range(max(8, top), 28):
            if open_maw and y < 24:
                # maw cells stay free of red, including when the picture is shifted by 4 pixels
                fr[y, 4:8] = red
                fr[y, 24:28] = red
            else:
                half = 3 if y < top + 3 else 5
                fr[y, 16 - half:16 + half] = red
                fr[y, 4:8] = red
                fr[y, 24:28] = red
        if name == "slit":
            fr[16:18, 12:16] = yel
        elif name == "half":
            fr[13:20, 12:16] = yel
        elif name in ("awake", "left", "right"):
            fr[10:22, 12:16] = yel
        # left and right keep the same lit columns; the open maw is the look
        # sky engine drops these corner cells
        fr[:8, :4] = 0
        fr[24:, :4] = 0
        fr[:8, 28:] = 0
        fr[24:, 28:] = 0
        strip[:, i * 32:(i + 1) * 32] = fr
    return strip

def title_layer2():
    """256x192 Layer 2 title. Palette index image plus 256 colour palette as 8-bit RRRGGGBB."""
    pal = np.zeros((256, 3), np.uint8)
    # desert palette
    for i in range(256):
        pal[i] = (i, i // 2, i // 4)
    def setp(i, r, g, b):
        pal[i] = (r, g, b)
    setp(0, 8, 4, 2)
    setp(1, 40, 18, 8)
    setp(2, 90, 40, 12)
    setp(3, 160, 80, 24)
    setp(4, 210, 140, 50)
    setp(5, 240, 200, 90)
    setp(6, 255, 230, 140)
    setp(7, 255, 250, 220)
    setp(8, 180, 50, 20)
    setp(9, 120, 30, 16)
    setp(10, 60, 90, 110)
    setp(11, 30, 50, 70)
    setp(12, 200, 90, 30)
    setp(13, 255, 180, 40)
    setp(14, 80, 40, 20)
    setp(15, 20, 10, 6)
    pix = np.zeros((192, 256), np.uint8)
    for y in range(192):
        for x in range(256):
            if y < 70:
                pix[y, x] = 11 if y < 28 else 10 if y < 50 else 2
            elif y < 110:
                pix[y, x] = 3 if (x + y) % 17 else 4
            else:
                pix[y, x] = 2 if (x * 3 + y) % 11 else 1
    # twin suns
    for cx, cy, rad, col in ((70, 36, 10, 6), (96, 42, 6, 5)):
        for y in range(cy - rad, cy + rad):
            for x in range(cx - rad, cx + rad):
                if 0 <= x < 256 and 0 <= y < 192 and (x - cx) ** 2 + (y - cy) ** 2 <= rad * rad:
                    pix[y, x] = col
    # dunes
    for x in range(256):
        h = 118 + int(8 * math.sin(x * 0.04)) + int(4 * math.sin(x * 0.11))
        pix[h:150, x] = 4
        pix[h:h + 2, x] = 5
    # dunes first, then the sandworm rears out of them and stays rooted in the sand
    dune = []
    for x in range(256):
        h = 118 + int(8 * math.sin(x * 0.04)) + int(4 * math.sin(x * 0.11))
        dune.append(h)
        pix[h:150, x] = 4
        pix[h:h + 2, x] = 5
    # body climbs from the dune crest; the sand keeps the base
    for y in range(68, 140):
        half = 6 + (y - 68) // 5
        for x in range(128 - half, 128 + half):
            if 0 <= x < 256 and y <= dune[x] + 2:
                pix[y, x] = 9 if (y % 5 == 0) else 8
    # open maw on the raised head
    pix[74:92, 116:140] = 15
    pix[78:90, 120:136] = 13
    pix[82:88, 124:132] = 15
    # dune sand closes over the buried root
    for x in range(108, 149):
        h = dune[x]
        pix[h:150, x] = 4
        pix[h:h + 2, x] = 5
        # a little sand lip in front of the body
        if 118 <= x <= 138:
            pix[h - 1:h + 1, x] = 5
    # title word
    draw = Image.fromarray(pix, "L")
    # draw text with a simple block font via PIL default is small; stamp blocks
    img = draw
    pix = np.array(img)
    FONT = {
        "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
        "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
        "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
        "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
        "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
        "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
        "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01111"],
        "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
        "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
        "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
        "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
        "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
        "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
        "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
        "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
        "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
        "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
        "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
        "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
        "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
        "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
        "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
        "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
        "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
        "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
        "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
        " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    }
    def stamp(text, x, y, col):
        for i, ch in enumerate(text):
            glyph = FONT.get(ch, FONT[" "])
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit == "1" and 0 <= x + i * 6 + gx < 256 and 0 <= y + gy < 192:
                        pix[y + gy, x + i * 6 + gx] = col
    stamp(GAME["title"], 98, 6, 6)
    stamp(GAME["subtitle"], 76, 16, 5)
    stamp("PRESS A KEY", 94, 158, 7)
    stamp(GAME["credits"], 28, 172, 4)
    stamp(GAME["next_credit"], 40, 182, 5)
    # palette bytes RRRGGGBB
    raw = bytearray()
    for r, g, b in pal:
        raw.append(((int(r) >> 5) << 5) | ((int(g) >> 5) << 2) | (int(b) >> 6))
    return pix, bytes(raw)

def main():
    os.makedirs(ASSETS, exist_ok=True)
    save_l(f"{ASSETS}/walls/tile.png", wall_tile())
    save_l(f"{ASSETS}/walls/brick.png", wall_brick())
    save_l(f"{ASSETS}/walls/glass.png", wall_glass())
    save_l(f"{ASSETS}/walls/roots.png", wall_roots())
    save_l(f"{ASSETS}/walls/door.png", wall_door())
    for kind in ("ghoul", "matron"):
        for pose in ("walk", "attack", "dead"):
            save_l(f"{ASSETS}/things/{kind}_{pose}.png", creature(kind, pose))
    for kind in ("box", "vial", "key", "gun"):
        save_l(f"{ASSETS}/things/{kind}.png", item(kind))
    for name in ("blade", "pistol", "shotgun", "ripper", "mortar", "soul"):
        save_rgb(f"{ASSETS}/weapon/{name}_idle.png", weapon(name, False))
        save_rgb(f"{ASSETS}/weapon/{name}_fire.png", weapon(name, True))
    save_rgb(f"{ASSETS}/weapon/shotgun_pump.png", weapon("shotgun", pump=True))
    for name in ("blade", "bullet", "shell", "bomb", "soul"):
        save_rgb(f"{ASSETS}/icons/{name}.png", icon(name))
    save_rgb(f"{ASSETS}/hud.png", hud())
    save_rgb(f"{ASSETS}/frame_left.png", frame("left"))
    save_rgb(f"{ASSETS}/frame_right.png", frame("right"))
    save_1(f"{ASSETS}/digits.png", digits())
    save_rgb(f"{ASSETS}/moon.png", worm_strip())
    pix, pal = title_layer2()
    open(os.path.join(ROOT, "build", "title.l2"), "wb").write(pix.tobytes())
    open(os.path.join(ROOT, "build", "title.pal"), "wb").write(pal)
    # preview
    rgb = np.zeros((192, 256, 3), np.uint8)
    pal_rgb = []
    for b in pal:
        r = ((b >> 5) & 7) * 36
        g = ((b >> 2) & 7) * 36
        bl = (b & 3) * 85
        pal_rgb.append((r, g, bl))
    for y in range(192):
        for x in range(256):
            rgb[y, x] = pal_rgb[pix[y, x]]
    save_rgb(os.path.join(ROOT, "build", "title_preview.png"), rgb)
    print("art written", ASSETS)

if __name__ == "__main__":
    main()
