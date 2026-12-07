"""
Lip sync for the blockworld cast.

The mouth is its own layer of the face (pose.bones["head"]["mouth"]), so a
character can talk while smiling, frowning or wearing any expression.

  say(rig, "Hello there! Lovely day.", start=40)
      Rough lip sync from the words alone: letters become mouth shapes at a
      natural speaking pace (or stretched to fit `end`). Good for quick
      blocking, crowds and background chatter.

  say(rig, cues="line01.tsv", start=40, audio="line01.wav")
      Accurate lip sync from a recorded line. Make the cue file with Rhubarb
      Lip Sync (free, https://github.com/DanielSWolf/rhubarb-lip-sync):
          rhubarb -f tsv -d line01.txt -o line01.tsv line01.wav
      or call run_rhubarb() below. With `audio`, the sound is also added to
      the scene's video sequencer at the same frame.

Each line becomes its own small action on the rig's "dialogue" NLA track,
above the body actions, so it only drives the mouth (and the eyes if you
pass `expression`). Between lines the body action's face shows through.
Move a line by sliding its strip in the NLA editor.
"""

import json
import os
import re
import shutil
import subprocess

import bpy

import build_character as bc
import motions

# Rhubarb / Preston Blair letters -> our mouth names
RHUBARB = {"A": "mbp", "B": "ee", "C": "eh", "D": "aa", "E": "oh", "F": "oo", "G": "fv", "H": "l", "X": "rest"}

# Letter groups -> mouth shape, longest first. Vowel shapes are held longer.
_RULES = [
    ("ough", "oh"), ("augh", "aa"), ("tion", "ee"),
    ("ee", "ee"), ("ea", "ee"), ("ie", "ee"), ("ey", "ee"), ("oo", "oo"), ("ou", "oo"), ("ow", "oh"),
    ("oa", "oh"), ("oi", "oh"), ("au", "oh"), ("aw", "oh"), ("ai", "eh"), ("ay", "eh"), ("ue", "oo"),
    ("th", "l"), ("sh", "ee"), ("ch", "ee"), ("ph", "fv"), ("wh", "oo"), ("ck", "ee"), ("ng", "ee"),
    ("qu", "oo"), ("er", "oh"), ("ar", "aa"), ("or", "oh"),
    ("a", "aa"), ("e", "eh"), ("i", "eh"), ("o", "oh"), ("u", "eh"), ("y", "ee"),
    ("m", "mbp"), ("b", "mbp"), ("p", "mbp"), ("f", "fv"), ("v", "fv"), ("w", "oo"), ("l", "l"),
    ("r", "oh"), ("s", "ee"), ("z", "ee"), ("t", "ee"), ("d", "ee"), ("n", "ee"), ("k", "ee"),
    ("g", "ee"), ("c", "ee"), ("j", "ee"), ("x", "ee"), ("h", None), ("q", "oo"),
]
_VOWELS = {"aa", "eh", "oh", "oo"}
_PAUSE = {",": 5, ";": 6, ":": 6, ".": 9, "!": 9, "?": 9, "-": 4}


def text_cues(text, fps=24, rate=11.0):
    """Turn a line of text into [(seconds, mouth), ...] at `rate` mouth
    shapes per second (vowels last 1.6x longer, punctuation pauses)."""
    cues, t = [], 0.0
    beat = 1.0 / rate
    for token in re.findall(r"[A-Za-z']+|[,.;:!?-]", text):
        if token in _PAUSE:
            cues.append((t, "rest"))
            t += _PAUSE[token] / fps
            continue
        word = token.lower().replace("'", "")
        if word.endswith("e") and len(word) > 2 and word[-2] not in "aeiouy":   # silent e
            word = word[:-1]
        i = 0
        while i < len(word):
            for key, shape in _RULES:
                if word.startswith(key, i):
                    i += len(key)
                    if shape:
                        if cues and cues[-1][1] == shape and cues[-1][0] >= t - beat * 1.7:
                            t += beat * 0.5           # a doubled shape just holds a little longer
                        else:
                            cues.append((t, shape))
                            t += beat * (1.6 if shape in _VOWELS else 1.0)
                    break
            else:
                i += 1
        t += beat * 0.4                               # tiny gap between words
    cues.append((t, "rest"))
    return cues


def read_cues(path):
    """Read a Rhubarb Lip Sync result (.tsv, .json or .xml-free text):
    returns [(seconds, mouth), ...]."""
    with open(path, encoding="utf-8") as fh:
        data = fh.read()
    if path.lower().endswith(".json"):
        cues = [(c["start"], RHUBARB[c["value"]]) for c in json.loads(data)["mouthCues"]]
    else:
        cues = []
        for line in data.splitlines():
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] in RHUBARB:
                cues.append((float(parts[0]), RHUBARB[parts[1]]))
    return cues


