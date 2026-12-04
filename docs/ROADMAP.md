# Roadmap

Updated 2026-09-30. The order of "Next" is **a proposal**. The owner hasn't ranked it yet, so
reorder freely.

## Done

- **The walk (M1–M4):** real footprints and heights, period façades and roofs, cobbles, the Town Hall
  and St Casimir's (in its c. 1900 Orthodox form), townsfolk, cabs, the market, rain, sound, the
  title screen, credits. See `README.md` and the git log.
- **The road to the Subačius Gate:** the walk now runs from the square down Didžioji g. and along Subačiaus g. to
  the Bokšto corner, where the city wall's east gate stood until 1801, and a few steps outside it. The gate stands
  there whole, with the wall either side, as it was before 1801, after P. Smuglevičius's drawing of 1785–86: a
  century out of its time, the owner's choice (`src/world/subacius.ts`, `docs/gates.md` §8). `?gate=ghost` shows it
  instead as a ghost in pale ink over the street, rising from ragged remnants of the wall. `gate.html` shows the
  model on its own, in clear daylight, to be turned round (published as a claude.ai artifact). The
  walk's edge is now a shape, not a circle (`src/world/zone.ts`, `WALK_SHAPES` in `tools/build-area.mjs`): barriers,
  street furniture, water, townsfolk and the map follow it, so growing the walk street by street is a data change.
  The LiDAR was extended east to cover the gate site (`tools/lidar/README.md`). Cost: about 7% more draw calls and
  14% more triangles when the road is in view (the houses along Subačiaus are big blocks, windowed on every side).
- **St Casimir's west front, c.1900:** rebuilt from the owner's photos and postcard and the 1870s and 1889 photos: tower
  attics with cartouches and urns under bell domes and open lanterns, bells in the belfries, painted icons in the niches,
  the 1864–68 turret with its scrolls and dormered dome, the porch with its broken pediment and clock, rustication below
  (`src/world/stcasimir.ts`, `docs/REFERENCES.md` §5.3).
- **The Rūdninkai Gate:** the west gate modelled after P. Smuglevičius's drawing of 1785 and the descriptions: the
  tall tower, the two-storey barbican of 1675–79 with its gateway, round cannon ports, the guard's niche, the wall
  along Pylimo g. to the houses on its line (`src/world/rudninkai.ts`, `docs/gates.md` §9). It stands at its site, at
  the end of Rūdninkų g., outside the walk for now; `gate.html#rudninkai` shows it on its own. Next: a road to it.
- **The seven other lost gates:** the Trakai, Vilija, Tatar, Wet, Castle, Bernardine and Saviour's gates, built on one
  tower-gate kit from what the sources say of each (`src/world/towergate.ts`, `src/world/lostgates.ts`,
  `docs/gates.md` §10); the Rūdninkai Gate now runs on the same kit. Much is conjecture: no picture survives of any
  but the Wet Gate's north side. All nine lost gates are at `vilnius.gg/gates`; the Saviour's Gate also stands in the
  walk's world, at its far edge by the Užupis bridge, and on the map. The rest wait for the world to reach them.
- **The city gates on the map:** all ten gates of the city wall are drawn where they stood, from the heritage
  register (KVR 39), Wikipedia, the LNDM and V. Drėma; a dotted ring where the site was never found
  (`src/world/citygates.ts`, `docs/gates.md` §2). The register's strip along the wall is drawn as the wall's line,
  the castles the wall met at the Castle Gate are drawn from the register's castle site (KVR 141) and OSM, and the
  full map now reaches the whole Old Town out to the gates and the castle hill, from OpenStreetMap outlines that load only when
  the map opens (`tools/build-oldtown.mjs`, `public/data/oldtown.json`, 156 KB).
- **Street title:** the name of the street you are walking on shows at the top for a few seconds, then fades
  (`src/ui/place.ts`). Today's names from OpenStreetMap, like the map's: what each street was called around 1900 is
  not researched (open question 4), so the title will need a second source when it is.
- **The menu:** title and pause screens in the "iron and oxblood" style (`src/ui/overlay.ts`, `options.ts`,
  `settings.ts`; the approved artboards are in the Design canvas "Main menu styles", set A), with Options and Credits, for
  desktop, phone upright and phone on its side. The 1900s "gilt and green" set B was not chosen.
- **The map:** a round plan in the corner that follows the walker (north up, with the view cone), and
  a full-screen view (Tab, or a tap on the corner map) with pan, zoom, street names and an "About this
  map" note on what each layer is and from when. Three looks: pastel (default), dark, glow. `src/ui/map.ts`, `docs/map-sources.md`.
- **Fidelity pass:** seven parallel streams covering surfaces, house geometry, wet reflections,
  cabs, people, street props and landmarks, all merged (`docs/FIDELITY-PLAN.md`).
- **Travel (B1, 2026-10-17):** on the full map (Tab) a "Travel here" button under Town Hall and the Subačius Gate;
  the screen fades to black, the walker is put down there (on the square facing the Town Hall, or on Subačiaus g.
  facing the gate) and it fades back in (`TravelSpot` in `src/ui/map.ts`, `travel` in `main.ts`).
