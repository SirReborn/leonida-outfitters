"""draw.py: our lens designs as eye pictures in the layout of the game's: 512 x 512, iris round the middle, eye white and lid edge outside, alpha = the dome over the iris.
Everything is drawn from numbers. v = draw:<number in contacts-1> (the nine of 12-25, unchanged) or draw:new (round 2: NEW below). python -I draw.py <out folder> <list.tsv>"""
import os, sys, types, colorsys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import lenslib as Z
C = Z.H + '../contacts-1/'; N = 512; SS = 2; IRIS = 104.; EDGE = 102.      # iris radius in the picture; radius where the game's dome ends
def designs():
    m = types.ModuleType('l'); exec(open(C + 'lenses.py', encoding='utf-8').read(), m.__dict__); return m.L
_E = []
def engine():
    "draw_eyes.py on our square instead of its eye opening: only its patterns and lens_layer are used"
    if _E: return _E[0]
    t = open(C + 'draw_eyes.py', encoding='utf-8').read()
    for a, b in (('W,H,SS=720,406,2', f'W,H,SS={N},{N},{SS}'), ('XR=2.3\n', f'XR={N / 2 / IRIS!r}\n'), ('Y=Y-0.03\n', '\n')): assert t.count(a) == 1, a; t = t.replace(a, b)
    m = types.ModuleType('d'); m.__file__ = C + 'draw_eyes.py'; exec(compile(t, 'draw_eyes', 'exec'), m.__dict__); _E.append(m); return m
def base(D):
    "own eye white: tones by distance as measured on the game's brown eye, clouds and veins our own"
    r = D.R * IRIS; n = D.samp(D.field(21, 512, 64, 14, 6), D.T, r / 380); at = [0, 104, 112, 122, 135, 160, 190, 210, 225, 245, 370]
    tone = [(118, 124, 126), (118, 124, 126), (146, 146, 144), (164, 156, 149), (173, 160, 150), (177, 161, 150), (176, 151, 140), (169, 131, 119), (155, 107, 98), (146, 99, 94), (143, 97, 97)]
    c = np.stack([np.interp(r + 5 * n, at, [t[k] / 255 for t in tone]) for k in range(3)], -1) ** 2.2
    for seed, st, sr, wide, a in ((31, 9, 5, .05, .42), (47, 5, 3, .035, .30)):
        v = np.abs(D.samp(D.field(seed, 512, 64, st, sr), D.T + .35 * np.sin(3 * D.R + seed) / np.maximum(D.R, 1), r / 260)); m = D.sm(.1, .9, D.samp(D.field(seed + 1, 512, 64, 40, 9), D.T, r / 260))
        c = D.mix(c, D.hx('#a4483f') * np.ones(3), a * (1 - D.sm(0, wide, v)) * m * D.sm(130, 165, r) * (1 - D.sm(215, 235, r)))
    return c * (1 + .025 * n)[..., None]
def dome():
    y, x = np.mgrid[:N * 4, :N * 4]; r = np.hypot((x + .5) / 4 - N / 2, (y + .5) / 4 - N / 2); a = np.sqrt(np.clip(1 - (r / (EDGE + 1.5)) ** 2, 0, 1))
    a = a.reshape(N, 4, N, 4).mean((1, 3)); k = np.exp(-np.arange(-8, 9) ** 2 / (2 * 2.4 ** 2)); k /= k.sum()
    for ax in (0, 1): a = np.apply_along_axis(lambda m: np.convolve(m, k, 'same'), ax, a)
    return (np.clip(a / a.max(), 0, 1) * 255 + .5).astype('u1')
# ---- round 2. ramp: color by distance from the middle (iris edge = 1); fib: how strong the fibres are; ring: color, width, softness; pupil: round radius | slit | flat | None; over: extra drawing
def iris(ramp, fib=.75, ring=None, rw=.14, rs=.05, pupil=.33, pa=1., ps=.012, over=None, eyewhite=None, warp=.03): return dict(ramp=ramp, fib=fib, ring=ring, rw=rw, rs=rs, pupil=pupil, pa=pa, ps=ps, over=over, eyewhite=eyewhite, warp=warp)
W = '#efefeb'; K = '#050505'
def rings(D, c, e):      # even black and white circles
    return D.mix(c, np.ones(3) * .002, e * D.sm(-.16, .16, np.sin((D.R - .33) * 2 * np.pi / .27)) * D.sm(.3, .33, D.R))
