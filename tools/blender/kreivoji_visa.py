"""The whole Crooked Castle after S. Lasavickas: the citadel and its outer works over the hills of Kalnų parkas.

Not run on its own: kreivoji_pilis.py runs it with --whole, in its own namespace (the builders, materials, sdf() and
the citadel's height() are that script's), and exports public/assets/models/kreivoji_pilis_visa.glb.

    blender -b -P tools/blender/kreivoji_pilis.py -- --whole

The ground is today's, from the national LiDAR (tools/lidar/hills_grid.py -> data/kalnai_ground.npz), as in the main
script, which also stands the citadel's levelled summit and rampart on it. The works follow the
reconstruction drawing as traced on the real hills (docs/research/kreivoji-pilis.md §3-4): the outer wall with its
towers, the inner wall, the spur, Bekešo Hill's ring, the round fort on Gedimino kapo kalnas, the walled way down to
a bridge over the Vilnia, the second bridge at the south end, the houses in the outer bailey and outside by the
river. All of it is conjecture [U]: no tower, gate or wall line of the outer castle has been found. The wall is the
same section as the citadel's (log cribs, a roofed gallery, clay daub outside), without the lean-to rooms.

Adapted from the drawing [U]: its citadel outline (165 x 80 m) is wider than the summit the digs give (65 x 35 m),
so here the summit keeps the main script's citadel and the drawing's outline becomes a lower ring on the slopes,
pushed out to clear the rampart; the front wall on the west slope merges with that ring; the walled way starts at it.
Frame: as the main script (origin the summit's middle at its level, 162.0 m; X east, Y north). Game frame: G() below.
"""
import numpy as np

MAT['cabin'] = material('kv_cabin', 'weathered_planks', (1.55, 1.12, 0.74), normal=1.4)    # log walls, courses as boards
MAT['trodden'] = material('kv_trodden', 'grass_ground', (0.62, 0.6, 0.38))                # the bailey's yards: worn grass

def G(X, Z):
    """Game frame (X = E - 583000, Z = -(N - 6061000)) to this model's frame."""
    return Vector((X - SUMMIT[0], -(Z - SUMMIT[1]), 0))

# Today's ground and water [V], loaded by the main script (lidar(), water_np()). Its height() already stands the
# citadel's summit and rampart on that ground; beyond them it is the ground, and the rivers' cells sit 1.6 m lower.
citadel_height = height

def height(x, y):
    if sdf(x, y) < 40: return citadel_height(x, y)
    return lidar(x, y) - (1.6 if water_np(x, y) else 0.0)

# --------------------------------------------------------------------------------------------- the plan [U]
# The drawing traced on the real hills (game frame), docs/research/kreivoji-pilis.md §3.
T = lambda pts: [G(X, Z) for X, Z in pts]
RING_TRACE = T([(625, -1036), (690, -1042), (706, -960), (700, -884), (640, -878), (627, -950)])
OUTER_TRACE = T([(628, -1040), (660, -1100), (720, -1114), (800, -1094), (870, -1052), (903, -995), (882, -920), (862, -850), (830, -782), (720, -764), (566, -767)])
INNER_TRACE = T([(700, -884), (722, -856), (760, -812), (830, -782)])
SPUR_TRACE = T([(830, -782), (950, -735)])
BEKESO, KAPO = G(716, -826), G(1015, -706)
WATCH = G(880, -650)
BRIDGE_TRACE = [G(434, -934), G(566, -767)]
RING_CLEAR = 27.0                          # how far outside the summit's edge the lower ring runs

def push_out(p, clear):
    """Move p outward from the summit until it is `clear` metres outside the summit's edge."""
    d = sdf(p.x, p.y)
    if d >= clear: return p.copy()
    r = Vector((p.x, p.y, 0)); r.normalize()
    q = p.copy()
    for _ in range(40):
        q = q + r * (clear - sdf(q.x, q.y)) * 0.9
        if abs(sdf(q.x, q.y) - clear) < 0.2: break
    return q

def spline(pts, closed=False, step=2.0, bow=0.0, centre=None):
    """Catmull-Rom through pts, sampled every `step` m. With bow, each span bulges away from `centre` by bow x its
    length: walls drawn round the hills rather than straight between the towers (the owner's note on the map)."""
    P = [Vector((p.x, p.y, 0)) for p in pts]
    if bow and centre is not None:
        Q = []
        n = len(P) if closed else len(P) - 1
        for i in range(n):
            a, b_ = P[i], P[(i + 1) % len(P)]
            m = (a + b_) / 2; out = m - centre; out.z = 0
            Q += [a, m + out.normalized() * bow * (b_ - a).length]
        if not closed: Q.append(P[-1])
        P = Q
    n = len(P)
    seg = range(n) if closed else range(n - 1)
    out = []
    for i in seg:
        p0 = P[(i - 1) % n] if closed or i > 0 else P[0]
        p1, p2 = P[i], P[(i + 1) % n]
        p3 = P[(i + 2) % n] if closed or i + 2 < n else P[-1]
        L = (p2 - p1).length; k = max(1, int(math.ceil(L / step)))
        for j in range(k):
            t = j / k; t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(out[0].copy() if closed else P[-1].copy())
    return out

BAILEY_C = G(780, -950)                    # roughly the middle of the outer bailey: walls face away from it

