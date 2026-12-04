"""The Crooked Castle (Kreivoji pilis) as it may have stood before it burned in 1390: a Blender build script.

Run headless (Blender 4.2 LTS):
    blender -b -P tools/blender/kreivoji_pilis.py -- [--out public/assets/models/kreivoji_pilis.glb] [--render DIR]

Everything is built from code, so it can be re-run and tuned. Research and tags: docs/research/kreivoji-pilis.md.
Frame: Blender X east, Y north, Z up, metres; the origin is the middle of the summit at its level (163.6 m above
sea level). glTF export turns it Y-up with north at -Z, the game's frame (src/world/citygates.ts).

What follows the evidence [V]: the summit, 65 x 35 m long north-south; the clay rampart round it, 4 m high and
17 m wide at the base; a timber wall on the crest, 4 m high (the assumed minimum), clay-plastered outside (the
last of the three walls was plastered).
Conjecture [U]: the rampart outside the summit's edge rather than on it; the wall built as log cribs (tarasai)
with a roofed gallery; the gate tower on the south, towards the plateau; the log houses inside; the hill's shape
below the summit (no LiDAR reaches it yet); the Vilnia's line at the foot.
"""
import bpy, bmesh, math, os, random, sys
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
TEX = os.path.join(ROOT, 'public', 'assets', 'tex')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default
OUT = os.path.join(ROOT, arg('--out', 'public/assets/models/kreivoji_pilis.glb'))
RENDER = arg('--render')

rnd = random.Random(1390)

# ---------------------------------------------------------------------------------------------- scene and materials
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def image(texid, mapname, colour):
    path = os.path.join(TEX, texid, mapname + '.webp')
    img = bpy.data.images.load(path, check_existing=True)
    if not colour: img.colorspace_settings.name = 'Non-Color'
    return img

def material(name, texid, tint=(1, 1, 1), rough=1.0, normal=1.0, metal=0.0):
    """Poly Haven texture set (public/assets/tex/<id>/diff, nor, rough) on a Principled BSDF, glTF-exportable."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = metal
    if texid is None:
        bsdf.inputs['Base Color'].default_value = (*tint, 1)
        bsdf.inputs['Roughness'].default_value = rough
        return m
    diff = nt.nodes.new('ShaderNodeTexImage'); diff.image = image(texid, 'diff', True)
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 1.0
    ins = {i.identifier: i for i in mix.inputs}
    ins['B_Color'].default_value = (*tint, 1)
    nt.links.new(diff.outputs['Color'], ins['A_Color'])
    nt.links.new([o for o in mix.outputs if o.identifier == 'Result_Color'][0], bsdf.inputs['Base Color'])
    rimg = nt.nodes.new('ShaderNodeTexImage'); rimg.image = image(texid, 'rough', False)
    if rough != 1.0:
        mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = rough
        nt.links.new(rimg.outputs['Color'], mul.inputs[0]); nt.links.new(mul.outputs[0], bsdf.inputs['Roughness'])
    else:
        nt.links.new(rimg.outputs['Color'], bsdf.inputs['Roughness'])
    nimg = nt.nodes.new('ShaderNodeTexImage'); nimg.image = image(texid, 'nor', False)
    nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.inputs['Strength'].default_value = normal
    nt.links.new(nimg.outputs['Color'], nmap.inputs['Color'])
    nt.links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    return m

MAT = {
    'grass':   material('kp_grass', 'grass_ground', (0.78, 0.95, 0.55)),
    'yard':    material('kp_yard', 'dirt_floor', (0.42, 0.33, 0.25)),         # trodden clay and dung
    'earth':   material('kp_earth', 'dirt_floor', (0.38, 0.30, 0.24)),        # the cut sides of the model
    'plaster': material('kp_plaster', 'clay_plaster', (1.25, 1.18, 1.08)),    # clay daub on the wall's outer face
    'logs':    material('kp_logs', 'weathered_planks', (1.15, 1.05, 0.95), normal=1.2),
    'boards':  material('kp_boards', 'weathered_planks', (0.95, 0.9, 0.85)),
    'water':   material('kp_water', None, (0.10, 0.14, 0.13), rough=0.08),
    'dark':    material('kp_dark', None, (0.03, 0.025, 0.02), rough=1.0),     # inside of slits and doorways
}

# ------------------------------------------------------------------------------------------------ mesh builders
class Builder:
    """Collects one object's geometry: shared vertices, faces with per-corner UVs and a material slot each."""
    def __init__(self, name):
        self.name, self.v, self.f, self.uv, self.mat = name, [], [], [], []
        self.slots = []
    def vert(self, p):
        self.v.append(tuple(p)); return len(self.v) - 1
    def face(self, idx, uvs, mat):
        if mat not in self.slots: self.slots.append(mat)
        self.f.append(tuple(idx)); self.uv.append(list(uvs)); self.mat.append(self.slots.index(mat))
    def quad(self, a, b, c, d, mat, uvs=None):
        """A loose quad (own vertices). UVs default to a planar map on its own plane, 1 unit = 1 m."""
        if uvs is None: uvs = planar_uv([a, b, c, d])
        self.face([self.vert(p) for p in (a, b, c, d)], uvs, mat)
    def tri(self, a, b, c, mat, uvs=None):
        if uvs is None: uvs = planar_uv([a, b, c])
        self.face([self.vert(p) for p in (a, b, c)], uvs, mat)
    def box(self, centre, size, mat, rot=0.0, uvscale=1.0, faces='all'):
        """An axis box (rotated about Z by rot) with each face planar-mapped."""
        cx, cy, cz = centre; sx, sy, sz = (s / 2 for s in size)
        c, s = math.cos(rot), math.sin(rot)
        P = lambda x, y, z: Vector((cx + x * c - y * s, cy + x * s + y * c, cz + z))
        corners = [P(x, y, z) for z in (-sz, sz) for y in (-sy, sy) for x in (-sx, sx)]
        quads = {'-z': (0, 2, 3, 1), '+z': (4, 5, 7, 6), '-y': (0, 1, 5, 4), '+y': (3, 2, 6, 7), '-x': (2, 0, 4, 6), '+x': (1, 3, 7, 5)}
        for k, q in quads.items():
            if faces != 'all' and k not in faces: continue
            pts = [corners[i] for i in q]
            self.quad(*pts, mat, [(u * uvscale, v * uvscale) for u, v in planar_uv(pts)])
    def build(self, smooth_angle=50):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata(self.v, [], self.f)
        uvl = me.uv_layers.new(name='UVMap')
        li = 0
        for poly, uvs in zip(me.polygons, self.uv):
            for k, loop in enumerate(poly.loop_indices):
                uvl.data[loop].uv = uvs[k]
        for i, poly in enumerate(me.polygons): poly.material_index = self.mat[i]
        for m in self.slots: me.materials.append(MAT[m])
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(smooth_angle))
        me.validate(); me.update()
        ob = bpy.data.objects.new(self.name, me)
        scene.collection.objects.link(ob)
        return ob

