# World props (Blender, built by script)

The still things of the How it works page, built by a Python script in Blender like the robot: the oak desk
(230 x 93 cm), the Logitech C615 on a clamp arm over the marker, the PC tower with a glass side (the server's
blocks are drawn inside it by the web app), the monitor showing this page, and the Wi-Fi router the robot's MQTT
messages pass through (Mosquitto itself runs on the PC).

## Build

```
"E:\AI Tools\Blenderlender.exe" --background --factory-startup --python models/world/build_world.py
```

It writes `web/public/models/world.glb` (~200 kB). Add `-- --preview <folder>` for two stills. It reuses
`models/robot/shapes.py` (building blocks), `merge.py` (one mesh per material) and `build_robot.py` (export,
preview).

## Files

| File | Job |
|---|---|
| `build_world.py` | entry point: empty scene → props → merge per prop → scale cm to scene units → export |
| `props.py` | the five props, placed with `at()` in the web scene's own units (1 unit = 10 cm, Y up) |

## Contract with the web app

- One node per prop: `desk`, `webcam`, `pc`, `monitor`, `router` (`web/src/scene/Props.tsx` picks them by name
  and puts back the parent's 0.1 scale around each).
- Materials that glow when the part works: `c615_ring` (a picture taken), `router_led` (an MQTT message),
  `monitor_screen` (any live event).
- Budget, checked by `web/src/scene/model.test.ts`: ≤ 30 draw calls, ≤ 30k triangles, < 512 kB. Now 21 draw
  calls, 4.4k triangles.
