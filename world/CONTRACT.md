# THE MIT GAME: shared contract

A browser multiplayer game set on an accurate, realistic replica of MIT Manipal as it looks in 2025-26.
Target: looks like a modern stylised-realistic PC game, 60 fps at 1080p on an RTX 3050 laptop, 30 fps on a mid-range phone.
Static files + Three.js 0.181 (WebGL2, plain ES modules, import map, no bundler). Two servers share the same logic: local Node
(`scripts/play.mjs`) and Cloudflare Durable Objects (`cloudflare/worker.mjs`).

## Ground rules for everyone
- **No new interiors for now.** Keep any interior work already done, working and enterable, but add nothing more indoors. Otherwise model and light only what is visible from outside, including open corridors, courtyards and canopies. Close parts that were never built: solid doors, `p.block` over the footprint, interactions at an outside spot. This overrides any mention of interiors below.
- Several people work in this folder at once. Edit ONLY the files you own (your brief lists them). If you need a change elsewhere,
  put it in your final report. Never run git commands that change state (no commit, checkout, stash, reset, clean). Never delete files you did not create.
- Do not touch `data/` (private accounts and keys), `.dev.vars*`, or anything on the live site. No deploys, no pushes.
- C: is nearly full. Temp files, downloads and caches go in `E:/mitgame/tmp/<your-name>`. Python is `E:/mitgame/venv/Scripts/python.exe`
  (numpy, shapely 2.2, Pillow). Install extra Python packages only with UV_CACHE_DIR=E:/mitgame/uv-cache. No new npm runtime dependencies without a strong reason.
- Shared laptop (6 cores, 32 GB, RTX 3050): run one headless browser at a time and close it, at most 3 build processes, no busy loops.
  Keep any single check under about a minute. Use a free port (0) or the port range in your brief.
- Reference photos and briefs: `MIT Manipal Reference Images/2026 research/*/BRIEF.md` plus images. They are reference only: never copy photos into the game or its textures.
  Shipped assets must be made by us or be CC0 (Poly Haven, ambientCG); log each download in `public/world/CREDITS.txt`.
- No real company logos or brand names on signs (say SPORTSWEAR, ATM, CAMPUS SHOPPING), no university crest, no real people's names or likenesses.
  Place names students use are fine: Student Plaza, AB1-AB5, NLH, FC1, FC2, block numbers, mess names, TECHSHOP.
- Verify by LOOKING: render screenshots, open them with the Read tool, compare with the reference photo, fix, repeat. State honestly what you did not verify.
- Clean, compact code. Comments only where the reason is not obvious.

## Coordinates
Modelling frame: x east, y north, z up, metres, origin at the Student Plaza centre, z = 0 at the plaza ring road.
Game frame (Three.js): X = east, Y = up, Z = -north. There is NO campus rotation any more. Angles are degrees anticlockwise from east unless stated.
In game yaw, a player facing (dx, dz) has yaw = atan2(dx, dz).

## World pipeline (Python, `world/`)
- `place.py` corrected site registry: `place.B[name]` = poly, base, floors, metres; `place.ground(e, n)`; `place.rect(...)`. Read-only for modellers.
- `kit.py` modelling primitives. Read the whole file before you start. Read-only for modellers; put module-specific helpers in your own module.
- `build.py` builds, packs (3 levels of detail) and links. `python world/build.py mypiece` takes a second or two. Files: one module per owner.

A piece:

    from build import piece
    import place
    @piece('ab3', 'AB3', ranges=(110, 320, 1500))        # place name or (e, n) or (e, n, z); local origin is there, no rotation
    def ab3(p, lod):
        b = place.get('AB3')
        with p.at(-p.origin[0], -p.origin[1]):            # now local x, y are campus east, north and z is height above the base
            p.shell(b['poly'], 0, 15.4, 'brick', ...)

