# Blockworld characters: Blender models, rigs and animations

Python scripts that build a cast of blocky characters in Blender from scratch: models,
materials, faces with lip sync, skeletons and animations, plus helpers for directing a scene.

![cast](previews/cast_sheet.jpg)

![demo](previews/demo_still.jpg)

`previews/demo.mp4` is a 24-second scene made with `demo_scene.py`. It shows walking along
paths, waving, lip-synced dialogue, pointing, a parcel picked up and carried off, and a trip,
fall and get-up.

## Files

| File | What it is |
|---|---|
| `build_character.py` | The builder: body, hair, hats, glasses, text, face atlas, armature, skinning, actions, studio scene. Builds one character. |
| `cast.py` | The 24 cast members as data specs, plus reusable outfit pieces (belt, hi-vis vest, stripes, apron, tie, props…). |
| `motions.py` | 26 extra motions (talking, gestures, picking up, driving, climbing, falling…) and the shot helpers `perform`, `walk_path`, `climb_to`, `turn_to`, `grab`, `release`. |
| `lipsync.py` | Lip sync: from a line of text, or from a recording via Rhubarb Lip Sync. |
| `demo_scene.py` | A worked example scene that uses all of the above. Copy it as a template. |
| `build_cast.py` | Builds the whole cast into one `.blend`, renders the labelled line-up and preview sheets, and exports one `.glb` per character. |
| `blockworld_cast.blend` | The built cast, ready to use. |
| `glb/<id>.glb` | One file per character (skinned mesh + 32 animation clips) for three.js / WebXR. |

## Run it

In Blender (4.2 or newer, tested on 5.3): open `build_cast.py` in the Scripting tab and press
**Run Script**. The script clears the current scene first.

Headless:

```bash
# whole cast
blender --background --python build_cast.py -- \
    --save blockworld_cast.blend --render previews --extras previews --glb glb --engine CYCLES

# the demo scene, rendered to frames + demo.mp4
blender --background --python demo_scene.py -- --render renders/demo --engine CYCLES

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
4. Animate with the shared actions (listed under [Motions](#motions)). You can do this by
   hand: assign actions in the Action editor (Dope Sheet › Action Editor), mix them in the
   NLA editor, or keyframe bones directly. Or script it with the shot helpers (see
   [Directing a scene](#directing-a-scene-from-a-script)). Children use `child_walk` and so on.
5. To change the face, keyframe `expression` (eyes and brows) and `mouth` on the head bone
   (N-panel › Bone › Custom Properties). The numbers are listed under [Faces](#faces). Keys
   hold until the next key, so faces switch instantly, like a cartoon.
6. Add dialogue with `lipsync.say()` (see [Lip sync](#lip-sync)).

Several copies of one character (e.g. a crowd of police) can be linked repeatedly; each override
animates independently.

## Faces

![faces](previews/faces_sheet.jpg)

The face has two layers, so any eyes go with any mouth (e.g. angry while talking):

* **`expression`** sets the eyes and brows. Brows take a darker shade of the character's hair
  colour.

  | # | | # | | # | | # | |
  |---|---|---|---|---|---|---|---|
  | 0 | neutral | 5 | sad | 10 | laugh | 15 | look_left |
  | 1 | happy | 6 | angry | 11 | love | 16 | look_right |
  | 2 | surprised | 7 | worried | 12 | dizzy | 17 | look_up |
  | 3 | wink | 8 | scared | 13 | determined | 18 | look_down |
  | 4 | blink | 9 | sleepy | 14 | confused | | |

* **`mouth`** sets the mouth, drawn on a transparent decal over the lower face. `0 rest` is no
  mouth, the cast's normal look. 1–8 are the speech shapes for lip sync. The rest are emotive
  mouths.

  | # | shape | sounds | # | shape |
  |---|---|---|---|---|
  | 0 | rest | silence | 9 | smile |
  | 1 | mbp | M B P (lips together) | 10 | grin |
  | 2 | ee | EE S T K D N (teeth) | 11 | frown |
  | 3 | eh | EH AE (open) | 12 | o |
  | 4 | aa | AA (wide open) | 13 | flat |
  | 5 | oh | O ER (round) | 14 | smirk |
  | 6 | oo | OO W Q (pucker) | 15 | grimace |
  | 7 | fv | F V (teeth on lip) | 16 | tongue |
  | 8 | l | L TH (tongue up) | 17 | wavy |

In scripts, `Animator.face(frame, "angry")` keys the eyes together with a matching mouth (from
`EXPRESSION_MOUTH`). Pass `mouth=None` to keep the mouth as it is, or name another one.

## Lip sync

```python
import lipsync
# From the words alone: quick, and good enough for most dialogue
end = lipsync.say(rig, "Have you seen my son?", start=120, expression="worried")

