#!/usr/bin/env python3
"""Grow ground_grid.json east and north over the castle hills (Kalnų parkas), for the Crooked Castle in the walk.

The new cells come from data/kalnai_ground.npz (hills_grid.py: the same 2019 municipal tiles, 2 m, aligned with this
grid). Cells this grid already measured keep their values; cells it only filled take the hills grid's where that
reaches; the corner neither covers (south-east) is filled from its neighbours. Run once, after hills_grid.py:

    python3 extend_grid_hills.py
"""
import json, os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
E1, N1 = 584250.0, 6062350.0                       # the new east and north edges

gg = json.load(open(os.path.join(HERE, 'ground_grid.json')))
e0, n0 = gg['origin']; cell = gg['cell']; nx, ny = gg['nx'], gg['ny']
old = np.array(gg['values'], dtype=np.float64).reshape(ny, nx)
om = np.array([c == '1' for c in gg['measured']]).reshape(ny, nx)
NX, NY = int(round((E1 - e0) / cell)), int(round((N1 - n0) / cell))
assert NX >= nx and NY >= ny, 'already grown'
z = np.full((NY, NX), np.nan); m = np.zeros((NY, NX), bool)
z[:ny, :nx] = old; m[:ny, :nx] = om

h = np.load(os.path.join(HERE, '..', 'blender', 'data', 'kalnai_ground.npz'))
hz = h['z'].astype(np.float64) / 10 + 60; hm = h['measured']; he0, hn0 = (float(v) for v in h['origin'])
assert float(h['cell']) == cell
i0, j0 = int(round((he0 - e0) / cell)), int(round((hn0 - n0) / cell))
hny, hnx = hz.shape
for j in range(hny):
    J = j0 + j
    if J < 0 or J >= NY: continue
    I = np.arange(i0, i0 + hnx); ok = (I >= 0) & (I < NX)
    row_new = np.isnan(z[J, I[ok]]) | ~m[J, I[ok]]          # new, or only filled before
    take = row_new
    zz = z[J, I[ok]]; zz[take] = hz[j][ok][take]; z[J, I[ok]] = zz
    mm = m[J, I[ok]]; mm[take] = hm[j][ok][take]; m[J, I[ok]] = mm
while np.isnan(z).any():                            # the corner neither grid covers
    pad = np.pad(z, 1, constant_values=np.nan)
    nb = np.stack([pad[1 + a:1 + a + NY, 1 + b:1 + b + NX] for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b])
    have = ~np.isnan(nb)
    mean = np.where(have.any(0), np.nansum(nb, 0) / np.maximum(have.sum(0), 1), np.nan)
    hole = np.isnan(z) & ~np.isnan(mean); z[hole] = mean[hole]

gg['nx'], gg['ny'] = NX, NY
gg['values'] = [round(float(v), 2) for v in z.ravel()]
gg['measured'] = ''.join('1' if v else '0' for v in m.ravel())
json.dump(gg, open(os.path.join(HERE, 'ground_grid.json'), 'w'), separators=(',', ':'))
print(f'ground_grid.json: {nx} x {ny} -> {NX} x {NY} cells; {m.mean() * 100:.1f} % measured')