def planar_uv(pts):
    """Map points on (roughly) one plane to UVs in metres: u along the first edge, v across it in the plane."""
    o = Vector(pts[0]); e1 = (Vector(pts[1]) - o)
    if e1.length < 1e-9: e1 = Vector((1, 0, 0))
    n = e1.cross(Vector(pts[-1]) - o)
    if n.length < 1e-9: n = Vector((0, 0, 1))
    e1.normalize(); n.normalize()
    # keep v pointing up on walls and north on floors, so the planks' grain runs up walls
    e2 = n.cross(e1)
    if abs(n.z) < 0.7:        # a wall: u horizontal, v vertical
        e1 = Vector((0, 0, 1)).cross(n); e1.normalize() if e1.length > 1e-9 else None; e2 = Vector((0, 0, 1))
    return [((Vector(p) - o).dot(e1), (Vector(p) - o).dot(e2)) for p in pts]

def log(b, p0, p1, r, mat='logs', sides=7, caps=True, rot=0.0):
    """A round log from p0 to p1 (a prism of `sides` faces): grain along the log, end grain on the caps."""
    p0, p1 = Vector(p0), Vector(p1)
    ax = p1 - p0; L = ax.length; ax.normalize()
    up = Vector((0, 0, 1)) if abs(ax.z) < 0.9 else Vector((1, 0, 0))
    s1 = ax.cross(up); s1.normalize(); s2 = s1.cross(ax)
    u0 = rnd.random()
    ring0, ring1 = [], []
    for k in range(sides + 1):
        a = rot + 2 * math.pi * k / sides
        off = (s1 * math.cos(a) + s2 * math.sin(a)) * r * (1 + 0.04 * math.sin(3 * a + u0 * 9))
        ring0.append(b.vert(p0 + off)); ring1.append(b.vert(p1 + off))
    circ = 2 * math.pi * r
    for k in range(sides):
        ua, ub = u0 + circ * k / sides * 0.35, u0 + circ * (k + 1) / sides * 0.35
        b.face([ring0[k], ring0[k + 1], ring1[k + 1], ring1[k]], [(ua, 0), (ub, 0), (ub, L / 2), (ua, L / 2)], mat)
    if caps:
        for ring, flip in ((ring0, True), (ring1, False)):
            idx = ring[:sides]
            pts = [Vector(b.v[i]) for i in idx]
            uvs = [((p - pts[0]).dot(s1) * 0.6 + 0.3, (p - pts[0]).dot(s2) * 0.6) for p in pts]
            if flip: idx, uvs = idx[::-1], uvs[::-1]
            b.face(idx, uvs, mat)

def log_path(b, pts, r, mat='logs', sides=4, half=True, normal_sign=1.0):
    """A log along a polyline (2D points, constant height: pts are (x, y, z)). With half, only the half facing the
    side of normal_sign (left of the direction of travel for +1) is built: the rest is buried in the wall."""
    rings = []
    n_pts = len(pts)
    for i, p in enumerate(pts):
        p = Vector(p)
        a = Vector(pts[max(i - 1, 0)]); c = Vector(pts[min(i + 1, n_pts - 1)])
        t = (c - a); t.z = 0; t.normalize()
        nrm = Vector((-t.y, t.x, 0)) * normal_sign
        ring = []
        for k in range(sides + 1):
            a_ = (math.pi * k / sides) if half else (2 * math.pi * k / sides)
            off = nrm * math.sin(a_) * r + Vector((0, 0, 1)) * math.cos(a_) * r
            if half and normal_sign < 0: off = nrm * math.sin(a_) * r + Vector((0, 0, -1)) * math.cos(a_) * r
            ring.append(b.vert(p + off))
        rings.append(ring)
    s = 0.0; u0 = rnd.random()
    for i in range(n_pts - 1):
        seg = (Vector(pts[i + 1]) - Vector(pts[i])).length
        for k in range(sides):
            ua, ub = u0 + 0.12 * k / sides, u0 + 0.12 * (k + 1) / sides
            q = [rings[i][k], rings[i][k + 1], rings[i + 1][k + 1], rings[i + 1][k]]
            uvs = [(ua, s / 2), (ub, s / 2), (ub, (s + seg) / 2), (ua, (s + seg) / 2)]
            if normal_sign < 0: q, uvs = q[::-1], uvs[::-1]
            b.face(q, uvs, mat)
        s += seg

