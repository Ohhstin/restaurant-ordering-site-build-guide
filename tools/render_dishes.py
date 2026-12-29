"""Renders the OLMO menu: one plate, one light, camera straight down, transparent background.
usage: python tools/render_dishes.py <dish> <size> <samples> <outdir>
dishes: burrata margherita tagliatelle risotto beet torta (the site uses size 1100, samples 56)
needs Python 3.13 and: pip install bpy==5.1.2
Also writes <dish>.json with the exact image position of each ingredient."""
import bpy, sys, json, math, random
import numpy as np
from mathutils import Vector, Euler, Matrix

DISH, SIZE, SPP, OUT = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
random.seed(7); rng = np.random.default_rng(7)
VIEW = 2.08                                   # world units across the image
marks = {}
def mark(name, x, y): marks[name] = [round(.5 + x / VIEW, 4), round(.5 - y / VIEW, 4)]

# ---------- numpy noise ----------
def _h(ix, iy, iz):
    n = (ix * 374761393 + iy * 668265263 + iz * 2147483647 % 1000003 * 91) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0
def noise(x, y, z=0.0):
    x, y = np.asarray(x, float) + 100, np.asarray(y, float) + 100
    z = np.broadcast_to(np.asarray(z, float) + 100, x.shape)
    ix, iy, iz = (np.floor(a).astype(np.int64) for a in (x, y, z))
    f = lambda t: t * t * t * (t * (t * 6 - 15) + 10)
    u, v, w = f(x - ix), f(y - iy), f(z - iz)
    r = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                r = r + _h(ix + a, iy + b, iz + c) * (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w)
    return r
def fbm(x, y, z=0.0, o=4):
    s = 0; a = .5; t = 0
    for i in range(o):
        s = s + a * noise(x * 2 ** i, y * 2 ** i, np.asarray(z) + i * 7.3); t += a; a *= .5
    return s / t
def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def wobble(th, seed=0.):
    s1, s2, s3, s4 = (seed * 2.7 + 1, seed * 4.1 + 2, seed * 1.3 + .5, seed * 5.9)
    return .45 * np.sin(th + s1) + .5 * np.sin(2 * th + s2) + .38 * np.sin(3 * th + s3) + .16 * np.sin(5 * th + s4)
