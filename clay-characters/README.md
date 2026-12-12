# Clay characters: Ellis, Graham and Finn

Rigged, animation-ready characters in a modern cartoon clay style for grown-up films, built
entirely from Python in Blender. They all share one body, skeleton, set of face controls, lip
sync and set of actions, so any animation works on any of them.

| Ellis | Graham | Finn |
|---|---|---|
| ![Ellis](previews/ellis/shots/portrait.jpg) | ![Graham](previews/graham/shots/portrait.jpg) | ![Finn](previews/finn/shots/portrait.jpg) |
| Clean-shaven, slim oval face, long straight nose, almond-shaped blue eyes, a dark moulded mop of hair, cream shirt, olive knit sweater vest, maroon tie. | Silver hair swept up and back, a slim oval face, long straight nose, almond-shaped blue eyes, a big toothy grin, blue button-up shirt. | A boy, about 1.4 m tall with a child's larger head: short blonde crop, round freckled face, small upturned nose, big blue eyes, grey T-shirt with a space badge, navy shorts, white trainers. |

Contact sheets for each character are in `previews/<id>/`: `<id>_turnaround.jpg`,
`<id>_expressions.jpg`, `<id>_mouths.jpg`, `<id>_poses.jpg` and `<id>_hair_styles.jpg`. Every single still is in
`previews/<id>/shots/`. There is no video.

![Graham turnaround](previews/graham/graham_turnaround.jpg)
![Graham expressions](previews/graham/graham_expressions.jpg)
![Ellis expressions](previews/ellis/ellis_expressions.jpg)

## Hair styles

Each character has five moulded hair styles. The first is the default (`hair_cap`); the other four are
in the hidden `hair_styles` collection of the `.blend` as `hair_<style>`, already skinned to the head
bone. To swap, hide `hair_cap` and show another. The GLB carries only the default.

| Graham | Ellis | Finn |
|---|---|---|
| `swept`: swept-back quiff (default) | `mop`: moulded mop (default) | `crop`: short textured crop (default) |
| `side_part`: classic side part | `curtains`: centre-parted curtains | `spiky`: spiky top |
| `crew`: short crew cut | `spiky`: spiky top | `curtains`: centre-parted curtains |
| `slick`: slicked back | `quiff_fade`: faded sides, side quiff | `mop`: moulded mop |
| `curly_top`: curly top, short sides | `shaggy`: shaggy layers over the ears | `side_part`: classic side part |

![Graham hair styles](previews/graham/graham_hair_styles.jpg)
![Ellis hair styles](previews/ellis/ellis_hair_styles.jpg)
![Finn hair styles](previews/finn/finn_hair_styles.jpg)

To render the sheets: `python render_hair_styles.py --character <id>`. To make another style the
default, set `hair_style` in the character's entry to one of its `hair_styles`.

## Files

| File | What it is |
|---|---|
| `clay_ellis.blend`, `clay_graham.blend`, `clay_finn.blend` | The built characters, ready to animate. Each has the character's collection (meshes and the `<Name>_rig` armature), 10 actions and a small studio (lights, backdrop, stool). |
| `glb/ellis.glb`, `glb/graham.glb`, `glb/finn.glb` | Skinned meshes, face shape keys and the 10 actions, for game engines and three.js / WebXR. |
| `build_clay_character.py` | Builds one character: sculpt, rig, actions, `.blend`, GLB and preview stills. |
| `model.py` | The sculpt. Every part is a signed-distance shape melted together like pressed clay, plus the clay materials. Each character is an entry in `CHARACTERS`. |
| `sdf.py` | A small NumPy toolkit: SDF primitives, smooth unions, a surface-nets mesher and Taubin smoothing. |
| `rig.py` | Skeleton, skin weights, face shape keys and the face controls that drive them. |
| `render_hair_styles.py` | Renders each hair style from the front, side and back into `<id>_hair_styles.jpg`. |
| `animate.py` | The pose helpers, expressions, lip-sync mouths, text-to-lip-sync and the 10 actions. |
| `compose_sheets.py` | Lays out a character's stills as contact sheets. |