Rules
- Wall frames (`p.along`, `p.wall`, footprint edges taken anticlockwise): x runs along the wall, OUTSIDE is local -y. Signs, seats and doors default to facing -y.
- lod 0 is what players touch: real reveals, frames, sills, railings, gutters, pipes, AC units, steps, stains via tint. Budget 15k-60k triangles, up to 120k for a hero building.
  lod 1 keeps silhouette, windows as flat glass, main colours: under 8k. lod 2: under 800, silhouette and colour only, use the `windows` material with
  UVs in bays and floors for repeated windows. Use `lod` to skip detail; the kit already degrades itself.
- Put the base slightly into the ground (plinth from z = -1.5, more on slopes: compare `place.ground` around the footprint) so nothing floats.
- Collision is separate and hand-placed (lod 0 only): `p.walk(poly, z)` for floors, landings and ramps, `p.block(poly, z0, z1)` for solids, `p.block_line` per wall for hollow buildings.
  Ordinary solid buildings: one `p.block` of the footprint (split polygons with courtyards into wall-side parts). Players are 1.75 m tall, radius 0.35 m, step up 0.36 m. Doorways at least 1.4 m wide, headroom at least 2.2 m.
  Every place a player can see and reasonably walk (steps, galleries, terraces, courtyards, corridors) must be walkable. Terrain itself is provided separately.
- `p.light` at every real lamp, tube and wall washer. `p.spot` for things to use. `p.sign` for all lettering. IDs are lower-case and prefixed with the piece name.
- Real roofs are visible from the towers and the fly camera, so model roofs: tanks, solar rows, stair heads, AC units.
- Weathering matters: Manipal is wet. Off-white plaster has grey-black streaks under ledges and parapets, laterite dust and moss near the ground. Use `plaster_old`, darker tint bands and thin stain quads, tastefully.
- Preview: `node tools/shot.mjs E:/mitgame/tmp/x.png p=ab3 az=215 el=20 d=1.6` (options at the top of the file; `solids`, `spots`, `lod=1`, several shots separated by `--`). It is a neutral viewer; the game renderer adds real textures, trees and light.

Materials (`kit.MATS`) are layers of one texture array with albedo, normal, roughness and AO. Tintable, near-neutral: plaster, plaster_old, concrete, sheet_metal, metal, court, floor_tile,
fabric, paint, marble, glow, glass. Own colour, use a near-white tint: brick, brick_dark, clay_tile, granite, granite_dark, plaza_stone, paver_red, paver_grey, asphalt, cobble, grass, laterite, forest_floor, stone_wall,
track, turf, wood, solar, sand. A tint multiplies the texture, so tint e.g. clay_tile 'ffffff' for as-is or 'd8c0b0' to dull it. Until the real textures are in, the preview shows the tint only: pass a
realistic tint for tintables, and near-white for the rest. Vertex alpha: 255 normal; 0-254 on `glass` picks a night-light seed; on `glow` it is brightness when lit (0 = off by day).

`.mesh` file: gzip of `MIT1`, uint32 header length, JSON `{o:[x,y,z], s, groups:[{g,nv,ni,wide,off:[pos,normal,uv,colour,index]}]}`, then 4-byte aligned arrays. Position uint16x3 normalised (matrix = translate o, uniform scale s) plus
uint16 layer; normal int8x4; uv int16x2 in 1/256 m; colour uint8x4, rgb is sRGB and must be decoded in the shader. Draw groups: solid, glass, glow, cut. Loader example: `tools/view.js`.
`public/world/world.json`: pieces (bounds, ranges, lods with file, hash h, bytes b, triangles t), lights, signs, spots. Positions there are in the modelling frame.

## Terrain (`world/terrain.py`, owner: terrain)
Emits ground tiles in the same `.mesh` format to `public/world/ground/`, listed in `public/world/ground.json`; `shared/ground-data.mjs` (height triangles for physics);
`public/world/groundmap.bin` (gzip, 1 m cells: uint8 kind + int16 height in cm) for grass, footsteps and puddles; `public/world/plants.json` (planting instances) and `public/world/minimap.json` (vector map layers for the UI).
Plant species ids: rain_tree, broadleaf_a, broadleaf_b, jackfruit, gulmohar, banyan, ashoka, coconut, areca, casuarina, bamboo, shrub, ixora, hibiscus, bougainvillea, fern, hedge.