def rays(D, c, e):       # long thin black spikes from the pupil outward, uneven
    a = D.samp(D.field(505, 1024, 8, 5, 3), D.T, D.R * 0 + .5); k = np.abs(np.sin(D.T * 11 + .5 * a)); L = .52 + .30 * D.samp(D.field(506, 1024, 8, 14, 3), D.T, D.R * 0 + .5).clip(-.6, 1)
    w = np.clip((L - D.R) / np.maximum(L - .3, .05), 0, 1); return D.mix(c, np.ones(3) * .001, e * D.sm(-.06, .06, w - k * .95) * (D.R < L))
def cracks(D, c, e):
    m = np.zeros_like(D.R); g = np.random.default_rng(8)
    for i in range(11):
        t = i * 2 * np.pi / 11 + g.uniform(-.2, .2); j = D.samp(D.field(600 + i, 64, 256, 1, 7), D.T * 0, D.R) * .09; d = np.abs((D.T - t - j + np.pi) % (2 * np.pi) - np.pi) * D.R; m = np.maximum(m, (1 - D.sm(.010, .028, d)) * D.sm(.3, .36, D.R))
        r = g.uniform(.5, .85); q = np.abs((D.T - t - .28 + np.pi) % (2 * np.pi) - np.pi); m = np.maximum(m, (1 - D.sm(.008, .022, np.abs(D.R - r - (D.T - t) % (2 * np.pi) * g.uniform(-.25, .25)))) * (q < .28))
    return D.mix(c, np.ones(3) * .003, e * m)
def stars(D, c, e):
    n = D.samp(D.field(71, 512, 96, 30, 12), D.T + D.R * 1.6, D.R); c = D.mix(c, D.hx('#8a2fb8') * np.ones(3), e * .75 * D.sm(.2, 1.7, n)); n = D.samp(D.field(72, 512, 96, 26, 10), D.T + D.R * 1.6, D.R); c = D.mix(c, D.hx('#1f8fc4') * np.ones(3), e * .7 * D.sm(.3, 1.8, n)); g = np.random.default_rng(4)
    for i in range(80):
        r, t = np.sqrt(g.uniform(.15, .95)), g.uniform(0, 2 * np.pi); s = g.choice([.011, .015, .024], p=[.55, .33, .12]); c = D.mix(c, np.ones(3) * .95, e * np.exp(-((D.X - r * np.cos(t)) ** 2 + (D.Y - r * np.sin(t)) ** 2) / s ** 2))
    return c
def wheel(D, c, e):
    h = (D.T / (2 * np.pi) + .02 * D.N1) % 1; x = np.stack([np.interp(h, np.linspace(0, 1, 25), [colorsys.hsv_to_rgb(i / 24, .88, .95)[k] ** 2.2 for i in range(25)]) for k in range(3)], -1); return D.mix(c, x * (.55 + .8 * D.F2)[..., None], e)
def half(D, c, e): return D.mix(c, np.ones(3) * .004, e * D.sm(-.012, .012, D.X))
def checker(D, c, e):
    a = np.sin(D.T * 8); r = np.sin((D.R - .33) / .235 * np.pi); return D.mix(c, np.ones(3) * .002, e * D.sm(-.10, .10, a * r))
def scales(D, c, e):      # reptile: small net of darker cells, light flecks round the slit
    a = D.T * 13 / np.pi; q = np.abs(np.sin(np.pi * (a + D.R * 7)) * np.sin(np.pi * (a - D.R * 7))); return D.mix(c, D.hx('#0c1606') * np.ones(3), e * .62 * (1 - D.sm(.05, .30, q)) * D.sm(.25, .5, D.R))
def cross(D, c, e):       # aiming mark
    m = np.minimum(np.abs(D.X), np.abs(D.Y)); k = np.maximum((1 - D.sm(.030, .045, m)) * D.sm(.16, .18, D.R), 1 - D.sm(.035, .05, np.abs(D.R - .60))); return D.mix(c, D.hx('#ff2416') * np.ones(3), e * np.maximum(k, 1 - D.sm(.07, .085, D.R)))
def splash(D, c, e):      # paint on white: thick drops of red
    n = D.samp(D.field(91, 512, 96, 15, 9), D.T, D.R); return D.mix(c, D.hx('#a80c10') * np.ones(3), e * D.sm(.35, .5, n + .55 * (D.R - .55)))
