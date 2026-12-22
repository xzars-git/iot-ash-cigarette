/**
 * The robot blueprint data: where every part sits on the robot and how it is wired, in the order you fit them.
 * One place for these facts: the Build page's drawing, its step list and its pin table all read it, and
 * blueprint.test.ts checks it against the rules of the pin map (docs/pin-map.md): no pin used twice (except the
 * shared I2C pair), none of the pins that are off limits.
 *
 * Frame (same as models/robot): X forward, Y left, origin = the turning centre (between the wheels), millimetres.
 * Sizes and places come from the 3D model (models/robot/parts_top.py, parts_frame.py, sweeper.py), so the drawing and
 * the 3D robot agree. They are the usual module sizes, not measured on your parts: measure before you drill.
 *
 * Data flow: this file ──▶ components/BlueprintDeck.tsx (drawing), PartCard.tsx, PinTable.tsx ──▶ pages/Build.tsx
 */

/** The three levels of the robot, bottom to top. */
export type View = "under" | "lower" | "upper";

export const VIEWS: ReadonlyArray<{ value: View; label: string; note: string }> = [
  { value: "under", label: "Under the base", note: "Hangs below the lower plate: motors, wheel sensors, edge sensors and the sweeper." },
  { value: "lower", label: "Lower deck", note: "On the lower plate: the heavy battery, low and in the middle." },
  { value: "upper", label: "Upper deck", note: "On the upper plate: the brain, the driver and the sensors." },
];

export type Xy = readonly [number, number];

/** The kit's own shape (models/robot/parts_frame.py): the one place the drawing and the 3D view read it. mm. */
export const FRAME = {
  plateRadius: 67.5,
  lowerPlate: { z: 44, thickness: 3 }, // z = the plate's underside above the desk
  upperPlate: { z: 77, thickness: 3 },
  posts: [[41, 41], [41, -41], [-41, 41], [-41, -41]] as readonly Xy[], // brass posts between the plates
  postRadius: 2.8,
  casters: [[50, 0], [-50, 0]] as readonly Xy[],
  casterRadius: 6,
  wheel: { radius: 32.5, rimRadius: 22, width: 26, y: 58 }, // y = the wheel's centre plane, left and right
} as const;

/** One wire or connection: the part's own pin, and where it goes (a GPIO number, a power rail or another part). */
export interface Wire {
  pin: string;
  to: string;
  note?: string;
}

/** One numbered part of the blueprint. Its place in BLUEPRINT is its number and its position in the build order. */
export interface Placed {
  id: string;
  name: string;
  short: string; // the label inside the drawing
  view: View;
  size: Xy; // mm: length along X (forward), width along Y (left)
  at: readonly Xy[]; // centre(s), mm: one entry per copy (two motors, two wheel sensors)
  where: string;
  how: string;
  wires: readonly Wire[];
  planned?: boolean; // not bought yet
}

const I2C = (power = "3V3"): Wire[] => [
  { pin: "SDA", to: "GPIO38", note: "The shared I2C data wire." },
  { pin: "SCL", to: "GPIO39", note: "The shared I2C clock wire." },
  { pin: "VCC", to: power },
  { pin: "GND", to: "GND" },
];

