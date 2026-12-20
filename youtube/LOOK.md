# Painted look: backgrounds and characters

The HyperFrames renderer (`pipeline/hf.py`) adds two things to each shot that has custom art. Both are optional, and a story without them renders like before.

## 1. Painted background plates (automatic)

`assets/bg/<name>.webp` are painted backgrounds made once with Stable Diffusion (Animagine XL 4.0, openrail++ license) on a home PC. Each `.json` next to a plate holds its prompt and seed. The renderer (`pipeline/look.py`) picks one per shot from the beat's `setting`, `time`, `weather` and `subject`. It fades the art's own flat sky and water rectangles to 12% (`HL_PLATE_FADE`), so the painting shows through and the art's objects sit on top of it. Close-ups (gauge, map, radio and so on) get a blurred, darker plate.

To choose a plate yourself, set `"bg"` in the beat's `scene` to one of these names:

- **Ocean:** `ocean-storm-night`, `ocean-calm-night`, `ocean-open-day`, `ocean-open-dusk`, `ocean-deep`, `ocean-seabed`, `ocean-sub-interior`, `ocean-ship-deck-day`, `ocean-ship-deck-night`, `ocean-rescue-ship`, `ocean-coast-cliffs`
- **Arctic:** `arctic-ice-day`, `arctic-ice-night`, `arctic-ice-dusk`, `arctic-ship-in-ice`, `arctic-camp-night`, `arctic-tundra`
- **Mountain:** `mountain-slope-day`, `mountain-summit-dusk`, `mountain-storm-night`, `mountain-crevasse`
- **Sky:** `sky-clouds-day`, `sky-storm-night`, `sky-sunset`, `sky-jungle-canopy`
- **Mine and cave:** `mine-tunnel`, `mine-flooded`, `mine-rescue-site`, `cave-flooded`
- **City:** `city-street-night`, `city-control-room`, `city-newsroom`, `city-hospital`, `city-harbor-day`
- **Other:** `desert-dunes-dusk`, `jungle-floor`

When drawing custom art for a shot with a plate, keep the sky and sea as plain full-width rectangles first in the file, so they can be faded. Put the subject (the sub, the boat, the door) on top.

## 2. Rigged characters (opt-in per beat)

Add `"cast"` to a beat's `scene` to have animated, shaded people act in that shot. They're drawn by `assets/rig.js`, which is built from `youtube/rig/`. When a beat has a cast, the people drawn in its custom art are hidden, so nobody appears twice.

```json
"scene": {"setting": "ocean", "time": "night", "subject": "group", "shot": "medium",
  "cast": [
    {"role": "officer", "action": "talk", "x": 0.3, "y": 0.55, "talk": true, "expression": "worried"},
    {"role": "sailor", "action": "huddle", "x": 0.55, "y": 0.58},
    {"role": "sailor", "action": "swim", "x": 0.95, "y": 0.45, "to": [0.55, 0.42], "facing": -1}
  ]}
```

- `role`: `sailor`, `officer`, `diver`, `climber`, `miner`, `pilot`, `rescuer`, `explorer`, `woman`, `teen`, `child` or `astronaut`
- `action`: `idle`, `talk`, `walk`, `run`, `point`, `reach`, `lift`, `carry`, `fear`, `cower`, `shock`, `crossarms`, `lookaround`, `wave`, `sit`, `lie`, `fall`, `swim`, `climb`, `shiver`, `huddle`, `kneel` or `sleep`
- `x` and `y`: the feet position, as a fraction of the frame (0 to 1). Keep `y` between 0.45 and 0.6, so people stand in the picture above the captions (values are clamped to 0.2 to 0.66).
- `to`: `[x, y]` to walk, swim or climb there over the shot
- `scale`: 1 is about 400 px tall
- `facing`: 1 or -1
- `expression`: `neutral`, `talk`, `fear`, `worried`, `sad`, `pain`, `shock`, `determined`, `angry`, `happy` or `closed`
- `talk`: true moves the mouth

Use at most 4 people per shot. Characters suit `figure`, `two_figures` and `group` beats. Leave close-ups (gauge, map, radio) without a cast.
