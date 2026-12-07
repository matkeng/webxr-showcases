# Blockworld Breakfast: a morning-TV studio for the blockworld cast

`build_studio.py` builds a breakfast-TV studio in Blender from code. It has four sets: a news
desk, a weather wall, a lounge for guest interviews, and a kitchen and science lab for cooking
segments and experiments. It also adds the crew and kit that film them, and a short directed
rundown with lip sync and camera cuts.

![studio](previews/studio_sheet.jpg)

Each camera's still is also in `previews/shots/`.

## Run it

In Blender (4.2 or newer, tested on 5.3): open `build_studio.py` in the Scripting tab and press
**Run Script**. The script clears the current scene first. `../blockworld-character` must sit
next to this folder. If `../blockworld-town` is there too, its sunrise render becomes the view
from the lounge window.

Headless:

```bash
blender --background --python build_studio.py -- \
    --save blockworld_studio.blend --render previews --engine CYCLES --samples 32
blender --background --python build_studio.py -- \
    --show out/show --size 640x360 --engine CYCLES --samples 6
```

| Flag | Default | Effect |
|---|---|---|
| `--save FILE` | none | Write the .blend, with all images packed inside it |
| `--render DIR` | none | Render one still per camera into `DIR/shots/`, plus `studio_sheet.jpg` |
| `--show DIR` | none | Render the rundown as frames with lower thirds, plus `show.mp4` (needs ffmpeg) |
| `--size WxH` | 960x540 | Frame size for `--show` |
| `--step N` | 1 | With `--show`: render every Nth frame |
| `--engine` | `EEVEE` | `EEVEE` or `CYCLES` |
| `--samples` | 32 | Cycles samples |
| `--no-cast` | off | Leave the people out |

The studio is 50 × 24 m at 1 Blender unit = 1 m, the same scale as the town and the cast.

## What's in it

| Collection | Contents |
|---|---|
| Room & Lighting Grid | Floor, walls with acoustic panels, a truss grid with 15 hanging lamps, studio door with an **ON AIR** sign |
| Sets / News Desk | Riser with a light strip, curved desk with the show's name on the front, office chairs, laptops, mugs and scripts, a 10 m video wall showing the logo, pillars with light strips |
| Sets / Weather Wall | A 7.4 m weather-map screen (a mirror-image Australia with Tasmania), a lit plinth, and the presenter's floor mark |
| Sets / Lounge | Sofa, host armchair, coffee table with breakfast and a carrot cake, rug, bookshelf, plants, lamps, framed prints, and a window onto the town |
| Sets / Kitchen & Lab | Chequered tile floor, tiled splashback, cupboards, sink, hob, oven, extractor hood, fridge, shelves of jars, and a neon **KITCHEN & SCIENCE LAB** sign. The island has a cooking side (pot of batter on a hob, mixing bowl, flour, eggs, chopping board, a stack of pancakes) and a science side (test-tube rack, flasks of glowing liquid, a foaming beaker, a Bunsen burner, safety goggles and an erupting volcano). Also pendant lamps, a lab shelf of glassware and a periodic-table poster |
| Crew Kit | Eight pedestal cameras (the desk and kitchen cameras have teleprompters), a jib crane, an overhead camera on the grid above the island, a boom mic, four floor monitors, cables |
| Shot Cameras | The Blender cameras listed below |
| Lights | Key, fill and back lights per set, plus a crew wash and a house fill |
| People | Presenters, guests and crew |

### People

| Who | Where | Default action |
|---|---|---|
| Sam and Priya (news anchors) | News desk | `sit_listen`, `sit_talk` on their lines |
| Wes (weather) | Weather wall | `idle`, `present` on his line (sweeps an arm across the map) |
| Lou (lounge host) | Armchair | `sit_listen` / `sit_talk` |
| Zoo Keeper and Chef (guests, from the movie cast) | Sofa | `sit_listen` / `sit_talk` |
| Kai (cookery) | Kitchen island, cooking side | `stir` |
| Dr Ada (science), in a lab coat | Kitchen island, science side | `idle`, `pour` on her line |
| Eight camera operators, jib operator | Behind their cameras | `operate_camera` |
| Boom operator | Beside the lounge | `hold_boom` |
| Floor manager (headset, clipboard) | Beside the desk cameras | `cue` (counts the show in), then `idle` |

All crew wear headsets. Their specs are in `PEOPLE` in `build_studio.py`, in the same format as
`../blockworld-character/cast.py`, so swapping in any cast member is one line.

### Cameras