Formats core loads (modelling frame, little-endian, base64):
`shared/ground-data.mjs`: `export const vertices` (Float32 e,n,z per vertex), `triangles` (Uint32 indices), `bounds=[minE,minN,maxE,maxN]`.
`shared/trunks-data.mjs`: `export const trunks` (Float32 e,n,z,radius per trunk).
`shared/drive.mjs` (terrain writes it): the new buggy route, exporting `spine, spur, lanes, stopIndices, BUGGY_STOPS` in campus east/north metres.
The root `drive.mjs` and `buggy.mjs` belong to the old game. Nobody edits them or imports them from new code.

## Shared simulation (`shared/`, owner: core)
Zero Three.js. `shared/physics.mjs`: `height(x, z, y)` returns the best standing height at that point for a player whose feet are at y (or null if blocked), combining terrain, floors, solids and trunks.
`shared/clock.mjs`: `gameTime(epochMs)` gives hour 0-24 (one game day = 48 real minutes, night runs faster) and `weather(epochMs)` gives {rain 0-1, wet 0-1, cloud 0-1, wind, thunder} so every player sees the same sky.
Both servers and the client import these files.

Buggies: `shared/buggy.mjs` exports `sampleBuggy, passenger, getBuggySchedule, BUGGY_STOP_WORLD, BUGGY_COUNT` in the game frame and reads `shared/drive.mjs`.

## Client (`game/`)
`game/main.js` (core) boots, owns the frame loop and builds `ctx`:

    ctx = { T, scene, camera, renderer, bus, net, input, settings, clock, player, world, gfx, chars, ui, play, audio }

Each subsystem exports `async create(ctx)` returning an object with `update(dt, now)`; heavy work is streamed and never blocks a frame for more than about 4 ms.
`bus` (`game/bus.js`): `on(name, fn)`, `emit(name, data)`. Events: `ready`, `spot:near` {spot|null}, `spot:use` {spot}, `toast` {text, kind}, `mode` {mode}, `mission:*`, `quality` {tier}, `area` {place}, `step` {kind}.
- `game/render/` + `game/world/` (graphics): materials, sky, sun, shadows, post, weather, piece and ground streaming, plants, grass, lamps, signs, quality tiers `low|medium|high|ultra`.
  API: `gfx.setQuality(tier)`, `gfx.groundKind(x,z)`, `gfx.collectColliders(pos, radius, out)` for the camera, `gfx.onPieceLoaded`.
- `game/characters/` avatars, animation, crowd, animals. `game/vehicles/` buggies, cycles.
- `game/ui/` HUD, menus, map, phone, onboarding, touch controls, `landing.html`. DOM + CSS, not canvas text.
- `game/play/` missions and mini-games on top of `shared/missions.mjs`. `game/audio/` sound.
Served files: every file under `game/`, `shared/`, `public/world/`, `public/models/`, `public/audio/` is public. Nothing else is, except the listed pages.
CSP: scripts from 'self' only, no eval, no wasm, no external requests at runtime.

Players: every player, local and remote, is in `ctx.net.players`, a Map id -> `{id, self, info:{name, look, shirt, equipped, effect, ...}, pos: Vector3, yaw, speed, vy, air,
mode: 'walk'|'cycle'|'ride'|'sit'|'drive', spot, buggyId, buggySeat, emote, emoteEnd}`. `pos` is already interpolated for the frame before `chars.update(dt, now)` runs.

## Wave 2: characters, vehicles, interface, play, sound
Owners: characters + vehicles = `game/characters/`, `game/vehicles/`, `public/models/people/`; interface = `game/ui/`, `game.html`, `landing.html`; play + sound + servers = `game/play/`, `game/audio/`, `public/audio/`, `shared/` (except data files), `scripts/`, `cloudflare/`, `game/*.js`.
Everything below is fixed. Need a change: ask the owner by message, do not work around it. Until a part exists, the stand-in runs, so every part must cope with a missing neighbour (`ctx.chars.actor?.(...)`).

