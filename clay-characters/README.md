# Clay characters: Ellis

A rigged, animation-ready character in a modern cartoon clay style for grown-up films,
built entirely from Python in Blender. Ellis is a clean-shaven man with big friendly eyes,
rope-like curly clay hair, a cream shirt, an olive knit sweater vest and a maroon tie. He is the first of a planned
clay cast.

> **Work in progress:** the scripts are complete, but the preview stills, `clay_ellis.blend` and
> `glb/ellis.glb` have not been generated yet. Run `python build_clay_character.py` to make them.

![portrait](previews/shots/portrait.jpg)

![turnaround](previews/ellis_turnaround.jpg)
![expressions](previews/ellis_expressions.jpg)
![mouths](previews/ellis_mouths.jpg)
![poses](previews/ellis_poses.jpg)

## Files

| File | What it is |
|---|---|
| `clay_ellis.blend` | The built character, ready to animate: the `Ellis` collection (meshes and the `Ellis_rig` armature), 10 actions, and a small studio (lights, backdrop, stool). |
| `glb/ellis.glb` | Skinned meshes, face shape keys and the 10 actions, for game engines and three.js / WebXR. |
| `build_clay_character.py` | Builds everything: sculpt, rig, actions, `.blend`, GLB and preview stills. |
| `model.py` | The sculpt. Every part is a signed-distance shape melted together like pressed clay, plus the clay materials. |
| `sdf.py` | A small NumPy toolkit: SDF primitives, smooth unions, a surface-nets mesher and Taubin smoothing. |
| `rig.py` | Skeleton, skin weights, face shape keys and the face controls that drive them. |
| `animate.py` | The pose helpers, expressions, lip-sync mouths, text-to-lip-sync and the 10 actions. |
| `compose_sheets.py` | Lays out the preview stills as the contact sheets above. |
| `previews/` | Contact sheets and every individual still (`previews/shots`). No video. |

## Build it

```bash
pip install bpy            # or use Blender 4.2+ (tested on Blender 5.3)
python build_clay_character.py              # full quality: about 30 to 40 min on CPU, mostly rendering
python build_clay_character.py --quick      # coarse meshes and fast renders, for checking changes
python build_clay_character.py --no-renders # just the .blend and the GLB (a couple of minutes)
python compose_sheets.py                    # rebuild the contact sheets (needs Pillow)

# or inside Blender
blender -b -P build_clay_character.py -- --no-renders
```

## The model

* **Scale and orientation:** 1 unit = 1 m. He is about 1.85 m tall, stands at the origin and
  faces -Y. His left (`.L`) is +X.
* **Sculpted look:** the head is about 1.24× life size for a cartoon read, with large eyes and
  thick upper lids. Every part has a soft subsurface clay material with faint fingerprints
  and smudges. The hair has rope grooves, the vest is knitted with rolled rib trims, and the shirt and trousers have a
  fabric grain.
* **Separate parts:** each part is its own object, so you can recolour or swap it:
  * `body` (shirt, trousers and shoes)
  * `hand.L/R`
  * `head` (skin, lips and the inside of the mouth)
  * `hair_cap` and `hair_coils` (the curls)
  * `brow.L/R`
  * `eye.L/R` and the upper and lower lids
  * upper and lower teeth
  * `vest`, `collar`, `tie` and `belt`

  All the colours live in `SPEC` at the top of `model.py`. Setting `beard_on=True` there adds an
  optional short clay beard and moustache, which get the same face shape keys.
* **Mesh density:** the meshes are clean quads with a Subdivision modifier (viewport 0,
  render 1), so the viewport stays light while renders stay smooth.

## The rig (`Ellis_rig`)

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

**Face sliders.** These are custom properties on the `face` bone: `smile`, `frown`,
`smirk` (one-sided smile), `wide`, `pucker`, `press` and `sneer`. Each one runs from 0 to 1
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
rig = bpy.data.objects["Ellis_rig"]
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

## Using Ellis in a film

1. Keep `clay_ellis.blend` as a character library. In each shot file, use
   **File › Link…** › `Collection` › `Ellis`, then
   **Object › Library Override › Make › Selected & Content**.
2. Animate with the actions in the NLA editor, plus keys of your own. Face sliders are on
   the `face` bone (**Pose Mode › Item › Properties**).
3. Render with Cycles. The clay materials rely on subsurface scattering and bump, and look
   best with soft area lights and some depth of field, as in `render_portrait`.