Each studio camera carries a Blender camera at its lens, parented to the camera head. Moving or
re-aiming the prop moves the shot with it.

| Camera | Shot | Lens |
|---|---|---|
| `CAM1_priya` | Close-up of Priya (cross-shot from the left) | 75 mm |
| `CAM2_desk` | Both anchors, the desk and the video wall | 30 mm |
| `CAM3_sam` | Close-up of Sam (cross-shot from the right) | 75 mm |
| `CAM4_weather` | Weather wall and presenter | 26 mm |
| `CAM5_lounge` | Lounge wide | 27 mm |
| `CAM6_guests` | Two-shot of the guests on the sofa | 55 mm |
| `CAM7_jib` | High wide shot of the desk from the jib | 22 mm |
| `CAM8_kitchen` | Kitchen wide: both presenters at the island | 30 mm |
| `CAM9_overhead` | Top shot looking straight down on the cooking (no operator) | 16 mm |
| `CAM10_science` | The science side of the island and Dr Ada | 50 mm |
| `cam_overview` | Behind the scenes: all four sets and the crew, from high on the front wall | 13 mm |
| `cam_crew` | Behind the scenes: the crew, seen from behind the anchors | 18 mm |

Each studio camera's **red tally light** is keyframed to glow while that camera is on air, as on
a real studio floor.

## Directing a show

The rundown at the top of the "rundown" section of `build_studio.py` is the whole show:

```python
OPENING = 72        # frames on the jib before the first line
RUNDOWN = [  # (camera, speaker, line, expression)
    ("CAM2_desk", "sam", "Good morning, and welcome to Blockworld Breakfast!", "happy"),
    ("CAM1_priya", "priya", "Coming up, a very special guest from the zoo...", "happy"),
    ("CAM4_weather", "wes", "Morning both! Lots of sunshine in the west...", "happy"),
    ...
]
CLOSING = ("cam_overview", 96)
```

`direct()` turns the rundown into the animation:

* It times every line from its words, with `GAP` frames between lines.
* Speakers do `sit_talk` on their lines and `sit_listen` otherwise. The weather presenter
  uses `present` and `idle`, the cook stirs throughout, and the scientist uses `pour` and
  `idle` (all set in `TALK`).
* It adds lip sync and the line's expression (`lipsync.say`).
* It adds one timeline marker per cut, bound to that line's camera. Blender switches cameras
  at the markers, so the viewport and renders play the edited programme.
* It keys the tally lights, and dips the boom over the guests only while `CAM6_guests` is live.
  The rest of the time the boom is held up out of the wide shot.

To make a new episode, edit `RUNDOWN` (new lines, other cameras, other expressions) and run the
script again. For one-off business between lines, use the character tools after `build()`, for
example `motions.perform(rigs["priya"], [("nod", 24)], start=…)`.

`NAMES` holds the on-screen name straps used by `--show`.

## Screens

`graphics.py` draws the screen pictures with Pillow, in the cast's pixel style, into
`textures/`:

| File | Used on |
|---|---|
| `logo_wall.png` | Video wall: pixel sunrise over a blocky skyline, show logo, LIVE badge and clock |
| `weather_map.png` | Weather wall: Australia, mirror-imaged (east on the left), with Tasmania, a sandy coast, a green rim and a red centre, plus forecast icons (sun, cloud, rain, snow) and temperatures |
| `kitchen_sign.png` | The kitchen's neon sign and the island front |
| `periodic.png` | Periodic-table poster on the lab wall |
| `desk_front.png` | Front of the news desk |
| `program.png` | Floor monitors: the programme with a headline strap and ticker |
| `prompter.png` | Teleprompter glass on the desk cameras |
| `window.png` | Lounge window (a town render if available) |

Change `HEADLINE`, `TICKER` or `FORECAST` at the top of `graphics.py` and rebuild.
`FORECAST` places each icon by real longitude and latitude, with an optional pixel offset. The
coastline is `MAINLAND` and `TASMANIA`, mirrored by `map_projection`. The screens
are emissive with no reflections, so the studio lights don't glare on them.

## Notes

* EEVEE needs a GPU. Without one (as on a headless server), render with `--engine CYCLES`.
* The eight studio motions (`sit_talk`, `sit_listen`, `present`, `operate_camera`, `hold_boom`,
  `cue`, `stir`, `pour`) live in `../blockworld-character/motions.py`, so every cast member and the movie
  scenes can use them too.
* Seated characters sit with their root over the seat, and their hips land at knee height above
  it. The desk chairs, sofa and armchair are sized for adults.
