# EMG Sensor v3 Circuit Connection Guide (Dual 9V Battery Supply)

This guide provides the complete, step-by-step wiring instructions, schematic diagrams, and safety precautions for connecting the **EMG Sensor v3** (featuring `Vs+`, `Vs-`, `GND`, `GND`, and `Signal` pins) using **two standard 9V batteries** to create a true bipolar ($\pm 9\,\text{V}$) dual-rail power supply.

---

## Table of Contents
1. [Why Two 9V Batteries Are Required](#1-why-two-9v-batteries-are-required)
2. [Dual 9V Battery Circuit Diagram](#2-dual-9v-battery-circuit-diagram)
3. [EMG Sensor v3 Pinout & Wire Mapping](#3-emg-sensor-v3-pinout--wire-mapping)
4. [Connecting to Microcontrollers (Pico W / Arduino / ESP32)](#4-connecting-to-microcontrollers-pico-w--arduino--esp32)
5. [The Critical Common Ground Rule](#5-the-critical-common-ground-rule)
6. [3.3V ADC Protection (Pico W & ESP32)](#6-33v-adc-protection-pico-w--esp32)
7. [Receiving End (Actuator) Circuit: ESP32 + Servo + LED](#7-receiving-end-actuator-circuit-esp32--servo--led)
8. [Complete End-to-End System Schematic](#8-complete-end-to-end-system-schematic)
9. [Step-by-Step Multimeter Verification](#9-step-by-step-multimeter-verification)
10. [Electrode Placement & Skin Preparation](#10-electrode-placement--skin-preparation)
11. [Troubleshooting & FAQs](#11-troubleshooting--faqs)

---

## 1. Why Two 9V Batteries Are Required

The **EMG Sensor v3** (Advancer Technologies / OYOMotion / Grove-compatible medical-grade bio-amplifier) uses an instrumentation amplifier (such as the INA128, INA106, or TL072/TL082 family) to amplify microvolt-level ($\mu\text{V}$) electrical signals generated during skeletal muscle contraction.

Operational and instrumentation amplifiers in this topology require **bipolar dual-rail power**:
* **Positive Rail ($+9\,\text{V}$)**: Powered by Battery 1 Positive.
* **Negative Rail ($-9\,\text{V}$)**: Powered by Battery 2 Negative.
* **Zero-Volt Virtual Ground ($0\,\text{V}$)**: Created by joining Battery 1 Negative and Battery 2 Positive.

```
       [ +9V Rail ] --------> Connects to Sensor Vs+
            ▲
      [ Battery 1 (9V) ]
            ▼
       [  0V Ground ] -------> Connects to Sensor GND & Microcontroller GND
            ▲
      [ Battery 2 (9V) ]
            ▼
       [ -9V Rail ] --------> Connects to Sensor Vs-
```

> [!CAUTION]
> **Never connect a single 9V battery directly to `Vs+` and `Vs-`!** Doing so will omit the $0\,\text{V}$ reference point, destroy the differential amplifier's common-mode rejection ratio (CMRR), and prevent the sensor from producing any usable signal.

---

## 2. Dual 9V Battery Circuit Diagram

Using two standard 9V snap connectors (each having a **Red = Positive** and **Black = Negative** lead):

```text
               +-----------------------------+
               |       9V BATTERY 1          |
               |  (+) [RED]      (-) [BLACK] |
               +---|-------------------|-----+
                   |                   |
                   |                   +-------------------------+
                   |                                             |
                   |   [COMMON 0V REFERENCE POINT / GND] <-------+
                   |                                             |
                   |                   +-------------------------+
                   |                   |
               +---|-------------------|-----+
               |  (+) [RED]      (-) [BLACK] |
               |       9V BATTERY 2          |
               +-----------------------|-----+
                                       |
                                       ▼
```

### Wiring Instructions for the Battery Pack:
1. Take **Battery 1** and attach its 9V clip.
2. Take **Battery 2** and attach its 9V clip.
3. Twist/solder together:
   * **Black wire of Battery 1** (Negative)
   * **Red wire of Battery 2** (Positive)
   * **This combined junction is your 0V GROUND (GND).**
4. The remaining **Red wire of Battery 1** is your **$+9\,\text{V}$ (`Vs+`)**.
5. The remaining **Black wire of Battery 2** is your **$-9\,\text{V}$ (`Vs-`)**.

---

## 3. EMG Sensor v3 Pinout & Wire Mapping

The EMG Sensor v3 board provides 5 connection pins:

| Pin Name on Board | Function | Connects To | Wire Color (Recommended) |
| :--- | :--- | :--- | :--- |
| **`Vs+`** | Positive Power Rail ($+9\,\text{V}$) | **Battery 1 Positive (+ / Red wire)** | 🔴 Red |
| **`Vs-`** | Negative Power Rail ($-9\,\text{V}$) | **Battery 2 Negative (- / Black wire)** | 🔵 Blue or Green |
| **`GND` (Pin 1)** | Circuit Ground ($0\,\text{V}$) | **Battery Junction (Bat 1 Black + Bat 2 Red)** | ⚫ Black |
| **`GND` (Pin 2)** | Ground Reference ($0\,\text{V}$) | **Microcontroller GND Pin** *(Mandatory!)* | ⚫ Black |
| **`SIG` / `Signal`** | Analog Output ($0\,\text{V} - 3.3\,\text{V}$ or $5\,\text{V}$) | **Microcontroller ADC Input Pin** | 🟡 Yellow / White |

> [!NOTE]
> The two `GND` pins on the EMG Sensor v3 PCB are internally connected together on the ground copper plane. Having two pins allows you to plug one wire directly to the battery junction and the other wire directly to your microcontroller without needing external wire splicing.

---

## 4. Connecting to Microcontrollers (Pico W / Arduino / ESP32)

Choose your acquisition microcontroller below:

### Option A: Raspberry Pi Pico W (Recommended for this project)
| EMG Sensor v3 Pin | Pico W Board Pin | Physical Pin Number | Function |
| :--- | :--- | :--- | :--- |
| **`SIG`** | **`GP26`** | **Pin 31** | ADC0 (12-bit ADC, $0 - 4095$) |
| **`GND`** | **`AGND`** or **`GND`** | **Pin 33** or **Pin 38** | Analog Ground Reference |
| **`Vs+`** | *Do NOT connect to Pico!* | Connects to Battery 1 (+) | $+9\,\text{V}$ |
| **`Vs-`** | *Do NOT connect to Pico!* | Connects to Battery 2 (-) | $-9\,\text{V}$ |

*Firmware Sketch:* Flash `pico_w_sensor/pico_w_sensor.ino` or `main.py`.

---

### Option B: Arduino Uno / Nano (5V Tolerant)
| EMG Sensor v3 Pin | Arduino Pin | Function |
| :--- | :--- | :--- |
| **`SIG`** | **`A0`** | Analog In (10-bit ADC, $0 - 1023$) |
| **`GND`** | **`GND`** | Ground Reference |
| **`Vs+`** | *Do NOT connect to Arduino!* | Connects to Battery 1 (+) |
| **`Vs-`** | *Do NOT connect to Arduino!* | Connects to Battery 2 (-) |

*Firmware Sketch:* Flash `sensor_arduino/sensor_arduino.ino`.

---

### Option C: ESP32 as Acquisition Node
| EMG Sensor v3 Pin | ESP32 Pin | Function |
| :--- | :--- | :--- |
| **`SIG`** | **`GPIO 36 (VP)`** | ADC1_CH0 (12-bit ADC, Wi-Fi safe) |
| **`GND`** | **`GND`** | Ground Reference |

---

## 5. The Critical Common Ground Rule

```
  [ 2x 9V Battery 0V Junction ]
               |
               +------------------------+
               |                        |
               ▼                        ▼
       [ EMG Sensor v3 GND ]    [ Microcontroller GND ]
               ▲                        ▲
               +===== COMMON GROUND ====+\
```

> [!IMPORTANT]
> **Why Common Ground is Essential:**
> 1. Voltage is a **difference of electric potential between two points**.
> 2. The microcontroller's ADC pin measures the voltage at `SIG` relative to its own `GND` pin.
> 3. If you do not connect the battery $0\,\text{V}$ junction to the microcontroller's `GND`, the microcontroller and the sensor have **floating ground potentials**.
> 4. Symptoms of missing common ground:
>    * The ADC reads constant `0`, constant `4095`, or erratic random noise.
>    * Extreme 50 Hz / 60 Hz mains electrical interference is picked up.
>    * Touching the board or wire dramatically shifts the reading.

---

## 6. 3.3V ADC Protection (Pico W & ESP32)

While the Arduino Uno uses a $5\,\text{V}$ ADC, the **Raspberry Pi Pico W** and **ESP32** have a **$3.3\,\text{V}$ maximum input limit** on their ADC pins.

Most EMG Sensor v3 boards feature an onboard **gain trimmer potentiometer** (a small blue square with a screw).

### Calibration & Protection Options:
1. **Gain Trimmer Adjustment (Easiest)**:
   * Turn the gain potentiometer counter-clockwise to reduce amplification until strong muscle clenches produce peak signals around $2.5\,\text{V} - 3.0\,\text{V}$ (reading $\approx 3100 - 3700$ on the Pico W 12-bit ADC).
2. **Optional Voltage Divider (Extra Protection for High Gains)**:
   If your sensor output swings above $3.3\,\text{V}$, insert a simple 2-resistor voltage divider between `SIG` and Pico `GP26`:
   ```
   EMG SIG ────[ 10 kΩ Resistor ]────┬────> Pico GP26 (Pin 31)
                                     │
                               [ 20 kΩ Resistor ]
                                     │
                                    GND
   ```
   *Ratio:* $\frac{20\,\text{k}\Omega}{10\,\text{k}\Omega + 20\,\text{k}\Omega} = 0.67$ (Steps $5.0\,\text{V}$ down to $3.33\,\text{V}$).

---

## 7. Receiving End (Actuator) Circuit: ESP32 + Servo + LED

The receiving actuator node operates independently over Wi-Fi UDP. It receives classification datagrams from the PC pipeline and moves the servo.

### Servo Motor (SG90 / MG996R) Wiring:
| Servo Wire Color | Function | Connects To |
| :--- | :--- | :--- |
| **Orange / Yellow** | PWM Signal | **ESP32 GPIO 18** |
| **Red** | Power ($+5\,\text{V}$) | **External 5V 2A Power Supply (+)** *(or ESP32 VIN when on USB)* |
| **Brown / Black** | Ground | **External Power Supply (-) & ESP32 GND** *(Common Ground)* |

> [!WARNING]
> **Never power high-torque servos (like MG996R) from the ESP32 3.3V pin!** Servo motors draw sudden current spikes exceeding $1\,\text{A}$, which will cause the ESP32 to brown out and continuously reboot. Always share common ground between the external power supply and the ESP32.

### Visual Indicator (LED or Relay on GPIO 19):
* **Normal LED**: Long leg (Anode) $\rightarrow 330\,\Omega$ resistor $\rightarrow$ **GPIO 19**; Short leg (Cathode) $\rightarrow$ **GND**.
* **Relay Module**: Signal $\rightarrow$ **GPIO 19**, VCC $\rightarrow 5\,\text{V}$, GND $\rightarrow$ **GND**.

---

## 8. Complete End-to-End System Schematic

```text
========================================================================================
                          TRANSMITTER: SENSOR ACQUISITION NODE
========================================================================================

    +-------------------+
    |   9V BATTERY 1    |
    |  (+)         (-)  |
    +---|-----------|---+
        | RED       | BLACK
        |           |
        |           +-------------------------+
        |                                     |
        |   [COMMON 0V REFERENCE POINT] <-----+=============================+
        |                                     |                             |
        |           +-------------------------+                             |
        |           |                                                       |
        |           | RED                                                   |
    +---|-----------|---+                                                   |
    |  (-)         (+)  |                                                   |
    |   9V BATTERY 2    |                                                   |
    +---|---------------+                                                   |
        | BLACK                                                             |
        |                                                                   |
        |               EMG SENSOR v3 BOARD                                 |
        |         +-----------------------------+                           |
        +-------->| Vs+                         |                           |
                  |                             |                           |
                  | GND (1) <-------------------+                           |
                  |                             |                           |
                  | GND (2) --------------------+                           |
                  |                             |                           |
        +-------->| Vs-                         |                           |
        |         |                             |                           |
        |         | SIG (Signal)                |                           |
        |         +-------|---------------------+                           |
        |                 |                                                 |
        |                 | (Analog Signal 0 - 3.3V)                        |
        |                 ▼                                                 ▼
        |         +-------------------------------------------------------------+
        |         |                   RASPBERRY PI PICO W                       |
        |         |  Pin 31 (GP26 / ADC0)           Pin 33 / 38 (AGND / GND)    |
        |         +-------------------------------------------------------------+
        |                                       |
        |                                 [ Micro-USB ]
        |                                       ▼
        |                             HOST PC (C++ Pipeline)
        |                             Runs DSP + Neural Net
        |                                       │
        |                                  [ Wi-Fi UDP ]
        |                                 Port 8888 (2.4GHz)
        |                                       ▼
========================================================================================
                          RECEIVER: BIONIC ACTUATOR NODE
========================================================================================
        |                                       ▼
        |         +-------------------------------------------------------------+
        |         |                      ESP32 DEVKIT v1                        |
        |         |  GPIO 18 (PWM)      GPIO 19 (LED/Relay)         GND         |
        |         +---|--------------------------|-------------------|----------+
        |             |                          |                   |
        |             | PWM Control              | Trigger           | Common
        |             ▼                          ▼                   | Ground
        |         +-------------+          +-----------+             |
        |         | SERVO MOTOR |          | STATUS    |             |
        |         | (SG90/MG996)|          | LED/RELAY |             |
        |         +------|------+          +-----------+             |
        |                |                                           |
        |         [Red: +5V Power]                                   |
        |                ▲                                           |
        |                |                                           |
        |         +------|-------------------------------------------|----------+
        |         |  (+) 5V                      EXTERNAL POWER      (-) GND    |
        +---------|                             SUPPLY (5V 2A-3A)               |
                  +-------------------------------------------------------------+
```

---

## 9. Step-by-Step Multimeter Verification

Before connecting the EMG sensor to your microcontroller, use a digital multimeter to confirm the battery voltages. This prevents any risk of damage.

Set your multimeter to **DC Volts (20V range)**:

1. **Test Positive Rail (`Vs+` to `GND`)**:
   * Red probe $\rightarrow$ Sensor `Vs+` (or Battery 1 Red wire)
   * Black probe $\rightarrow$ Sensor `GND` (or 0V Battery Junction)
   * **Expected Reading:** $+9.0\,\text{V}$ to $+9.6\,\text{V}$ (for fresh batteries).
2. **Test Negative Rail (`Vs-` to `GND`)**:
   * Red probe $\rightarrow$ Sensor `Vs-` (or Battery 2 Black wire)
   * Black probe $\rightarrow$ Sensor `GND` (or 0V Battery Junction)
   * **Expected Reading:** $-9.0\,\text{V}$ to $-9.6\,\text{V}$ (note the negative sign!).
3. **Test Total Rail-to-Rail Span (`Vs+` to `Vs-`)**:
   * Red probe $\rightarrow$ Sensor `Vs+`
   * Black probe $\rightarrow$ Sensor `Vs-`
   * **Expected Reading:** $\approx +18.0\,\text{V}$ to $+19.2\,\text{V}$.
4. **Test Continuity to Microcontroller Ground**:
   * Multimeter on **Continuity / Beep mode**
   * Red probe $\rightarrow$ Battery 0V Junction
   * Black probe $\rightarrow$ Pico W / Arduino `GND` pin
   * **Expected Result:** Beep / $0.0\,\Omega$ resistance (confirms common ground).

---

## 10. Electrode Placement & Skin Preparation

Signal quality depends directly on electrode contact resistance:

```
          [ELBOW] (Bony Olecranon Process)
             │
             ├─── [BLACK / REF]  <-- Reference Electrode (Zero Muscle Activity)
             │
             ▼
          [FOREARM] (Flexor Digitorum Superficialis)
             │
             ├─── [RED / IN+]    <-- Electrode 1 (Center of Muscle Belly)
             │      ↕ (2 - 3 cm distance)
             └─── [BLUE / IN-]   <-- Electrode 2 (Along Muscle Fiber Length)
```

1. **Skin Cleansing**: Clean the inner forearm with an alcohol prep pad or soap/water. Dead skin cells and oils cause high contact impedance and 50 Hz power-line interference.
2. **Electrode 1 (`RED` / `IN+`)**: Place over the primary muscle belly that bulges when you make a fist.
3. **Electrode 2 (`BLUE` / `IN-`)**: Place 2 to 3 cm away from the first electrode along the length of the forearm muscle fibers.
4. **Reference Electrode (`BLACK` / `REF`)**: Place on a bony area with **no muscle tissue underneath** (the elbow bone or the bony bump on the outside of your wrist).

---

## 11. Troubleshooting & FAQs

### Problem 1: ADC value is pinned at 0 or 4095 constantly.
* **Cause 1:** Missing Common Ground. Verify that the Battery 0V junction is firmly connected to the microcontroller's `GND` pin.
* **Cause 2:** Inverted battery polarity. Verify with a multimeter that `Vs+` is positive and `Vs-` is negative.
* **Cause 3:** Gain potentiometer set too high, saturating the op-amp rail. Turn the trimmer screw 5 turns counter-clockwise.

### Problem 2: Signal has massive 50 Hz / 60 Hz hum (high baseline oscillations even when muscle is relaxed).
* **Cause 1:** The **Reference (Black/REF)** electrode is detached or placed over active muscle. Move it firmly onto the elbow bone.
* **Cause 2:** Dried gel on disposable electrodes. Replace with fresh Ag/AgCl adhesive electrodes.
* **Cause 3:** PC Laptop charger injecting AC ripple. Unplug the laptop power adapter and run on battery power to test. The C++ DSP pipeline also includes a dedicated 50 Hz notch filter to reject this interference.

### Problem 3: The ESP32 reboots every time the servo moves.
* **Cause:** The servo is powered from the ESP32 3.3V pin or drawing excessive current from USB.
* **Fix:** Power the servo using a separate 5V 2A power adapter or power bank, and ensure the power adapter's negative terminal is tied to the ESP32 `GND`.

---

## Quick Reference Checklist
* [ ] Battery 1 Negative joined to Battery 2 Positive ($0\,\text{V}$ Junction).
* [ ] Battery 1 Positive to EMG Sensor `Vs+`.
* [ ] Battery 2 Negative to EMG Sensor `Vs-`.
* [ ] Battery $0\,\text{V}$ Junction to EMG Sensor `GND`.
* [ ] EMG Sensor `GND` connected to Microcontroller `GND` (Common Ground).
* [ ] EMG Sensor `SIG` connected to Pico W `GP26` (Pin 31) or Arduino `A0`.
* [ ] Multimeter verified $+9\,\text{V}$ and $-9\,\text{V}$ relative to ground.
* [ ] Reference electrode placed on elbow bone.
* [ ] ESP32 Servo powered with external 5V supply sharing common ground.