def strip(b, pts_a, pts_b, mat, vscale=1.0, flip=False):
    """Quads between two matching polylines; u along them (metres), v across."""
    s = 0.0
    for i in range(len(pts_a) - 1):
        a0, a1, b0, b1 = (Vector(p) for p in (pts_a[i], pts_a[i + 1], pts_b[i], pts_b[i + 1]))
        seg = (a1 - a0).length
        w0, w1 = (b0 - a0).length * vscale, (b1 - a1).length * vscale
        q, uvs = [a0, a1, b1, b0], [(s, 0), (s + seg, 0), (s + seg, w1), (s, w0)]
        if flip: q, uvs = q[::-1], uvs[::-1]
        b.quad(*q, mat, uvs)
        s += seg

# --------------------------------------------------------------------------------------------------------- the plan
A, B, R = 17.5, 32.5, 12.0          # the summit: half-width (E-W), half-length (N-S), corner radius [V size; corners U]

def edge_wobble(x, y):
    """How far the summit's true edge lies outside the regular rounded rectangle here: a slow, hand-made
    irregularity of a metre or two, so the rampart and the wall are not drawn with a compass [U]."""
    return 1.7 * noise.noise(Vector((x / 22, y / 22, 7.7))) + 0.6 * noise.noise(Vector((x / 9, y / 9, 2.9)))

def sdf(x, y):
    """Signed distance from the summit's edge (an irregular rounded rectangle): negative inside."""
    return sdf_regular(x, y) - edge_wobble(x, y)

def sdf_regular(x, y):
    qx, qy = abs(x) - (A - R), abs(y) - (B - R)
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - R

def rr_path(off, step=1.2, gap=0.0):
    """The rounded rectangle offset by `off` from the summit's edge, as a polyline, counter-clockwise from the
    south side's middle; with gap, it starts at x=+gap and ends at x=-gap on the south side (the gate)."""
    a, b, r = A - R, B - R, R + off
    pts = []
    def line(p, q):
        n = max(1, int(math.ceil((Vector(q) - Vector(p)).length / step)))
        for i in range(n): pts.append(Vector(p).lerp(Vector(q), i / n))
    def arc(cx, cy, a0):
        n = max(4, int(math.ceil(r * math.pi / 2 / step)))
        for i in range(n):
            t = a0 + math.pi / 2 * i / n
            pts.append(Vector((cx + r * math.cos(t), cy + r * math.sin(t), 0)))
    line((gap, -b - r, 0), (a, -b - r, 0)); arc(a, -b, -math.pi / 2)
    line((a + r, -b, 0), (a + r, b, 0)); arc(a, b, 0)
    line((a, b + r, 0), (-a, b + r, 0)); arc(-a, b, math.pi / 2)
    line((-a - r, b, 0), (-a - r, -b, 0)); arc(-a, -b, math.pi)
    line((-a, -b - r, 0), (-gap, -b - r, 0)); pts.append(Vector((-gap, -b - r, 0)))
    return pts

def ss(t):
    t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)

# The hill below the summit, by direction: how far it drops (H) and over what distance (L). [U] Steep to the Vilnia
# (west) and the Neris (north); a saddle to Karigailos and Stalo (east); the plateau south of Three Crosses.
SLOPES = [(0, 24, 60), (45, 50, 85), (90, 60, 105), (135, 62, 75), (180, 63, 55), (225, 52, 75), (270, 17, 55), (315, 26, 70)]
def slope_params(th):
    deg = math.degrees(th) % 360
    for i in range(len(SLOPES)):
        a0, h0, l0 = SLOPES[i]; a1, h1, l1 = SLOPES[(i + 1) % len(SLOPES)]
        a1e = a1 if a1 > a0 else a1 + 360
        if a0 <= deg < a1e:
            t = ss((deg - a0) / (a1e - a0))
            return h0 + (h1 - h0) * t, l0 + (l1 - l0) * t
    return SLOPES[0][1], SLOPES[0][2]

RIDGES = [math.radians(a) for a in (45, 90, 135)]      # ridges 10 m wide running off NE, N, NW [V today's survey]
def hill(x, y):
    d = sdf(x, y)
    t = max(0.0, d - 8.0)
    if t <= 0: return 0.0
    H, L = slope_params(math.atan2(y, x))
    u = t / L
    f = 1 - (1 + 4 * u) * math.exp(-4 * u)
    for a in RIDGES:
        dx, dy = math.cos(a), math.sin(a)
        along = x * dx + y * dy
        if along <= 0: continue
        perp = abs(x * dy - y * dx)
        f *= 1 - 0.28 * math.exp(-(perp / 7.0) ** 2) * ss(t / 18)
    return -H * f

def rampart(d):
    """The clay rampart: 4 m high, 17 m at the base [V]; outside the summit's edge [U]. Inner slope 5 m, crest 5 m."""
    if d <= 0 or d >= 17: return 0.0
    if d < 5: return 4 * ss(d / 5)
    if d < 10: return 4.0
    return 4 * (1 - ss((d - 10) / 7))