- **Travel to the other two gates (B2, 2026-10-17):** the Rūdninkai and Saviour's gates get a walkable strip along
  the street through each (30 m into town, a few steps out; `WALK_SHAPES` in `tools/build-area.mjs`), reached only by
  travel; you arrive 22 m inside the town facing the gate and can walk through it. The map's title panel lists all four
  places ("Travel to"); the buttons on the map show only from a medium zoom up, and not on phones.
- **Travel to the gates further out (2026-10-17):** the Bernardine, Castle, Wet, Tatar and Vilija gates stand in the
  world too, each with a walkable strip through it, reached by travel. The LiDAR grid was grown to reach them
  (`tools/lidar/README.md`). The **Trakai Gate** followed (2026-10-17), moved 49 m north to where Girlevičius (2009,
  p. 75) puts it: across the west end of Trakų g., 10 m out from the west front of Trakų g. 2/24, the wall's plane; the
  register's "gap between Pylimo g. 22 and Trakų g. 2" is where the wall ran on north of it. The **Gate of Dawn**
  followed the same day (`src/world/dawn.ts`, docs/gates.md §11): ten gates in all. The Wet Gate's leaves are shut,
  so its strip ends at the gate.
- **The Crooked Castle (2026-12-04):** the research from the 1 Dec map page saved as `docs/research/kreivoji-pilis.md`,
  and the timber citadel on Three Crosses Hill, burned in 1390, built in Blender from code
  (`tools/blender/kreivoji_pilis.py` → `public/assets/models/kreivoji_pilis.glb`): the summit, the 4 m clay rampart and a
  clay-plastered timber wall from the sources; the wall's form after S. Lasavickas's section (cribs, a roofed
  fighting gallery, lean-to rooms inside), the gate tower, the log houses and the hill's shape conjecture. On its own
  at `vilnius.gg/gates#kreivoji`, the viewer's eleventh place. **The whole castle** after Lasavickas followed the same day
  (`kreivoji_pilis.py --whole`, with `tools/blender/kreivoji_visa.py` → `kreivoji_pilis_visa.glb`, `#kalnai`): the citadel,
  a lower ring, the outer bailey with 165 houses, 24 towers and gates, Bekešo's ring, a round fort on Gedimino kapo kalnas,
  the walled way and two bridges over the Vilnia, all conjecture, on today's ground from 20 new LiDAR tiles
  (`tools/lidar/hills_grid.py`); walls and towers sited on the ground (high points, brows, contours, gates at
  saddles; least-cost routes in `kreivoji_visa.py`). The citadel itself now stands on the real summit and hill (1 m
  LiDAR; it had been 17 m off, on an invented hill). Lasavickas's 1960 plan and Vaitkevičius's 2010 plan are noted in
  the research doc, not yet modelled.