def run_rhubarb(audio, text=None, out=None, exe=None):
    """Run Rhubarb Lip Sync on a recording (.wav or .ogg); returns the cue
    file path. `text`, the words spoken, makes it more accurate."""
    exe = exe or shutil.which("rhubarb")
    if not exe:
        raise FileNotFoundError("rhubarb not found: download it from "
                                "https://github.com/DanielSWolf/rhubarb-lip-sync/releases and put it on PATH")
    out = out or os.path.splitext(audio)[0] + ".tsv"
    cmd = [exe, "-f", "tsv", "-o", out, audio]
    if text:
        txt = os.path.splitext(out)[0] + ".txt"
        with open(txt, "w", encoding="utf-8") as fh:
            fh.write(text)
        cmd[1:1] = ["-d", txt]
    subprocess.run(cmd, check=True)
    return out


def dialogue_track(rig, start, end):
    """The first dialogue track with room for [start, end]; lines that
    overlap (interruptions) go on an extra track above."""
    motions.body_tracks(rig)              # body tracks first, so dialogue sits above them
    ad = rig.animation_data
    i = 0
    while True:
        name = "dialogue" if i == 0 else f"dialogue_{i + 1}"
        if name not in ad.nla_tracks:
            tr = ad.nla_tracks.new(prev=ad.nla_tracks[len(ad.nla_tracks) - 1])
            tr.name = name
            return tr
        tr = ad.nla_tracks[name]
        if all(st.frame_end < start or st.frame_start > end for st in tr.strips):
            return tr
        i += 1


def say(rig, text=None, start=1, end=None, cues=None, audio=None, expression=None, fps=None, name=None):
    """Key the mouth for one line of dialogue starting at frame `start`.
    Give `text` (lip sync from the words) or `cues` (a Rhubarb .tsv/.json
    file, or a list of (seconds, mouth)). `end` stretches text timing to
    fit; `expression` sets the eyes for the line. Returns the end frame."""
    sc = bpy.context.scene
    fps = fps or sc.render.fps / sc.render.fps_base
    if cues is None:
        if text is None:
            raise ValueError("say() needs text or cues")
        cues = text_cues(text, fps)
        if end is not None and cues[-1][0] > 0:
            k = (end - start) / fps / cues[-1][0]
            cues = [(t * k, m) for t, m in cues]
    elif isinstance(cues, str):
        cues = read_cues(cues)
    length = max(2, round(cues[-1][0] * fps) + 2)

    ad = rig.animation_data_create()
    keep, keep_slot = ad.action, getattr(ad, "action_slot", None)
    act = bpy.data.actions.new(name or f"say_{rig.name}_{int(start)}")
    act.use_fake_user = True
    ad.action = act
    head = rig.pose.bones["head"]
    last = None
    if expression:
        head["expression"] = bc.EXPRESSIONS.index(expression)
        head.keyframe_insert('["expression"]', frame=1, group="head")
    for t, mouth in cues:
        f = 1 + round(t * fps)
        if mouth == last:
            continue
        head["mouth"] = bc.MOUTHS.index(mouth)
        head.keyframe_insert('["mouth"]', frame=f, group="head")
        last = mouth
    for fc in bc.channelbag(act, rig).fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
    act.frame_start, act.frame_end = 1, length
    act.use_frame_range = True
    ad.action = keep
    if keep is not None and keep_slot is not None:
        ad.action_slot = keep_slot

    track = dialogue_track(rig, start, start + length - 1)
    st = track.strips.new(act.name, int(start), act)
    if hasattr(st, "action_slot") and st.action_slot is None and len(act.slots):
        st.action_slot = act.slots[0]
    st.extrapolation = "NOTHING"
    if audio:
        add_audio(audio, start)
    return start + length - 1


def add_audio(path, frame, channel=None):
    """Put a sound file in the scene's video sequencer at `frame`."""
    sc = bpy.context.scene
    ed = sc.sequence_editor or sc.sequence_editor_create()
    strips = getattr(ed, "strips", None) or ed.sequences
    used = {s.channel for s in strips if s.frame_final_start <= frame < s.frame_final_end}
    ch = channel or next(c for c in range(1, 64) if c not in used)
    return strips.new_sound(os.path.basename(path), os.path.abspath(path), ch, int(frame))