# From a recording: accurate. Needs Rhubarb Lip Sync (free):
#   https://github.com/DanielSWolf/rhubarb-lip-sync/releases
cues = lipsync.run_rhubarb("audio/line07.wav", text="Have you seen my son?")
lipsync.say(rig, cues=cues, start=120, audio="audio/line07.wav", expression="worried")
```

* Each line becomes a short action on a **dialogue** NLA track above the body animation. It
  only drives the mouth, plus the eyes if you pass `expression`. The character can keep
  walking, pointing or waving while they talk.
* To retime a line, slide its strip in the NLA editor.
* Overlapping lines (interruptions) go on a second dialogue track automatically.
* `audio=` also places the sound in the Video Sequencer at the same frame.
* You can also run Rhubarb yourself (`rhubarb -f tsv -o line07.tsv line07.wav`) and pass
  `cues="line07.tsv"`.
* Text timing runs at a natural speaking pace with pauses at punctuation. Pass `end=` to
  stretch a line to fit a given number of frames.

## Motions

![motions](previews/motions_sheet.jpg)

| Group | Actions |
|---|---|
| Basics | `idle`, `walk`, `run`, `sit` (on the floor), `lie`, `wave` |
| Talking | `talk`, `talk_excited`, `point`, `shrug`, `nod`, `shake_head`, `think` |
| Feelings | `cheer`, `clap`, `dance`, `cower`, `look_around` |
| Everyday | `pick_up`, `carry`, `sit_chair`, `type`, `drive`, `push`, `throw`, `salute`, `kneel`, `jump` |
| Action | `climb`, `fall`, `get_up`, `fall_back` |
| TV studio | `sit_talk`, `sit_listen`, `present`, `operate_camera`, `hold_boom`, `cue`, `stir`, `pour` (see `../blockworld-studio`) |

* **Loops vs one-shots:** loops repeat. One-shots (`point`, `shrug`, `pick_up`, `throw`,
  `salute`, `jump`, `fall`, `get_up`, `fall_back`, `cue`) play once and hold their last pose.
  `fall` ends lying face down, which is where `get_up` starts. `pick_up` ends in the `carry`
  pose.
* **Seated motions:** `sit_chair`, `type`, `drive`, `sit_talk` and `sit_listen` sit on a seat at knee height (0.375 m
  for adults, 0.25 m for children). Place the root just in front of the seat.
* **Moving actions:** `walk`, `run`, `carry`, `push` and `climb` play on the spot. Move the rig
  with `walk_path` / `climb_to` below, which match the speed to the footsteps.
* **Expressions:** most motions set a face to suit, e.g. `fall` turns dizzy, `cheer` laughs
  and `push` grimaces. A dialogue line's `expression` overrides it while the line plays.

## Directing a scene from a script

`demo_scene.py` is a complete example. The core of it:

```python
import build_character as bc, cast, motions as mo, lipsync

mum, _ = bc.build_character(cast.get("mum"), (-6, -0.4, 0))
police, _ = bc.build_character(cast.get("police"), (0.7, 0, 0))

# walk to a spot at real walking speed (no foot sliding), then turn to face the officer
arrive = mo.walk_path(mum, [(-6, -0.4), (-1, -0.4)], start=1, then=())
mo.turn_to(mum, police.location.xy, arrive)

# queue actions, each blending into the next; perform() carries on where the last one ended
mo.perform(mum, [("wave", 30), ("talk", 110), ("clap", 46), ("idle", 80)])
mo.perform(police, [("idle", 170), ("talk", 50), ("point", 40), ("pick_up", 44)], start=1)

# dialogue
end = lipsync.say(mum, "Hello officer!", arrive + 4, expression="happy")
lipsync.say(mum, "Have you seen my son?", end + 8, expression="worried")

# a prop (any object, placed between the hands): picked up at pick_up's frame 24, then carried away
parcel = bpy.data.objects["parcel"]
mo.grab(parcel, police, 170 + 50 + 40 + 24)
mo.walk_path(police, [(0.7, 0), (7, 0.6)], gait="carry")
```

How it's built, so you can keep editing in Blender afterwards:

* **Body actions:** these become strips on two NLA tracks, `body_0` and `body_1`. They
  alternate so each step can cross-fade into the next.
* **Movement:** the rig's own movement (position and turning) goes in its active action,
  `move_<rig>`.
* **Props:** a held prop gets a **Child Of** constraint to the forearm, with keyed influence.
* **Climbing:** `climb_to(rig, height)` climbs a ladder in front of the character at 0.5 m
  per cycle.
* **Gaits:** `walk_path` takes `gait="walk"`, `"run"`, `"carry"` or `"push"`.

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

Each file contains the skinned mesh and one clip per action (32 in all; the eight TV-studio
motions came later: build_character.py adds them to any rig it builds, but these exports
predate them), for
`THREE.AnimationMixer`. The face switches are Blender drivers and aren't exported. In three.js,
offset the textures instead:

* eyes: material `face_<id>`, `map.offset.x = expression / 19`
* mouth: material `mouth_<id>` (transparent), `map.offset.x = mouth / 18`

Text-based lip sync in the browser can reuse the letter rules in `lipsync.text_cues`.