### Characters (`ctx.chars`)
- `looks`: options for the creator: `[{id, label, options: [{id, label, swatch?}]}]`; `encode(parts) -> look`, `decode(look) -> parts`, `random(seed?) -> look`. A look passes `validLook` in `shared/look.mjs`.
- `showcase = {look, x, y, z, yaw, emote?} | null`: an extra avatar for the creator, standing in the real world under real light. The interface points the camera at it through `ctx.title`.
- `emotes`: `[{index, id, name, loop}]`, index 0 to 15 play once, 16 to 31 loop; sent with `net.emote(index)`.
- `actor({kind: 'person'|'dog'|'cat', look?, x, y, z, yaw, anim?}) -> {pos, yaw, speed, play(anim), carry(item|null), remove()}`: local people and animals for missions. Moving is done by the caller, the walk cycle follows from the speed.
- `crowd` = 0 to 1, how full the campus is; the default follows the hour, the place and the weather. The crowd is seeded from the game clock so that everybody sees about the same people.
- Name labels over heads belong to the interface; `chars.head(id, out)` gives the world position above a player's head.

### Vehicles (`ctx.vehicles`)
- `create('buggy'|'cycle') -> {group, set({speed, steer, brake, lights, riders}), seat(i, out), remove()}` for missions. Shared buggies and the players' cycles are drawn by themselves.

### Missions (`ctx.play`)
- `missions`: `[{id, name, line, place, x, y, z, minutes, players, tag, unlocked, best}]`; `active` (or null); `start(id, options)`, `restart()`, `abort()`; `records(id) -> Promise<[{name, value, self}]>`.
- Bus, sent by play, drawn by the interface: `mission:offer {mission}` (the player used a mission's starting point: show its card with Start), `mission:start {mission}`, `mission:count {n}` (3, 2, 1, 0 = go), `mission:hud {objective, detail, time, timer: 'down'|'up'|null, score, scoreLabel, step, steps, meters: [{id, label, value 0-1, warn}]}` (at most ten a second, only changed fields, the interface keeps the clock running between them), `mission:prompt {text, key, hold 0-1|null} | {text: ''}`, `mission:flash {text, kind: 'good'|'bad'|'info'}`, `mission:end {mission, result: 'win'|'lose'|'abort', title, lines: [{label, value}], stars 0-3, best, isBest}` (the interface offers Again and Close, and calls `restart()` or nothing).
- `waypoint {id, x, y, z, label, kind: 'mission'|'user'|'person'}` sets or moves a marker, `waypoint:clear {id}` removes it. The interface draws markers on the compass, map and screen edge; play draws beacons in the world. The map sets `kind: 'user'` with id `user`.
- Mission input uses the actions in `game/input.js`; the interface adds touch buttons for `mission:prompt` and never blocks the stick or camera during a mission.

### Interface (`ctx.ui`)
- `signIn(net)`, `open(name, data)`, `close()`, `isOpen`. Panels that need the keyboard or mouse call `input.block(name)` and `input.unblock(name)`.
- `spot:use` for shops, boards, info desks and doors is taken by the interface (`handled = true`). Shop menus come from `shared/menus.mjs` (core: `menuFor(spot) -> {title, hours, items: [...]}`), orders go through `net.post('/intent')` and `/confirm`.

### Sound (`ctx.audio`)
- `play(name, {x, y, z, volume, rate} | {})`; other parts ask over the bus: `sound {name, x?, y?, z?, volume?}`. Interface names: `ui-tap`, `ui-open`, `ui-close`, `ui-confirm`, `ui-error`, `ui-reward`, `count`, `go`. Sound starts after the first touch, click or key. Follows `settings` volume, music, effects, ambience; `captions` shows important sounds as `caption {text}`.