ROAD_HALF = 1.9
RIVER_X = -85.0                      # the Vilnia, ~80 m west of the summit, flowing north (the map page) [U line]
def height(x, y):
    d = sdf(x, y)
    h = hill(x, y) + rampart(d)
    amp = ss((d - 14) / 25)
    # gullies and spurs on the slopes, a few metres deep, and small lumps
    h += amp * (3.5 * noise.noise(Vector((x / 45, y / 45, 0.3))) + 1.2 * noise.noise(Vector((x / 16, y / 16, 1.7))) + 0.3 * noise.noise(Vector((x / 5, y / 5, 3.3))))
    # gullies running down the steep slopes, as rain cuts them in clay; deeper where the hill falls further [U]
    H, _ = slope_params(math.atan2(y, x))
    r = math.hypot(x, y); th = math.atan2(y, x)
    g = max(0.0, 1 - abs(noise.noise(Vector((math.cos(th) * 7.5, math.sin(th) * 7.5, r / 75)))) * 2.2) ** 3
    h -= 7.0 * (H / 63) ** 2 * ss((d - 16) / 22) * g * ss((h + 60) / 8)
    if d < 0: h += 0.08 * noise.noise(Vector((x / 6, y / 6, 4.1)))
    if y < -30:                      # the road up from the plateau, through the rampart under the gate tower
        w = 1 - ss((abs(x) - ROAD_HALF) / 0.6)
        if w > 0:
            road = hill(0.0, y) + 0.4 * ss((-y - 60) / 40) * noise.noise(Vector((0, y / 20, 2.2)))
            h = h * (1 - w) + road * w
    rx = abs(x - RIVER_X)
    if rx < 30:
        bank = -63.4 + 0.22 * max(0.0, rx - 7) ** 1.25
        h = min(h, bank)
    return h

def is_yard(x, y):
    return sdf(x, y) < 0.6 or (y < -30 and abs(x) < ROAD_HALF + 0.4)

# --------------------------------------------------------------------------------------------------------- the hill
RADIUS, FLOOR = 160.0, -82.0
def build_terrain():
    b = Builder('kp_hill')
    radii = []
    r = 0.6
    while r < 62: radii.append(r); r += 0.8
    while r < RADIUS: radii.append(r); r += 0.8 + (r - 62) * 0.035
    radii.append(RADIUS)
    N = 440
    centre = b.vert((0, 0, height(0, 0)))
    rings = []
    for r in radii:
        ring = []
        for k in range(N):
            a = 2 * math.pi * k / N
            x, y = r * math.cos(a), r * math.sin(a)
            ring.append(b.vert((x, y, height(x, y))))
        rings.append(ring)
    def uvs(idx, s):
        p = [Vector(b.v[i]) for i in idx]
        n = (p[1] - p[0]).cross(p[-1] - p[0])
        if n.length < 1e-9 or abs(n.normalized().z) > 0.72: return [(q.x / s, q.y / s) for q in p]
        n.normalize()
        if abs(n.x) > abs(n.y): return [(q.y / s, q.z / s) for q in p]
        return [(q.x / s, q.z / s) for q in p]
    def mat_of(idx):
        cx = sum(b.v[i][0] for i in idx) / len(idx); cy = sum(b.v[i][1] for i in idx) / len(idx)
        return 'yard' if is_yard(cx, cy) else 'grass'
    for k in range(N):
        idx = [centre, rings[0][k], rings[0][(k + 1) % N]]
        m = mat_of(idx); b.face(idx, uvs(idx, 5 if m == 'yard' else 7), m)
    for i in range(len(rings) - 1):
        for k in range(N):
            idx = [rings[i][k], rings[i + 1][k], rings[i + 1][(k + 1) % N], rings[i][(k + 1) % N]]
            m = mat_of(idx); b.face(idx, uvs(idx, 5 if m == 'yard' else 7), m)
    # the model's cut edge and base, like a museum diorama
    outer = rings[-1]; s = 0.0
    bottom = [b.vert((b.v[i][0], b.v[i][1], FLOOR)) for i in outer]
    for k in range(N):
        i0, i1, j0, j1 = outer[k], outer[(k + 1) % N], bottom[k], bottom[(k + 1) % N]
        seg = 2 * math.pi * RADIUS / N
        b.face([i0, j0, j1, i1], [(s / 5, b.v[i0][2] / 5), (s / 5, FLOOR / 5), ((s + seg) / 5, FLOOR / 5), ((s + seg) / 5, b.v[i1][2] / 5)], 'earth')
        s += seg
    b.face(bottom[::-1], [(b.v[i][0] / 10, b.v[i][1] / 10) for i in bottom[::-1]], 'earth')
    ob = b.build(smooth_angle=80)
    if '--no-decimate' not in argv:
        dec = ob.modifiers.new('decimate', 'DECIMATE'); dec.ratio = 0.38
    return ob

def build_water():
    b = Builder('kp_river')
    half = 8.5; z = -62.9
    pts_l, pts_r = [], []
    ymax = math.sqrt(RADIUS ** 2 - (RIVER_X - half) ** 2) - 0.3
    for i in range(41):
        y = -ymax + 2 * ymax * i / 40
        wob = 1.5 * math.sin(y / 37)
        for side, lst in ((-half, pts_l), (half, pts_r)):
            x = RIVER_X + wob + side
            yy = max(-math.sqrt(max(RADIUS ** 2 - x * x, 0)) + 0.3, min(math.sqrt(max(RADIUS ** 2 - x * x, 0)) - 0.3, y))
            lst.append((x, yy, z))
    strip(b, pts_l, pts_r, 'water', flip=True)
    return b.build()

# --------------------------------------------------------------------------------------------------- the wall [V/U]
CREST = 7.5                       # the rampart's crest line, offset from the summit's edge
WALL_IN, WALL_OUT = 6.0, 9.0      # the log-crib wall, 3 m thick [U]
BASE_Z, TOP_Z = 3.8, 8.0          # 4 m above the crest [V: at least 3-4 m]
GATE_HALF = 2.6                   # the gate tower's half-width (E-W)

def offset_path(path, off):
    """Points of the centre path pushed out to offset `off` from the summit's edge (the path is at CREST)."""
    out = []
    for i, p in enumerate(path):
        a = path[max(i - 1, 0)]; c = path[min(i + 1, len(path) - 1)]
        t = (c - a); t.z = 0; t.normalize()
        n = Vector((t.y, -t.x, 0))          # right of a counter-clockwise path: outwards
        out.append(p + n * (off - CREST + edge_wobble(p.x, p.y)))
    return out

