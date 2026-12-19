/**
 * The robot's parts list (docs/shopping-list.md), in the order the x-ray numbers them: the node in robot.glb that
 * carries the callout, the shopping-list name, and the one job it does. The one place these words live: the 3D
 * callouts (scene/Robot.tsx) and the parts list in the Robot card (scene/Cards.tsx) both read it, and
 * model.test.ts checks every node exists in the model.
 */
export interface Part {
  node: string; // object name in models/robot (Blender) = node name in robot.glb
  name: string;
  job: string;
}

export const PARTS: Part[] = [
  { node: "esp32", name: "ESP32-S3 CAM board", job: "The brain: Wi-Fi and MQTT, drives the motors, servo and sensors." },
  { node: "camera", name: "OV5640 camera", job: "Checks the ash up close before a sweep." },
  { node: "battery", name: "Battery Shield V3 + 2× 18650", job: "Holds and charges the cells; 5 V for everything." },
  { node: "motor_L", name: "TT gear motors ×2", job: "1:48 gearboxes that turn the wheels." },
  { node: "wheel_R", name: "Wheels 65 mm", job: "Turning in place: one rolls forward, one back." },
  { node: "drv8833", name: "DRV8833 motor driver", job: "The ESP32 pins cannot power motors; this can." },
  { node: "mpu6050", name: "MPU6050 gyro", job: "Exact turns; stops the motors if the robot is lifted." },
  { node: "servo", name: "Servo MG90S", job: "On the dustpan tower: swings the front arm down and back." },
  { node: "broom_arm", name: "Front arm + brush flap (DIY)", job: "Like an excavator: drags the ash into the pan; the flap lifts on the way back." },
  { node: "dustpan", name: "Dustpan (DIY / 3D print)", job: "A fixed scoop at the front; it also holds the servo." },
  { node: "tcrt_FL", name: "TCRT5000 edge sensors ×3", job: "Look down at the table: stop before the edge." },
  { node: "aht20", name: "AHT20 + BMP280", job: "Temperature, humidity and pressure for the dashboard." },
  { node: "mq135", name: "MQ-135 gas sensor", job: "Smells smoke: a smoking session starts the cooldown." },
  { node: "mosfet", name: "MOSFET D4184", job: "Heats the MQ-135 only while it measures: days of battery, not hours." },
  { node: "ina219", name: "INA219 battery monitor", job: "Voltage and current: the real battery percentage." },
  { node: "breadboard", name: "Breadboard 170P", job: "Shares 5 V and GND between the modules." },
  { node: "led", name: "Status LED", job: "Pulses while the robot is alive." },
  { node: "wires", name: "Jumper wires", job: "Female to female: S3 pins straight to the modules." },
  { node: "chassis", name: "2WD chassis kit", job: "Two round acrylic plates (13.5 cm) on brass posts; casters front and back." },
];
