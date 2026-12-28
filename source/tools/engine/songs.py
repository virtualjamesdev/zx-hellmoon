"""Hellmoon's own music: instruments and scores.  Written for this game; tools/engine/music.py turns it into bytes for src/music.asm.
A score is a list of parts: (television frames per row, channel A, channel B, channel C).  A bar has 16 rows and ends with |, a row is one word:
  E2 a note with the first instrument of @first/second, e2 (small letter) the same note with the second one;   . the note goes on;   - silence
  drums are single letters (DRUMS);  =E1 sets the note that sounds below them.   A channel that is shorter than its part starts again.
Channel A: guitar.  B: second guitar, lead, bell.  C: drums and bass."""
import re
# ------------------------------------------------------------ instruments: what happens in each television frame
# T tone, N noise, TN both, X none; +k -k semitones above the note; pP this period; vV or vV*n volume, for n frames; nK period of the noise; w*n wait;
# buzz:S volume by envelope S with the pitch of the last tone; ~d detuned by d; [ ... ] again and again; . it stays as it is
INSTRUMENTS = {
    # guitar: a sawtooth from the envelope generator, chopped by a tone a fifth above it.  Like the two strings of a power chord in a distorted amplifier
    # this also produces the tone an octave below.  Both begin with a brighter frame, the plectrum.  A damped string is the sawtooth alone (chopped by a
    # tone of its own pitch it would be up to 17 dB quieter from one note to the next, depending on how the two happen to meet)
    'power': "T +0 buzz:8 +19 w*1 +7 .",
    'damp':  "T +0 buzz:8 +19 w*1 X w*2 T +0 v8 v0 .",
    'deep':  "T +0 buzz:8 -12 .",
    # second guitar, lead
    'stab':  "T +0 v13 +7 v12 +12 v11 [ +0 v11 +7 v11 +12 v10 ]",
    'lead':  "T -1 v12 +0 v13*3 v12*6 [ ~2 v11*2 ~0 v12*2 ~-2 v11*2 ~0 v11*2 ]",
    'solo':  "T +12 v11 +0 v13 v12*2 v11 [ ~1 v11*2 ~0 v11*2 ~-1 v10*2 ~0 v10*2 ]",
    'bell':  "T +12 v14 +0 v14 +19 v13 +0 v13 +12 v12 +0 v12*3 v11*5 v10*8 v9*8 v8*8 v7*8 v6*8 v5*8 v4*8 v3*8 v0 .",
    # drums; some of them go on as the bass
    'kick':  "TN n8 p380 v15 T p760 v15 p1200 v15 p1750 v14 p2300 v12 +0 v10*2 v9*4 v8*6 .",
    'snare': "TN n3 p420 v15 n5 p540 v15 p640 v14 N n4 v13 n5 v12 v11 v10 v8 v6 v4 v2 v0 .",
    'ghost': "N n4 v11 v9 v7 v4 v0 .",
    'hat':   "N n1 v10 v7 T +0 v8*3 v7*8 .",
    'crash': "TN n2 p420 v15 p800 v15 p1300 v15 N n3 v14*2 v13*3 v12*4 v11*5 v10*5 v9*6 v8*6 v7*6 v6*6 v5*6 v4*6 v3*6 v0 .",
    'tom1':  "TN n10 p300 v15 T p360 v15 p430 v14 p520 v13 p620 v11 p740 v9 v6 v0 .",
    'tom2':  "TN n10 p440 v15 T p530 v15 p640 v14 p770 v13 p920 v11 p1100 v9 v6 v0 .",
    'tom3':  "TN n12 p640 v15 T p780 v15 p950 v14 p1150 v13 p1400 v12 p1700 v10 v7 v0 .",
}
DRUMS = {'K': 'kick', 'S': 'snare', 's': 'ghost', 'H': 'hat', 'X': 'crash', '1': 'tom1', '2': 'tom2', '3': 'tom3'}
# ------------------------------------------------------------ tools for writing scores
def note(s): m = re.fullmatch(r'([A-Ga-g])(#|b)?(\d)', s); assert m, s; return 12 * int(m[3]) + 'C D EF G A B'.index(m[1].upper()) + {'#': 1, 'b': -1, None: 0}[m[2]] - 9          # A0 = 27.5 Hz = 0
def name(n, small=False): q = 'A A# B C C# D D# E F F# G G#'.split()[n % 12] + str((n + 9) // 12); return q.lower() if small else q
def up(s, k): return re.sub(r'(?<![\w@/])([A-Ga-g][#b]?\d)', lambda m: name(note(m[1]) + k, m[1][0].islower()), s)
def bars(s): return [b.strip() + ' | ' for b in s.split('|') if b.strip()]
def J(*parts): return ''.join(p if isinstance(p, str) else ''.join(p) for p in parts)
G = "@power/damp "; REST = "- . . . . . . . . . . . . . . . | "
# ------------------------------------------------------------ the theme of the bell-ringer: chorus of the level's song, and of the title.  E minor, with F and the chord on B
def drive(roots): return [' '.join([f"{r} . {r.lower()} {r.lower()}"] * 4) + ' | ' for r in roots.split()]
THEME = bars("""B4 . . . . . E5 . D5 . . . B4 . . . | C5 . . . . . E5 . D5 . . . C5 . . . | A4 . . . . . D5 . C5 . . . A4 . . . | B4 . . . . . . . D#5 . . . F#5 . . . |
                G5 . . . . . F#5 . E5 . . . B4 . . . | C5 . . . . . E5 . G5 . . . E5 . . . | F5 . . . . . E5 . C5 . . . A4 . . . | B4 . . . D#5 . . . F#5 . . . A5 . . . """)
THEME_GUITAR = drive("E2 C3 D3 B2 E2 C3 F2 B2"); THEME_BASS = "E1 C2 D2 B1 E1 C2 F1 B1".split()
def beat(roots, fill): return [f"={b} " + ("K . H K S . H K K . H K S . H K | " if i % 4 < 3 else fill) for i, b in enumerate(roots)]
def crash(l): return [l[0].replace('K', 'X', 1)] + l[1:]
THEME_DRUMS = beat(THEME_BASS, "K . H K S . H K K . K . S . S S | ")
# ------------------------------------------------------------ the song of the level: 150 beats a minute
GAUNTLET = bars("e2 . e2 e2 e2 . e2 e2 F2 . . e2 G2 . . . | e2 . e2 e2 e2 . e2 e2 Bb2 . . e2 A2 . G2 . | e2 . e2 e2 e2 . e2 e2 F2 . . e2 G2 . . . | D3 . . C3 . . Bb2 . A2 . G2 . F2 . . .")
G_STABS = bars("- . . . . . . . F3 . . - G3 . . . | - . . . . . . . Bb3 . . - A3 . G3 . | - . . . . . . . F3 . . - G3 . . . | D4 . . C4 . . Bb3 . A3 . G3 . F3 . . .")
G_LEAD = bars("E5 . . . . . B4 . F5 . . . G5 . . . | . . . . E5 . . . Bb5 . . . A5 . G5 . | E5 . . . . . B4 . F5 . . . G5 . . . | D6 . . C6 . . Bb5 . A5 . G5 . F5 . . .")
G_DRUMS = bars("=E1 K . H K S . H K =F1 K . H =E1 K S . H . | =E1 K . H K S . H K =Bb1 K . H =E1 K S . S . | =E1 K . H K S . H K =F1 K . H =E1 K S . H . | =D2 K . . =C2 K . . =Bb1 K . S . S . K S S S")
G_COUNT = bars("- . . . H . . . H . . . H . . . | H . . . H . . . H . . . H . . . | H . . . H . . . H . H . H . H . | K . . K . . K . S . S . 1 1 2 3")
STOMP = bars("E2 . - E2 . - G2 . F#2 . F2 . - . . . | E2 . - E2 . - Bb2 . A2 . G2 . - . . . | E2 . - E2 . - G2 . F#2 . F2 . - . . . | E2 . - E2 . - D3 . C3 . B2 . - . . .")
S_ANSWER = bars("- . . . . . . . . . . . B4 D5 E5 G5 | - . . . . . . . . . . . A5 G5 E5 D5 | - . . . . . . . . . . . B4 D5 E5 G5 | - . . . . . . . . . . . B5 A5 F#5 D#5")
S_DRUMS = bars("=E1 K . H K S . K . K . K . S . H H | =E1 K . H K S . K . K . K . S . s s | =E1 K . H K S . K . K . K . S . H H | =E1 K . H K S . K . K . K . S S S S")
SPIDER = bars("e2 e2 F2 . e2 e2 G2 . e2 e2 G#2 . G2 . F2 . | e2 e2 F2 . e2 e2 G2 . e2 e2 Bb2 . A2 . F2 . | g2 g2 G#2 . g2 g2 Bb2 . g2 g2 B2 . Bb2 . G#2 . | a2 a2 Bb2 . a2 a2 C3 . b2 b2 b2 b2 B2 . . .")
P_LEAD = bars("- . F4 . - . G4 . - . G#4 . G4 . F4 . | - . F4 . - . G4 . - . Bb4 . A4 . F4 . | - . G#4 . - . Bb4 . - . B4 . Bb4 . G#4 . | - . Bb4 . - . C5 . D#5 . F#5 . B5 . . .")
P_DRUMS = bars("=E1 K . S . K K S . K . S . K . S . | =E1 K . S . K K S . K . S . K . S . | =G1 K . S . K K S . K . S . K . S . | =A1 K . S . K . S . S S S S S S S S")
PIT = bars("@deep/damp E2 . . . . . . . @power/damp e2 . e2 e2 F2 . . . | @deep/damp E2 . . . . . . . @power/damp Bb2 . . . A2 . . . | @deep/damp E2 . . . . . . . @power/damp e2 . e2 e2 F2 . . . | @power/damp G2 . . . F#2 . . . F2 . . . Bb1 . . .")
PIT_BELL = bars("E5 . . . . . . . Bb4 . . . . . . . | E5 . . . . . . . . . . . . . . . | F5 . . . . . . . B4 . . . . . . . | Bb4 . . . . . . . . . . . . . . .")
PIT_DRUMS = bars("=E1 X . . . . . . . S . . . K . . . | K . . . . . K K S . . . K . . . | K . . . . . . . S . . . K . . . | K . . . K . . . S . . . 1 2 3 3 | X . . . . . . . S . K K K . . . | K . . . . . K K S . . . K . . . | K . . . . . . . S . K K K . . . | K . K . K . K . S S S S 1 1 2 3")
def run(a, b, c, d): return ' '.join([a, b, c] * 4 + d.split()) + ' | '
SOLO = [run('E5', 'B4', 'G4', 'E5 G5 B5 G5'), run('E5', 'B4', 'G4', 'B4 E5 G5 B5'), "E5 D5 C5 B4 D5 C5 B4 A4 C5 B4 A4 G4 B4 C5 D5 E5 | ", "F#5 E5 D5 C5 E5 D5 C5 B4 D5 C5 B4 A4 D5 E5 F#5 A5 | ",
        run('G5', 'E5', 'B4', 'E5 G5 B5 E6'), run('G5', 'D5', 'B4', 'D5 G5 B5 D6'), run('A5', 'F5', 'C5', 'F5 A5 C6 F6'), "F#6 . . D#6 . . B5 . A5 . F#5 . D#5 . . . | "]
SOLO_GUITAR = drive("E2 E2 C3 D3 E2 G2 F2 B2"); SOLO_DRUMS = beat("E1 E1 C2 D2 E1 G1 F1 B1".split(), "K . H K S . H K K . K K S S S S | ")
LEVEL = [(5, J(G, GAUNTLET), None, J(G_COUNT)), '*',
    (5, J(G, GAUNTLET * 2), J("@stab ", G_STABS, "@lead ", G_LEAD), J(crash(G_DRUMS), G_DRUMS)),
    (5, J(G, [up(b, 5) for b in GAUNTLET[:2]], GAUNTLET[2:]), J("@stab ", [up(b, 5) for b in G_STABS[:2]], G_STABS[2:]), J(crash([up(G_DRUMS[0], 5)]), up(G_DRUMS[1], 5), G_DRUMS[2:])),
    (5, J(G, STOMP * 2), J(REST * 4, "@solo ", S_ANSWER), J(crash(S_DRUMS), S_DRUMS)),
    (5, J(G, SPIDER), J("@solo ", P_LEAD), J(P_DRUMS)),
    (5, J(G, THEME_GUITAR), J("@lead ", THEME), J(crash(THEME_DRUMS))),
    (5, J(G, GAUNTLET), J("@stab ", G_STABS), J(crash(G_DRUMS))),
    (5, J(PIT * 2), J("@bell ", PIT_BELL * 2), J(PIT_DRUMS)),
    (5, J(G, SOLO_GUITAR), J("@solo ", SOLO), J(crash(SOLO_DRUMS))),
    (5, J(G, THEME_GUITAR), J("@lead ", THEME), J(crash(THEME_DRUMS)))]
# ------------------------------------------------------------ the title: slower and heavier, 125 beats a minute, 24 bars = 46 s, as long as the title waits for a player
OMEN = bars("E2 . . . . . . . . . . . F2 . . . | E2 . . . . . . . . . . . Bb2 . A2 . | E2 . . . . . . . . . . . F2 . . . | G2 . . . . . F#2 . F2 . . . B1 . . .")
OMEN_BELL = bars("E5 . . . . . . . . . . . . . . . | Bb4 . . . . . . . . . . . . . . . | E5 . . . . . . . . . . . . . . . | F5 . . . . . . . B4 . . . . . . .")
OMEN_DRUMS = bars("=E1 X . . . . . . . K . . . K . . . | K . . . . . . . S . . . K . K . | K . . . . . . . K . . . K . . . | K . . . . . K . S . . . 1 1 2 3")
MARCH = bars("E2 . e2 . e2 e2 G2 . . . F#2 . F2 . . . | E2 . e2 . e2 e2 Bb2 . . . A2 . G2 . . . | E2 . e2 . e2 e2 G2 . . . F#2 . F2 . . . | C3 . . . B2 . . . A2 . G2 . F#2 . D#2 .")
MARCH_STABS = bars("- . . . . . G3 . . . F#3 . F3 . . . | - . . . . . Bb3 . . . A3 . G3 . . . | - . . . . . G3 . . . F#3 . F3 . . . | C4 . . . B3 . . . A3 . G3 . F#3 . D#3 .")
MARCH_LEAD = bars("E5 . . . . . G5 . . . F#5 . F5 . . . | E5 . . . B4 . Bb5 . . . A5 . G5 . . . | E5 . . . . . G5 . . . F#5 . F5 . . . | C6 . . . B5 . . . A5 . G5 . F#5 . D#5 .")
MARCH_DRUMS = bars("=E1 K . H . S . K . H . K . S . H . | =E1 K . H . S . K . H . K . S . H K | =E1 K . H . S . K . H . K . S . H . | =C2 K . H . =B1 S . K K =A1 K . K . S . S S")
FAREWELL = bars("C3 . c3 c3 C3 . c3 c3 D3 . d3 d3 D3 . d3 d3 | E3 . e3 e3 E3 . e3 e3 E3 . e3 e3 D3 . d3 d3 | C3 . c3 c3 C3 . c3 c3 B2 . b2 b2 B2 . b2 b2 | @deep/damp E2 . . . . . . . . . . . . . . .")
FAREWELL_LEAD = bars("G5 . . . . . . . A5 . . . . . . . | B5 . . . . . . . G5 . . . F#5 . . . | E5 . . . G5 . . . F#5 . . . D#5 . . . | @bell E5 . . . . . . . . . . . . . . .")
FAREWELL_DRUMS = bars("=C2 X . H K S . H K =D2 K . H K S . H K | =E2 K . H K S . H K K . H K =D2 S . H K | =C2 K . H K S . H K =B1 K . K K S S S S | =E1 X . . . . . . . . . . . . . . .")
TITLE = ['*', (6, J("@deep/damp ", OMEN), J("@bell ", OMEN_BELL), J(OMEN_DRUMS)), (6, J(G, MARCH * 2), J("@stab ", MARCH_STABS, "@lead ", MARCH_LEAD), J(crash(MARCH_DRUMS), MARCH_DRUMS)),
         (6, J(G, THEME_GUITAR), J("@lead ", THEME), J(crash(THEME_DRUMS))), (6, J(G, FAREWELL), J("@lead ", FAREWELL_LEAD), J(FAREWELL_DRUMS))]
# ------------------------------------------------------------ the ends
DEATH = [(7, "@deep/damp G2 . . . F#2 . . . F2 . . . . . . . | E2 . . . . . . . . . . . . . . . | - . . . . . . . . . . . . . . . |", "@bell E5 . . . D#5 . . . D5 . . . . . . . | Bb4 . . . . . . . E4 . . . . . . . | . . . . . . . . . . . . . . . . |",
          "=G1 X . . . 1 . 2 . 3 . . . . . . . | =E1 X . . . . . . . . . . . . . . . | . . . . . . . . . . . . . . . . |"), '*', (7, REST, REST, REST)]
VICTORY = [(5, J(G, "E2 . e2 e2 G2 . . . A2 . a2 a2 C3 . . . | D3 . d3 d3 D3 . d3 d3 D3 . d3 d3 D3 D3 D3 D3 | E3 . . . . . . . . . . . . . . . | . . . . . . . . . . . . . . . . |"),
            "@lead B4 . . . D5 . . . E5 . . . G5 . . . | A5 . . . . . F#5 . A5 . . . F#5 . A5 . | G#5 . . . . . . . . . . . . . . . | @bell E5 . . . . . . . . . . . . . . . |",
            "=E1 X . H K =G1 S . H K =A1 K . H K =C2 S . H K | =D2 K . H K S . H K K . K K S S S S | =E2 X . . . . . . . . . . . . . . . | . . . . . . . . . . . . . . . . |"), '*', (5, REST, REST, REST)]
SILENCE = ['*', (10, REST, REST, REST)]
SONGS = [SILENCE, LEVEL, SILENCE, DEATH, VICTORY, TITLE]                   # by number: the title is the last one, its own bars lie elsewhere