def build_wall():
    b = Builder('kp_wall')
    path = rr_path(CREST, step=1.0, gap=GATE_HALF)
    inner, outer = offset_path(path, WALL_IN), offset_path(path, WALL_OUT)
    at = lambda pts, z: [Vector((p.x, p.y, z)) for p in pts]
    # outer face: clay daub from below the crest to the breastwork's top. It keeps the faint ribs of the log courses
    # under it, thicker in places, as daub laid by hand does.
    SLIT_Z, TOPB = 8.95, 9.6
    nrm_out = []
    for i, p in enumerate(outer):
        a = outer[max(i - 1, 0)]; c = outer[min(i + 1, len(outer) - 1)]
        t = (c - a); t.z = 0; t.normalize(); nrm_out.append(Vector((t.y, -t.x, 0)))
    rows, z = [], BASE_Z - 0.6
    while z < TOPB - 1e-6:
        rows.append(z); z += 0.15
    rows.append(TOPB)
    def row(z):
        rib = 0.5 + 0.5 * math.cos(2 * math.pi * (z - BASE_Z) / 0.3) if BASE_Z < z < TOPB - 0.1 else 0.5
        return [Vector((p.x, p.y, z)) + n * (0.045 * rib * (0.6 + 0.4 * noise.noise(Vector((p.x / 6, p.y / 6, z / 3))))
                                             + 0.03 * noise.noise(Vector((p.x / 2.5, p.y / 2.5, z / 1.5))))
                for p, n in zip(outer, nrm_out)]
    prev = row(rows[0])
    for z in rows[1:]:
        cur = row(z); strip(b, prev, cur, 'plaster', flip=True); prev = cur
    # loopholes, narrow and tall, every 2.4 m [U]
    acc, nxt = 0.0, 1.2
    for i in range(len(outer) - 1):
        p0, p1 = outer[i], outer[i + 1]; seg = (p1 - p0).length
        while acc + seg >= nxt:
            t = (nxt - acc) / seg; p = p0.lerp(p1, t); n = nrm_out[i]
            tang = (p1 - p0); tang.z = 0; tang.normalize(); q = p + n * 0.1
            b.quad(Vector((q.x, q.y, SLIT_Z - 0.28)) + tang * 0.09, Vector((q.x, q.y, SLIT_Z - 0.28)) - tang * 0.09,
                   Vector((q.x, q.y, SLIT_Z + 0.28)) - tang * 0.09, Vector((q.x, q.y, SLIT_Z + 0.28)) + tang * 0.09, 'dark')
            nxt += 2.4
        acc += seg
    # breastwork's inner face and its top
    bw_in = offset_path(path, WALL_OUT - 0.25)
    strip(b, at(bw_in, TOP_Z), at(bw_in, TOPB), 'boards')
    strip(b, at(bw_in, TOPB), at(outer, TOPB), 'boards')
    # the walk on top of the cribs
    strip(b, at(inner, TOP_Z), at(bw_in, TOP_Z), 'boards')
    # inner face: a flat backing, half-logs laid along it, and the cribs' cross walls showing as log ends
    strip(b, at(inner, BASE_Z), at(inner, TOP_Z), 'logs')
    r = 0.15
    z = BASE_Z + r
    while z < TOP_Z - 0.05:
        log_path(b, at(inner, z), r, sides=4, half=True, normal_sign=1.0)
        z += 2 * r * 0.97
    acc, nxt = 0.0, 1.6
    for i in range(len(inner) - 1):
        p0, p1 = inner[i], inner[i + 1]; seg = (p1 - p0).length
        while acc + seg >= nxt:
            t = (nxt - acc) / seg; p = p0.lerp(p1, t)
            tang = (p1 - p0); tang.z = 0; tang.normalize(); nrm = Vector((-tang.y, tang.x, 0))
            z = BASE_Z + r
            while z < TOP_Z - 0.05:
                q = Vector((p.x, p.y, z))
                log(b, q - nrm * 0.05, q + nrm * 0.38, r * 0.95, sides=6, caps=True)
                z += 2 * r * 0.97
            nxt += 3.6
        acc += seg
    # doors into the cribs, from the rampart's top, every few bays [U]
    acc, nxt = 0.0, 3.4
    for i in range(len(inner) - 1):
        p0, p1 = inner[i], inner[i + 1]; seg = (p1 - p0).length
        while acc + seg >= nxt:
            t = (nxt - acc) / seg; p = p0.lerp(p1, t)
            tang = (p1 - p0); tang.z = 0; tang.normalize(); nrm = Vector((-tang.y, tang.x, 0))
            q = p + nrm * 0.17; z0 = BASE_Z + 0.05
            b.quad(Vector((q.x, q.y, z0)) - tang * 0.5, Vector((q.x, q.y, z0)) + tang * 0.5,
                   Vector((q.x, q.y, z0 + 1.7)) + tang * 0.5, Vector((q.x, q.y, z0 + 1.7)) - tang * 0.5, 'boards')
            for side in (-0.58, 0.58):
                log(b, Vector((q.x, q.y, z0)) + tang * side, Vector((q.x, q.y, z0 + 1.85)) + tang * side, 0.07, sides=5)
            log(b, Vector((q.x, q.y, z0 + 1.82)) - tang * 0.75, Vector((q.x, q.y, z0 + 1.82)) + tang * 0.75, 0.08, sides=5)
            nxt += 14.4
        acc += seg
    # the gallery roof: boards from above the breastwork down over the walk; posts carry it [U]
    ROOF_OUT, ROOF_IN = 10.75, 9.35
    eave_out, eave_in = offset_path(path, WALL_OUT + 0.45), offset_path(path, WALL_IN - 0.55)
    strip(b, at(eave_in, ROOF_IN), at(eave_out, ROOF_OUT), 'boards', flip=True)
    strip(b, at(eave_in, ROOF_IN - 0.08), at(eave_out, ROOF_OUT - 0.08), 'boards')
    strip(b, at(eave_out, ROOF_OUT - 0.08), at(eave_out, ROOF_OUT), 'boards', flip=True)
    strip(b, at(eave_in, ROOF_IN - 0.08), at(eave_in, ROOF_IN), 'boards')
    post_out, post_in = offset_path(path, WALL_OUT - 0.15), offset_path(path, WALL_IN + 0.15)
    acc, nxt = 0.0, 0.9
    for i in range(len(path) - 1):
        seg = (path[i + 1] - path[i]).length
        while acc + seg >= nxt:
            t = (nxt - acc) / seg
            po = post_out[i].lerp(post_out[i + 1], t); pi = post_in[i].lerp(post_in[i + 1], t)
            log(b, (po.x, po.y, TOPB - 0.05), (po.x, po.y, ROOF_OUT - 0.1), 0.09, sides=5)
            log(b, (pi.x, pi.y, TOP_Z - 0.02), (pi.x, pi.y, ROOF_IN - 0.05), 0.11, sides=5)
            nxt += 1.8
        acc += seg
    # ladders up the inner face [U]
    for frac in (0.18, 0.47, 0.8):
        i = int(len(inner) * frac); p, q = inner[i], inner[i + 1]
        tang = (q - p); tang.z = 0; tang.normalize(); nrm = Vector((-tang.y, tang.x, 0))
        foot = p + nrm * 2.4; foot.z = height(foot.x, foot.y) - 0.05
        for side in (-0.28, 0.28):
            log(b, foot + tang * side, Vector((p.x, p.y, TOP_Z + 0.6)) + tang * side + nrm * 0.15, 0.05, sides=5)
        for k in range(1, 13):
            t = k / 13
            a = foot.lerp(Vector((p.x, p.y, TOP_Z + 0.6)) + nrm * 0.15, t)
            log(b, a - tang * 0.3, a + tang * 0.3, 0.035, sides=4, caps=False)
    # wall ends against the gate tower
    for p_in, p_out in ((inner[0], outer[0]), (inner[-1], outer[-1])):
        b.quad(Vector((p_in.x, p_in.y, BASE_Z)), Vector((p_out.x, p_out.y, BASE_Z)), Vector((p_out.x, p_out.y, TOPB)), Vector((p_in.x, p_in.y, TOPB)), 'logs')
    return b.build()

