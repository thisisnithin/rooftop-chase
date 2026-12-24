# Singapore map data

`singapore_cbd_osm.json`: building outlines and heights for the business district, from OpenStreetMap through the Overpass API.
Area: 1.2735 to 1.2935 north, 103.8440 to 103.8620 east. Licence: ODbL, credit "OpenStreetMap contributors".
`singapore_cbd_roads_osm.json`: roads, rivers and the bay for the same area, same source and licence.

# Scanned surfaces and gear

`PolyHaven/`: 2k surface photos (colour, bumps, roughness) and small rooftop models from polyhaven.com. Licence: CC0, no credit needed.

# Making the city again

Scripts marked B run inside Blender, U inside Unreal, P in plain Python. Each script says at the top what it reads and writes.

1. `city_plan.py` (P): turns the map into `Saved/Chase/city.json`, lined up with the chase route. It also finds the buildings that stand over a road and lifts them onto columns.
2. `city_model.py` (B, parts `kit near far ground`), `facade_kit.py`, `vehicle_models.py`, `chunk_model.py`, `storm_models.py`, `street_models.py`, `umbrella_model.py` (B): buildings, rooms, cars, helicopter, rooftop gear, linkway, umbrella.
3. `traffic_plan.py` (P): the lanes the cars follow.
4. `tree_models.py` (B), then `make_trees.py` (U): trees and shrubs. Leaf and bark scans come from Unreal's own vegetation plugin.
5. `grab_people.py` (U), `people_models.py` (B), `make_people.py` (U): the people. They start as MetaHuman presets, copied to `/Game/Krrish/People/Source/MHC_NAME` with their joined body made. Blender drops the clothes on them as cloth.
6. `splash_sim.py`, then `splash_frames.py` (B): simulate the step and stomp water and save one model for each 1/60 s.
7. `make_city_materials.py` (U): every wet, glowing and moving surface, the rain and the low cloud.
8. `build_city.py` (U): places everything. Run it again after every `build_chase.py`. Set `REIMPORT` to the names of any models that changed.
