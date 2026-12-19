# Robot model (Blender, built by script)

The 3D robot the web app shows (the AR view on Live, the x-ray on How it works): every part from
[docs/shopping-list.md](../../docs/shopping-list.md) at its real size, about 21 × 15 cm, built by a Python script
in Blender, not by hand. To change a part, change its numbers here and run the build again.

## Build

Needs Blender 4.2 or newer (tested with 5.3.1, installed at `E:\AI Tools\Blender`).

```
"E:\AI Tools\Blender\blender.exe" --background --factory-startup --python models/robot/build_robot.py
```

It writes `web/public/models/robot.glb` (~480 kB). Add `-- --preview <folder>` to also render two stills
(three-quarter front, and top-down) for a check by eye. Then rebuild the web app (`npm run build` in `web/`).

## Files

| File | Job |
|---|---|
| `build_robot.py` | entry point: empty scene → parts → scale to metres → export, optional preview renders |
| `parts_frame.py` | shared sizes and materials; acrylic plates and brass posts; TT motors, wheels, caster |
| `parts_top.py` | battery shield + cells, ESP32-S3 board + OV5640, modules, servo + broom arm, dustpan, edge sensors, LED, wires |
| `shapes.py` | bpy building blocks: materials, box, cylinder, sphere, wire, header pins, part groups |

## Contract with the web app

- Frame: X forward, Y left, Z up, origin = turning centre (between the wheels) on the desk; mm while building,
  metres in the file.
- Node names the app moves: `wheel_L`, `wheel_R` (roll about the axle), `broom_arm` (swings about the servo shaft),
  `led_status` (pulses). Part group names are listed, with their shopping-list name and job, in
  `web/src/scene/parts.ts`; `web/src/scene/model.test.ts` fails if a name goes missing.
- Metals use metalness 0.5: the web scene has no reflections, and full metal renders black there.

## Honest limits

- Module sizes are the usual ones for these boards, not measured on your parts yet. The broom arm and dustpan
  are a guess: their DIY design is not decided.
- Once the real robot is built, a phone scan (Polycam, RealityScan) could replace this model; keep the node names.