# ---------------------------------------------------------------------------------------------- log buildings [U]
def log_frame(b, cx, cy, w, l, z0, z1, rot=0.0, r=0.16, openings=(), over=0.32):
    """Log walls w (along local x) by l (local y), courses crossing at notched corners. openings: (side, u0, u1,
    zt) cut out of the courses below zt; side is 'n','s','e','w', u along the side from its local -x/-y end."""
    c, s = math.cos(rot), math.sin(rot)
    P = lambda x, y, z: Vector((cx + x * c - y * s, cy + x * s + y * c, z))
    hw, hl = w / 2, l / 2
    z = z0 + r
    while z < z1:
        for side in ('s', 'n', 'w', 'e'):
            zz = z + (r if side in 'we' else 0)     # the cross walls ride half a log higher: the notched corners
            if zz > z1 + r: continue
            if side in 'sn':
                y = -hl if side == 's' else hl; span = (-hw - over, hw + over)
                cuts = sorted((o[1] - hw, o[2] - hw) for o in openings if o[0] == side and zz < o[3])
                segs, a = [], span[0]
                for u0, u1 in cuts: segs.append((a, u0)); a = u1
                segs.append((a, span[1]))
                for a0, a1 in segs:
                    if a1 - a0 > 0.2: log(b, P(a0, y, zz), P(a1, y, zz), r)
            else:
                x = -hw if side == 'w' else hw; span = (-hl - over, hl + over)
                cuts = sorted((o[1] - hl, o[2] - hl) for o in openings if o[0] == side and zz < o[3])
                segs, a = [], span[0]
                for u0, u1 in cuts: segs.append((a, u0)); a = u1
                segs.append((a, span[1]))
                for a0, a1 in segs:
                    if a1 - a0 > 0.2: log(b, P(x, a0, zz), P(x, a1, zz), r)
        z += 2 * r * 0.96
    return P

def gable_roof(b, P, hw, hl, z_eave, pitch_deg, over_e=0.55, over_g=0.4, mat='boards', gable_mat='boards'):
    """A gable roof over a w x l frame, ridge along local y. Boards run down the slope."""
    rise = (hw + over_e) * math.tan(math.radians(pitch_deg))
    ze = z_eave - over_e * math.tan(math.radians(pitch_deg))
    zr = z_eave + hw * math.tan(math.radians(pitch_deg))
    y0, y1 = -hl - over_g, hl + over_g
    for sgn in (-1, 1):
        e0, e1 = P(sgn * (hw + over_e), y0, ze), P(sgn * (hw + over_e), y1, ze)
        r0, r1 = P(0, y0, zr), P(0, y1, zr)
        slope = (r0 - e0).length
        uv = [(0, 0), (y1 - y0, 0), (y1 - y0, slope), (0, slope)]
        q = [e0, e1, r1, r0] if sgn > 0 else [e1, e0, r0, r1]
        b.quad(*q, mat, [(v * 0.5, u * 0.5) for u, v in uv])
        th = Vector((0, 0, -0.09))
        b.quad(*[p + th for p in q[::-1]], mat, [(v * 0.5, u * 0.5) for u, v in uv[::-1]])
        b.quad(e0 + th, e1 + th, e1, e0, mat) if sgn > 0 else b.quad(e1 + th, e0 + th, e0, e1, mat)
    # gables: vertical boards, closing the triangle above the top course
    for y, flip in ((-hl, True), (hl, False)):
        pts = [P(-hw, y, z_eave), P(hw, y, z_eave), P(0, y, zr)]
        if flip: pts = pts[::-1]
        b.tri(*pts, gable_mat)
    return zr