# ------------------------------------------------------------------------ siting the works on the ground [U]
# The drawing gives the plan in outline; the walls themselves are put where a builder on these hills would put them.
# Towers stand on the nearest high point; a wall between two towers keeps to the high ground (ridges, the brows of the
# slopes) and climbs gently, by a least-cost route over the LiDAR ground that stays within reach of the drawn line;
# a ring round a hilltop follows a contour, on the hill's shoulder; gates sit where the wall line is lowest (a saddle,
# where a road can come up); the walled way comes down a spur to the river.
import heapq
from numpy.lib.stride_tricks import sliding_window_view
PC = 2.0                                                      # the planning grid: 2 m
PXS = np.arange(-340.0, 455.0 + 1e-6, PC); PYS = np.arange(-400.0, 300.0 + 1e-6, PC)
_PX, _PY = np.meshgrid(PXS, PYS)
HP = lidar_np(_PX, _PY) - 1.6 * water_np(_PX, _PY)
_lx, _ly = loc(_PX, _PY)
_qx, _qy = np.abs(_lx) - (A - R), np.abs(_ly) - (B - R)
SDP = np.hypot(np.maximum(_qx, 0), np.maximum(_qy, 0)) + np.minimum(np.maximum(_qx, _qy), 0) - R
for _j, _i in zip(*np.nonzero(SDP < 48)): HP[_j, _i] = height(float(_PX[_j, _i]), float(_PY[_j, _i]))
WP = water_np(_PX, _PY)
def _maxfilter(a, k):
    pad = np.pad(a, k // 2, mode='edge')
    return sliding_window_view(sliding_window_view(pad, k, axis=0).max(-1), k, axis=1).max(-1)
TOPS = _maxfilter(HP, 41)                                     # the highest ground within 40 m
CELL_COST = 1.0 + 0.35 * (TOPS - HP)                          # every metre below the local top costs more
CELL_COST[WP] = 1e4
CELL_COST[SDP < 19] = 1e4                                     # not through the citadel's rampart

def pidx(p):
    return int(round((p.y - PYS[0]) / PC)), int(round((p.x - PXS[0]) / PC))
def ppt(j, i):
    return Vector((float(PXS[i]), float(PYS[j]), 0))

def snap_high(p, r=25.0):
    """The highest dry ground within r of p (a little nearer is preferred)."""
    j0, i0 = pidx(p); k = int(r / PC)
    js, is_ = slice(max(j0 - k, 0), j0 + k + 1), slice(max(i0 - k, 0), i0 + k + 1)
    d = np.hypot(_PX[js, is_] - p.x, _PY[js, is_] - p.y)
    score = np.where((d <= r) & ~WP[js, is_] & (SDP[js, is_] > 19), HP[js, is_] - 0.04 * d, -1e9)
    j, i = np.unravel_index(np.argmax(score), score.shape)
    return ppt(j + js.start, i + is_.start)

def _seg_dist(X, Y, guide):
    d = np.full(X.shape, np.inf)
    for a_, c_ in zip(guide[:-1], guide[1:]):
        dx, dy = c_.x - a_.x, c_.y - a_.y; L2 = dx * dx + dy * dy + 1e-9
        t = np.clip(((X - a_.x) * dx + (Y - a_.y) * dy) / L2, 0, 1)
        d = np.minimum(d, np.hypot(X - a_.x - t * dx, Y - a_.y - t * dy))
    return d

def route(a, c, guide=None, corridor=22.0, margin=60.0):
    """A least-cost wall line from a to c over the ground: high ground and gentle grades preferred, kept near the
    drawn line (`guide`, a polyline; a to c by default). Returns points every 2 m, smoothed."""
    guide = guide or [a, c]
    xs = [p.x for p in guide] + [a.x, c.x]; ys = [p.y for p in guide] + [a.y, c.y]
    j0, i0 = pidx(Vector((min(xs) - margin, min(ys) - margin, 0))); j1, i1 = pidx(Vector((max(xs) + margin, max(ys) + margin, 0)))
    j0, i0 = max(j0, 0), max(i0, 0); j1, i1 = min(j1, len(PYS) - 1), min(i1, len(PXS) - 1)
    H = HP[j0:j1 + 1, i0:i1 + 1]; C = CELL_COST[j0:j1 + 1, i0:i1 + 1].copy()
    dg = _seg_dist(_PX[j0:j1 + 1, i0:i1 + 1], _PY[j0:j1 + 1, i0:i1 + 1], guide)
    C += 0.03 * np.maximum(dg - corridor, 0) ** 2
    ny, nx = C.shape
    sa, sc = pidx(a), pidx(c)
    sa = (min(max(sa[0] - j0, 0), ny - 1), min(max(sa[1] - i0, 0), nx - 1)); sc = (min(max(sc[0] - j0, 0), ny - 1), min(max(sc[1] - i0, 0), nx - 1))
    C[sa] = min(C[sa], 1.0); C[sc] = min(C[sc], 1.0)          # the ends may be anywhere asked
    dist = np.full((ny, nx), np.inf); prev = {}
    dist[sa] = 0; heap = [(0.0, sa)]
    steps = [(dy, dx, PC * math.hypot(dy, dx)) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx]
    while heap:
        dcur, (j, i) = heapq.heappop(heap)
        if (j, i) == sc: break
        if dcur > dist[j, i]: continue
        for dy, dx, L in steps:
            jj, ii = j + dy, i + dx
            if not (0 <= jj < ny and 0 <= ii < nx): continue
            grade = abs(H[jj, ii] - H[j, i]) / L
            nd = dcur + L * (0.5 * (C[j, i] + C[jj, ii]) + 25.0 * grade * grade)
            if nd < dist[jj, ii]:
                dist[jj, ii] = nd; prev[(jj, ii)] = (j, i); heapq.heappush(heap, (nd, (jj, ii)))
    cells, k = [sc], sc
    while k != sa: k = prev[k]; cells.append(k)
    pts = [ppt(j + j0, i + i0) for j, i in cells[::-1]]
    pts[0], pts[-1] = a.copy(), c.copy()
    # smooth (keeping the ends), then resample every 2 m
    for _ in range(3):
        pts = [pts[0]] + [(pts[i - 1] + pts[i] * 2 + pts[i + 1]) / 4 for i in range(1, len(pts) - 1)] + [pts[-1]]
    return resample(pts, 2.0)

def resample(pts, step):
    out, acc = [pts[0].copy()], 0.0
    for p, q in zip(pts[:-1], pts[1:]):
        L = (q - p).length; t = step - acc
        while t <= L:
            out.append(p.lerp(q, t / L)); t += step
        acc = (acc + L) % step if L > 0 else acc
        acc = L - (t - step) if L > 0 else acc
    if (out[-1] - pts[-1]).length > 0.5: out.append(pts[-1].copy())
    return out

def contour_ring(centre, level_fn, rays=120, r_min=4.0, r_max=60.0, smooth=5):
    """A closed line round `centre` where the ground falls below level_fn(direction): walked out along rays,
    smoothed round the ring. Used for walls on a hill's shoulder."""
    rs = []
    for k in range(rays):
        a_ = 2 * math.pi * k / rays; dx, dy = math.cos(a_), math.sin(a_)
        r, lvl = r_min, level_fn(a_)
        while r < r_max and height(centre.x + dx * r, centre.y + dy * r) >= lvl: r += 0.75
        rs.append(r)
    rs = np.array(rs)
    for _ in range(smooth): rs = (np.roll(rs, 1) + 2 * rs + np.roll(rs, -1)) / 4
    pts = [Vector((centre.x + math.cos(2 * math.pi * k / rays) * rs[k], centre.y + math.sin(2 * math.pi * k / rays) * rs[k], 0)) for k in range(rays)]
    return resample(pts + [pts[0]], 2.0)

def hill_ring(top_guess, radius):
    """A ring round a hilltop on the contour whose mean distance from the top is about `radius`."""
    top = snap_high(top_guess, 30.0); htop = height(top.x, top.y)
    best = None
    for drop in np.arange(1.0, 14.0, 0.5):
        rs = []
        for k in range(24):
            a_ = 2 * math.pi * k / 24; r = 3.0
            while r < 60 and height(top.x + math.cos(a_) * r, top.y + math.sin(a_) * r) >= htop - drop: r += 1.0
            rs.append(r)
        err = abs(float(np.median(rs)) - radius)
        if best is None or err < best[0]: best = (err, drop)
    return top, contour_ring(top, lambda a_: htop - best[1], rays=96, r_max=radius * 2.2)

def on_path(path, p):
    return min(path, key=lambda q: (q - p).length_squared).copy()

def lowest_near(path, p, reach=60.0):
    """The lowest point of a wall line within `reach` of p: where a gate would go."""
    cand = [q for q in path if (q - p).length < reach] or [on_path(path, p)]
    return min(cand, key=lambda q: height(q.x, q.y)).copy()

def highest_between(path, lo=0.2, hi=0.8):
    n = len(path); seg = path[int(n * lo):max(int(n * lo) + 1, int(n * hi))]
    return max(seg, key=lambda q: height(q.x, q.y)).copy()

# the lower ring round the citadel hill: a contour on the hill's shoulder, about 27 m outside the summit's edge
_ring_level = float(np.median([height(p.x, p.y) for p in [push_out(Vector((math.cos(t) * 50, math.sin(t) * 50, 0)), RING_CLEAR) for t in np.linspace(0, 2 * math.pi, 48)]]))
RING_PATH = contour_ring(Vector((0, 0, 0)), lambda a_: _ring_level, rays=180, r_min=20.0, r_max=95.0, smooth=8)
RING_PATH = [push_out(p, 22.0) for p in RING_PATH]              # never on the rampart
RING_PATH = resample(RING_PATH, 2.0)
RING = [on_path(RING_PATH, push_out(p, RING_CLEAR)) for p in RING_TRACE]   # its corners, towards the drawn ones

# the outer wall: towers on the high points near the drawn ones, high ground between them
OUTER_TOWERS = [snap_high(p) for p in OUTER_TRACE[1:10]]
_south_end = OUTER_TRACE[-1]
if WP[pidx(_south_end)]:                                        # end on the river's bank, not in it
    d_ = (OUTER_TOWERS[-1] - _south_end).normalized()
    while WP[pidx(_south_end)]: _south_end = _south_end + d_ * 1.0
_outer_pts = [RING[0]] + OUTER_TOWERS + [_south_end]
OUTER_PATH = []
for p, q in zip(_outer_pts[:-1], _outer_pts[1:]):
    OUTER_PATH += route(p, q)[:-1]
OUTER_PATH.append(_outer_pts[-1].copy())
INNER_PATH = route(RING[3], OUTER_TOWERS[7], guide=[RING[3]] + INNER_TRACE[1:3] + [OUTER_TOWERS[7]])
SPUR_END = snap_high(SPUR_TRACE[1])
SPUR_PATH = route(OUTER_TOWERS[7], SPUR_END)
WATCH_AT = snap_high(WATCH, 30.0)
BEKESO_TOP, BEKESO_RING = hill_ring(BEKESO, 18.0)
KAPO_TOP, KAPO_RING = hill_ring(KAPO, 21.0)

# gates where the line is lowest near the drawn gates; more towers on long stretches, on their high points
GATE_TOWERS = [lowest_near(OUTER_PATH, G(720, -1114)), lowest_near(OUTER_PATH, G(720, -764))]
EXTRA = []
for p, q in zip(_outer_pts[:-1], _outer_pts[1:]):
    seg = route(p, q)
    if len(seg) * 2.0 > 130: EXTRA.append(highest_between(seg))
TOWERS = RING + OUTER_TOWERS + [SPUR_END, WATCH_AT] + EXTRA

def ring_point_towards(target):
    """Where a straight line from the summit to `target` crosses the lower ring."""
    d = Vector((target.x, target.y, 0)); d.normalize()
    best, bd = None, 1e9
    for p in RING_PATH:
        q = Vector((p.x, p.y, 0)); q.normalize()
        if (q - d).length < bd: best, bd = p, (q - d).length
    return best.copy()

# ------------------------------------------------------------------------------------------ the rivers and bridges
def river_crossing(p, direction, reach=90.0):
    """Along `direction` through p, the water's near and far edge (model points), or None."""
    d = Vector((direction.x, direction.y, 0)); d.normalize()
    ts = np.arange(-reach, reach, 0.5)
    xs, ys = p.x + d.x * ts, p.y + d.y * ts
    w = water_np(xs, ys)
    if not w.any(): return None
    idx = np.nonzero(w)[0]
    i0 = idx[np.argmin(np.abs(ts[idx]))]                     # the water nearest the traced point
    a = b_ = i0
    while a > 0 and w[a - 1]: a -= 1
    while b_ < len(ts) - 1 and w[b_ + 1]: b_ += 1
    return Vector((xs[a], ys[a], 0)), Vector((xs[b_], ys[b_], 0))

# --------------------------------------------------------------------------------------------- builders [U]
WALL_HALF, CRIB_H, GALLERY_H = 1.5, 4.0, 2.0
PITCH = math.tan(math.radians(48))

def curtain(b, path, outward, cut=()):
    """Lasavickas's wall along a path on the ground: log cribs 3 m thick and 4 m high, a gallery 2 m high on them
    under a gable roof, clay daub on the outer face with loopholes, logs on the inner face with small windows.
    `outward(p)` gives the outer side's normal; `cut` is a list of (point, radius) where the wall stops (gates)."""
    pts = [Vector((p.x, p.y, 0)) for p in path]
    keep = [all((p - c).length > r for c, r in cut) for p in pts]
    # runs of kept points
    runs, cur = [], []
    for p, k in zip(pts, keep):
        if k: cur.append(p)
        elif cur: runs.append(cur); cur = []
    if cur: runs.append(cur)
    for run in runs:
        if len(run) < 2: continue
        g = [height(p.x, p.y) for p in run]
        # the gallery's line, smoothed along the wall so the roof does not follow every lump
        gs = [sum(g[max(0, i - 3):i + 4]) / len(g[max(0, i - 3):i + 4]) for i in range(len(g))]
        # on a steep run the wall steps down the slope in 8 m bays, as a timber wall must, instead of sloping
        steps_ = []
        for k0 in range(0, len(gs), 4):
            blk = gs[k0:k0 + 4]; steps_ += [sum(blk) / len(blk)] * len(blk)
        for i in range(len(gs)):
            j_ = min(i + 1, len(gs) - 1); i_ = max(i - 1, 0)
            grade = abs(gs[j_] - gs[i_]) / max((run[j_] - run[i_]).length, 1e-6)
            w_ = min(1.0, max(0.0, (grade - 0.08) / 0.1))
            gs[i] = gs[i] * (1 - w_) + steps_[i] * w_
        nrm = []
        for i, p in enumerate(run):
            t = run[min(i + 1, len(run) - 1)] - run[max(i - 1, 0)]; t.z = 0; t.normalize()
            n = Vector((t.y, -t.x, 0))
            if n.dot(outward(p)) < 0: n = -n
            nrm.append(n)
        base = [min(height(p.x + n.x * s, p.y + n.y * s) for s in (-WALL_HALF, 0, WALL_HALF)) - 0.6 for p, n in zip(run, nrm)]
        crib = [z + CRIB_H for z in gs]; eave = [z + GALLERY_H for z in crib]
        at = lambda off, zs: [Vector((p.x + n.x * off, p.y + n.y * off, z)) for p, n, z in zip(run, nrm, zs)]
        out_lo, out_hi = at(WALL_HALF, base), at(WALL_HALF, eave)
        in_lo, in_hi = at(-WALL_HALF, base), at(-WALL_HALF, eave)
        strip(b, out_lo, out_hi, 'plaster', flip=_flip(run, nrm, True))
        strip(b, in_lo, in_hi, 'logs', flip=_flip(run, nrm, False))
        # the sill beam showing through the daub, and the gallery's floor line inside
        strip(b, at(WALL_HALF + 0.08, [z - 0.12 for z in crib]), at(WALL_HALF + 0.08, [z + 0.12 for z in crib]), 'logs', flip=_flip(run, nrm, True))
        # the gable roof: boards both sides, eaves 0.5 m out
        over = 0.5; half = WALL_HALF + over
        e_z = [z - over * PITCH for z in eave]; r_z = [z + WALL_HALF * PITCH for z in eave]
        e_out, ridge, e_in = at(half, e_z), at(0, r_z), at(-half, e_z)
        for lo, hi, side in ((e_out, ridge, True), (e_in, ridge, False)):
            fl = _flip(run, nrm, side)
            strip(b, lo, hi, 'boards', flip=not fl)
            strip(b, [v - Vector((0, 0, 0.1)) for v in lo], [v - Vector((0, 0, 0.1)) for v in hi], 'boards', flip=fl)
        # loopholes outside, small windows inside
        for (p, t, n), k in zip(along(run, 2.4, 1.2), range(10 ** 6)):
            i = _nearest(run, p); n = nrm[i]; z = eave[i]
            q = p + n * (WALL_HALF + 0.03)
            b.quad(Vector((q.x, q.y, z - 1.35)) - t * 0.1, Vector((q.x, q.y, z - 1.35)) + t * 0.1,
                   Vector((q.x, q.y, z - 0.75)) + t * 0.1, Vector((q.x, q.y, z - 0.75)) - t * 0.1, 'dark') if n.cross(t).z < 0 else \
            b.quad(Vector((q.x, q.y, z - 1.35)) + t * 0.1, Vector((q.x, q.y, z - 1.35)) - t * 0.1,
                   Vector((q.x, q.y, z - 0.75)) - t * 0.1, Vector((q.x, q.y, z - 0.75)) + t * 0.1, 'dark')
            if k % 2 == 0:
                q = p - n * (WALL_HALF + 0.03)
                c0, c1 = Vector((q.x, q.y, z - 1.0)), Vector((q.x, q.y, z - 0.62))
                b.quad(c0 + t * 0.22, c0 - t * 0.22, c1 - t * 0.22, c1 + t * 0.22, 'dark') if n.cross(t).z < 0 else \
                b.quad(c0 - t * 0.22, c0 + t * 0.22, c1 + t * 0.22, c1 - t * 0.22, 'dark')
        # ends: closed
        for i in (0, -1):
            poly = [out_lo[i], out_hi[i], e_out[i], ridge[i], e_in[i], in_hi[i], in_lo[i]]
            for pp in (poly, poly[::-1]): b.face([b.vert(v) for v in pp], planar_uv(pp), 'logs')

def _away_from_line(p, line):
    q = min(line, key=lambda v: (v - p).length_squared)
    v = Vector((p.x - q.x, p.y - q.y, 0))
    return v.normalized() if v.length > 1e-6 else Vector((1, 0, 0))

def _flip(run, nrm, outer):
    """strip() faces point left of the path; flip when that is not the side we want."""
    t = run[1] - run[0]; left = Vector((-t.y, t.x, 0))
    facing_out = left.dot(nrm[0]) > 0
    return facing_out == outer      # strip() faces right of the path

def _nearest(run, p):
    best, bd = 0, 1e9
    for i in range(0, len(run)):
        d = (run[i] - p).length_squared
        if d < bd: best, bd = i, d
    return best

def fighting_storey(b, cx, cy, w, l, zf, hip=4.6):
    """A boarded storey jettied out over a log tower, slits in its sides, under a hipped board roof (as the
    citadel's gate tower)."""
    zt = zf + 2.6
    ow, ol = w + 1.3, l + 1.3
    for k in range(5):
        x = cx - w / 2 + w * k / 4
        log(b, (x, cy - ol / 2 - 0.1, zf - 0.15), (x, cy + ol / 2 + 0.1, zf - 0.15), 0.14, sides=6)
    b.box((cx, cy, zf), (ow, ol, 0.14), 'boards', faces=('-z', '+z'))
    V = lambda p, z: Vector((p.x, p.y, z))
    for (x0, y0, x1, y1) in ((-ow / 2, -ol / 2, ow / 2, -ol / 2), (ow / 2, -ol / 2, ow / 2, ol / 2), (ow / 2, ol / 2, -ow / 2, ol / 2), (-ow / 2, ol / 2, -ow / 2, -ol / 2)):
        a, c = Vector((cx + x0, cy + y0, 0)), Vector((cx + x1, cy + y1, 0))
        L = (c - a).length; n = max(2, int(L / 1.4))
        for k in range(n):
            p0, p1 = a.lerp(c, k / n), a.lerp(c, (k + 1) / n)
            m0, m1 = p0.lerp(p1, 0.42), p0.lerp(p1, 0.58)
            b.quad(V(p0, zf), V(p1, zf), V(p1, zf + 1.3), V(p0, zf + 1.3), 'boards')
            b.quad(V(p0, zf + 1.85), V(p1, zf + 1.85), V(p1, zt), V(p0, zt), 'boards')
            b.quad(V(p0, zf + 1.3), V(m0, zf + 1.3), V(m0, zf + 1.85), V(p0, zf + 1.85), 'boards')
            b.quad(V(m1, zf + 1.3), V(p1, zf + 1.3), V(p1, zf + 1.85), V(m1, zf + 1.85), 'boards')
            b.quad(V(m0, zf + 1.3), V(m1, zf + 1.3), V(m1, zf + 1.85), V(m0, zf + 1.85), 'dark')
        nrm = Vector((-(c - a).y, (c - a).x, 0)).normalized() * 0.06
        b.quad(V(c + nrm, zf), V(a + nrm, zf), V(a + nrm, zt), V(c + nrm, zt), 'boards')
    ew, el, ze, apex = ow / 2 + 0.7, ol / 2 + 0.7, zt - 0.35, zt + hip
    E = [Vector((cx - ew, cy - el, ze)), Vector((cx + ew, cy - el, ze)), Vector((cx + ew, cy + el, ze)), Vector((cx - ew, cy + el, ze))]
    top = Vector((cx, cy, apex))
    for i in range(4):
        e0, e1 = E[i], E[(i + 1) % 4]
        L = (e1 - e0).length; h = (top - e0.lerp(e1, 0.5)).length
        b.tri(e0, e1, top, 'boards', [(0, 0), (L / 2, 0), (L / 4, h / 2)])
        b.tri(e1 + Vector((0, 0, -0.1)), e0 + Vector((0, 0, -0.1)), top + Vector((0, 0, -0.1)), 'boards', [(0, 0), (L / 2, 0), (L / 4, h / 2)])
    log(b, top + Vector((0, 0, -0.3)), top + Vector((0, 0, 1.0)), 0.06, sides=5)

def tower(b, p, size=5.6, above=9.0, gate_dir=None):
    """A square log tower standing over the wall: its fighting storey `above` m over the ground at its middle.
    With gate_dir (a direction), a passage through it that way."""
    g = height(p.x, p.y)
    hs = size / 2
    z0 = min(height(p.x + dx, p.y + dy) for dx in (-hs, 0, hs) for dy in (-hs, 0, hs)) - 0.3
    rot = math.atan2(gate_dir.y, gate_dir.x) - math.pi / 2 if gate_dir is not None else rnd.uniform(-0.15, 0.15)
    openings = []
    if gate_dir is not None:
        zg = g + 3.2
        openings = [('s', hs - 1.5, hs + 1.5, zg), ('n', hs - 1.5, hs + 1.5, zg)]
    P = log_frame(b, p.x, p.y, size, size, z0, g + above, rot, r=0.2, openings=openings, sides=4, caps=False)
    if gate_dir is not None:
        for y in (-hs, hs):
            log(b, P(-1.8, y, g + 3.32), P(1.8, y, g + 3.32), 0.2)
        c = P(0, 0, 0)
        b.box((c.x, c.y, g + 3.5), (size - 0.3, size - 0.3, 0.12), 'boards', rot=rot, faces=('-z',))
    # the storey is built axis-aligned in the tower's own frame: rotate by building at the centre, then turning
    first = len(b.v)
    fighting_storey(b, 0.0, 0.0, size, size, g + above)
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(first, len(b.v)):
        x, y, z = b.v[i]
        b.v[i] = (p.x + x * cr - y * sr, p.y + x * sr + y * cr, z)

def cabin(b, x, y, w, l, rot, wh=2.5, roof='boards'):
    """A small log house for the outer bailey, kept to a few faces: log walls, a gable roof, a dark doorway."""
    c, s = math.cos(rot), math.sin(rot)
    P = lambda u, v, z: Vector((x + u * c - v * s, y + u * s + v * c, z))
    hw, hl = w / 2, l / 2
    zs = [height(*P(u, v, 0).xy) for u in (-hw, hw) for v in (-hl, hl)]
    z0 = min(zs) + 0.05; zb = min(zs) - 0.8
    top = max(zs) + wh                  # downhill, the house stands on a taller log base
    corners = [P(-hw, -hl, 0), P(hw, -hl, 0), P(hw, hl, 0), P(-hw, hl, 0)]
    for i in range(4):
        a, c_ = corners[i], corners[(i + 1) % 4]
        L = (c_ - a).length
        # the planks texture turned on its side: its boards, 0.3 m apart, read as log courses
        b.quad(Vector((a.x, a.y, zb)), Vector((c_.x, c_.y, zb)), Vector((c_.x, c_.y, top)), Vector((a.x, a.y, top)), 'cabin',
               [(zb / 3.3, 0), (zb / 3.3, L / 3.3), (top / 3.3, L / 3.3), (top / 3.3, 0)])
    # the door, on the long side facing -v
    d0, d1 = P(-0.45, -hl - 0.02, 0), P(0.45, -hl - 0.02, 0)
    zd = height(*P(0, -hl, 0).xy)
    b.quad(Vector((d0.x, d0.y, zd)), Vector((d1.x, d1.y, zd)), Vector((d1.x, d1.y, zd + 1.75)), Vector((d0.x, d0.y, zd + 1.75)), 'dark')
    # roof, ridge along v (l), eaves over the long walls
    pitch = math.tan(math.radians(rnd.uniform(40, 48)))
    ov = 0.5
    ze = top - ov * pitch; zr = top + hw * pitch
    for sgn in (-1, 1):
        e0, e1 = P(sgn * (hw + ov), -hl - 0.35, ze), P(sgn * (hw + ov), hl + 0.35, ze)
        r0, r1 = P(0, -hl - 0.35, zr), P(0, hl + 0.35, zr)
        q = [e0, e1, r1, r0] if sgn > 0 else [e1, e0, r0, r1]
        b.quad(*q, roof)
        b.quad(*[v - Vector((0, 0, 0.08)) for v in q[::-1]], 'boards')
    for v_, flip in ((-hl, True), (hl, False)):
        tri = [P(-hw, v_, top), P(hw, v_, top), P(0, v_, zr)]
        uv = [(v.z / 3.3, (v - tri[0]).length / 3.3) for v in tri]
        b.tri(*(tri[::-1] if flip else tri), 'cabin', uv[::-1] if flip else uv)

def bridge(b, near, far):
    """A timber bridge on pile trestles from bank to bank, 3.6 m wide, its deck above the higher bank [U]."""
    d = far - near; d.z = 0; L0 = d.length; d.normalize()
    a, c = near - d * 7.0, far + d * 7.0
    n = Vector((-d.y, d.x, 0))
    za, zc = height(a.x, a.y), height(c.x, c.y)
    zd = max(za, zc, height(near.x, near.y), height(far.x, far.y)) + 2.4
    L = (c - a).length; k = max(2, int(L / 4.5))
    a, c = Vector((a.x, a.y, 0)), Vector((c.x, c.y, 0))
    deck = [a.lerp(c, i / k) for i in range(k + 1)]
    # ramps down to the banks
    for end, zend in ((a, za), (c, zc)):
        out = end - d * 8 if end is a else end + d * 8
        zo = height(out.x, out.y)
        q = [Vector((end.x, end.y, zd)) + n * 1.8, Vector((end.x, end.y, zd)) - n * 1.8, Vector((out.x, out.y, zo + 0.1)) - n * 1.8, Vector((out.x, out.y, zo + 0.1)) + n * 1.8]
        b.quad(*q, 'boards'); b.quad(*q[::-1], 'boards')
    strip(b, [Vector((p.x, p.y, zd)) - n * 1.8 for p in deck], [Vector((p.x, p.y, zd)) + n * 1.8 for p in deck], 'boards')
    strip(b, [Vector((p.x, p.y, zd - 0.25)) + n * 1.8 for p in deck], [Vector((p.x, p.y, zd - 0.25)) - n * 1.8 for p in deck], 'boards')
    for p in deck:
        zg = height(p.x, p.y) - 1.0
        for side in (-1.5, 1.5):
            log(b, Vector((p.x, p.y, zg)) + n * side, Vector((p.x, p.y, zd)) + n * side, 0.16, sides=6)
        log(b, Vector((p.x, p.y, zd - 0.35)) + n * 2.0, Vector((p.x, p.y, zd - 0.35)) - n * 2.0, 0.15, sides=6)
        for side in (-1.75, 1.75):
            log(b, Vector((p.x, p.y, zd)) + n * side, Vector((p.x, p.y, zd + 1.0)) + n * side, 0.07, sides=5)
    for side in (-1.75, 1.75):
        log(b, Vector((a.x, a.y, zd + 1.0)) + n * side, Vector((c.x, c.y, zd + 1.0)) + n * side, 0.07, sides=5, caps=False)

# --------------------------------------------------------------------------------------------------- assembly
BX0, BX1, BY0, BY1 = -340.0, 455.0, -400.0, 300.0     # the model's extent (game X 319-1114, Z -1254 to -554)
STEP = 1.25

def inside(poly, p):
    """Point in polygon (model x, y)."""
    x, y, ins = p.x, p.y, False
    for i in range(len(poly)):
        a, c = poly[i], poly[i - 1]
        if (a.y > y) != (c.y > y) and x < (c.x - a.x) * (y - a.y) / (c.y - a.y) + a.x: ins = not ins
    return ins

def wall_dist(p, paths):
    return min(min((Vector((q.x, q.y, 0)) - p).length for q in path[::2]) for path in paths)

def place_houses(paths, way):
    """The outer bailey's houses on the high ground east of the citadel, and some outside the south wall by the
    river [U]: on a jittered grid, where the ground is gentle and clear of the walls and towers."""
    houses = []
    bailey = [Vector((p.x, p.y, 0)) for p in OUTER_PATH] + [Vector((p.x, p.y, 0)) for p in INNER_PATH[::-1]]
    # close back along the ring's east side, from the inner wall's start to the outer wall's start
    i3 = min(range(len(RING_PATH)), key=lambda i: (RING_PATH[i] - RING[3]).length)
    i0 = min(range(len(RING_PATH)), key=lambda i: (RING_PATH[i] - RING[0]).length)
    k = i3
    while k != i0:
        bailey.append(Vector((RING_PATH[k].x, RING_PATH[k].y, 0))); k = (k + 1) % len(RING_PATH)
    def try_area(x0, x1, y0, y1, spacing, keep_p, test):
        y = y0
        while y < y1:
            x = x0
            while x < x1:
                p = Vector((x + rnd.uniform(-0.3, 0.3) * spacing, y + rnd.uniform(-0.3, 0.3) * spacing, 0))
                x += spacing
                if rnd.random() > keep_p or not test(p): continue
                gx = height(p.x + 3, p.y) - height(p.x - 3, p.y); gy = height(p.x, p.y + 3) - height(p.x, p.y - 3)
                if math.hypot(gx, gy) / 6 > 0.3: continue
                if bool(water_np(np.array([p.x]), np.array([p.y]))[0]): continue
                if wall_dist(p, paths) < 8.5 or min((t - p).length for t in TOWERS + GATE_TOWERS) < 8: continue
                if min((p - q).length for q in BEKESO_RING[::3]) < 7 or (p - BEKESO_TOP).length < 22 or (p - KAPO_TOP).length < 30: continue
                if way and min((q - p).length for q in way[::2]) < 10: continue
                rot = math.atan2(gy, gx) + math.pi / 2 + rnd.uniform(-0.25, 0.25)   # ridge along the contour
                w, l = rnd.uniform(4.2, 6.2), rnd.uniform(5.0, 8.5)
                houses.append((p, w, l, rot, rnd.uniform(2.2, 2.8), 'grass' if rnd.random() < 0.3 else 'boards'))
            y += spacing
    try_area(-30, 260, -200, 180, 11.0, 0.75, lambda p: inside(bailey, p) and sdf(p.x, p.y) > RING_CLEAR + 8)
    south = G(640, -735)                                # outside the south wall, by the river
    try_area(south.x - 80, south.x + 70, south.y - 45, south.y + 5, 12.0, 0.7,
             lambda p: not inside(bailey, p) and (p - BEKESO).length > 40 and p.y < G(0, -765).y - 8)
    return houses

def build_ground(houses):
    """Today's ground on a 1.25 m grid (the citadel's own round the summit), cut square with a diorama's base."""
    xs = np.arange(BX0, BX1 + 1e-6, STEP); ys = np.arange(BY0, BY1 + 1e-6, STEP)
    nx, ny = len(xs), len(ys)
    X, Y = np.meshgrid(xs, ys)
    Hz = lidar_np(X, Y)
    W = water_np(X, Y)
    Hz = Hz - 1.6 * W
    # the citadel's ground where it counts: compute exactly only near the summit
    lx, ly = loc(X, Y)
    qx, qy = np.abs(lx) - (A - R), np.abs(ly) - (B - R)
    sd = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - R
    for j, i in zip(*np.nonzero(sd < 48)):
        Hz[j, i] = height(float(X[j, i]), float(Y[j, i]))
    nv = nx * ny
    floor = float(Hz.min()) - 8.0
    verts = np.zeros((nv + 2 * (2 * (nx + ny) - 4), 3))
    verts[:nv, 0], verts[:nv, 1], verts[:nv, 2] = X.ravel(), Y.ravel(), Hz.ravel()
    idx = lambda j, i: j * nx + i
    J, I = np.meshgrid(np.arange(ny - 1), np.arange(nx - 1), indexing='ij')
    quads = np.stack([idx(J, I), idx(J, I + 1), idx(J + 1, I + 1), idx(J + 1, I)], -1).reshape(-1, 4)
    # material per quad: yard in the citadel and round each house, grass elsewhere
    cxq = (X[:-1, :-1] + STEP / 2).ravel(); cyq = (Y[:-1, :-1] + STEP / 2).ravel()
    yard = np.zeros(len(quads), bool)
    near = np.nonzero(sd[:-1, :-1].ravel() < 2)[0]
    for q in near: yard[q] = is_yard(float(cxq[q]), float(cyq[q]))
    for p, w, l, rot, wh, _ in houses:
        r = max(w, l) / 2 + 1.2
        m = (np.abs(cxq - p.x) < r) & (np.abs(cyq - p.y) < r)
        sel = np.nonzero(m)[0]
        yard[sel[(cxq[sel] - p.x) ** 2 + (cyq[sel] - p.y) ** 2 < r * r]] = True
    # the cut edge: walk the border counter-clockwise, a wall of earth down to the floor
    border = [idx(0, i) for i in range(nx)] + [idx(j, nx - 1) for j in range(1, ny)] + \
             [idx(ny - 1, i) for i in range(nx - 2, -1, -1)] + [idx(j, 0) for j in range(ny - 2, 0, -1)]
    base0 = nv
    for k, v in enumerate(border):
        verts[base0 + k] = (verts[v, 0], verts[v, 1], floor)
    nb = len(border)
    verts = verts[:base0 + nb]
    skirt = [(border[k], border[(k + 1) % nb], base0 + (k + 1) % nb, base0 + k) for k in range(nb)]
    me = bpy.data.meshes.new('kv_ground')
    faces = [tuple(q) for q in quads.tolist()] + [tuple(s)[::-1] for s in skirt] + [tuple(range(base0 + nb - 1, base0 - 1, -1))]
    me.from_pydata(verts.tolist(), [], faces)
    for m in ('grass', 'yard', 'earth', 'trodden'): me.materials.append(MAT[m])
    citadel = sd[:-1, :-1].ravel() < 2
    mi = np.concatenate([np.where(yard, np.where(citadel, 1, 3), 0), np.full(nb + 1, 2)]).astype(np.int32)
    me.polygons.foreach_set('material_index', mi)
    # UVs: from above on gentle ground, from the side on steep; the skirt along its length
    uvl = me.uv_layers.new(name='UVMap')
    loops = np.zeros(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', loops)
    V = verts[loops]
    nq = len(quads)
    qV = V[:nq * 4].reshape(nq, 4, 3)
    nrm = np.cross(qV[:, 1] - qV[:, 0], qV[:, 3] - qV[:, 0])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
    s = np.where(yard, 5.0, 7.0)[:, None]
    flat = np.abs(nrm[:, 2]) > 0.72
    side_x = np.abs(nrm[:, 0]) > np.abs(nrm[:, 1])
    u = np.where(flat[:, None], qV[:, :, 0], np.where(side_x[:, None], qV[:, :, 1], qV[:, :, 0])) / s
    v = np.where(flat[:, None], qV[:, :, 1], qV[:, :, 2]) / s
    uv = np.zeros((len(me.loops), 2))
    uv[:nq * 4, 0], uv[:nq * 4, 1] = u.ravel(), v.ravel()
    rest = V[nq * 4:]
    uv[nq * 4:, 0] = (rest[:, 0] + rest[:, 1]) / 5; uv[nq * 4:, 1] = rest[:, 2] / 5
    uvl.data.foreach_set('uv', uv.ravel())
    me.shade_smooth(); me.set_sharp_from_angle(angle=math.radians(80))
    me.validate(); me.update()
    ob = bpy.data.objects.new('kv_ground', me); scene.collection.objects.link(ob)
    if '--no-decimate' not in argv:
        # thin the slopes and the far ground; keep the summit, the rampart and the road whole
        vg = ob.vertex_groups.new(name='keep')
        keep = np.nonzero((sd.ravel() < 24) | ((Y.ravel() < -30) & (Y.ravel() > -110) & (np.abs(X.ravel()) < 6)))[0]
        vg.add(keep.tolist(), 1.0, 'REPLACE')
        f = len(keep) / nv                                # the ratio is of the whole mesh: count the kept part in
        dec = ob.modifiers.new('decimate', 'DECIMATE'); dec.ratio = f + float(arg('--ratio', '0.1')) * (1 - f)
        dec.vertex_group = 'keep'; dec.invert_vertex_group = True; dec.vertex_group_factor = 1000.0
    return ob, Hz, W, X, Y

def build_rivers(Hz, W, X, Y):
    """The water: a sheet over the scan's empty river cells, at the banks' foot (the filled height)."""
    sub = 2                                             # every other grid point: 2.5 m
    Ws, Hs, Xs, Ys = W[::sub, ::sub], Hz[::sub, ::sub] + 1.6 - 0.35, X[::sub, ::sub], Y[::sub, ::sub]
    ny, nx = Ws.shape
    # a cell is water if any of its corners is: the sheet runs under the banks a little
    cell = Ws[:-1, :-1] | Ws[1:, :-1] | Ws[:-1, 1:] | Ws[1:, 1:]
    # level the sheet: each point takes the lowest water height within 6 points (no steps up the banks)
    from numpy.lib.stride_tricks import sliding_window_view
    Hw = np.where(Ws, Hs, np.inf)
    pad = np.pad(Hw, 6, constant_values=np.inf)
    Hl = sliding_window_view(pad, (13, 13)).min(axis=(2, 3))
    Hl = np.where(np.isfinite(Hl), Hl, Hs)
    b = Builder('kv_water')
    vid = {}
    def V(j, i):
        if (j, i) not in vid: vid[(j, i)] = b.vert((float(Xs[j, i]), float(Ys[j, i]), float(Hl[j, i])))
        return vid[(j, i)]
    for j, i in zip(*np.nonzero(cell)):
        q = [V(j, i), V(j, i + 1), V(j + 1, i + 1), V(j + 1, i)]
        b.face(q, [(float(Xs[jj, ii]) / 10, float(Ys[jj, ii]) / 10) for jj, ii in ((j, i), (j, i + 1), (j + 1, i + 1), (j + 1, i))], 'water')
    return b.build(smooth_angle=30)

WALK_OUT = os.path.join(ROOT, 'public', 'assets', 'models', 'kreivoji_walk.json')
def write_walk(gate_ring):
    """For the walk (src/world/castle.ts): where the walker may go, where travel puts them down, and the ground's
    height there (this model's own: the levelled yard, the rampart's cut, the road), in the game's frame."""
    import json
    gx = lambda x: round(x + SUMMIT[0], 2); gz = lambda y: round(SUMMIT[1] - y, 2)
    def L(lx, ly):
        x, y = wld(lx, ly); return [gx(x), gz(y)]
    ring_ly = loc(gate_ring.x, gate_ring.y)[1]                 # the lower ring's gate, along the axis (negative)
    arrive = L(0, ring_ly - 18)
    shapes = [
        {'line': [L(0, -21), L(0, 4)], 'w': 7.0},             # the yard, clear of the houses along its sides
        {'line': [L(0, -24), L(0, ring_ly - 20)], 'w': 1.5},   # out through the gate tower, down the road, through the ring's gate
        {'circle': L(0, ring_ly - 20), 'r': 6.0},
    ]
    # heights: 0.5 m over the box round them, this model's ground, metres above sea level
    xs_, ys_ = [], []
    for lx in (-20, 20):
        for ly in (ring_ly - 30, 12):
            x, y = wld(lx, ly); xs_.append(x); ys_.append(y)
    x0, x1, y0, y1 = min(xs_), max(xs_), min(ys_), max(ys_)
    c = 0.5
    nx, ny = int((x1 - x0) / c) + 1, int((y1 - y0) / c) + 1
    h = []
    for j in range(ny):                                        # row 0 = north (smallest game Z)
        y = y1 - j * c
        for i in range(nx): h.append(round(height(x0 + i * c, y) + SUMMIT[2], 2))
    data = {'about': 'kreivoji_visa.py write_walk(): the Crooked Castle in the walk', 'shapes': shapes,
            'arrive': [*arrive, round(TURN, 4)],                  # facing up the road: the walk's yaw = atan2(-dx, -dz)
            'origin': [gx(0), gz(0), SUMMIT[2]], 'box': [gx(BX0), gz(BY1), gx(BX1), gz(BY0)],
            'ground': {'x0': gx(x0), 'z0': gz(y1), 'cell': c, 'nx': nx, 'nz': ny, 'h': h}}
    with open(WALK_OUT, 'w') as f: json.dump(data, f, separators=(',', ':'))
    print(f'kreivoji_visa: wrote {WALK_OUT} ({os.path.getsize(WALK_OUT) // 1024} KB)')

def build_whole():
    objs = []
    # the walled way: from the lower ring down a spur to a bridge over the Vilnia (game X 434)
    w_ = water_np(_PX, _PY); jj, ii = np.nonzero(w_)
    k = int(np.argmin((_PX[jj, ii] - BRIDGE_TRACE[0].x) ** 2 + (_PY[jj, ii] - BRIDGE_TRACE[0].y) ** 2))
    bank = ppt(jj[k], ii[k]); towards = (Vector((0, 0, 0)) - bank).normalized()
    while WP[pidx(bank)]: bank = bank + towards * 1.0
    way_end = bank + towards * 6.0                                # the bridgehead, 6 m back from the water
    way_start = ring_point_towards(way_end)
    way = route(way_start, way_end, corridor=35.0)
    d = (way[-1] - way[-6]); d.z = 0; d.normalize()
    cross = river_crossing(way_end, d)
    def offset(path, off):
        out = []
        for i, p in enumerate(path):
            t = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]; t.z = 0; t.normalize()
            out.append(p + Vector((-t.y, t.x, 0)) * off)
        return out
    paths = [RING_PATH, OUTER_PATH, INNER_PATH, SPUR_PATH]
    houses = place_houses(paths, way)
    print(f'kreivoji_visa: {len(houses)} houses')
    ground, Hz, W, X, Y = build_ground(houses)
    objs += [ground, build_rivers(Hz, W, X, Y)]
    # the main script's citadel on the summit
    objs += [build_wall(), build_houses(), build_gate()]
    # walls
    b = Builder('kv_walls')
    away_from = lambda c: (lambda p: (Vector((p.x, p.y, 0)) - c).normalized())
    gate_ring = ring_point_towards(Vector((*wld(0, -100), 0)))     # the road from the plateau, on the citadel's axis
    write_walk(gate_ring)
    curtain(b, RING_PATH, away_from(Vector((0, 0, 0))), cut=[(gate_ring, 3.3), (way_start, 4.2)])
    curtain(b, OUTER_PATH, away_from(BAILEY_C), cut=[(g, 3.3) for g in GATE_TOWERS])
    curtain(b, INNER_PATH, away_from(BAILEY_C))
    curtain(b, SPUR_PATH, lambda p: Vector((-0.36, -0.93, 0)))
    for side in (-1, 1):                                          # the walled way, 9 m between its walls
        side_path = offset(way, 4.5 * side)
        curtain(b, side_path, lambda p, sp=side_path, s=side: _away_from_line(p, way))
    curtain(b, BEKESO_RING, away_from(BEKESO_TOP))
    curtain(b, KAPO_RING, away_from(KAPO_TOP))
    objs.append(b.build())
    # towers and gates
    b = Builder('kv_towers')
    special = GATE_TOWERS + [gate_ring, way_start, BEKESO_TOP, KAPO_TOP, way_end]
    plain = []
    for t in TOWERS:                                              # unless a gate or another tower stands there
        if min((t - s).length for s in special + plain) > 15: plain.append(t)
    for t in plain: tower(b, t)
    print(f'kreivoji_visa: {len(plain) + len(special)} towers')
    for g in GATE_TOWERS:
        k = min(range(len(OUTER_PATH) - 1), key=lambda i: (OUTER_PATH[i] - g).length)
        tdir = OUTER_PATH[k + 1] - OUTER_PATH[k]; tdir.z = 0
        tower(b, OUTER_PATH[k], size=6.0, above=10.0, gate_dir=Vector((-tdir.y, tdir.x, 0)).normalized())
    tower(b, gate_ring, size=6.0, above=10.0, gate_dir=gate_ring.normalized())
    tower(b, way_start, size=6.2, above=10.0, gate_dir=(way[5] - way[0]).normalized())
    tower(b, BEKESO_TOP, size=6.0, above=12.0)                     # Bekešo's own tower on its top
    tower(b, KAPO_TOP, size=6.5, above=13.0)                       # the round fort's tower
    tower(b, way_end, size=6.0, above=9.0, gate_dir=d)             # the bridgehead
    objs.append(b.build())
    # houses
    b = Builder('kv_houses')
    for p, w, l, rot, wh, roof in houses: cabin(b, p.x, p.y, w, l, rot, wh, roof)
    objs.append(b.build())
    # bridges
    b = Builder('kv_bridges')
    if cross: bridge(b, *cross)
    south = BRIDGE_TRACE[1]
    sc = river_crossing(OUTER_PATH[-1], OUTER_PATH[-1] - OUTER_PATH[-8])
    if sc: bridge(b, *sc)
    objs.append(b.build())
    return objs
