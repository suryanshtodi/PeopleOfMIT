# MIT Manipal exterior study

Open MIT-Manipal-Exteriors.blend in Blender 4.5 LTS. The scene includes the existing plaza for alignment. Select a building to see the estimated base, wall height, floor count and reference ID in Custom Properties. The cameras in studio.py have numbered still views. The source model exteriors.glb contains the buildings and ground with a packed texture, without the separate plaza. All new geometry is exterior only.

## Scale and limits

One unit represents one metre. The approximate plaza centre is 74.793324° E, 13.347325° N. Blender uses X east, Y north, Z up. Web assets use X east, Y up, negative Z north. Placement uses a local tangent-plane approximation. The existing plaza reference is rotated by -117 degrees around Blender Z. The live game rotates the streamed tiles into the plaza coordinate frame.

The plan and buildings.csv index 180 structures, including 166 OpenStreetMap footprints and 14 estimated additions. 118 unnamed footprints retain their source IDs. Map coverage is incomplete. Gate markers are approximate guard structures, not detailed arches. The web client and both servers use the same terrain triangles and buffered wall footprints. The shuttle follows a simplified in-game circuit.

21 floor counts follow OSM, two use distinct MTTN map levels, and 157 are estimates. Mapped levels can include a basement or omit floors. For AB4, MTTN gives six levels and OSM five. For AB3, the MTTN data checked showed one level, so the model uses OSM's four. Block 19 follows Nakshatra in place of a duplicated Block 16 label. Smaller annex names and some workshop assignments are provisional. The eave heights use floor-count estimates multiplied by 3.15, 3.85 or 4.6 metres depending on type, with separate values for the estimated additions. Roof equipment and below-grade foundations extend beyond these heights.

The terrain uses a roughly 30 m elevation grid. Building pads are flattened and the surface between them is interpolated. Elevations in the table are relative to SP, not surveyed heights. Tall buildings and tree cover can bias the source. Window placement, doors, roof pitches and service equipment are reconstructions. Highest-priority checks are AB2/AB5 grade transitions, the hostel ridge, ground-facing façades, the south campus and newer buildings. A surveyed site plan with spot levels and dimensioned elevations would supersede these assumptions.

## References and credit

- © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The derived spatial data in site.json and buildings.csv are provided under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Retain visible attribution and link to the source data if publishing. [OSM extract](https://api.openstreetmap.org/api/0.6/map?bbox=74.787,13.337,74.801,13.357), campus way 171870089.
- [Terrain Tiles on AWS](https://registry.opendata.aws/terrain-tiles/), [N13E074 elevation sample](https://s3.amazonaws.com/elevation-tiles-prod/skadi/N13/N13E074.hgt.gz). Elevation reference from Mapzen terrain tiles.
- [Nakshatra](https://mit.nakshatramaps.com/) for location and name checks and [MTTN](https://freshers.manipalthetalk.org/mit-maps) for academic levels. No indoor geometry was imported.
- Five user aerial images from MIT Manipal Reference Images, preview frames from the [campus tour](https://www.youtube.com/watch?v=84xCRO0TyeA) and [aerial view](https://www.youtube.com/watch?v=ubw3n2i0hag), the [MAHE conference aerial](https://conference.manipal.edu/RAiSE-2023/SliderDefault/img/7..jpg) and [AB5 reference](https://image-static.collegedunia.com/public/reviewPhotos/1073230/0cf2b23e-5b51-465b-9907-2c33280f4bec.jpeg). Facebook returned no usable footage. Textures are procedurally drawn.

The four dining locations use the [Nakshatra food layer](https://mit.nakshatramaps.com/data/Mess.geojson) with OSM outlines. FC1 is east of SP, Adithya is between Blocks 5 and 6, FC2 is on the hostel ridge. The [campus food guide](https://manipalblog.com/all-about-that-bite-places-eat-mit-campus/) supports the Block 8 area for Apoorva. Its assignment to the nearby annex is provisional. The [academic kiosk row](https://mit.nakshatramaps.com/data/Shops.geojson) is offset slightly to clear NLH. The [ridge aerial](https://images.livemint.com/img/2021/03/18/original/Manipal_Institute_of_Technology_1616043418860.jpg) helps place FC2 between the towers. The new FC2 photos inform the raised deck, split stairs, sloping side glazing and ochre roof. The AB3 and AB4 photos inform the drum, bridge and curved glazing. The new sports site is centred 37 metres east and 420 metres south of the plaza, estimated from the marked screenshot. Its layout follows the provided aerial. The two courts remain at the old location. Shop finishes, grades and palm positions are approximate.

The eight boarding zones use the same smoothed lane geometry as the asphalt in roads.py and the navigation overlay. Rebuild after changing drive.mjs. The game follows left-hand traffic. Stop markers are painted on the road. The camera in the high aerial review uses a longer near plane and lighter fog to show the whole sports site.

## Web assets

Keep public/models/campus together. Each GLB there references facades.png beside it. Load terrain once and choose either near or far for each manifest zone. All sections share world coordinates. Use the shared texture pattern in check.mjs to avoid duplicate GPU uploads. The standalone exteriors.glb is for inspection and editing. The game loads ground.mjs for both rendering and movement. The two sports sites are streamed with the other models. Vehicles, shop lettering and palms are drawn separately.

## Rebuilding

Use Python 3.12 with Shapely 2.2, NumPy and Pillow. Run from the repository root. Generated files are replaced on rebuild, so save hand edits in a separate file.

1. Use the included campus/site.json or regenerate it with python campus/survey.py test-results/campus using the two downloads above named campus.osm and terrain.gz.
2. With Node 24 on PATH, run python campus/build.py and python campus/index_map.py (Windows Arial fonts).
3. Run blender -b --factory-startup --python-exit-code 1 --python campus/studio.py with CAMPUS_RENDER=1 for previews. This reads public/models/mit-student-plaza.glb.
4. Run node campus/check.mjs with the project's dev dependencies and Edge. The test renders all sections at each detail level and checks mesh and draw totals. It does not measure mobile frame rate.
5. Run `node campus/views.mjs` for street and aerial views in the game renderer, or pass a camera name such as `om` for a single shot. The temporary camera override runs only in the test browser.