def house(b, cx, cy, w, l, rot, wall_h=2.5, pitch=42, door_side='s', z0=None):
    if z0 is None: z0 = min(height(cx + dx, cy + dy) for dx in (-w / 2, w / 2) for dy in (-l / 2, l / 2)) - 0.1
    u_mid = (w if door_side in 'sn' else l) / 2
    P = log_frame(b, cx, cy, w, l, z0, z0 + wall_h, rot, openings=[(door_side, u_mid - 0.5, u_mid + 0.5, z0 + 1.75)])
    # the door: planks set back in the opening, a dark gap round them
    hw, hl = w / 2, l / 2
    if door_side in 'sn':
        y = (-hl if door_side == 's' else hl) * 0.98
        b.quad(P(-0.5, y, z0), P(0.5, y, z0), P(0.5, y, z0 + 1.8), P(-0.5, y, z0 + 1.8), 'boards')
        b.quad(P(0.5, y * 0.96, z0), P(-0.5, y * 0.96, z0), P(-0.5, y * 0.96, z0 + 1.8), P(0.5, y * 0.96, z0 + 1.8), 'dark')
    else:
        x = (-hw if door_side == 'w' else hw) * 0.98
        b.quad(P(x, 0.5, z0), P(x, -0.5, z0), P(x, -0.5, z0 + 1.8), P(x, 0.5, z0 + 1.8), 'boards')
    gable_roof(b, P, hw, hl, z0 + wall_h + 0.1, pitch)
    # a floor plate under the bottom course so the house sits on the ground
    b.box(((P(0, 0, 0).x), P(0, 0, 0).y, z0 - 0.1), (w, l, 0.3), 'logs', rot=rot, faces=('+z',))

