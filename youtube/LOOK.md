# Animated characters

The HyperFrames renderer (`pipeline/hf.py`) can add animated people to a shot that has custom art. It is optional: a beat without `cast` renders like before.

## Rigged characters (opt-in per beat)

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