- **The Crooked Castle in the walk (2026-12-04, the owner's choice: standing in 1900, like the gates):** "Crooked
  Castle" on the map's travel list (`src/world/castle.ts`; `#castle` starts there). It is the whole-castle model, loaded
  on the first travel there, behind the veil (12 MB), on its own ground; the walk's ground
  sinks under it and a grass apron carries the hills on. The walker arrives on the road below the lower ring's gate
  (moved onto the citadel's axis for this), and may walk up through both gates into the citadel's yard;
  `kreivoji_walk.json` (written by `kreivoji_visa.py`) holds those strips, the arrival and the model's ground there.
  The walk's ground grid grew over the hills for it (`tools/lidar/extend_grid_hills.py`; area.json 2.4 → 3.0 MB).
  Next: Kontrimas et al. 2026 (blocked by Cloudflare here); the rest of the castle walkable (the bailey, the walled way);
  the walls as obstacles for the camera.
- **Shipping:** GitHub → Vercel. Every push to `main` goes live at https://vilnius.gg.
- **Faster loading (A0–A4, 2026-10-17):** textures and models download on a worker from page open
  (`src/render/assets.ts`), not after the 9 s world build; textures as WebP (12.5 → 4.6 MB); sounds load after the
  walk is ready; Walk unlocks once the world is drawn and the walker dressed, and the townsfolk and carriages fade
  in after (`src/render/fadein.ts`); shaders compile in the background where the browser can. Measured with
  `tools/load-profile.mjs` in a container (software WebGL): 22.2 → 16.9 s at 25 Mbit/s, 29.7 → 21.8 s at 10.
  Next: stream tiles while walking (C1).
- **Façades on workers (A5, 2026-10-17):** the house fronts (half the world build) are built on up to three
  workers, a share of the 150 m squares each, while the page builds the rest (`world/facadeworkers.ts`,
  `facades.worker.ts`; `facadeParts` / `assembleFacades` in `facades.ts`). Pre-building them at publish time was
  dropped: they are 257 MB of geometry in memory (1.9 M triangles), several MB to download even compressed, slower
  than building them. World build 13.5 → 8 s in the container. The same squares are the tiles to stream (C1).

## Next (proposed order)

1. **Mobile.** The owner is building the touch controls. After that: an add-to-home-screen manifest
   (`"display": "fullscreen"`, the only real fullscreen on iPhone); `requestFullscreen()` on the
   "Click to walk" button (Android); keeping the screen awake (Wake Lock); viewport and CSS hardening
   (`viewport-fit=cover`, `touch-action: none` on the canvas, `overscroll-behavior: none`, no pinch
   zoom); and a lighter phone quality tier (fewer shadow cascades, AO off, capped pixel ratio). Keep
   touch controls out of the bottom ~20 px on iPhone. As the walk grows, build or hide the façade chunks by
   distance to the walker, not to the walk, for phones.
2. **The knygnešys**, the book courier. The brief is ready: `docs/characters/knygnesys.md`. Needs a
   scripted route-follower NPC; St Nicholas' Church modelled (or the walk extended west); and,
   optionally, a November-dusk light preset.
3. **More characters.** The roster is in `docs/characters/README.md`.
4. **The other gates.** `docs/gates.md`. All nine lost gates are modelled (§8–10); the Subačius, Rūdninkai and
   Saviour's gates stand in the world. Next: roads to the Rūdninkai and Saviour's gates in `WALK_SHAPES`, the Gate of
   Dawn (the one gate still standing, a careful pass of its own), and the world grown to reach the northern gates.
   The 1648 Getkant and 1740 Fürstenhoff plans would firm up the lost gates' footprints. The Trakai Gate now follows
   Smuglevičius's 1785 drawing and Kamarauskas's 1898 painting, the Tatar Gate Kamarauskas's 1894–97 paintings and
   its excavated plan (`docs/gates.md` §10). Next to refine the same way: the Vilija Gate (Kamarauskas 1895, 1898)
   and the Saviour's Gate (his 1892 panorama). L. Girlevičius's dissertation (2009) gives the 1802 inventories'
   sizes for more gates, the Bernardine Gate's among them.
5. **The Great Synagogue and the Shulhoyf.** No model exists to import; it would be built from
   archives (`docs/research/city-1900.md` §6). It sits inside the existing map frame.
6. **The crowd, balanced to the 1897 census.** Mix in `docs/research/city-1900.md` §2.
7. **Info points and Lithuanian (README M5).**

## Small jobs

- **Faded plaster on the other houses** (about half an hour). St Casimir's has a faded, uneven limewash (`fade` in
  `age()`, `src/world/ageing.ts`, after the tinted 1915-18 postcard). Turn it on for the plain house walls
  (`main.ts`, `wallMat`), the hero houses' plaster (`houseMaterials.ts`) and the Town Hall, tuned per material: the
  houses are cream, ochre and grey, and the Town Hall should stay the cleanest. Check in rain and dry weather.
- **Music:** klezmer (Harry Kandel's Orchestra, 1921) that drifts in near the west and north edges of the walk, where
  the German Street meets the Jewish quarter, and nowhere else: there is no music everywhere. See `docs/music.md`. Free
  in Europe, not only in the US. Open: more places with their own music (a German Street zone), a piece by Čiurlionis or
  Moniuszko.
- **Map:** the 1842 tracing cannot be re-run from the repo (its georeference and helper module live in
  a scratch folder; see `docs/map-sources.md`, Known gaps). Trace the 1866 plan into a second layer, or
  find a plan from about 1900, and let the map show which era each block comes from.

- **Web Analytics.** There is currently no visitor counting. The owner enables it under the
  project's Analytics in Vercel, which gives a unique script path; then add the two-line HTML
  snippet to `index.html`. Until then, Observability shows edge requests and data transfer.
  Data transfer ÷ 33.5 MB ≈ the number of full first-time loads.
- **Attach `vilniusobscura.com`** to the Vercel project as a second domain.
- **Lighting presets** are all dated 1800 (`LIGHTS` in `src/main.ts`). The sun is the same in 1900,
  but a new dusk preset should be dated to the setting.

## Open research questions

1. How did smuggled books actually reach the city: rail, cart or on foot, and by which road?
2. Were there police or toll posts on the roads into the city around 1902?
3. Were street lamps in the Old Town lit by hand in 1902, and at what time?
4. What were the 1902 (Russian imperial) names of the streets on the courier's routes?
5. Where exactly were the Tatar, Vilija and Subačius gates? The English and Lithuanian sources
   disagree.
6. What did the lost gates look like? Modelled from the descriptions (`docs/gates.md` §10); pictures, if any survive
   (the Getkant and Fürstenhoff plans, Smuglevičius's panorama), would replace the guesswork.
7. Where did ordinary Lithuanian-speaking servants and workers live? Nothing found so far.

## Superseded

`SHADOWS-OF-VILNIUS-MASTER.md` and `prompts/`: the earlier stealth-game plan. Kept for history only.