export const BLUEPRINT: readonly Placed[] = [
  { id: "motors", name: "TT gear motors ×2", short: "Motor", view: "under", size: [67, 22.5], at: [[-8.5, 33], [-8.5, -33]],
    where: "Under the lower plate, one on each side, the wheels outside. Your kit has them fitted already.",
    how: "Each motor has two solder tabs on its back. Solder a lead on each tab and run both leads up to the DRV8833.",
    wires: [{ pin: "Left motor", to: "DRV8833 OUT A" }, { pin: "Right motor", to: "DRV8833 OUT B" }] },
  { id: "wheel_sensors", name: "Wheel sensors ×2 (LM393 slot type)", short: "Wheel", view: "under", size: [14, 8], at: [[0, 19], [0, -19]], planned: true,
    where: "Beside each motor, on the inner side, with the slotted black disc from your kit passing through the U-shaped gap.",
    how: "Fix each module to the plate with a screw or hot glue. The disc must spin freely in the middle of the 5 mm gap. One pulse per slot lets the robot count wheel turns.",
    wires: [
      { pin: "D0", to: "a free GPIO (not chosen yet)", note: "See docs/pin-map.md: only a few pins are left." },
      { pin: "VCC", to: "3V3", note: "Never 5 V: its output would reach 5 V and could damage the ESP32." },
      { pin: "GND", to: "GND" },
    ] },
  { id: "battery", name: "Battery Shield V3 + 2× 18650", short: "Battery", view: "lower", size: [98, 60], at: [[-8, 0]],
    where: "On the lower plate, in the middle. Heavy parts go low, so the robot does not tip.",
    how: "Stand the board on 3 mm spacers. Put the cells in with the + end as marked. Keep the switch OFF while you wire.",
    wires: [{ pin: "5V out", to: "Breadboard + rail" }, { pin: "GND out", to: "Breadboard - rail" }] },
  { id: "breadboard", name: "Breadboard 170P (power rail)", short: "Power rail", view: "upper", size: [47, 35], at: [[-41, 0]],
    where: "On the upper plate, at the back. Its sticky back holds it.",
    how: "It shares 5 V and GND with every module. Join all grounds here: one common ground.",
    wires: [{ pin: "+ rail", to: "5V", note: "From the battery shield." }, { pin: "- rail", to: "GND" }] },
  { id: "esp32", name: "ESP32-S3 CAM board", short: "ESP32-S3", view: "upper", size: [64, 28], at: [[16, 0]],
    where: "In the middle of the upper plate, antenna to the front, on female headers.",
    how: "Plug it on the headers. Keep the two USB-C ports free: one flashes, one shows the serial monitor.",
    wires: [{ pin: "5V", to: "5V rail" }, { pin: "3V3", to: "3V3 rail", note: "Feeds the I2C modules, the TCRT5000 and the wheel sensors." }, { pin: "GND", to: "GND" }] },
  { id: "drv8833", name: "DRV8833 motor driver", short: "DRV", view: "upper", size: [18.5, 16], at: [[-22, -32]],
    where: "Upper plate, right side, close to the motors' leads.",
    how: "The ESP32 pins cannot power a motor; this module can. Add a 10 k pull-down from each input to GND so the motors stay off while the chip boots.",
    wires: [
      { pin: "AIN1", to: "GPIO41", note: "Left motor forward (PWM)." },
      { pin: "AIN2", to: "GPIO42", note: "Left motor reverse (PWM)." },
      { pin: "BIN1", to: "GPIO47", note: "Right motor forward (PWM)." },
      { pin: "BIN2", to: "GPIO21", note: "Right motor reverse (PWM)." },
      { pin: "VM", to: "5V", note: "TT motors are rated 3-6 V: do not feed them 7.4 V." },
      { pin: "GND", to: "GND" },
    ] },
  { id: "ina219", name: "INA219 battery monitor", short: "INA219", view: "upper", size: [25.5, 22.3], at: [[8, -38]],
    where: "Upper plate, right side, beside the driver.",
    how: "Put it in series with the battery's + wire: current flows through it, so it can measure it.",
    wires: [...I2C(), { pin: "VIN+ / VIN-", to: "in the battery's + line", note: "Check the silkscreen for which side is which." }] },
  { id: "mpu6050", name: "MPU6050 gyro", short: "MPU6050", view: "upper", size: [16, 21], at: [[-22, 32]],
    where: "Upper plate, left side. Flat, and fixed firmly: it feels every shake.",
    how: "Fix it with a screw or double-sided tape, X arrow to the front. It gives exact turns and stops the motors if the robot is lifted.",
    wires: I2C() },
  { id: "aht20", name: "AHT20 + BMP280", short: "AHT20", view: "upper", size: [12, 16], at: [[34, 30]],
    where: "Upper plate, front left, at the edge and away from warm parts.",
    how: "It measures air temperature, so keep it clear of the ESP32, the driver and the MQ-135, which all give off heat.",
    wires: I2C() },
  { id: "mq135", name: "MQ-135 gas sensor", short: "MQ-135", view: "upper", size: [32, 22], at: [[5, 44]],
    where: "Upper plate, left side, with air around it. Its metal can gets hot.",
    how: "Give it room: it needs 60 s to warm up. In a test, AO straight to GPIO1 is fine in clean air; a bigger signal needs the divider.",
    wires: [
      { pin: "AO", to: "GPIO1", note: "ADC1: keeps working with Wi-Fi. Divider: AO - 10 k - GPIO1, then two 10 k in series to GND." },
      { pin: "VCC", to: "5V" },
      { pin: "GND", to: "MOSFET (switched)", note: "The MOSFET cuts the heater between readings." },
    ] },
  { id: "mosfet", name: "MOSFET module D4184", short: "MOSFET", view: "lower", size: [17, 34], at: [[55, 0]],
    where: "Lower plate, at the front, with the battery behind it.",
    how: "It switches the MQ-135's ground, so the heater (150 mA) is on only while measuring. Wire from its silkscreen and test with the multimeter first.",
    wires: [{ pin: "Gate (SIG)", to: "GPIO40" }, { pin: "Load -", to: "MQ-135 GND" }] },
  { id: "tcrt_fl", name: "TCRT5000 edge sensor, front left", short: "Edge", view: "under", size: [10, 14], at: [[45, 48]],
    where: "At the front left corner, hanging below the plate edge, eyes down at the table.",
    how: "The eyes must be about 10 mm above the desk. A dark mark or a table edge changes its signal, and the robot stops.",
    wires: [{ pin: "DO", to: "GPIO2" }, { pin: "VCC", to: "3V3" }, { pin: "GND", to: "GND" }] },
  { id: "tcrt_fr", name: "TCRT5000 edge sensor, front right", short: "Edge", view: "under", size: [10, 14], at: [[45, -48]],
    where: "At the front right corner, the same height as the left one.",
    how: "Mirror of the left sensor. Both are clear of the wheel notches.",
    wires: [{ pin: "DO", to: "GPIO3", note: "A strapping pin, but a plain input is fine here." }, { pin: "VCC", to: "3V3" }, { pin: "GND", to: "GND" }] },
  { id: "tcrt_r", name: "TCRT5000, rear (spare)", short: "Edge", view: "under", size: [10, 14], at: [[-62, 0]],
    where: "At the back, in the middle. Not wired yet.",
    how: "Keep it for a rear edge sensor later, or as a spare.",
    wires: [] },
  { id: "dustpan", name: "Dustpan (3D print or DIY)", short: "Dustpan", view: "under", size: [43, 84], at: [[90.5, 0]],
    where: "At the front, bolted under the lower plate, its floor flat on the desk.",
    how: "The lip is 112 mm ahead of the turning centre. The robot brings ash about 120 mm ahead, so the brush pulls it over the lip.",
    wires: [] },
  { id: "servo", name: "Servo MG90S", short: "Servo", view: "under", size: [23, 12], at: [[90, -37]],
    where: "On the dustpan's tower, lying on its side, the shaft across the robot.",
    how: "It swings the front arm down and back. Power it from 5 V, never from a GPIO pin.",
    wires: [{ pin: "Signal (orange)", to: "GPIO14", note: "50 Hz PWM." }, { pin: "Power (red)", to: "5V" }, { pin: "Ground (brown)", to: "GND" }] },
  { id: "camera", name: "OV5640 camera", short: "Cam", view: "upper", size: [4, 14], at: [[51, 0]],
    where: "At the front of the upper plate, looking ahead at the dustpan.",
    how: "Its ribbon goes into the ESP32 board's camera socket. The camera uses 14 pins, so none of them can be used for anything else.",
    wires: [] },
];