NEW = {
 'white_out':   iris([(0, W), (1, W)], .10, '#8f8f8b', .05, .02, .20, .82, .05),
 'white_mesh':  'mesh',
 # ringed and two-tone colors
 'cinnamon_black_ring': iris([(0, '#c07a3a'), (.45, '#b06a30'), (.9, '#8a4a20')], .8, '#0b0503', .20, .08),
 'wolf_gold_ring':      iris([(0, '#ffd45a'), (.5, '#f0ae28'), (.9, '#b8720f')], .85, '#080401', .19, .07),
 'emerald_black_ring':  iris([(0, '#8fdc7a'), (.45, '#2fae5e'), (.9, '#137a44')], .8, '#020a05', .19, .07),
 'husky_blue_ring':     iris([(0, '#eaf6fb'), (.5, '#b9ddf0'), (.9, '#7fb4d6')], .65, '#0a1420', .16, .07),
 'aqua_blue_edge':      iris([(0, '#a6f0de'), (.48, '#4fd2c4'), (.72, '#1f7fd0'), (1, '#123a9a')], .7, '#081a50', .08, .06),
 'silver_black_ring':   iris([(0, '#f2f4f5'), (.5, '#cfd5d9'), (.9, '#99a2a9')], .65, '#060708', .20, .07),
 'violet_blue_fade':    iris([(0, '#e29af0'), (.42, '#b45be0'), (.72, '#5a3ad8'), (1, '#1f2f9c')], .7, '#0c1040', .08, .06),
 'grape_black_ring':    iris([(0, '#c78bff'), (.5, '#8a3fe0'), (.9, '#5a1fa8')], .75, '#07020c', .20, .07),
 'burning_ember':       iris([(0, '#ffe070'), (.42, '#ffb52a'), (.62, '#f0560f'), (.85, '#a81208'), (1, '#3a0403')], .9, None, warp=.07),
 'scarlet_black_edge':  iris([(0, '#ff5a3a'), (.42, '#d8160f'), (.62, '#7a0806'), (.85, '#160202'), (1, '#050101')], .8, None, warp=.05),
 # unique
 'red_cat_slit':     iris([(0, '#ff7a3a'), (.35, '#ee2a18'), (.9, '#8c0a0a')], .9, '#080101', .12, .04, 'slit'),
 'ice_cat_slit':     iris([(0, '#f2fbff'), (.4, '#bfe6f6'), (.9, '#5fa6cc')], .75, '#06121c', .12, .04, 'slit'),
 'violet_cat_slit':  iris([(0, '#e8a8ff'), (.4, '#a94fea'), (.9, '#4f1a92')], .85, '#0a0210', .12, .04, 'slit'),
 'green_lizard':     iris([(0, '#e8ee6a'), (.35, '#b6d23a'), (.75, '#4f8f22'), (1, '#1f4a12')], .7, '#040a02', .10, .04, 'slit', over=scales),
 'amber_goat':       iris([(0, '#f0cf7a'), (.5, '#d6a23c'), (.95, '#8a5a18')], .8, '#120a02', .10, .05, 'flat'),
 'black_sun_rays':   iris([(0, '#ffe25a'), (.6, '#ffc41e'), (.95, '#e08a0c')], .5, K, .13, .03, .33, over=rays),
 'black_white_ring': iris([(0, '#060606'), (.70, '#060606'), (.715, W), (.86, W), (.875, '#060606'), (1, '#060606')], .05, None, pupil=None, warp=0),
 'white_red_ring':   iris([(0, W), (1, W)], .10, '#b80d12', .19, .02),
 'black_red_core':   iris([(0, '#ff6a3a'), (.36, '#f0200f'), (.50, '#7a0604'), (.66, '#0a0202'), (1, '#040101')], .8, None, pupil=.20, warp=.04),
 'bullseye_rings':   iris([(0, W), (1, W)], .0, K, .05, .02, .2, over=rings),
 'checkered_flag':   iris([(0, W), (1, W)], .0, K, .06, .02, over=checker),
 'cracked_glass':    iris([(0, W), (.8, '#dfe6e6'), (1, '#b9c4c6')], .12, '#1a1c1d', .07, .03, over=cracks),
 'starry_galaxy':    iris([(0, '#2a1452'), (.6, '#141040'), (1, '#070718')], .25, '#040410', .08, .06, over=stars),
 'rainbow_wheel':    iris([(0, W), (1, W)], .0, K, .10, .03, over=wheel),
 'half_red_black':   iris([(0, '#e8201a'), (1, '#a80c0c')], .5, K, .09, .03, over=half),
 'blood_splash':     iris([(0, W), (1, W)], .10, K, .07, .03, over=splash),
 'red_crosshair':    iris([(0, '#101010'), (1, '#060606')], .1, None, pupil=None, over=cross),
 'pinpoint_gray':    iris([(0, '#c2c8c2'), (.6, '#a3aba4'), (1, '#6d756f')], .45, '#3c423e', .10, .07, .10),
 'black_eye_red':    iris([(0, '#ff5530'), (.45, '#e01a10'), (.95, '#8a0808')], .8, None, eyewhite='#050404'),
 'black_eye_gold':   iris([(0, '#ffe88a'), (.45, '#ffc52a'), (.95, '#c07a0c')], .8, None, eyewhite='#050404'),
 'red_eye_black':    iris([(0, '#0a0404'), (1, '#040202')], .3, None, pupil=None, eyewhite='#a10d0d'),
}
def mine(D, key):
    d = NEW[key]; O = np.ones(3); c = base(D); R = D.R; e = 1 - D.sm(1.0, 1.05, R)
    if d == 'mesh':      # as before, with a small round hole; the own pupil shows in it, softly
        g = .115; u = np.abs((D.X / g) % 1 - .5); v = np.abs((D.Y / g) % 1 - .5); dots = 1 - D.sm(.40, .46, np.maximum(u, v)); i = D.base_iris('brown'); i = D.mix(i, np.zeros(3) + .009, 1 - D.sm(.33, .36, R)); c = D.mix(c, i, 1 - D.sm(.955, 1.045, R))
        c = D.mix(c, D.hx('#efefeb') * O, (.90 * dots + .10) * e); return D.mix(c, D.hx('#141210') * O, .84 * (1 - D.sm(.15, .26, R)))
    if d['eyewhite']:
        r = R * IRIS; t = D.hx(d['eyewhite']) * O * (1 + .10 * D.samp(D.field(21, 512, 64, 14, 6), D.T, r / 380))[..., None]; c = t * (1 - .35 * D.sm(1.6, 2.4, R))[..., None]
    x = D.ramp(d['ramp'], np.clip(R + d['warp'] * D.N2, 0, 1)) * (1 + d['fib'] * 1.5 * (D.F2 - .52) + .04 * D.FINE * (d['fib'] > .3))[..., None]; c = D.mix(c, np.clip(x, 0, 1), e)
    if d['over']: c = d['over'](D, c, e)
    if d['ring']: c = D.mix(c, D.hx(d['ring']) * O, e * D.sm(1.03 - d['rw'] - d['rs'], 1.03 - d['rw'] + d['rs'], R + (.012 * D.N2 if d['rs'] > .04 else 0)))
    p = d['pupil']; s = d['ps']
    if p == 'slit': hw = .15 * np.clip(1 - (np.abs(D.Y) / .86) ** 2, 0, 1); m = D.sm(-.012, .012, hw - np.abs(D.X))
    elif p == 'flat': q = np.maximum(np.abs(D.X) - .42, 0); m = 1 - D.sm(.15, .175, np.hypot(q, D.Y))
    elif p: m = 1 - D.sm(p - s, p + s, R + .002 * D.N1)
    else: m = 0 * R
    return D.mix(c, O * .004, m * d['pa'])
