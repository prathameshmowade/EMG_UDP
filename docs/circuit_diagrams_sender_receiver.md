# EMG Control System: Separate Circuit Diagrams (Sender & Receiver)

This guide provides visual circuit diagrams, schematics, and complete wiring pinout tables for both ends of the system separately:
1. **[Sender End (Transmitter Node)](#1-sender-end-emg-acquisition-circuit)**: Raspberry Pi Pico W + EMG Sensor v3 + Dual 9V Battery Supply + Electrodes.
2. **[Receiver End (Actuator Node)](#2-receiver-end-bionic-actuator-circuit)**: ESP32 DevKit v1 + Servo Motor (SG90 / MG996R) + Status LED / Relay + 5V 2A Power Supply.

---

## 1. Sender End: EMG Acquisition Circuit

The sender node acquires bio-potential analog signals ($\mu\text{V} - \text{mV}$) from forearm muscle contractions using the EMG Sensor v3, powered by a true bipolar $\pm 9\,\text{V}$ dual-rail supply, and converts them to 12-bit digital values via the Raspberry Pi Pico W ADC0 (`GP26`).

### Visual Circuit Layout (Sender Node)

![EMG Acquisition Sender Circuit](images/sender_circuit.jpg)

### Dual 9V Battery Rail Creation ($\pm 9\,\text{V}$)
```text
  [Battery 1 (+) RED]   ────────────────────────────────────────> Sensor Vs+ (+9V Rail)
  [Battery 1 (-) BLACK] ──┐
                          ├─[0V VIRTUAL GROUND / COMMON GND]────> Sensor GND (1) & Pico W GND (Pin 38)
  [Battery 2 (+) RED]   ──┘
  [Battery 2 (-) BLACK] ────────────────────────────────────────> Sensor Vs- (-9V Rail)
```

### Sender Wiring & Pinout Table

| Component | Pin / Lead | Connects To | Wire Color | Function / Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Battery 1** | Positive (+) | **EMG Sensor `Vs+`** | 🔴 Red | $+9\,\text{V}$ Positive Rail |
| **Battery 1** | Negative (-) | **Battery 2 Positive (+)** | ⚫ Black + 🔴 Red | Combined 0V Common Ground |
| **Battery 2** | Negative (-) | **EMG Sensor `Vs-`** | 🔵 Blue / Black | $-9\,\text{V}$ Negative Rail |
| **EMG Sensor v3** | **`Vs+`** | Battery 1 (+) | 🔴 Red | Positive Supply: $+9\,\text{V}$ |
| **EMG Sensor v3** | **`Vs-`** | Battery 2 (-) | 🔵 Blue | Negative Supply: $-9\,\text{V}$ |
| **EMG Sensor v3** | **`GND` (Pin 1)**| Battery 0V Junction | ⚫ Black | Virtual Ground reference |
| **EMG Sensor v3** | **`GND` (Pin 2)**| **Pico W `GND` / `AGND`** (Pin 38/33) | ⚫ Black | **Mandatory Common Ground** |
| **EMG Sensor v3** | **`SIG` / `OUT`**| **Pico W `GP26` / ADC0** (Pin 31) | 🟡 Yellow | 0V to 3.3V Analog Signal |
| **Electrode 1** | Red (Mid-muscle) | Forearm muscle belly | 🔴 Red | Flexor Digitorum Superficialis |
| **Electrode 2** | Blue (Muscle end) | 2–3 cm away along muscle | 🔵 Blue | Parallel to muscle fibers |
| **Electrode 3** | Black (Reference)| Bony wrist or elbow | ⚫ Black | Neutral reference (no muscle) |

> [!IMPORTANT]
> **Common Ground Rule**: Always connect the battery 0V junction to the Pico W `GND` pin (Pin 38 or Pin 33). Without this connection, the ADC reading will float, outputting random electrical noise or staying stuck at 0 or 4095.

---

## 2. Receiver End: Bionic Actuator Circuit

The receiver node operates wirelessly over Wi-Fi UDP (Port 8888). Upon receiving a validated classification packet from the PC pipeline, the ESP32 drives the servo motor angle and toggles the status indicator.

### Visual Circuit Layout (Receiver Node)

![ESP32 Actuator Receiver Circuit](images/receiver_circuit.jpg)

### Receiver Wiring & Pinout Table

| Component | Pin / Lead | Connects To | Wire Color | Function / Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Servo Motor** | **PWM Signal** | **ESP32 `GPIO 18`** | 🟠 Orange / Yellow | 50 Hz PWM control signal |
| **Servo Motor** | **Power (`+5V`)** | **External 5V 2A (+) / ESP32 `VIN`** | 🔴 Red | High-current +5V supply |
| **Servo Motor** | **Ground (`GND`)**| **External Power GND & ESP32 `GND`** | 🟤 Brown / Black | Shared ground return |
| **Status LED** | Anode (+) Long leg| **`330 Ω` Resistor** $\rightarrow$ **ESP32 `GPIO 19`** | 🟢 Green / Yellow | Current limiting resistor |
| **Status LED** | Cathode (-) Short | **ESP32 `GND`** | ⚫ Black | Ground return |
| **External Supply**| Positive (+5V) | Servo Power Red wire | 🔴 Red | Dedicated 5V 2A power rail |
| **External Supply**| Ground (GND) | ESP32 GND & Servo GND | ⚫ Black | **Shared Common Ground** |

> [!WARNING]
> **Brownout Prevention**:
> - Never power servos from the ESP32 **3.3V** pin.
> - High-torque servos (like the MG996R) draw stall currents $> 1.5\,\text{A}$. Use an external 5V 2A supply with a $100\,\mu\text{F} - 470\,\mu\text{F}$ capacitor across $+5\,\text{V}$ and `GND`.
> - Always connect the External Power Supply Negative/GND to the ESP32 GND.

---

## 3. Real-Time Telemetry Workstation Dashboard

The central workstation runs the real-time DSP filter, deep learning neural network gesture classifier, and WebSocket telemetry stream. The dashboard visualizes real-time bio-signals, frequency spectrum FFT, 4-class softmax probabilities (RELAX, GRASP, OPEN, CLOSE), cybernetic bionic hand status, and ESP32 servo motor angle.

### Visual Dashboard Layout

![Real-Time EMG Telemetry Workstation Dashboard](images/dashboard.jpg)

---

## High-Resolution Image Files

The high-resolution images are stored in your repository at:
- `docs/images/sender_circuit.jpg` — Transmitter acquisition node (Pico W + EMG v3 + 2x 9V)
- `docs/images/receiver_circuit.jpg` — Receiver actuator node (ESP32 + Servo + LED)
- `docs/images/dashboard.png` (and `dashboard.jpg`) — Real-Time Telemetry Workstation Dashboard Screenshot
- `dashboard/images/dashboard.png` (and `dashboard.jpg`) — Direct copy inside the dashboard module


