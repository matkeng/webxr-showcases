# Blockworld character: Blender model + rig

`build_character.py` builds the blocky teal-shirt character in Blender from scratch: the
model, materials, face expressions, skeleton and animations.

![preview](previews/sheet.jpg)

## Run it

**In Blender (4.2 or newer, tested on 5.3):** open the *Scripting* workspace, open
`build_character.py`, and press **Run Script**. The script clears the current scene first.

**Headless:**

```bash
blender --background --python build_character.py -- \
    --save out/blockworld_character.blend \
    --export out/blockworld_character.glb \
    --render out/renders --engine CYCLES
```

Prebuilt `blockworld_character.blend` and `blockworld_character.glb` are included.

## What gets built

| Piece | Details |
|---|---|
| Mesh | One mesh made of boxes (1 px = 1/16 m, 32 px = 2 m tall, faces −Y). A Bevel modifier with hardened normals gives the soft vinyl-toy edges. |
| Skinning | Each box is weighted 1.0 to a single bone (rigid skinning), so the blocks never stretch. |
| Skeleton | `root › hips › torso › head`, `upper_arm.L/R › forearm.L/R`, `thigh.L/R › shin.L/R`. Elbows and knees are hinges (X rotation only). |
| Face | A 5-cell pixel atlas: neutral, happy, surprised, wink, blink. To switch faces, set or keyframe the custom property `pose.bones["head"]["expression"]` (0–4); a driver on the face material reads it. |
| Actions | `idle` (breathing + blinks), `walk`, `run`, `sit`, `lie`, `wave`: in place, cyclic, 24 fps. |
| Scene | Studio lights, ground, camera, AgX colour. |

## Bone axis convention (for scripting your own motions)

Every bone's local Z axis points forward, so for **every** bone:

* **+X rotation** swings or bends forward (legs step forward, the torso leans forward;
  a knee bends with a negative value, an elbow with a positive value)
* **Y rotation** twists around the bone
* **Z rotation** moves sideways. For arms and legs, positive moves `.L` outward and `.R` inward.
* `hips` location is `(side, up, forward)`

New motions are a few lines with the `Animator` helper:

```python
import build_character as bc
rig = bpy.data.objects["blockworld_rig"]
a = bc.Animator(rig, "jump", length=20, cyclic=False)
a.loc("hips", 1, up=-3); a.rot("thigh.L", 1, x=40); a.rot("shin.L", 1, x=-70)
a.loc("hips", 10, up=8); a.rot("thigh.L", 10, x=0); a.rot("shin.L", 10, x=0)
a.face(1, "surprised")
a.finish()
```

## Using the .glb (three.js / WebXR)

The GLB contains the skinned mesh and all six actions as animation clips, and plays with
`THREE.AnimationMixer`. The expression switch is a Blender driver, so it is **not**
exported. In three.js, change the face by offsetting the face texture:
`material.map.offset.x = index / 5`.