def eye(D, l, kind='brown'):
    c = base(D); p = D.PUP[kind]; pj = p + .006 * D.N1; iris = D.base_iris(kind); iris = D.mix(iris, np.zeros(3) + .009, 1 - D.sm(-.012, .012, D.R - pj)); c = D.mix(c, iris, 1 - D.sm(.955, 1.045, D.R))
    if l['kind'] == 'soft': l = dict(l, ga=l.get('ga', .75) * .45)      # the light at the bottom only weakly: the game's own eye light may add it
    return D.mix(D.lens_layer(c, l, p), c, D.sm(1.06, 1.09, D.R) * (l['kind'] != 'full'))      # nothing of a lens outside the iris (the slit leaves a hairline there)
def picture(d):
    "512 x 512 x 3 bytes"
    D = engine(); c = mine(D, d['key']) if d['v'] == 'draw:new' else eye(D, designs()[int(d['v'].split(':')[1]) - 1])
    c = np.clip(c, 0, 1).reshape(N, SS, N, SS, 3).mean((1, 3)); return (np.clip(c, 0, 1) ** (1 / 2.2) * 255 + .5).astype('u1')
def main(out, lst):
    os.makedirs(out, exist_ok=True); a = dome(); L = [d for d in Z.read(lst) if d['route'] == 'picture']
    for d in L: Image.fromarray(np.dstack([picture(d), a])).save(f'{out}/{Z.picture(d["key"])}.png')
    print(len(L), 'pictures drawn')
if __name__ == '__main__': main(*sys.argv[1:])