def build_houses():
    b = Builder('kp_houses')
    # (x, y, w, l, rotation deg, wall height, door side) — the lord's hall at the north, rows along the walls [U]
    layout = [
        (0.0, 19.0, 9.0, 13.0, 0, 3.3, 's'),
        (-11.0, -19.0, 6.0, 5.0, 2, 2.4, 'e'), (-11.5, -8.0, 5.0, 7.0, -3, 2.4, 'e'), (-11.0, 3.5, 6.0, 6.0, 1, 2.5, 'e'),
        (11.0, -17.0, 6.0, 6.0, -2, 2.4, 'w'), (11.5, -5.0, 5.0, 7.5, 3, 2.5, 'w'), (11.0, 7.5, 5.5, 5.5, -1, 2.3, 'w'),
        (8.5, 22.5, 4.0, 4.0, 4, 2.2, 's'), (-9.0, 21.0, 4.5, 6.5, -4, 2.3, 'e'),
    ]
    for x, y, w, l, rdeg, wh, door in layout:
        house(b, x, y, w, l, math.radians(rdeg), wh, 44 if w < 7 else 40, door)
    # the well: a log crib, a post and a sweep [U]
    z = height(1.5, -6) - 0.05
    log_frame(b, 1.5, -6, 1.5, 1.5, z, z + 0.85, 0.3, r=0.11, over=0.2)
    b.box((1.5, -6, z + 0.5), (1.1, 1.1, 0.02), 'dark', rot=0.3, faces=('+z',))
    post = Vector((3.4, -5.0, z))
    log(b, post, post + Vector((0, 0, 3.2)), 0.12)
    log(b, post + Vector((2.6, 1.0, 1.4)), post + Vector((-2.4, -1.1, 4.6)), 0.07, sides=5)
    # a woodpile and a cart-less yard: a few logs stacked by the hall [U]
    for k in range(6):
        zz = height(-5.5, 13.5) + 0.12 + 0.22 * (k // 3)
        x0 = -6.6 + 0.24 * (k % 3) + 0.12 * (k // 3)
        log(b, (x0, 12.5, zz), (x0, 14.5, zz), 0.11, sides=6)
    return b.build()

def build_gate():
    """The gate tower over the road through the rampart, on the south side [U]."""
    b = Builder('kp_gate')
    cy = -(B + CREST) - edge_wobble(0, -(B + CREST))      # on the crest line, at the south
    w, l = 2 * GATE_HALF + 0.3, 6.6
    z0 = height(0, cy) - 0.2
    opening = 3.2
    P = log_frame(b, 0, cy, w, l, z0, z0 + 9.0, 0.0, r=0.17,
                  openings=[('s', w / 2 - 1.5, w / 2 + 1.5, z0 + opening), ('n', w / 2 - 1.5, w / 2 + 1.5, z0 + opening)])
    # lintels over the passage
    for y in (-l / 2, l / 2):
        log(b, P(-1.8, y, z0 + opening + 0.12), P(1.8, y, z0 + opening + 0.12), 0.2)
    # the leaves, open inward against the passage's sides
    for sgn in (-1, 1):
        hinge = P(sgn * 1.5, -l / 2 + 0.25, z0)
        b.box((hinge.x - sgn * 0.08, hinge.y + 0.75, z0 + 1.6), (0.12, 1.5, 3.1), 'boards')
    # the passage's ceiling
    b.box((0, cy, z0 + opening + 0.35), (w - 0.3, l - 0.3, 0.12), 'boards', faces=('-z',))
    # the fighting storey, jettied out on beams, boarded with slits [U]
    zf, zt = z0 + 9.0, z0 + 11.6
    ow, ol = w + 1.3, l + 1.3
    for k in range(5):
        x = -w / 2 + w * k / 4
        log(b, (x, cy - ol / 2 - 0.1, zf - 0.15), (x, cy + ol / 2 + 0.1, zf - 0.15), 0.14, sides=6)
    b.box((0, cy, zf), (ow, ol, 0.14), 'boards', faces=('-z', '+z'))
    for (x0, y0, x1, y1) in ((-ow / 2, -ol / 2, ow / 2, -ol / 2), (ow / 2, -ol / 2, ow / 2, ol / 2), (ow / 2, ol / 2, -ow / 2, ol / 2), (-ow / 2, ol / 2, -ow / 2, -ol / 2)):
        a, c = Vector((x0, cy + y0, 0)), Vector((x1, cy + y1, 0))
        L = (c - a).length; n = int(L / 1.2)
        for k in range(n):
            p0, p1 = a.lerp(c, k / n), a.lerp(c, (k + 1) / n)
            mid0, mid1 = p0.lerp(p1, 0.42), p0.lerp(p1, 0.58)
            V = lambda p, z: Vector((p.x, p.y, z))
            b.quad(V(p0, zf), V(p1, zf), V(p1, zf + 1.3), V(p0, zf + 1.3), 'boards')
            b.quad(V(p0, zf + 1.85), V(p1, zf + 1.85), V(p1, zt), V(p0, zt), 'boards')
            b.quad(V(p0, zf + 1.3), V(mid0, zf + 1.3), V(mid0, zf + 1.85), V(p0, zf + 1.85), 'boards')
            b.quad(V(mid1, zf + 1.3), V(p1, zf + 1.3), V(p1, zf + 1.85), V(mid1, zf + 1.85), 'boards')
            b.quad(V(mid0, zf + 1.3), V(mid1, zf + 1.3), V(mid1, zf + 1.85), V(mid0, zf + 1.85), 'dark')
            # inside faces
            nrm = Vector((-(c - a).y, (c - a).x, 0)).normalized() * 0.06
            b.quad(V(p1 + nrm, zf), V(p0 + nrm, zf), V(p0 + nrm, zt), V(p1 + nrm, zt), 'boards')
    # the hip roof: four board slopes to a point [U]
    ew, el, ze, apex = ow / 2 + 0.7, ol / 2 + 0.7, zt - 0.35, zt + 5.2
    E = [Vector((-ew, cy - el, ze)), Vector((ew, cy - el, ze)), Vector((ew, cy + el, ze)), Vector((-ew, cy + el, ze))]
    top = Vector((0, cy, apex))
    for i in range(4):
        e0, e1 = E[i], E[(i + 1) % 4]
        L = (e1 - e0).length; h = (top - e0.lerp(e1, 0.5)).length
        b.tri(e0, e1, top, 'boards', [(0, 0), (L / 2, 0), (L / 4, h / 2)])
        b.tri(e1 + Vector((0, 0, -0.1)), e0 + Vector((0, 0, -0.1)), top + Vector((0, 0, -0.1)), 'boards', [(0, 0), (L / 2, 0), (L / 4, h / 2)])
    log(b, top + Vector((0, 0, -0.3)), top + Vector((0, 0, 1.1)), 0.06, sides=5)
    return b.build()

# ------------------------------------------------------------------------------------------------------------ build
objects = [build_terrain(), build_water(), build_wall(), build_houses(), build_gate()]

os.makedirs(os.path.dirname(OUT), exist_ok=True)
for ob in scene.objects: ob.select_set(ob in objects)
bpy.context.view_layer.objects.active = objects[0]
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=True, export_apply=True, export_yup=True,
                          export_image_format='WEBP', export_image_quality=85, export_cameras=False, export_lights=False)
tris = sum(len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.loop_triangles) if hasattr(o.data, 'loop_triangles') else 0 for o in objects)
print(f'kreivoji_pilis: wrote {OUT} ({os.path.getsize(OUT) / 1024 / 1024:.2f} MB)')

# --------------------------------------------------------------------------------------------- check renders (Cycles)
if RENDER:
    os.makedirs(RENDER, exist_ok=True)
    world = bpy.data.worlds.new('sky'); scene.world = world; world.use_nodes = True
    sky = world.node_tree.nodes.new('ShaderNodeTexSky'); sky.sky_type = 'NISHITA'
    sky.sun_elevation = math.radians(28); sky.sun_rotation = math.radians(150); sky.air_density = 1.0; sky.dust_density = 1.0
    world.node_tree.links.new(sky.outputs['Color'], world.node_tree.nodes['Background'].inputs['Color'])
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.25
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); scene.collection.objects.link(sun)
    sun.data.energy = 3.2; sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(62), 0, math.radians(150 + 90))
    scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
    scene.cycles.samples = int(arg('--samples', '48')); scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1600, 900
    scene.view_settings.view_transform = 'AgX'; scene.view_settings.exposure = -0.6
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam); scene.camera = cam
    views = {
        'overview': ((-210, -150, 95), (0, -5, -8), 32),
        'gate': ((-30, -105, 6), (0, -38, 6), 40),
        'drawing': ((-400, 25, 20), (10, 0, -2), 20),             # from the Upper Castle hill, looking east
        'yard': ((7, -26, 1.7), (-4, 12, 3), 62),
        'wall': ((-48, 14, -4), (-24, 4, 6), 45),
    }
    only = arg('--views')
    for name, (loc, tgt, lens) in views.items():
        if only and name not in only.split(','): continue
        cam.location = loc
        d = Vector(tgt) - Vector(loc)
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = lens; cam.data.clip_end = 3000
        scene.render.filepath = os.path.join(RENDER, name + '.png')
        bpy.ops.render.render(write_still=True)
        print('rendered', name)