def hexc(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def mix(a, b, t):
    t = np.asarray(t)[..., None]; return a * (1 - t) + b * t

# ---------- scene ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'
S.cycles.samples = SPP; S.cycles.use_denoising = True; S.cycles.denoiser = 'OPENIMAGEDENOISE'
S.cycles.max_bounces = 6; S.render.film_transparent = True
S.render.resolution_x = S.render.resolution_y = SIZE
S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'
S.view_settings.view_transform = 'AgX'
try: S.view_settings.look = 'AgX - Medium High Contrast'
except Exception as e: print(e)
S.view_settings.exposure = .35
w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (.75, .85, 1, 1)
w.node_tree.nodes['Background'].inputs[1].default_value = .22
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = VIEW
co = bpy.data.objects.new('c', cam); co.location = (0, 0, 6); S.collection.objects.link(co); S.camera = co
def light(loc, size, power, col):
    l = bpy.data.lights.new('l', 'AREA'); l.size = size; l.energy = power; l.color = col
    o = bpy.data.objects.new('l', l); o.location = loc
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    S.collection.objects.link(o)
light((-2.7, 2.5, 2.5), 1.5, 185, (1, .94, .84))       # key: window, upper left
light((2.8, -1.8, 1.7), 2.4, 34, (.86, .93, 1))        # fill

def mat(name, rough=.5, sss=0, sssr=(.2, .1, .05), bump=0, bscale=60, coat=0, color=None, trans=0, spec=.5, sheen=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; p = nt.nodes['Principled BSDF']
    if color is None:
        a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = 'Col'
        nt.links.new(a.outputs['Color'], p.inputs['Base Color'])
    else: p.inputs['Base Color'].default_value = (*hexc(color), 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Specular IOR Level'].default_value = spec
    p.inputs['Subsurface Weight'].default_value = sss
    p.inputs['Subsurface Radius'].default_value = sssr; p.inputs['Subsurface Scale'].default_value = .12
    p.inputs['Coat Weight'].default_value = coat; p.inputs['Coat Roughness'].default_value = .08
    p.inputs['Transmission Weight'].default_value = trans
    if bump:
        t = nt.nodes.new('ShaderNodeTexCoord'); n = nt.nodes.new('ShaderNodeTexNoise'); b = nt.nodes.new('ShaderNodeBump')
        n.inputs['Scale'].default_value = bscale; n.inputs['Detail'].default_value = 6
        b.inputs['Strength'].default_value = bump; b.inputs['Distance'].default_value = .01
        nt.links.new(t.outputs['Object'], n.inputs['Vector']); nt.links.new(n.outputs[0], b.inputs['Height'])
        nt.links.new(b.outputs['Normal'], p.inputs['Normal'])
    return m

def mesh(name, V, F, m, C=None):
    me = bpy.data.meshes.new(name); me.from_pydata(V.tolist() if hasattr(V, 'tolist') else V, [], F); me.update()
    if C is not None:
        a = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
        a.data.foreach_set('color', np.c_[np.clip(C, 0, 1), np.ones(len(C))].ravel())
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.materials.append(m); return me
def put(me, loc=(0, 0, 0), rot=(0, 0, 0), sc=1):
    o = bpy.data.objects.new(me.name, me); o.location = loc; o.rotation_euler = rot
    o.scale = (sc,) * 3 if np.isscalar(sc) else sc
    S.collection.objects.link(o); return o

def disc(name, m, fn, R=1, nr=90, na=220, skirt=.02):
    """polar height field: fn(r 0..1, theta, x, y) -> (radius multiplier, z, colour)"""
    r = np.linspace(0.002, 1, nr); th = np.linspace(0, 2 * np.pi, na, endpoint=False)
    r, th = np.meshgrid(r, th, indexing='ij')
    x, y = r * np.cos(th) * R, r * np.sin(th) * R
    k, z, c = fn(r, th, x, y)
    V = np.stack([x * k, y * k, np.broadcast_to(z, x.shape)], -1).reshape(-1, 3)
    C = np.broadcast_to(c, x.shape + (3,)).reshape(-1, 3)
    b = V[-na:].copy(); b[:, 2] = -skirt; b[:, :2] *= .985
    V = np.r_[V, b]; C = np.r_[C, C[-na:]]
    F = [(i * na + j, (i + 1) * na + j, (i + 1) * na + (j + 1) % na, i * na + (j + 1) % na) for i in range(nr) for j in range(na)]
    F.append(tuple(range(na))[::-1])
    return mesh(name, V, F, m, C)

def blob(name, m, sc=(1, 1, 1), amp=.1, freq=2, seed=0, col=None, n=48, fn=None):
    u = np.linspace(0, np.pi, n); v = np.linspace(0, 2 * np.pi, n * 2, endpoint=False)
    u, v = np.meshgrid(u, v, indexing='ij'); N = n * 2
    d = np.stack([np.sin(u) * np.cos(v), np.sin(u) * np.sin(v), np.cos(u)], -1)
    r = 1 + amp * 2 * (fbm(d[..., 0] * freq + seed, d[..., 1] * freq, d[..., 2] * freq) - .5)
    c = np.broadcast_to(hexc(col or 'ffffff'), d.shape)
    if fn: r, c = fn(d, r, c, u, v)
    V = (d * r[..., None] * np.array(sc)).reshape(-1, 3)
    F = [(i * N + j, (i + 1) * N + j, (i + 1) * N + (j + 1) % N, i * N + (j + 1) % N) for i in range(n - 1) for j in range(N)]
    return mesh(name, V, F, m, np.ascontiguousarray(c).reshape(-1, 3))

# ---------- shared garnish ----------
def leaf_mesh(name, m, L=1, W=.55, dark='1f5a1c', lite='4f9a35', seed=0, cup=.25, curl=.3, n=26):
    t = np.linspace(0, 1, n * 2); s = np.linspace(-1, 1, n)
    t, s = np.meshgrid(t, s, indexing='ij')
    wid = W * .5 * np.sin(np.pi * t ** .72) ** .8 * (1 + .05 * np.sin(t * 40 + seed) * np.abs(s))
    x = (t - .5) * L; y = s * wid
    vein = np.abs(((t * 7 - np.abs(s) * 1.6) % 1) - .5) * 2
    z = cup * np.abs(s) ** 1.3 * wid + .022 * np.sqrt(np.abs(vein)) * (1 - np.abs(s) * .4) - curl * (t - .45) ** 2 + .05 * (fbm(t * 5 + seed, s * 2) - .5)
    c = mix(hexc(dark), hexc(lite), np.clip(.30 + .55 * (fbm(t * 4 + seed, s * 2 + 3) - .3), 0, 1))
    c = mix(c, hexc('9cc070'), .55 * (1 - ss(0, .09, np.abs(s))) + .16 * (1 - ss(.0, .22, vein)))
    V = np.stack([x, y, z], -1).reshape(-1, 3); a, b = t.shape
    F = [(i * b + j, (i + 1) * b + j, (i + 1) * b + j + 1, i * b + j + 1) for i in range(a - 1) for j in range(b - 1)]
    return mesh(name, V, F, m, c.reshape(-1, 3))
M_leaf = mat('leaf', .38, sss=.12, sssr=(.05, .2, .03), bump=.12, bscale=90, coat=.12)
basil = [leaf_mesh(f'basil{i}', M_leaf, W=.62, seed=i * 3.1, cup=.35 + .2 * (i % 2), curl=.4 + .15 * i) for i in range(3)]
micro = [leaf_mesh(f'micro{i}', M_leaf, W=.7, dark=d, lite=l, seed=i, cup=.3, curl=.5) for i, (d, l) in enumerate([('2f6d22', '7cb84a'), ('3f7a28', '94c95c'), ('4a1838', '7d3558')])]
def leaf(x, y, z, L, rot, tilt=.15, pool=None):
    put(random.choice(pool or basil), (x, y, z), (random.uniform(-tilt, tilt), random.uniform(-tilt, tilt), rot), L)
def sprig(x, y, z, L=.075, n=3, pool=None):
    a = random.uniform(0, 6.28)
    for i in range(n):
        b = a + i * 6.28 / n + random.uniform(-.3, .3)
        leaf(x + math.cos(b) * L * .45, y + math.sin(b) * L * .45, z + random.uniform(0, .012), L, b, .3, pool or micro)
def basil_top(x, y, z, L, a0=0):
    for i, (da, k) in enumerate([(0, 1), (2.2, .92), (4.2, .85), (1.1, .5), (3.4, .45)]):
        a = a0 + da; l = L * k
        leaf(x + math.cos(a) * l * .47, y + math.sin(a) * l * .47, z + .012 * i, l, a, .12)
M_salt = mat('salt', .15, color='ffffff', trans=.35, spec=.6)
M_pep = mat('pep', .7, color='1a1410')
def crystal(m, s):
    return mesh('x', np.array([(-1, -1, -.4), (1, -1, -.4), (1, 1, -.4), (-1, 1, -.4), (-.6, -.7, .4), (.7, -.6, .4), (.6, .7, .4), (-.7, .6, .4)]) * s,
                [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], m)
salt = crystal(M_salt, .0062); salt.polygons.foreach_set('use_smooth', [False] * 6)
pep = crystal(M_pep, .0052); pep.polygons.foreach_set('use_smooth', [False] * 6)
def sprinkle(me, n, cx, cy, spread, z=.012, zf=None):
    for _ in range(n):
        a = random.uniform(0, 6.283); r = spread * math.sqrt(random.random())
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        put(me, (x, y, zf(x, y) if zf else z), [random.uniform(-.6, .6), random.uniform(-.6, .6), random.uniform(0, 6)], random.uniform(.5, 1.4))
def pool(m, x, y, R, col, h=.012, wob=.25, seed=0, z=.0):
    def fn(r, th, X, Y):
        k = 1 + wob * .7 * wobble(th, seed)
        return k, z + h * np.sqrt(np.clip(1 - r ** 4, 0, 1)), hexc(col)
    put(disc('pool', m, fn, R, 24, 72, .0), (x, y, 0))
M_oil = mat('oil', .06, sss=0, coat=1, trans=.35, spec=.6)
M_sauce = mat('sauce', .16, sss=.1, coat=.7)

# ---------- the plate (same for every dish) ----------
def plate():
    prof = [(0, 0), (.3, 0), (.6, .001), (.70, .006), (.78, .022), (.86, .046), (.93, .070), (.965, .081), (.982, .084), (.994, .080), (1, .068), (.99, .045), (.93, .02), (.8, -.03), (.6, -.05), (0, -.05)]
    # densify
    pr = np.array(prof); d = np.r_[0, np.cumsum(np.hypot(*np.diff(pr, axis=0).T))]
    t = np.linspace(0, d[-1], 170); R = np.interp(t, d, pr[:, 0]); Z = np.interp(t, d, pr[:, 1])
    ker = np.ones(5) / 5; R[2:-2] = np.convolve(R, ker, 'valid'); Z[2:-2] = np.convolve(Z, ker, 'valid')
    na = 360; th = np.linspace(0, 2 * np.pi, na, endpoint=False)
    R, th = np.meshgrid(R, th, indexing='ij'); Z = np.repeat(Z[:, None], na, 1)
    k = 1 + .010 * (fbm(np.cos(th) * 1.3, np.sin(th) * 1.3, 0, 2) - .5) * 2 * ss(.5, 1, R)
    x, y = R * k * np.cos(th) * .985, R * k * np.sin(th) * .985
    g = fbm(x * 9, y * 9, 0, 5)
    c = mix(hexc('292d30'), hexc('33383b'), ss(.2, .8, fbm(x * 26, y * 26, 0, 3)))
    c = mix(c, hexc('8a8478'), .7 * ss(.972, .99, R) * ss(.35, .6, fbm(np.cos(th) * 9, np.sin(th) * 9, 3)))
    nr = R.shape[0]; V = np.stack([x, y, Z], -1).reshape(-1, 3)
    F = [(i * na + j, (i + 1) * na + j, (i + 1) * na + (j + 1) % na, i * na + (j + 1) % na) for i in range(nr - 1) for j in range(na)]
    put(mesh('plate', V, F, mat('stone', .42, bump=.16, bscale=75, spec=.5), c.reshape(-1, 3)))
plate()

# ---------- dishes ----------
def tomato_slice(name, wall, gel, skin, n=6, seed=0):
    def fn(r, th, x, y):
        k = 1 + .014 * np.cos(n * th + seed) + .03 * wobble(th, seed)
        a = ((th * n / (2 * np.pi) + .12 * np.sin(3 * r + seed)) % 1) - .5
        wob = .05 * (fbm(x * 30 + seed, y * 30) - .5)
        loc = ss(.30, .37, r + wob) * (1 - ss(.76, .83, r + wob)) * (1 - ss(.30, .37, np.abs(a) + wob + .03 / np.maximum(r, .2)))
        c = mix(hexc(wall), hexc(wall) * 1.25, fbm(x * 20 + seed, y * 20))
        c = mix(c, hexc('f3d3b0'), .35 * (1 - ss(.0, .20, r)))
        c = mix(c, hexc(gel), .9 * loc)
        # seeds
        sa = ((th * n * 3 / (2 * np.pi) + seed + 1.4 * noise(x * 6 + seed, y * 6)) % 1) - .5; sr = ((r * 7.5 + 1.5 * noise(x * 5, y * 5 + seed)) % 1) - .5
        seedm = loc * (1 - ss(.16, .28, np.hypot(sa * 1.1, sr)))
        c = mix(c, hexc('f2dc9c'), .85 * seedm)
        c = mix(c, hexc(skin), ss(.93, .97, r))
        z = .035 - .010 * loc + .006 * seedm - .03 * ss(.94, 1, r) + .002 * fbm(x * 60, y * 60)
        return k, z, c
    return disc(name, M_tom, fn, 1, 90, 260, 0)
M_tom = mat('tom', .2, sss=.25, sssr=(.3, .06, .03), coat=.45, bump=.08, bscale=70)

def cherry(x, y, r, rot, col='c3200f'):
    me = tomato_slice('ch', col, 'e2571f', '8f1208', 3, rot)
    o = put(me, (x, y, .02), (random.uniform(-.25, .25), random.uniform(-.25, .25), rot), (r, r, 1.1))

def burrata():
    pools = [(-.42, .40, .10), (.55, .18, .085), (.10, -.60, .10), (.30, .56, .05), (-.60, -.14, .06), (.47, -.40, .05)]
    for i, (x, y, r) in enumerate(pools): pool(M_oil, x, y, r, '4e7a12', .01, .35, i * 3)
    kinds = [tomato_slice(f't{i}', *k, n=n, seed=i * 1.7) for i, (k, n) in enumerate([(('c42413', 'd9491d', '8d120a'), 7), (('d98a12', 'e9b23a', 'c26a08'), 6), (('6d1a1c', '8a3a22', '3c1013'), 8), (('cf2f16', 'e0602a', '9c170b'), 6)])]
    ring = [(0, 100, .47, .175), (1, 58, .50, .15), (2, 18, .48, .165), (0, -26, .50, .16), (1, -68, .48, .165), (3, -112, .49, .17), (2, -152, .50, .155), (3, 166, .47, .17), (1, 132, .51, .14)]
    for i, (k, a, d, r) in enumerate(ring):
        a = math.radians(a); x, y = d * math.cos(a), d * math.sin(a)
        put(kinds[k], (x, y, .012 + .02 * (i % 2)), (random.uniform(-.07, .07), random.uniform(-.07, .07), random.uniform(0, 6)), (r, r, .9))
    mark('Heirloom tomato', .48 * math.cos(math.radians(18)), .48 * math.sin(math.radians(18)))
    for x, y, r, c in [(-.17, .63, .06, 'c3200f'), (.67, -.13, .058, 'd98a12'), (-.36, -.62, .062, 'c3200f'), (-.68, .12, .055, 'd98a12'), (.36, -.61, .052, 'c3200f')]:
        cherry(x, y, r, random.uniform(0, 6), c)
    def bf(d, r, c, u, v):
        top = np.clip(d[..., 2], 0, 1)
        sw = v + 1.6 * (1 - top)
        pleat = (np.cos(9 * sw) * .5 + np.cos(5 * sw + 1) * .35) * ss(.55, .93, top) * (1 - ss(.985, 1, top))
        r = r + .032 * pleat - .06 * ss(.90, .975, top) + .17 * ss(.977, .996, top)
        c = mix(hexc('f4ecdc'), hexc('fffaf0'), fbm(d[..., 0] * 3, d[..., 1] * 3, d[..., 2] * 3))
        return r, c
    put(blob('burrata', mat('bur', .3, sss=.55, sssr=(.35, .28, .2), coat=.35, bump=.1, bscale=24), (.295, .285, .23), .05, 1.6, 2, n=120, fn=bf), (0, 0, .15))
    mark('Burrata', -.10, .08)
    pool(M_oil, .13, -.10, .055, '5b8415', .02, .5, 9, .338)
    for x, y, L, a in [(-.27, .30, .21, 2.3), (.31, .28, .19, .6), (-.31, -.24, .20, 3.8), (.26, -.29, .17, 5.4), (.02, .35, .13, 1.4)]:
        leaf(x, y, .13, L, a)
    mark('Basil', -.27, .30)
    mark('Basil oil', .10, -.60)
    for _ in range(26):
        a = random.uniform(0, 6.28); r = random.uniform(.55, .73)
        pool(M_oil, r * math.cos(a), r * math.sin(a), random.uniform(.006, .017), random.choice(['4e7a12', '1c0a06', '4e7a12']), .008, .2, a)
    sprinkle(salt, 34, 0, 0, .19, zf=lambda x, y: .15 + .225 * math.sqrt(max(0, 1 - (x / .295) ** 2 - (y / .285) ** 2)))
    sprinkle(salt, 90, 0, 0, .68, .055); sprinkle(pep, 130, 0, 0, .68, .055)
    sprinkle(pep, 26, .02, .03, .2, zf=lambda x, y: .15 + .228 * math.sqrt(max(0, 1 - (x / .295) ** 2 - (y / .285) ** 2)))
    mark('Sea salt', .67, -.13)

def margherita():
    cz = [(-.30, .28, .15), (.12, .40, .12), (.38, .14, .15), (.02, .05, .13), (-.42, -.08, .12), (-.17, -.32, .15), (.22, -.24, .14), (.44, -.20, .09), (-.12, .52, .08), (.08, -.52, .10)]
    def fn(r, th, x, y):
        k = 1 + .014 * wobble(th, 3)
        b1 = fbm(x * 6 + 3, y * 6, 1); b2 = noise(x * 13, y * 13, 3)
        rim = ss(.79, .875, r + .03 * (b1 - .5)) * np.sqrt(np.clip(1 - np.clip((r - .90) / .10, 0, 1) ** 2.6, 0, 1))
        crust = ss(.80, .85, r + .035 * (b1 - .5))
        z = .035 + .075 * rim * (.72 + .62 * b1) + .016 * crust * ss(.6, .85, b2)
        g = fbm(x * 9, y * 9, 0, 5)
        c = mix(hexc('a81f08'), hexc('d64a14'), ss(.3, .72, g))
        c = mix(c, hexc('7d1406'), .5 * ss(.55, .75, fbm(x * 22 + 4, y * 22)))
        z = z + (1 - crust) * .012 * g
        ch = 0
        for i, (cx, cy, cr) in enumerate(cz):
            cx, cy, = cx / 1.0, cy / 1.0
            dx, dy = x - cx, y - cy; a = np.arctan2(dy, dx)
            R = cr * 1.08 * (1 + .17 * wobble(a, i * 1.7)) + .035 * (fbm(x * 16, y * 16, i) - .5)
            ch = np.maximum(ch, 1 - ss(.62, 1.12, np.hypot(dx, dy) / R))
        cc = mix(hexc('f6e7c4'), hexc('fff6e2'), fbm(x * 12, y * 12, 5))
        cc = mix(cc, hexc('c98a3a'), .85 * ss(.53, .66, fbm(x * 11 + 9, y * 11, 1)))
        cc = mix(cc, hexc('6b3410'), .75 * ss(.64, .74, fbm(x * 11 + 9, y * 11, 1)))
        c = mix(c, cc, ss(.25, .8, ch)); z = z + .024 * ch * (1 - crust)
        kc = mix(hexc('c98a45'), hexc('e6b878'), fbm(np.cos(th) * 7, np.sin(th) * 7, r * 9))
        kc = mix(kc, hexc('8a4c1a'), .75 * ss(.48, .68, b1) * ss(.84, .92, r))
        leop = ss(.56, .70, .72 * fbm(x * 10 + 5, y * 10, 2) + .28 * noise(x * 30, y * 30)) * ss(.83, .90, r)
        kc = mix(kc, hexc('1d0f07'), .92 * leop)
        c = mix(c, kc, crust)
        return k, z, c
    put(disc('pizza', mat('pz', .36, sss=.08, bump=.3, bscale=40, coat=.25), fn, .80, 230, 560, .0), (0, 0, .015))
    for x, y, L, a in [(-.10, .19, .20, .9), (.26, .29, .17, 2.6), (.22, -.05, .19, 5.6), (-.30, -.17, .18, 3.9), (.06, -.38, .16, 1.9), (-.44, .20, .14, 2.9)]:
        leaf(x, y, .09, L, a)
    mark('San Marzano', .20, .17 - .06); mark('Fior di latte', -.17, -.32); mark('Basil', .26, .29); mark('48-hour crust', -.72 * math.cos(.5), .72 * math.sin(.5))
    for i in range(16):
        a = random.uniform(0, 6.28); r = random.uniform(.1, .58)
        pool(M_oil, r * math.cos(a), r * math.sin(a), random.uniform(.012, .035), 'c98a1c', .008, .5, i, .062)
    sprinkle(pep, 60, 0, 0, .6, .08); sprinkle(salt, 25, 0, 0, .55, .085)

def ribbon(name, m, P, wid, thick, roll, col):
    P = np.array(P); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    up = np.array([0, 0, 1.0]); side = np.cross(T, up); side /= np.linalg.norm(side, axis=1)[:, None] + 1e-9
    nrm = np.cross(side, T); c, s = np.cos(roll)[:, None], np.sin(roll)[:, None]
    A = side * c + nrm * s; B = -side * s + nrm * c
    prof = [(-1, 0), (-.8, .8), (0, 1), (.8, .8), (1, 0), (.8, -.8), (0, -1), (-.8, -.8)]; q = len(prof)
    V = np.stack([P + A * (a * wid / 2) + B * (b * thick / 2) for a, b in prof], 1).reshape(-1, 3); n = len(P)
    F = [(i * q + j, (i + 1) * q + j, (i + 1) * q + (j + 1) % q, i * q + (j + 1) % q) for i in range(n - 1) for j in range(q)]
    F += [tuple(range(q)), tuple(range((n - 1) * q, n * q))[::-1]]
    C = np.repeat(col, q, 0)
    put(mesh(name, V, F, m, C))

def tagliatelle():
    pool(M_sauce, 0, 0, .60, '8a2a0c', .02, .10, 2)
    m = mat('pasta', .34, sss=.3, sssr=(.3, .18, .06), coat=.3, bump=.12, bscale=50)
    n = 130
    dome = lambda r: .03 + .20 * np.clip(1 - (r / .60) ** 2, 0, 1) ** .7
    for i in range(125):
        f = i / 125
        ox, oy = rng.normal(0, .075 * (1 - .4 * f), 2)
        R0 = (.50 - .32 * f) * (rng.uniform(.35, 1) if i % 4 == 0 else rng.uniform(.75, 1.05)) + .03; a0 = rng.uniform(0, 6.28); arc = rng.uniform(2.6, 5.6)
        t = np.linspace(0, 1, n); th = a0 + arc * t * (1 if i % 7 else -1)
        ph = rng.uniform(0, 6.28, 3)
        r = R0 * (1 + .13 * np.sin(2 * th + ph[0]) + .07 * np.sin(5 * th + ph[1])) - .10 * R0 * t
        x, y = ox + r * np.cos(th), oy + r * np.sin(th) * .95; rr = np.hypot(x, y)
        z = dome(rr) * (.35 + .68 * f) + .018 * np.sin(6 * th + ph[2]) + .012
        roll = .75 * np.sin(3.0 * t * rng.uniform(1, 2.4) + ph[0]) * rng.uniform(.3, 1)
        base = mix(hexc('dc9a3a'), hexc('f3c768'), np.full(n, rng.uniform(0, 1)))
        base = mix(base, hexc('b5531a'), .42 * ss(.45, .7, noise(x * 7 + 2, y * 7, 1)))
        ribbon('rib', m, np.stack([x, y, z], -1), rng.uniform(.042, .054), .009, roll, base)
    mm = mat('ragu', .28, sss=.12, sssr=(.2, .05, .02), coat=.5, bump=.5, bscale=60)
    bits = [blob(f'rg{i}', mm, (1, .85, .7), .45, 2.6, i * 5, c, 30) for i, c in enumerate(['5a1d0b', '7d2a0d', '4a1a0c', '9a330f', '6b260f'])]
    put(disc('sc', M_sauce, lambda r, th, x, y: (1 + .5 * (fbm(np.cos(th) * 2, np.sin(th) * 2, 4) - .5), .20 + .035 * (1 - r ** 2) + .03 * fbm(x * 14, y * 14) - .06 * r ** 6, mix(hexc('7a2009'), hexc('ad3d12'), fbm(x * 12, y * 12))), .235, 60, 140, -.1))
    for i in range(300):
        a = rng.uniform(0, 6.28); r = .30 * rng.random() ** .55; s = rng.uniform(.013, .036)
        put(random.choice(bits), (r * math.cos(a), r * math.sin(a), .235 - .5 * r ** 2 + rng.uniform(0, .02)), rng.uniform(0, 6, 3), s)
    for i in range(34):
        a = rng.uniform(0, 6.28); r = rng.uniform(.34, .56); put(random.choice(bits), (r * math.cos(a), r * math.sin(a), float(dome(r)) + .01), rng.uniform(0, 6, 3), rng.uniform(.010, .021))
    pm = mat('parm', .5, sss=.35, sssr=(.3, .22, .1), bump=.35, bscale=45)
    for i, (x, y, s, a) in enumerate([(-.18, .12, .27, .4), (.08, .22, .24, 1.9), (.22, -.04, .26, 2.9), (-.05, -.20, .25, .9), (-.27, -.08, .18, 2.2), (.32, .20, .15, .2)]):
        u, v = np.meshgrid(np.linspace(-1, 1, 40), np.linspace(-1, 1, 16), indexing='ij')
        w = .30 * (1 + .5 * (fbm(u * 2 + i, v * 0) - .5)) * np.sqrt(np.clip(1.02 - u ** 4, 0, 1))
        P = np.stack([u * .5, v * w, .16 * u ** 2 + .05 * np.sin(4 * u + i) + .04 * v * u], -1).reshape(-1, 3)
        F = [(p * 16 + q, (p + 1) * 16 + q, (p + 1) * 16 + q + 1, p * 16 + q + 1) for p in range(39) for q in range(15)]
        C = mix(hexc('f1d998'), hexc('fff0c4'), fbm(u * 3 + i, v * 3).ravel())
        put(mesh('parm', P, F, pm, C), (x, y, .275 - .4 * (x * x + y * y)), (random.uniform(-.2, .2), random.uniform(-.2, .2), a), s)
    basil_top(.01, .03, .30, .15, .7)
    mark('Beef and pork ragù', .14, -.17); mark('Egg tagliatelle', -.42, .16); mark('Parmigiano', -.17, .10); mark('Basil', .08, .09)
    sprinkle(pep, 60, 0, 0, .66, .02); sprinkle(pep, 40, 0, 0, .3, .26)
    for _ in range(22):
        a = random.uniform(0, 6.28); r = random.uniform(.62, .73); pool(M_oil, r * math.cos(a), r * math.sin(a), random.uniform(.006, .016), 'b5531a', .007, .2, a)

def risotto():
    def fn(r, th, x, y):
        k = 1 + .035 * wobble(th, 2)
        c = mix(hexc('e09205'), hexc('f2b01c'), fbm(x * 8, y * 8))
        return k, .055 * np.sqrt(np.clip(1 - r ** 5, 0, 1)) + .008 * fbm(x * 9, y * 9), c
    put(disc('cream', mat('cream', .2, sss=.35, sssr=(.3, .15, .03), coat=.6), fn, .64, 100, 240, 0))
    gm = mat('rice', .26, sss=.45, sssr=(.3, .18, .05), coat=.4)
    grains = [blob(f'g{i}', gm, (1, .47, .42), .06, 2, i, c, 14) for i, c in enumerate(['f0ab1c', 'f4b930', 'e89c10', 'f6c64c'])]
    for i in range(3600):
        a = rng.uniform(0, 6.283); r = .625 * math.sqrt(rng.random())
        kk = 1 + .035 * float(wobble(a, 2))
        x, y = r * kk * math.cos(a), r * kk * math.sin(a)
        z = .055 * math.sqrt(max(0, 1 - (r / .64) ** 5)) - .001 + rng.uniform(-.004, .005)
        put(grains[int(rng.integers(4))], (x, y, z), (rng.uniform(-.3, .3), rng.uniform(-.35, .35), rng.uniform(0, 6.28)), rng.uniform(.0185, .024))
    sm = mat('scal', .3, sss=.4, sssr=(.35, .25, .15), coat=.45, bump=.3, bscale=55)
    def scallop(seed):
        def f(r, th, x, y):
            k = 1 + .05 * (fbm(np.cos(th) * 1.5 + seed, np.sin(th) * 1.5) - .5) * 2 + .008 * np.cos(28 * th) * ss(.8, 1, r)
            z = .115 * np.clip(1 - r ** 7, 0, 1) ** .5 + .006 * fbm(x * 5 + seed, y * 5)
            s = fbm(x * 3.2 + seed * 3, y * 3.2, seed); fine = noise(x * 22 + seed, y * 22)
            c = mix(hexc('d08a3a'), hexc('8a4312'), ss(.35, .65, s))
            c = mix(c, hexc('4a1e08'), .75 * ss(.55, .75, s * .7 + fine * .3))
            c = mix(c, hexc('e9b568'), .6 * (1 - ss(.25, .42, s)))
            c = mix(c, hexc('f3dfba'), ss(.80, .95, r + .08 * (s - .5)))
            return k, z, c
        return disc('sc', sm, f, 1, 70, 180, 0)
    pos = [(-.24, .22, .145), (.10, .30, .135), (.30, .02, .15), (.05, -.10, .14), (-.28, -.13, .14), (.10, -.38, .125)]
    for i, (x, y, r) in enumerate(pos): put(scallop(i * 2.3 + 1), (x, y, .05), (random.uniform(-.06, .06), random.uniform(-.06, .06), i), (r, r, 1))
    for i, (x, y, r) in enumerate([(-.06, .11, .05), (.44, -.24, .055), (-.44, .08, .045), (-.10, -.36, .05), (.33, .30, .04), (-.10, .46, .035)]): pool(M_oil, x, y, r, '7a3a08', .012, .6, i * 3, .062)
    for x, y in [(-.05, .04), (.17, .12), (-.12, -.22), (.27, -.22), (-.41, .28), (-.08, .36), (.43, .16), (-.36, -.36)]: sprig(x, y, .10, .085, 4)
    th = mat('saf', .5, color='8c1405')
    for i in range(46):
        a = rng.uniform(0, 6.28); r = .55 * math.sqrt(rng.random()); L = rng.uniform(.03, .06); d = rng.uniform(0, 6.28); q = np.linspace(0, 1, 9)
        P = np.stack([r * math.cos(a) + L * q * math.cos(d) + .01 * np.sin(q * 5 + i), r * math.sin(a) + L * q * math.sin(d), .071 + .006 * np.sin(q * 3)], -1)
        ribbon('saf', th, P, .0042, .004, q * 0, np.ones((9, 3)))
    zm = mat('zest', .45, sss=.2, color='f4d21a')
    for i in range(38):
        a = rng.uniform(0, 6.28); r = .55 * math.sqrt(rng.random()); d = rng.uniform(0, 6.28); q = np.linspace(0, 1, 8)
        P = np.stack([r * math.cos(a) + .022 * np.cos(d + q * 2), r * math.sin(a) + .022 * np.sin(d + q * 2), .08 + 0 * q], -1); ribbon('z', zm, P, .006, .003, q * 0, np.ones((8, 3)))
    sprinkle(pep, 70, 0, 0, .58, .078); sprinkle(salt, 40, 0, 0, .45, .10)
    mark('Seared scallop', .30, .02); mark('Saffron rice', -.46, -.04 + .22); mark('Brown butter', .44, -.24); mark('Pea shoots', -.12, -.22)

def beet():
    bm = mat('beet', .2, sss=.3, sssr=(.3, .05, .08), coat=.6, bump=.12, bscale=60)
    def sl(kind, seed):
        def f(r, th, x, y):
            k = 1 + .05 * (fbm(np.cos(th) + seed, np.sin(th)) - .5) * 2
            q = r + .03 * (fbm(x * 3 + seed, y * 3) - .5); band = .5 + .5 * np.cos(q * 2 * np.pi * (6 if kind == 2 else 5))
            if kind == 0: c = mix(hexc('5e0a2a'), hexc('9c1748'), band * .8 + .2 * noise(x * 9, y * 9))
            elif kind == 1: c = mix(hexc('d98508'), hexc('f3b83a'), band * .8)
            else: c = mix(hexc('d3285e'), hexc('fbe3e4'), ss(.3, .7, band))
            c = mix(c, c * .55, ss(.95, .99, r))
            z = .012 + .035 * r ** 3 * np.cos(2 * th + seed) + .02 * r ** 2 + .0015 * band
            return k, z, c
        return disc('b', bm, f, 1, 80, 160, -.004)
    kinds = [[sl(k, s * 1.9 + k) for s in range(3)] for k in range(3)]
    i = 0
    for cnt, d, R, z0, off in [(13, .50, .185, .012, 0), (8, .27, .175, .062, .3), (1, 0, .165, .125, 0)]:
        for j in range(cnt):
            a = off + j * 2 * math.pi / cnt; k = [0, 2, 0, 1, 0][(i * 1) % 5] if cnt > 1 else 2; i += 1
            x, y = d * math.cos(a), d * math.sin(a); o = put(kinds[k][j % 3], (x, y, z0), (0, 0, 0), (R, R, 1))
            # lean each slice on its neighbour so the ring overlaps like shingles
            o.rotation_euler = Matrix.Rotation(-.16, 3, Vector((math.cos(a), math.sin(a), 0))).to_euler()
            if cnt == 13 and j == 1: mark('Candy beet', x + .05, y + .05)
            if cnt == 13 and j == 8: mark('Golden beet', x, y)
    gm = mat('goat', .6, sss=.4, sssr=(.3, .25, .2), bump=.6, bscale=30)
    gs = [blob(f'gt{q}', gm, (1, .8, .7), .5, 2.2, q * 3, 'fbf6ea', 30) for q in range(4)]
    for x, y, s in [(-.20, .20, .062), (.13, .27, .05), (.27, -.06, .058), (-.05, -.24, .06), (-.33, -.14, .045), (.36, .28, .04), (.18, -.40, .045), (-.42, .27, .04), (-.27, -.42, .042), (.02, .06, .05), (.50, -.20, .035), (-.02, .50, .038)]:
        put(random.choice(gs), (x, y, .145), rng.uniform(0, 6, 3), s)
        for _ in range(4): put(random.choice(gs), (x + rng.normal(0, .06), y + rng.normal(0, .06), .125), rng.uniform(0, 6, 3), rng.uniform(.008, .018))
    pm = mat('pist', .5, sss=.15, bump=.3, bscale=40)
    ps = [blob(f'ps{q}', pm, (1, .6, .55), .3, 2, q, c, 22) for q, c in enumerate(['7d9a35', '94ab45', '6a7f2a', '8a5a4a'])]
    for _ in range(74):
        a = rng.uniform(0, 6.28); r = .60 * math.sqrt(rng.random()); put(random.choice(ps), (r * math.cos(a), r * math.sin(a), .13), rng.uniform(0, 6, 3), rng.uniform(.010, .025))
    for x, y in [(-.08, .13), (.20, .10), (.07, -.12), (-.24, -.03), (.33, .12), (-.10, .37), (-.40, .06), (.33, -.27), (-.14, -.37), (.02, -.02), (.43, .03)]: sprig(x, y, .165, .085, 4)
    for q in range(26):
        a = rng.uniform(0, 6.28); r = rng.uniform(.62, .75); pool(M_oil, r * math.cos(a), r * math.sin(a), rng.uniform(.007, .022), random.choice(['4e7a12', '7a0f35', '4e7a12']), .008, .3, q)
    mark('Goat’s curd', -.05, -.24); mark('Pistachio and shoots', .20, .10)
    sprinkle(salt, 60, 0, 0, .6, .14); sprinkle(pep, 70, 0, 0, .66, .12)

def torta():
    tx, ty = -.12, .08; TR = .46
    sh = mat('shell', .55, sss=.05, bump=.5, bscale=50)
    def f(r, th, x, y):
        fl = .018 * np.cos(34 * th) * ss(.86, .95, r)
        k = 1 + fl
        rim = ss(.875, .90, r); wall = rim * (1 - ss(.985, 1, r))
        z = .10 + .022 * wall + .006 * fbm(x * 14, y * 14) * rim - .03 * ss(.985, 1, r)
        g = fbm(x * 18, y * 18)
        return k, z, mix(hexc('2a130a'), hexc('4a2412'), g)
    put(disc('shell', sh, f, TR, 130, 420, 0), (tx, ty, 0))
    def gan(r, th, x, y):
        sw = np.sin(r * 26 - th * 1.0 + 1.5 * (fbm(x * 3, y * 3) - .5))
        z = .108 + .0045 * sw * (1 - ss(.85, 1, r)) + .010 * ss(.9, 1, r) * 0
        return 1, z, mix(hexc('1c0a05'), hexc('32140a'), fbm(x * 5, y * 5))
    put(disc('ganache', mat('gan', .2, coat=.5, spec=.55), gan, TR * .885, 170, 240, 0), (tx, ty, 0))
    rm = mat('rasp', .3, sss=.4, sssr=(.35, .05, .06), coat=.35)
    dr = [blob(f'dr{q}', rm, (1, 1, 1), .06, 2, q, c, 14) for q, c in enumerate(['b3102c', 'c91a38', '960a24'])]
    core = blob('core', rm, (.92, .8, .8), 0, 1, 0, '6d0618', 20)
    def rasp(x, y, z, s, a):
        e = Euler((random.uniform(-.3, .3), random.uniform(-.2, .2), a)).to_matrix(); put(core, (x, y, z), e.to_euler(), s)
        N = 62
        for q in range(N):
            zz = 1 - 2 * (q + .5) / N; ph = q * 2.399963
            rr = math.sqrt(1 - zz * zz); v = Vector((zz * 1.0, rr * math.cos(ph) * .84, rr * math.sin(ph) * .84)); v = e @ (v * s)
            put(random.choice(dr), (x + v.x, y + v.y, z + v.z), (0, 0, 0), s * rng.uniform(.205, .235))
    for x, y, z, s, a in [(-.02, .20, .175, .072, .5), (.13, .11, .175, .075, 2.1), (.06, -.04, .175, .068, 4), (.095, .245, .17, .06, 1.2), (.21, -.03, .165, .058, 3)]: rasp(x, y, z, s, a)
    for x, y, s, a in [(.52, .30, .068, .3), (.40, -.50, .066, 1.3), (-.06, -.55, .062, 2.5)]: rasp(x, y, .055, s, a)
    mark('Raspberry', .13, .11); mark('Dark ganache', -.33, .06)
    # quenelle
    def qf(d, r, c, u, v):
        e = np.abs(d[..., 0]); r = r * (1 - .10 * e ** 3) + .012 * np.cos(3 * v) + .02 * np.sin(d[..., 1] * 9 + d[..., 0]) * ss(0, .6, d[..., 2])
        return r, mix(hexc('f6ecd8'), hexc('fffaf0'), fbm(d[..., 0] * 3, d[..., 1] * 3))
    put(blob('quen', mat('cf', .32, sss=.5, sssr=(.35, .28, .2), coat=.25, bump=.12, bscale=20), (.175, .092, .085), .05, 1.6, 4, n=70, fn=qf), (.44, -.23, .085), (0, 0, .75))
    mark('Crème fraîche', .44, -.23)
    cm = mat('crumb', .7, sss=.05, bump=.6, bscale=40)
    cs = [blob(f'cr{q}', cm, (1, .85, .75), .5, 2.4, q * 2, c, 18) for q, c in enumerate(['3a1c0e', '241008', '7a4a22', 'b07a3e', '4a2412'])]
    for q in range(330):
        t = rng.random(); a = math.radians(-118 + 148 * t); r = .53 + rng.normal(0, .035) + .03 * math.sin(t * 6)
        put(random.choice(cs), (tx + .12 + r * math.cos(a), ty - .08 + r * math.sin(a), .012), rng.uniform(0, 6, 3), rng.uniform(.006, .022))
    mark('Hazelnut crumb', .53 * math.cos(math.radians(-64)), .53 * math.sin(math.radians(-64)))
    gold = mat('gold', .25, color='e8b84a'); gold.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 1
    for q in range(12): put(random.choice(cs[:1]), (0, 0, -1), (0, 0, 0), .001)
    for x, y, z, L, a in [(.03, .10, .23, .13, .9), (.0, .06, .225, .11, 3.6), (.56, -.10, .10, .11, .9), (.52, -.13, .09, .09, 5.3)]: leaf(x, y, z, L, a)
    sprinkle(salt, 46, tx, ty, .34, .118)
    pool(M_sauce, .60, .05, .035, '8f0a26', .01, .2, 1); pool(M_sauce, .56, .14, .022, '8f0a26', .01, .2, 2); pool(M_sauce, .63, -.04, .015, '8f0a26', .008, .2, 3)

globals()[DISH]()
S.render.filepath = f'{OUT}/{DISH}.png'
bpy.ops.render.render(write_still=True)
json.dump(marks, open(f'{OUT}/{DISH}.json', 'w'), ensure_ascii=False, indent=1)
