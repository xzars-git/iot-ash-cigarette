# Robot model (Blender, built by script)

The 3D robot the web app shows (the AR view on Live, the x-ray on How it works): every part from
[docs/shopping-list.md](../../docs/shopping-list.md) at its real size (the round 2WD kit, 13.5 cm across), built by a Python script
in Blender, not by hand. To change a part, change its numbers here and run the build again.

## Build

Needs Blender 4.2 or newer (tested with 5.3.1, installed at `E:\AI Tools\Blender`).

```
"E:\AI Tools\Blender\blender.exe" --background --factory-startup --python models/robot/build_robot.py
```

It writes `web/public/models/robot.glb` (~790 kB). Add `-- --preview <folder>` to also render two stills
(three-quarter front, and top-down) for a check by eye. Then rebuild the web app (`npm run build` in `web/`).

## Files

| File | Job |
|---|---|
| `build_robot.py` | entry point: empty scene → parts → merge → scale to metres → export, optional preview renders |
| `parts_frame.py` | shared sizes and materials; acrylic plates and brass posts; TT motors, wheels, two casters. The kit's sizes are knobs at the top |
| `parts_top.py` | battery shield + cells, ESP32-S3 board + OV5640, modules, edge sensors, LED, wires |
| `sweeper.py` | the front sweeper: dustpan with a servo tower, MG90S, excavator-style arm with a hinged brush flap |
| `details.py` | SMD parts, jumper wires with Dupont housings on the header pins, servo cable, motor leads |
| `merge.py` | joins everything into one mesh per material (~30 draw calls) and stores each part's box |
| `shapes.py` | bpy building blocks: materials, box, cylinder, sphere, wire, header pins, part groups |

## Contract with the web app

- Frame: X forward, Y left, Z up, origin = turning centre (between the wheels) on the desk; mm while building,
  metres in the file.
- Node names the app moves: `wheel_L`, `wheel_R` (roll about the axle), `broom_arm` and `broom_flap` (swing about the servo shaft, built hanging straight down),
  and the material `led_green` (pulses). Part group names are listed, with their shopping-list name and job, in
  `web/src/scene/parts.ts`; each group is an empty with its bounding box in `extras.bbox` (three.js frame,
  metres), because its meshes are merged away. `web/src/scene/model.test.ts` fails if a name or box goes missing.
- Metals are real metal (metalness 1): the web scene lights them with a small studio environment
  (`web/src/scene/Studio.tsx`).

## Budget (an i3 10th gen laptop, Intel UHD, 4 GB RAM)

| | Limit | Now |
|---|---|---|
| Draw calls (the cost that matters on a laptop GPU) | ≤ 40 | 31 |
| Triangles | ≤ 80k | 23k |
| File | < 1.5 MB | ~790 kB |

`model.test.ts` checks these. Before the merge step the robot alone was 206 draw calls. To add detail, add
triangles freely, but a new material costs a draw call: reuse an existing one where you can.

## Honest limits

- Module sizes are the usual ones for these boards, not measured on your parts yet. The kit's plate size, plate gap, wheel track and
  caster places are the seller's figures (`parts_frame.py`): measure the real kit. The arm and dustpan are a
  first design (one servo, a one-way flap), not printed yet.
- Once the real robot is built, a phone scan (Polycam, RealityScan) could replace this model; keep the node names.
