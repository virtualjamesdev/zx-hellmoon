"""Build SIETCH for the ZX Spectrum Next -> sietch.nex
The original Hellmoon 128 build is left untouched. This script reuses its engine
and swaps in the pictures and strings under sietch/."""
import json, os, sys, subprocess, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
SRC = os.path.join(REPO, "source")
BUILD = os.path.join(ROOT, "build")
GAME = json.load(open(os.path.join(ROOT, "game.json")))

def assemble(name, src):
    out = os.path.join(BUILD, name)
    cmd = ["pasmo", src, out + ".bin", out + ".sym"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(src + "\n" + r.stdout + r.stderr)
    sym = {}
    for line in open(out + ".sym"):
        parts = line.split()
        if len(parts) >= 3 and parts[1].upper() == "EQU":
            sym[parts[0]] = int(parts[2].rstrip("Hh"), 16)
    return open(out + ".bin", "rb").read(), sym

def nex(banks, pc, entry_bank):
    """banks: dict bank number -> 16384 bytes. Order in the file is 5,2,0,1,3,4,6,7,8.."""
    order = [5, 2, 0, 1, 3, 4, 6, 7] + list(range(8, 112))
    present = [b for b in order if b in banks]
    header = bytearray(512)
    header[0:4] = b"Next"
    header[4:8] = b"V1.2"
    header[8] = 0
    header[9] = len(present)
    header[10] = 0
    header[11] = 0
    header[12:14] = (0xBFFE).to_bytes(2, "little")
    header[14:16] = pc.to_bytes(2, "little")
    for b in present:
        header[18 + b] = 1
    header[134] = 0
    header[135:138] = bytes([0, 0, 0])
    header[139] = entry_bank
    blob = bytearray(header)
    for b in present:
        data = banks[b]
        assert len(data) == 16384, (b, len(data))
        blob += data
    return bytes(blob)

def main():
    os.makedirs(BUILD, exist_ok=True)
    subprocess.check_call([sys.executable, os.path.join(ROOT, "tools", "make_art.py")])

    sys.path[:0] = [os.path.join(SRC, "tools", "engine"), os.path.join(SRC, "tools", "zxprof"), os.path.join(SRC, "tools", "title")]
    import art
    art.ASSETS = os.path.join(ROOT, "assets")
    art.TEX = {k: art.grey(f"walls/{k}.png", 128, 32, 32) for k in ("tile", "brick", "glass", "roots", "door")}
    art.INK = dict(tile=7, brick=2, glass=6, roots=3, door=5)
    art.THING = {f"{k}_{p}": art._creature(f"{k}_{p}") for k in art.CREATURES for p in ("walk", "attack", "dead")}
    art.THING |= {k: art.grey(f"things/{k}.png", 128, 96, 12) for k in art.ITEMS}

    import sky
    real_open = sky.Image.open
    moon = os.path.join(ROOT, "assets", "moon.png")
    def open_moon(path, *a, **k):
        if str(path).endswith("moon.png"):
            path = moon
        return real_open(path, *a, **k)
    sky.Image.open = open_moon

    import content
    content.TEX, content.INK = art.TEX, art.INK
    content.MESSAGES = GAME["messages"]
    content.ENDINGS = dict(MSGDEAD=tuple(GAME["endings"]["dead"]), MSGWON=tuple(GAME["endings"]["won"]))
    content.STEPTEX = GAME["step_texture"]
    rooms = GAME["rooms"]
    tex = GAME["room_textures"]
    new_polys = []
    for name, fl, ce, oldtex, pts in content.POLYS:
        new = rooms.get(name, name)
        new_polys.append((new, fl, ce, tex.get(new, oldtex), pts))
    content.POLYS = new_polys
    content.EXIT = rooms.get(content.EXIT, content.EXIT)
    content.PILLARS = [(rooms.get(n, n), t, r) for n, t, r in content.PILLARS]
    content.OPEN = [tuple(rooms.get(x, x) if isinstance(x, str) else x for x in item) for item in content.OPEN]
    content.DOORS = [tuple(rooms.get(x, x) if isinstance(x, str) else x for x in item) for item in content.DOORS]
    # things keep their places; the layout stays the measured one

    import hellmoon
    s, m, y, org = hellmoon.machine(title=False)
    print("START", hex(y["START"]), "MAINLP", hex(y["MAINLP"]), "DRAWF", hex(y["DRAWF"]), "BK8", hex(y["BK8"]))

    boot, bsym = assemble("boot", os.path.join(ROOT, "src", "boot.asm"))
    hook, hsym = assemble("hook", os.path.join(ROOT, "src", "hook.asm"))
    if len(boot) > 0x2000 or len(hook) > 0x2000:
        raise SystemExit("boot or hook does not fit in 8K")
    bank16 = bytearray(16384)
    bank16[:len(boot)] = boot
    pal = open(os.path.join(BUILD, "title.pal"), "rb").read()
    poff = bsym["PALETTE"] - 0xC000
    bank16[poff:poff + 256] = pal
    bank16[0x2000:0x2000 + len(hook)] = hook

    # Patch the main loop tail so each finished picture is copied to Layer 2.
    # call DRAWF ; nextreg 57h, 33 ; call E000h ; ld a,(BK8+1) ; out (FDh),a ; jr MAINLP
    bank2 = bytearray(m.bank(2))
    draw = y["DRAWF"]
    # find call DRAWF inside the main loop
    loop = y["MAINLP"] - 0x8000
    window = bytes(bank2[loop:loop + 40])
    call = bytes([0xCD, draw & 255, draw >> 8])
    at = window.find(call)
    if at < 0:
        raise SystemExit("could not find the draw call in the main loop")
    patch_at = loop + at
    patch = bytes([
        0xCD, draw & 255, draw >> 8,
        0xED, 0x91, 0x57, 33,
        0xCD, 0x00, 0xE0,
        0xCD, 0x40, 0x5B,
        0x18, 0xDF,
        0x00, 0x00,
    ])
    # original tail after the call is 14 bytes, patch is 17, so the call itself is included
    if len(patch) != 17:
        raise SystemExit("patch length")
    bank2[patch_at:patch_at + 17] = patch

    banks = {}
    for n in range(8):
        banks[n] = bytes(m.bank(n))
    banks[2] = bytes(bank2)
    title = open(os.path.join(BUILD, "title.l2"), "rb").read()
    assert len(title) == 49152
    for i, n in enumerate((12, 13, 14)):
        banks[n] = title[i * 16384:(i + 1) * 16384]
    banks[16] = bytes(bank16)

    out = os.path.join(REPO, "sietch.nex")
    open(out, "wb").write(nex(banks, 0xC000, 16))
    shutil.copy(out, os.path.join(BUILD, "sietch.nex"))
    print("wrote", out, os.path.getsize(out))

if __name__ == "__main__":
    main()
