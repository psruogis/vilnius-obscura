#!/usr/bin/env python3
"""A ground grid of the castle hills (Kalnų parkas) for the Crooked Castle's whole-castle model.

Reads the 20 municipal 250 m LAS tiles reduced by fetch_las_tiles.py (cache/tiles/76_32-0214 ... 0297: rows 10-14,
columns 13-16 of sheet 76/32, i.e. E 583250-584250, N 6061250-6062500) and writes a 2 m grid of ground heights:

    tools/blender/data/kalnai_ground.npz   z (int16, decimetres above 60 m), measured (bool), origin, cell

With --citadel, a 1 m grid of the 450 m square round Three Crosses Hill instead (data/kreivoji_ground.npz), which
the citadel's model prefers where it reaches.

Each cell is the median of its class-2 points; cells without any (water, roofs, dense cover) are filled from their
neighbours, outward, and marked unmeasured. Row 0 is the south edge.

    SSL_CERT_FILE=... python3 fetch_las_tiles.py --out cache/points_hills.npz 76_32-0214 76_32-0215 ...
    python3 hills_grid.py
    python3 hills_grid.py --citadel
"""
import os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OX, OY = 583000.0, 6061000.0
if '--citadel' in sys.argv:     # a finer grid round Three Crosses Hill, for the citadel's own model
    OUT = os.path.join(HERE, '..', 'blender', 'data', 'kreivoji_ground.npz')
    X0, Y0, X1, Y1, CELL = 583450.0, 6061750.0, 583900.0, 6062200.0, 1.0
else:
    OUT = os.path.join(HERE, '..', 'blender', 'data', 'kalnai_ground.npz')
    X0, Y0, X1, Y1, CELL = 583250.0, 6061250.0, 584250.0, 6062500.0, 2.0
TILES = [f'76_32-{r * 20 + c + 1:04d}' for r in range(10, 15) for c in range(13, 17)]

nx, ny = int((X1 - X0) / CELL), int((Y1 - Y0) / CELL)
xs, ys, zs = [], [], []
for t in TILES:
    f = os.path.join(HERE, 'cache', 'tiles', t + '.npz')
    if not os.path.exists(f): print(f'{t}: missing, left to be filled'); continue
    p = np.load(f)
    g = p['c'] == 2
    xs.append(p['x'][g] / 100 + OX); ys.append(p['y'][g] / 100 + OY); zs.append(p['z'][g] / 100)
X, Y, Z = (np.concatenate(a) for a in (xs, ys, zs))
ix = np.clip(((X - X0) / CELL).astype(int), 0, nx - 1)
iy = np.clip(((Y - Y0) / CELL).astype(int), 0, ny - 1)
flat = iy * nx + ix
order = np.lexsort((Z, flat))
fs, zz = flat[order], Z[order]
cells = np.arange(nx * ny)
starts, ends = np.searchsorted(fs, cells), np.searchsorted(fs, cells, side='right')
cnt = ends - starts
grid = np.full(nx * ny, np.nan)
grid[cnt > 0] = zz[(starts + (cnt - 1) // 2)[cnt > 0]]
grid = grid.reshape(ny, nx)
measured = ~np.isnan(grid)
print(f'{len(Z):,} ground points; {measured.mean() * 100:.1f} % of {nx} x {ny} cells measured')

# fill holes outward: each pass gives an empty cell the mean of its measured (or already filled) neighbours
while np.isnan(grid).any():
    pad = np.pad(grid, 1, constant_values=np.nan)
    nb = np.stack([pad[1 + dy:1 + dy + ny, 1 + dx:1 + dx + nx] for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy])
    have = ~np.isnan(nb)
    mean = np.where(have.any(0), np.nansum(nb, 0) / np.maximum(have.sum(0), 1), np.nan)
    hole = np.isnan(grid) & ~np.isnan(mean)
    grid[hole] = mean[hole]

# Water. The Neris, wide and empty of points, is what has no ground points and lies below 92 m (the old town's
# streets are higher). The Vilnia's narrow channel is in the scan as ground (its returns are classed 2), a band some
# 3 m below its banks under trees: its centre line was read off this grid by eye (game frame X, Z), and the water is
# the cells within 7 m of it.
VILNIA = [(760, -615), (747, -630), (710, -677), (623, -710), (577, -750), (563, -797), (530, -870), (477, -917),
          (437, -943), (410, -990), (393, -1050), (370, -1097), (347, -1137), (330, -1170), (318, -1190)]
cx = X0 + (np.arange(nx) + 0.5) * CELL - 583000; cz = -(Y0 + (np.arange(ny) + 0.5) * CELL - 6061000)
GX, GZ = np.meshgrid(cx, cz)
dist = np.full(grid.shape, np.inf)
for (ax, az), (bx_, bz) in zip(VILNIA[:-1], VILNIA[1:]):
    dx, dz = bx_ - ax, bz - az
    t = np.clip(((GX - ax) * dx + (GZ - az) * dz) / (dx * dx + dz * dz), 0, 1)
    dist = np.minimum(dist, np.hypot(GX - ax - t * dx, GZ - az - t * dz))
water = (~measured & (grid < 92)) | (dist < 7.0)
def grow(m, n, within):
    for _ in range(n):
        g = m.copy(); g[1:] |= m[:-1]; g[:-1] |= m[1:]; g[:, 1:] |= m[:, :-1]; g[:, :-1] |= m[:, 1:]; m = g & within
    return m
def shrink(m, n):
    for _ in range(n):
        g = m.copy(); g[1:] &= m[:-1]; g[:-1] &= m[1:]; g[:, 1:] &= m[:, :-1]; g[:, :-1] &= m[:, 1:]; m = g
    return m
water = shrink(grow(water, 2, grid < 93), 2) | (dist < 7.0)      # close the Neris's speckled gaps
print(f'water: {water.sum() * CELL * CELL / 1e4:.2f} ha')

os.makedirs(os.path.dirname(OUT), exist_ok=True)
np.savez_compressed(OUT, z=np.round((grid - 60) * 10).astype(np.int16), measured=measured, water=water,
                    origin=np.array([X0, Y0]), cell=np.array(CELL))
print(f'ground {grid.min():.1f} to {grid.max():.1f} m; wrote {os.path.relpath(OUT)} ({os.path.getsize(OUT) / 1e6:.2f} MB)')