/** The pins that must never get a wire, with the reason (docs/pin-map.md section 1). */
export const NEVER_USE: ReadonlyArray<{ pins: string; why: string }> = [
  { pins: "4-13, 15-18", why: "The OV5640 camera." },
  { pins: "35, 36, 37", why: "The PSRAM: using them can crash the chip." },
  { pins: "19, 20", why: "Native USB." },
  { pins: "43, 44", why: "The serial monitor (UART0)." },
  { pins: "0, 45, 46", why: "Strapping pins, read at boot." },
  { pins: "48", why: "The on-board RGB status LED." },
];

export interface PinRow {
  gpio: number;
  part: string;
  pin: string;
  note: string;
}

/** Every wire that goes to a GPIO, sorted by GPIO number: the pin table. Shared pins (I2C) give one row per part. */
export function pinTable(parts: readonly Placed[] = BLUEPRINT): PinRow[] {
  const rows: PinRow[] = [];
  for (const part of parts) {
    for (const wire of part.wires) {
      const match = /^GPIO(\d+)$/.exec(wire.to);
      if (match) rows.push({ gpio: Number(match[1]), part: part.name, pin: wire.pin, note: wire.note ?? "" });
    }
  }
  return rows.sort((a, b) => a.gpio - b.gpio);
}

/**
 * The SVG rectangle of a part of `size` (length along X, width along Y) centred at the robot position `at`.
 * The drawing's "up" is forward, so the robot's (x, y) is drawn at (-y, -x): left is on the left of the page.
 */
export function rectOf([x, y]: Xy, [length, width]: Xy) {
  return { x: -y - width / 2, y: -x - length / 2, width, height: length };
}

/** The number a part wears in the drawing and the list (1 = fit it first). 0 when the id is unknown. */
export const numberOf = (id: string): number => BLUEPRINT.findIndex((part) => part.id === id) + 1;
