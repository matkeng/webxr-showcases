# Blockworld characters: Blender models, rigs and animations

Python scripts that build a cast of blocky characters in Blender from scratch: models,
materials, face expressions, skeletons and animations.

![cast](previews/cast_sheet.jpg)

## Files

| File | What it is |
|---|---|
| `build_character.py` | The builder: body, hair, hats, glasses, text, face atlas, armature, skinning, actions, studio scene. Builds one character. |
| `cast.py` | The 24 cast members as data specs, plus reusable outfit pieces (belt, hi-vis vest, stripes, apron, tie, props…). |
| `build_cast.py` | Builds the whole cast into one `.blend`, renders the labelled line-up and exports one `.glb` per character. |
| `blockworld_cast.blend` | The built cast, ready to use. |
| `glb/<id>.glb` | One file per character (skinned mesh + 6 animation clips) for three.js / WebXR. |

## Run it

In Blender (4.2 or newer, tested on 5.3): open `build_cast.py` in the Scripting tab and press
**Run Script**. The script clears the current scene first.

Headless:

```bash
# whole cast
blender --background --python build_cast.py -- \
    --save blockworld_cast.blend --render previews --glb glb --engine CYCLES

# one character, with a turnaround / expression / pose sheet
blender --background --python build_character.py -- \
    --variant police --save police.blend --export police.glb --render renders/police
```

Cast ids: `everyday police fireman doctor army chef zookeeper nurse ambulance parking dad mum
son daughter construction teacher engineer mechanic pilot busdriver paramedic lifeguard
security shop`.

## Using the cast in your movie

1. Keep `blockworld_cast.blend` as your **character library**.
2. In each shot file: **File › Link…** › `blockworld_cast.blend` › `Collection` › pick the
   character (e.g. *Police*).
3. Select the linked character and run **Object › Library Override › Make › Selected & Content**.
   This makes the rig animatable while the model stays linked, so fixes made in the library
   show up in every shot.
4. Animate with the shared actions. In the Action editor (Dope Sheet › Action Editor), assign
   `walk`, `run`, `idle`, `sit`, `lie` or `wave` (children use `child_walk` and so on). Then
   combine and blend them in the NLA editor, or keyframe the bones by hand.
5. To change the face, keyframe `expression` on the head bone (N-panel › Bone › Custom
   Properties): 0 neutral, 1 happy, 2 surprised, 3 wink, 4 blink. Its keys hold their value
   until the next key, so expressions switch instantly.

Several copies of one character (e.g. a crowd of police) can be linked repeatedly; each override
animates independently.

## The rig

`root › hips › torso › head`, `upper_arm.L/R › forearm.L/R`, `thigh.L/R › shin.L/R`.
Every block is weighted 1.0 to a single bone (rigid skinning), so blocks never stretch. Hats,
glasses, props and the parrot belong to the bone they sit on (head, forearm, shoulder), so they
follow automatically.

Every bone uses the same axes, so motions are easy to script:

* **+X rotation** swings or bends forward (a knee bends with a negative value, an elbow with a
  positive value)
* **Y** twists
* **Z** moves sideways: positive moves `.L` outward and `.R` inward
* `hips` location is `(side, up, forward)` in metres

```python
import build_character as bc
rig = bpy.data.objects["rig_police"]
a = bc.Animator(rig, "salute", length=24, cyclic=False)   # angles in degrees, offsets in px
a.rot("upper_arm.R", 1);  a.rot("upper_arm.R", 8, x=90, z=-40);  a.rot("forearm.R", 8, x=110)
a.face(1, "neutral");     a.face(8, "happy")
a.finish()
```

## Adding a character

Add a spec to `CAST` in `cast.py`. Anything you leave out uses the default from `DEFAULT_SPEC`
in `build_character.py`:

```python
dict(id="postie", label="Postal Worker", shirt="#E53935", pants="#263A68",
     hat="peaked_cap", hat_color="#E53935", extras=[belt(), badge(GOLD, 2.2, 3.0)],
     text=[text("POST", WHITE, 0, 19.6, 2.3)])
```

* **Body types:** `adult`, `child`
* **Hair:** `short`, `bob`, `long`, `ponytail`
* **Hats:** `police_cap`, `peaked_cap`, `fire_helmet`, `beret`, `chef_hat`, `safari`, `nurse_cap`, `hard_hat`, `hair_clip`
* **Legwear:** `long`, `shorts`, `dress`
* **Sleeves:** `long`, `short`
* **Glasses:** `glasses`, `sunglasses`
* **Materials:** any `#hex` colour, or `camo`

## The .glb files

Each file contains the skinned mesh and the clips `idle`, `walk`, `run`, `sit`, `lie` and `wave`,
for `THREE.AnimationMixer`. The expression switch is a Blender driver and is not exported. In
three.js, change the face by offsetting the face texture: `map.offset.x = index / 5`.
