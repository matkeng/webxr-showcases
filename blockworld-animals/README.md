# Blockworld animals: rigged zoo animals for Blender

20 zoo animals built from code in the same toy-block style as the blockworld cast. Each has a
skeleton and ready-made animations. The town's zoo (`../blockworld-town`) is stocked with them.

![animals](previews/animals_sheet.jpg)

![actions](previews/animals_actions.jpg)

## Files

| File | What it is |
|---|---|
| `build_animal.py` | The species library (one short function per animal), rig builder, skinning and animations. Builds one animal. |
| `build_zoo_animals.py` | Builds all 20 into one `.blend`, renders the line-up and action sheets, exports one `.glb` per species. |
| `blockworld_animals.blend` | All the animals, built and ready to link. |
| `glb/<species>.glb` | Skinned mesh plus animation clips for three.js / WebXR. |

The scripts import `../blockworld-character/build_character.py` for the shared materials,
studio scene and animation helpers, so keep the folders side by side.

## Run it

In Blender (4.2 or newer, tested on 5.3): open `build_zoo_animals.py` in the Scripting tab and
press **Run Script**. The script clears the current scene first.

Headless:

```bash
# all animals
blender --background --python build_zoo_animals.py -- \
    --save blockworld_animals.blend --render previews --glb glb --engine CYCLES --samples 48

# one animal
blender --background --python build_animal.py -- --species lion --save lion.blend --export lion.glb
```

Species ids: `giraffe elephant camel ostrich rhino hippo lion tiger zebra gorilla polar_bear
brown_bear panda crocodile kangaroo flamingo monkey penguin tortoise parrot`.

## Skeletons and animations

| Skeleton | Species | Bones | Actions |
|---|---|---|---|
| quad | giraffe, elephant, camel, rhino, hippo, lion, tiger, zebra, gorilla, monkey, bears, panda, crocodile, tortoise | `root › body`, four legs (`front_leg_upper.L › front_leg_lower.L`, `back_leg_…`), neck chain, `head`, tail chain, plus ears, jaw or trunk where the animal has them | `idle`, `walk`, `run`, `eat`, `rest` |
| bird | penguin, flamingo, parrot, ostrich | `body`, two legs (`leg_upper.L › leg_lower.L`), `wing.L/R`, neck, `head`, tail | `idle`, `walk`, `flap`, `peck` |
| hopper | kangaroo | big legs, small arms (`arm.L/R`), ears, thick tail | `idle`, `hop`, `eat` |

* Elephant, rhino, hippo, lion, tiger and crocodile also have **`call`**: a trumpet, bellow, roar
  or jaw snap.
* Apes walk on their knuckles, flamingos idle on one leg, and penguins waddle.
* Actions are named `<species>_<action>`, e.g. `lion_call` is the lion's roar. All animals of a
  species share them.
* Every action loops apart from `call`, which plays once and then holds.
* Animals face −Y and stand on their origin. Scale matches the cast (1 unit = 1 m), so a
  giraffe is about 5.5 m tall next to a 2 m zookeeper.

Every block is weighted to exactly one bone, so blocks never stretch. Bone axes follow one rule,
so motions are easy to script. Every bone's local X points to the animal's right:

* **+X rotation** raises the nose: legs swing forward, the neck and head lift, the jaw closes and
  the tail droops
* **Y** twists or rolls
* **Z** moves sideways
* `body` location is `(side, forward, up)`; positive side moves to the animal's left

```python
import build_animal as ba
rig = bpy.data.objects["rig_lion"]
a = ba.Anim(rig, "lion_sniff", length=48)            # angles in degrees, offsets in px
a.rot("neck.1", 1);  a.rot("neck.1", 24, x=-25);  a.rot("neck.1", 48)
a.rot("head", 1);    a.rot("head", 24, x=-15);    a.rot("head", 48)
a.finish()
ba.play(rig, "lion_sniff", offset=10)                # loop via the NLA, 10 frames into the cycle
```

## Using them in the movie

Link from `blockworld_animals.blend` the same way as the cast: **File › Link…** › `Collection`
› pick the animal, then **Object › Library Override › Make › Selected & Content**. Assign actions
in the Action editor, or mix them in the NLA. To move an animal along a path, animate the rig
object's location and play its `walk`.

`ba.play(rig, action, offset)` loops an action through an NLA strip that starts part way into
the cycle. This is how the town keeps a herd sharing one action from moving in lockstep.

## Adding a species

Write a function that builds an `Animal` (see `zebra()` or `penguin()` for short examples) and
add it to `SPECIES`:

* `a.body(...)` makes the torso
* `a.leg(...)` makes a leg pair
* `a.chain(...)` makes the neck and tail
* `a.head(...)` makes the head, and `a.jaw_split(...)` gives it an opening jaw
* `a.eyes(...)`, `a.ear(...)` and `a.band(...)` add details and stripes

The skeleton type (`a.kind`) picks the animation set. Settings like `stride`, `graze` and
`walk_len` tune it per animal.
