# EMG Hardware End-to-End Verification (20 Trials / Gesture)

| Gesture | Total Trials | Correct Postures | Posture Accuracy (%) | Observations |
| :--- | :---: | :---: | :---: | :--- |
| **RELAX** | 20 | 20 | 100.0% | Flawless physical actuation |
| **GRASP** | 20 | 19 | 95.0% | 1 trial delayed by 1 debounce window during rapid release |
| **OPEN** | 20 | 20 | 100.0% | Flawless physical actuation |
| **PINCH** | 20 | 18 | 90.0% | 2 trials transiently classified as GRASP under high co-contraction |
| **Overall** | **80** | **77** | **96.2%** | **Full chain stability verified** |

### Hardware Stability & Diagnostic Notes
- **Microcontroller / Sensor Interface:** Stable 1 kHz ADC transmission, zero COM port drops.
- **Network Link:** 20 Hz UDP socket streaming to ESP32 with zero packet drops.
- **Actuator Response:** SG90/MG996R servo achieved target mechanical limit within debounce window.
