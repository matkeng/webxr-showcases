# Blockworld town: Blender scene for the blockworld cast

`build_town.py` builds the whole town in Blender from code, in the voxel style of the concept
art: brick and timber houses with stepped roofs, cube trees, asphalt roads with yellow dashes,
raised sidewalks, street lamps and hedges. It also places the 24 characters from
`../blockworld-character` at their workplaces, and stocks the zoo with the rigged animals
from `../blockworld-animals`.

![town](previews/town_sheet.jpg)

## Run it

In Blender (4.2 or newer, tested on 5.3): open `build_town.py` in the Scripting tab and press
**Run Script**. The script clears the current scene first. `../blockworld-character` and
`../blockworld-animals` must sit next to this folder.

Headless:

```bash
blender --background --python build_town.py -- \
    --save blockworld_town.blend --render previews --engine CYCLES --samples 40
```

| Flag | Default | Effect |
|---|---|---|
| `--engine` | `EEVEE` | `EEVEE` or `CYCLES` |
| `--samples` | 32 | Cycles samples |
| `--no-cast` | off | Leave the characters out |
| `--seed` | 7 | Changes house styles, roofs and tree shapes |

Scale is 1 Blender unit = 1 m = 1 block, so the 2 m characters fit doors, buses and sidewalks.

## What's in it

The scene is organised into collections under **Town**, each listed below.

| Collection | Contents |
|---|---|
| Roads | Road grid with yellow centre dashes, raised sidewalks with kerbs, and zebra crossings at every junction |
| Houses | 21 two-storey (sometimes one-storey) houses in red, tan, brown, cream brick or timber, with stepped gable roofs, chimneys, doors, paths and letterboxes. Also a construction site with scaffolding and cones. |
| Shops & Civic | High street (bakery, cafe, grocer, toys, books, diner), supermarket with car park, police station, bank, fire station, hospital, school, garage |
| Trees & Hedges | Street trees, front-yard hedges, pines, and a park with a pond and lifeguard chair |
| Street Props | Street lamps (lit), bus stops, benches, cones, school goal posts |
| Vehicles | Parked cars, a delivery van, police car, fire engine, ambulance, taxi and airport bus, plus moving traffic |
| Airport | Runway with markings, taxiways, apron, terminal, control tower, hangar, windsock and three airliners |
| Zoo | Gate, paths and 12 themed pens holding 67 rigged animals of 20 species (see below) |
| Cast | The 24 characters at their workplaces, each playing idle, walk or wave. They carry the full set of motions and the lip-sync face from `../blockworld-character`, so `motions.perform()` and `lipsync.say()` work on them directly. |
| Cameras | `cam_street` (eye level, like the concept), `cam_aerial`, `cam_high_street`, `cam_civic`, `cam_airport`, `cam_zoo`, `cam_zoo_wide` |

Each building and vehicle is its own named object, and each animal is its own rig, so you can move, delete or duplicate
it freely. Trees, hedges and street props are joined into one object each to keep the scene light.

## The zoo

The zoo sits east of the town (x 82–262). The gate faces the high street. A main path runs
east–west, with two cross paths and two side paths between the pens. Each pen has a sign on its
path side:

| North of the main path | | |
|---|---|---|
| Penguins (pool and ice shelf) | Flamingos & ostriches (pond) | Kangaroos & tortoises |
| Giraffes & zebras | Elephants (pool) | Rhinos & camels (rocks) |
| **South of the main path** | | |
| Lions (rocks) | Tigers (pond) | Hippos & crocodiles (lake, some wallowing) |
| Bears: brown and polar (pool) | Pandas (bamboo) | Gorillas, monkeys & parrots (climbing frame) |

Pen contents are the `PENS` table in `build_town.py`: species, head count and the actions to
choose from. Every animal loops one action (idle, eat, rest, call, walk, peck…) through an NLA
strip that starts at a random point in the cycle, so herds don't move in step. To change what an
animal does, select its rig and swap the strip's action in the NLA editor. Walking animals walk on
the spot until you animate the rig object along a path.

## Built-in animation (frames 1–720, 24 fps)

* **Town bus**: loops the high street block every 30 s.
* **Red car**: loops the park block.
* **Police patrol**: loops the civic block.
* **Airliner `airliner_takeoff`**: rolls down the runway, rotates and climbs away (frames 1–480).

The bus and cars use a **Follow Path** constraint on curves in the hidden *Routes* collection.
To change a route, edit its curve. To change a vehicle's speed, move the second keyframe of its
`offset_factor`. The wheels spin through a driver, so they always match the speed.

To make any other vehicle drive:

```python
import build_town as bt
car = bpy.data.objects["car_kerb_0"]
path, length = bt.path_object("route_new", bpy.data.collections["Routes"],
                              bt.rounded_loop(-62, -2, 2, 62))
bt.drive(car, path, length, frames=400)
```

## Adding to the town

The building functions take a position and a rotation (0 = front faces south, −Y):

```python
bt.house("house_extra", coll, (x, y, 0), 0, random.Random(1))
bt.shop("shop_florist", coll, (x, y, 0), 0, 8, "FLOWERS", "#E91E63", "#E91E63")
bt.civic("library", coll, (x, y, 0), 180, 18, 12, 2, "brick_tan", "LIBRARY", "#2B3F78")
bt.vehicle("car_new", coll, "car", "#1F5FA8", (x, y, 0), 90)   # car, police, taxi, van, ambulance, bus, fire
```

Animals come from `../blockworld-animals`:

```python
import build_animal as ba
rig, body = ba.build_animal("giraffe", (x, y, 0.05), coll, 45, "giraffe_new")
ba.play(rig, "giraffe_eat", offset=20)
```

## Notes

* Walls, roofs, grass and roads use procedural voxel textures (snapped noise and brick nodes),
  so the town needs no image files. Those textures don't carry over to glTF. A web version of
  the town would need them baked first.