## Build it

```bash
pip install bpy            # or use Blender 4.2+ (tested on Blender 5.3)
python build_clay_character.py --character graham                # full quality: about 30 to 40 min on CPU
python build_clay_character.py --character ellis --quick         # coarse meshes and fast renders
python build_clay_character.py --character graham --no-renders   # just the .blend and the GLB
python compose_sheets.py graham                                  # rebuild the contact sheets (needs Pillow)

# or inside Blender
blender -b -P build_clay_character.py -- --character graham --no-renders
```

## Adding a character

Copy an entry in `CHARACTERS` (`model.py`) and change it. Each entry sets:

* the colours (`spec`);
* the outfit switches: `vest_on`, `tie_on`, `glasses_on`, `buttons_on` and `beard_on`, plus the
  optional `collar_on`, `belt_on`, `tee` (short sleeves and a round neck), `shorts` and `badge_on`;
* the size: `scale` (the whole character, set on the rig) and `head_scale` (Finn uses 0.74 and 1.6
  for a child's proportions), and `freckles` in `spec` for a dusting across the nose and cheeks;
* the eye position and size, and the brow curve;
* the face shape (`face`): face width, jaw corners, cheeks, chin, nose tip and ears;
* the hairline, the hair styles it gets (`hair_styles`, any of the shapes in `HAIR_STYLES`) and
  which of them is the default (`hair_style`).

Then build it with `--character <id>`. The skeleton, weights, shape keys and actions all
adapt to the new face.

## The model

* **Scale and orientation:** 1 unit = 1 m. Ellis and Graham are about 1.85 m tall and Finn about 1.4 m
  (his rig object is scaled to 0.74). Each stands at the origin and faces -Y. His left (`.L`) is +X.
* **Sculpted look:** the head is about 1.24× life size, a cartoon read that keeps the body in
  proportion, with large eyes and thick upper lids. Every part has a soft subsurface clay material with faint fingerprints
  and smudges. The hair has rope grooves, the vest is knitted with rolled rib trims, and the shirt and trousers have a
  fabric grain.
* **Separate parts:** each part is its own object, so you can recolour or swap it:
  * `body` (shirt, trousers and shoes)
  * `hand.L/R`
  * `head` (skin, lips and the inside of the mouth)
  * `hair_cap` (the default hair style) and the alternative `hair_<style>` pieces
  * `brow.L/R`
  * `eye.L/R` and the upper and lower lids
  * upper and lower teeth (curved rows that show in a grin)
  * `collar` and `belt`, plus `vest` and `tie` (Ellis) or `placket` and `buttons` (Graham; `glasses` when `glasses_on` is set)
  * Finn's T-shirt trims instead: `collar` (the neck rib), `sleeves` and `hems`, and the chest `badge`

  Setting `beard_on=True` in a character's entry adds an optional short clay beard and
  moustache, which get the same face shape keys.
* **Mesh density:** the meshes are clean quads with a Subdivision modifier (viewport 0,
  render 1), so the viewport stays light while renders stay smooth.

## The rig (`Ellis_rig`, `Graham_rig`)

**Bones**

* Body:
  * root, hips, spine, chest, neck, head
  * clavicle, upper_arm, forearm and hand (.L/.R)
  * thigh, shin, foot and toe (.L/.R)
* Fingers: two joints each for index, middle, ring, pinky and thumb (`index_01.L`,
  `index_02.L`, ...).
* Face:
  * jaw
  * eye.L/R
  * lid.L/R (upper lids)
  * brow.L/R
  * `face`, a control bone that carries the face-shape sliders

The bones are sorted into the bone collections **body**, **face** and **fingers**. The rest
pose is an A-pose.

**Rotation axes.** Every bone is rolled so its local axes mean the same thing on both sides:

| Bones | +X | Y | Z |
|---|---|---|---|
| hips, spine, chest, neck, head | bend forward | +Y turns to his left | +Z tilts to his right |
| upper_arm, forearm | swing forward / bend the elbow | twist | `Z × side` raises the arm outward (side = +1 for .L, -1 for .R) |
| thigh / shin / foot | thigh forward / (knee bends with -X) / toes up | | |
| fingers, thumb | curl towards the palm | | spread |
| jaw | opens | | |
| eye.L/R | look up | | +Z looks to his left |
| lid.L/R | closes (78° is shut, negative opens wide) | | |
| brow.L/R | | `Y × side` lifts the outer end | location Z raises the brow |

**Face sliders.** These are custom properties on the `face` bone: `smile`, `beam` (a big open grin
showing the teeth), `frown`, `smirk` (one-sided smile), `wide`, `pucker`, `press` and `sneer`. Each one runs from 0 to 1
and drives shape keys on the head (and the beard, when it is on). A whole performance (body, jaw, eyes, lids,
brows and mouth) therefore sits in one armature action, which you can mix in the NLA editor.

**Skinning.** Skin weights are computed in Python from each vertex's distance to its bones.
Each vertex blends only with its nearest bone and that bone's parent and children, so
neighbouring limbs never drag each other along. Clothes follow the torso bones, and the
lower face follows the jaw.

## Animation

Ten actions, each with a fake user so they are kept in the file:

| Action | Frames | |
|---|---|---|
| `idle` | 96 | breathing, a glance, a blink (cyclic) |
| `walk` | 32 | in-place walk cycle (cyclic); move the root or the object along your path |
| `talk` | 120 | open-hand conversation gestures with a lip-synced line |
| `wave` | 60 | friendly wave with a smile |
| `point` | 48 | points off to his right |
| `shrug` | 48 | shoulders up, palms out, puzzled face |
| `nod` | 36 | agreeing nod |
| `think` | 72 | hand to chin, eyes up |
| `sit` | 48 | seated, breathing (seat height 0.46 m) |
| `look_around` | 96 | head and eyes scan left and right |

Posing and lip sync from Python (in Blender, with this folder on `sys.path`):

```python
import bpy, animate as A
rig = bpy.data.objects["Graham_rig"]
act = bpy.data.actions.new("shot_12"); rig.animation_data.action = act
A.pose(rig, A.RELAXED, frame=1)
A.pose(rig, A.EXPRESSIONS["happy"], frame=10)                  # 18 expressions
A.say(rig, "Morning! You won't believe what happened.", start=20, expression="happy")
A.say(rig, cues="line01.tsv", start=120)                       # from Rhubarb Lip Sync
A.pose(rig, A.mouth("smile"), frame=200)                       # any mouth shape by name
```

* The mouth shapes use the same names as the Blockworld cast:
  * lip sync: `rest mbp ee eh aa oh oo fv l`
  * expression mouths: `smile grin frown o flat smirk grimace wavy`

  Cue files from [Rhubarb Lip Sync](https://github.com/DanielSWolf/rhubarb-lip-sync)
  (`.tsv` or `.json`) map straight on.
* `A.sym(upper_arm=(10, 0, -30))` writes a pose for the left side and its mirror for the right.
* `A.merge(...)` layers poses on top of each other.

## Using the characters in a film

1. Keep `clay_ellis.blend` and `clay_graham.blend` as character libraries. In each shot file, use
   **File › Link…** › `Collection` › `Ellis` (or `Graham`), then
   **Object › Library Override › Make › Selected & Content**.
2. Animate with the actions in the NLA editor, plus keys of your own. Face sliders are on
   the `face` bone (**Pose Mode › Item › Properties**).
3. Render with Cycles. The clay materials rely on subsurface scattering and bump, and look
   best with soft area lights and some depth of field, as in `render_portrait`.
