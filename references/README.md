# References (offline)

Downloaded 2026-12-16. Datasheets come from the manufacturer where possible.
The original URL for each file is listed so it can be refreshed later.

| Part | File | Source |
|---|---|---|
| ESP32-S3 chip | `esp32-s3/esp32-s3_datasheet.pdf` | https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf |
| ESP32-S3-WROOM-1 module | `esp32-s3/esp32-s3-wroom-1_datasheet.pdf` | https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf |
| S3 CAM board pinout (Freenove layout) | `esp32-s3-cam-board/freenove_ESP32S3_Pinout.png`, `freenove_Board.jpg` | https://github.com/Freenove/Freenove_ESP32_S3_WROOM_Board |
| OV5640 camera | `ov5640/ov5640_datasheet.pdf` | https://cdn.sparkfun.com/datasheets/Sensors/LightImaging/OV5640_datasheet.pdf |
| DRV8833 motor driver | `drv8833/drv8833_datasheet.pdf` | https://www.ti.com/lit/ds/symlink/drv8833.pdf |
| INA219 current sensor | `ina219/ina219_datasheet.pdf` | https://www.ti.com/lit/ds/symlink/ina219.pdf |
| MPU6050 (spec) | `mpu6050/mpu6050_product_spec.pdf` | https://cdn.sparkfun.com/datasheets/Components/General%20IC/PS-MPU-6000A.pdf (TDK site was down) |
| MPU6050 (registers) | `mpu6050/mpu6050_register_map.pdf` | https://cdn.sparkfun.com/datasheets/Sensors/Accelerometers/RM-MPU-6000A.pdf |
| BMP280 pressure | `bmp280/bmp280_datasheet.pdf` | https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bmp280-ds001.pdf |
| AHT20 temp/humidity | `aht20/aht20_datasheet.pdf` | https://cdn-learn.adafruit.com/assets/assets/000/091/676/original/AHT20-datasheet-2020-4-16.pdf |
| MQ-135 gas | `mq135/mq135_datasheet.pdf` | https://www.olimex.com/Products/Components/Sensors/Gas/SNS-MQ135/resources/SNS-MQ135.pdf (Winsen site blocked) |
| TCRT5000 IR | `tcrt5000/tcrt5000_datasheet.pdf` | https://www.vishay.com/docs/83760/tcrt5000.pdf |
| MOSFET D4184 (AOD4184A) | `mosfet-d4184/aod4184a_datasheet.pdf` | https://www.aosmd.com/res/datasheets/AOD4184A.pdf |
| Servo MG90S | `mg90s/mg90s_datasheet.pdf` | https://www.electronicoscaldas.com/datasheet/MG90S_Tower-Pro.pdf |
| OpenCV: ArUco detection | `opencv/aruco_detection.md` | https://github.com/opencv/opencv (doc/tutorials/objdetect/aruco_detection) |
| OpenCV: camera calibration | `opencv/py_camera_calibration.md` | https://github.com/opencv/opencv (doc/py_tutorials/py_calib3d/py_calibration) |
| OpenCV: pose estimation | `opencv/py_pose_estimation.md` | https://github.com/opencv/opencv (doc/py_tutorials/py_calib3d/py_pose) |

No datasheet: Battery Shield V3 (no-name board), Doublepow 18650, TT motor kit, AHT20+BMP280 combo board
(use the two chip datasheets). For those, measure with the multimeter.

## Key facts (check against the PDFs)

**I2C addresses (all on one bus, no conflict):** MPU6050 `0x68`, AHT20 `0x38`, BMP280 `0x76` or `0x77`,
INA219 `0x40` (default).

| Part | Supply | Notes |
|---|---|---|
| ESP32-S3 | 3.3V logic, board takes 5V | ADC2 does not work while Wi-Fi is on → use ADC1 pins |
| DRV8833 | 2.7-10.8V motor supply | 4 inputs (2 per motor), PWM for speed |
| MG90S | 4.8-6V | 50 Hz PWM, ~0.5-2.5 ms pulse |
| MQ-135 | 5V heater (~150 mA) | Analog out up to 5V → 10K/20K divider before the S3 |
| TCRT5000 module | 3.3-5V | Digital out; potentiometer sets the threshold |
| AOD4184A | logic-level N-MOSFET | Low-side switch for the MQ-135 heater |

## Free pins on the S3 CAM board (Freenove layout)

Confirm the printed pin labels on my board first. Clones can differ.

- **Camera uses:** 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18
- **PSRAM uses (don't touch):** 35, 36, 37. **USB:** 19, 20
- **Free and safe:** 1, 2, 14, 21, 41, 42, 47 (+ 38, 39, 40 if the SD card is not used; 48 drives the RGB LED)
- **Avoid if possible (strapping/boot/UART):** 0, 3, 45, 46, 43, 44
- **MQ-135 analog** → GPIO1 or GPIO2 (ADC1)

Need ~12 pins: 2 I2C + 4 motor + 1 servo + 3 IR + 1 ADC + 1 MOSFET.
That fits with 1, 2, 14, 21, 38-42, 47 (no SD card). It's tight, so ask the embedded friend.
