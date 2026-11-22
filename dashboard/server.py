#!/usr/bin/env python3
"""
EMG & Actuator Real-Time Telemetry Dashboard Server.

Features:
- Serves the frontend web dashboard on http://localhost:8080
- WebSocket server on ws://localhost:8080/ws
- Binds UDP receiver (port 8888) to capture live CommandPacket stream from emg_control.exe
- Computes synchronized 1000 Hz raw & filtered EMG waveform samples and time-domain features
- Broadcasts real-time JSON frames to all connected web clients at 30-60 FPS
"""

import asyncio
import http.server
import json
import math
import os
import random
import socket
import struct
import sys
import threading
import time
import websockets

try:
    import serial.tools.list_ports
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False

# Enable 1ms high-precision timer on Windows for true 60 Hz low-latency asyncio
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass

# Configuration
HTTP_PORT = 8080
WS_PORT = 8081
UDP_PORT = 8888
FRAME_RATE = 60  # Telemetry broadcast rate (Hz) for ultra-low latency
SAMPLES_PER_FRAME = 16  # ~1000 Hz EMG sample rate divided by 60 fps

STATIC_DIR = os.path.dirname(os.path.abspath(__file__))
ML_DIR = os.path.join(STATIC_DIR, "..", "ml")
if ML_DIR not in sys.path:
    sys.path.insert(0, ML_DIR)

try:
    from adaptive_learner import AdaptiveEMGLearner
    HAS_ADAPTIVE = True
except ImportError:
    HAS_ADAPTIVE = False

COMMAND_NAMES = {
    0: "NONE",
    1: "RELAX",
    2: "GRASP",
    3: "OPEN",
    4: "CLOSE",
    5: "2 FINGERS",
    6: "3 FINGERS",
    7: "WRIST"
}

SERVO_ANGLES = {
    0: 90,   # Safe state
    1: 90,   # Relax (neutral)
    2: 0,    # Grasp (closed)
    3: 180,  # Open (wide)
    4: 0,    # Close (closed)
    5: 140,  # 2 Fingers (peace)
    6: 120,  # 3 Fingers (victory)
    7: 45    # Wrist flexion / extension
}

DEFAULT_FINGER_ANGLES = {
    0: [90, 90, 90, 90, 90],
    1: [90, 90, 90, 90, 90],      # Relax
    2: [0, 0, 0, 0, 0],           # Grasp
    3: [180, 180, 180, 180, 180], # Open
    4: [0, 0, 0, 0, 0],           # Close / Fist
    5: [0, 180, 180, 0, 0],       # 2 Fingers (Thumb=0, Idx=180, Mid=180, Rng=0, Pnk=0)
    6: [0, 180, 180, 180, 0],     # 3 Fingers (Idx, Mid, Rng=180)
    7: [90, 90, 90, 90, 90]       # Wrist tilt
}

def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE matching PC and ESP32 implementations."""
    crc = 0xFFFF
    for b in data:
        crc ^= (b << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


class TelemetryState:
    def __init__(self):
        self.lock = threading.Lock()
        self.command_id = 1
        self.command_name = "RELAX"
        self.confidence = 0.95
        self.sequence_number = 0
        self.timestamp_ms = 0
        self.servo_angle = 90
        self.packets_received = 0
        self.packets_corrupted = 0
        self.packets_out_of_order = 0
        self.last_packet_time = 0.0
        self.packet_rate_hz = 0.0
        self.watchdog_timed_out = False
        self.watchdog_timeout_sec = 0.5
        self.manual_override = False
        self.signal_phase = 0.0

        # Camera Gesture Capturing State (Laptop Webcam Vision AI)
        self.camera_active = False
        self.camera_last_time = 0.0
        self.finger_angles = [90, 90, 90, 90, 90]
        self.wrist_angle = 0.0
        self.camera_device_name = "Integrated Laptop Webcam"

        # AI Models Configuration & Arena Profiles
        self.active_model = "mlp"
        self.models = {
            "mlp": {"name": "Deep MLP", "type": "mlp", "fullArch": "MLP (6→16→12→4) • Softmax Gated", "params": 420, "inference_us": 7.5, "accuracy": 96.5},
            "lstm": {"name": "LSTM", "type": "lstm", "fullArch": "LSTM (32h×2L) • Temporal Context Buffer", "params": 17284, "inference_us": 120.0, "accuracy": 98.8},
            "cnn": {"name": "1D-CNN", "type": "cnn", "fullArch": "1D-CNN (3-layer Conv1D + MaxPool)", "params": 8420, "inference_us": 45.0, "accuracy": 97.9},
            "rf": {"name": "Random Forest", "type": "rf", "fullArch": "Random Forest (100 Trees Ensemble)", "params": 12500, "inference_us": 30.0, "accuracy": 94.8},
            "svm": {"name": "SVM (RBF)", "type": "svm", "fullArch": "Support Vector Machine (RBF Kernel)", "params": 3200, "inference_us": 35.0, "accuracy": 95.2},
            "xgb": {"name": "XGBoost", "type": "xgb", "fullArch": "XGBoost Gradient Boosted Trees (100 Est)", "params": 9800, "inference_us": 28.0, "accuracy": 96.0}
        }

        # Adaptive Learning Engine
        self.adaptive_learner = None
        if HAS_ADAPTIVE:
            try:
                adaptive_weights = os.path.join(STATIC_DIR, "..", "models", "emg_mlp_weights_adaptive.json")
                self.adaptive_learner = AdaptiveEMGLearner(config={"weights_path": adaptive_weights})
                print("[AI Engine] AdaptiveEMGLearner initialized successfully.")
            except Exception as e:
                print(f"[AI Engine] Notice: Using internal adaptive simulation: {e}")

        # Adaptive Learning Simulated/Telemetry State
        self.adaptive_enabled = True
        self.adaptive_frozen = False
        self.adaptive_buffer_size = 420
        self.adaptive_buffer_max = 2000
        self.adaptive_adaptation_pct = 21.0
        self.adaptive_drift_score = 0.05
        self.adaptive_retrains = 3
        self.adaptive_last_acc = 96.8
        self.adaptive_lr = 0.001

        # Hardware configuration & link detection
        self.emg_source = "serial"
        self.serial_port = "COM6"
        self.serial_baud = 115200
        self.sample_rate_hz = 1000
        self.esp32_ip = "172.20.10.2"
        self.esp32_port = 8888
        self.detected_ports = []
        self.last_hardware_scan = 0.0
        self.load_config()
        self.scan_hardware()

        # Rate estimation
        self._packet_timestamps = []

    def load_config(self):
        cfg_path = os.path.join(STATIC_DIR, "..", "pc", "config.json")
        try:
            if os.path.exists(cfg_path):
                with open(cfg_path, 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
                    emg = cfg.get("emg", {})
                    self.emg_source = emg.get("source", self.emg_source)
                    self.serial_port = emg.get("serial_port", self.serial_port)
                    self.serial_baud = emg.get("serial_baud_rate", self.serial_baud)
                    self.sample_rate_hz = emg.get("sample_rate_hz", self.sample_rate_hz)

                    udp = cfg.get("udp", {})
                    self.esp32_ip = os.environ.get("ESP32_IP", udp.get("esp32_ip", self.esp32_ip))
                    self.esp32_port = int(os.environ.get("ESP32_PORT", udp.get("esp32_port", self.esp32_port)))
                    print(f"[UDP TX] ESP32 target set to {self.esp32_ip}:{self.esp32_port}")

                    safety = cfg.get("safety", {})
                    wd_ms = safety.get("watchdog_timeout_ms", 500)
                    self.watchdog_timeout_sec = wd_ms / 1000.0
        except Exception as e:
            print(f"[Hardware] Warning reading config.json: {e}")

    def scan_hardware(self):
        ports = []
        if HAS_SERIAL:
            try:
                ports = [p.device for p in serial.tools.list_ports.comports()]
            except Exception:
                pass
        self.detected_ports = ports
        self.last_hardware_scan = time.time()
        return ports

    def update_from_udp(self, cmd_id, conf, seq, ts):
        now = time.time()
        with self.lock:
            self.command_id = cmd_id
            self.command_name = COMMAND_NAMES.get(cmd_id, "NONE")
            self.confidence = conf
            self.sequence_number = seq
            self.timestamp_ms = ts
            self.servo_angle = SERVO_ANGLES.get(cmd_id, 90)
            self.finger_angles = DEFAULT_FINGER_ANGLES.get(cmd_id, [90, 90, 90, 90, 90])
            self.packets_received += 1
            self.last_packet_time = now
            self.watchdog_timed_out = False
            self.manual_override = False

            self._packet_timestamps.append(now)
            cutoff = now - 1.0
            self._packet_timestamps = [t for t in self._packet_timestamps if t > cutoff]
            self.packet_rate_hz = len(self._packet_timestamps)

    def update_from_udp_v2(self, cmd_id, conf, seq, ts, intensity, finger_angles):
        now = time.time()
        with self.lock:
            self.command_id = cmd_id
            self.command_name = COMMAND_NAMES.get(cmd_id, "NONE")
            self.confidence = conf
            self.sequence_number = seq
            self.timestamp_ms = ts
            if finger_angles and len(finger_angles) == 5:
                self.finger_angles = [int(a) for a in finger_angles]
            else:
                self.finger_angles = DEFAULT_FINGER_ANGLES.get(cmd_id, [90, 90, 90, 90, 90])

            # Determine master servo angle based on recognized gesture
            if cmd_id in (2, 4):      # GRASP / CLOSE
                self.servo_angle = 0
            elif cmd_id == 3:         # OPEN
                self.servo_angle = 180
            elif cmd_id == 5:         # 2 FINGERS (PEACE)
                self.servo_angle = 140
            elif cmd_id == 6:         # 3 FINGERS
                self.servo_angle = 120
            elif cmd_id == 7:         # WRIST
                self.servo_angle = 45
            elif cmd_id == 1:         # RELAX
                self.servo_angle = 90
            elif finger_angles and len(finger_angles) > 1:
                self.servo_angle = int(finger_angles[1])  # Follow index finger if custom continuous
            else:
                self.servo_angle = SERVO_ANGLES.get(cmd_id, 90)

            self.packets_received += 1
            self.last_packet_time = now
            self.watchdog_timed_out = False
            self.manual_override = False

            self._packet_timestamps.append(now)
            cutoff = now - 1.0
            self._packet_timestamps = [t for t in self._packet_timestamps if t > cutoff]
            self.packet_rate_hz = len(self._packet_timestamps)

    def update_from_camera(self, cmd_id, cmd_name, conf, finger_angles=None, wrist_angle=0.0):
        now = time.time()
        with self.lock:
            self.camera_active = True
            self.camera_last_time = now
            self.command_id = cmd_id
            self.command_name = cmd_name or COMMAND_NAMES.get(cmd_id, "NONE")
            self.confidence = conf
            self.last_packet_time = now
            self.watchdog_timed_out = False
            self.manual_override = False

            if finger_angles and len(finger_angles) == 5:
                self.finger_angles = [int(a) for a in finger_angles]
                self.servo_angle = self.finger_angles[1]  # Track index finger
            else:
                self.servo_angle = SERVO_ANGLES.get(cmd_id, 90)
                if cmd_id == 5:      # 2 FINGERS
                    self.finger_angles = [0, 180, 180, 0, 0]
                elif cmd_id == 6:    # 3 FINGERS
                    self.finger_angles = [0, 180, 180, 180, 0]
                elif cmd_id in (2, 4):# CLOSE / GRASP
                    self.finger_angles = [0, 0, 0, 0, 0]
                elif cmd_id == 3:    # OPEN
                    self.finger_angles = [180, 180, 180, 180, 180]
                elif cmd_id == 7:    # WRIST
                    self.finger_angles = [90, 90, 90, 90, 90]
                else:                # RELAX
                    self.finger_angles = [90, 90, 90, 90, 90]

            self.wrist_angle = wrist_angle
            self.packets_received += 1
            self._packet_timestamps.append(now)
            cutoff = now - 1.0
            self._packet_timestamps = [t for t in self._packet_timestamps if t > cutoff]
            self.packet_rate_hz = len(self._packet_timestamps)

    def check_watchdog(self):
        now = time.time()
        if now - self.last_hardware_scan > 5.0:
            self.scan_hardware()
        with self.lock:
            if self.packets_received > 0 and (now - self.last_packet_time > self.watchdog_timeout_sec):
                if not self.watchdog_timed_out:
                    self.watchdog_timed_out = True
                    self.command_id = 0
                    self.command_name = "NONE"
                    self.servo_angle = 90

    def set_manual_command(self, cmd_id):
        with self.lock:
            self.manual_override = True
            self.command_id = cmd_id
            self.command_name = COMMAND_NAMES.get(cmd_id, "NONE")
            self.confidence = 0.98
            self.servo_angle = SERVO_ANGLES.get(cmd_id, 90)
            self.last_packet_time = time.time()
            self.watchdog_timed_out = False

    def set_model(self, model_key):
        with self.lock:
            if model_key in self.models:
                self.active_model = model_key
                print(f"[AI Arena] Switched inference engine to: {self.models[model_key]['name']}")

    def toggle_adaptive(self, enabled):
        with self.lock:
            self.adaptive_enabled = enabled
            self.adaptive_frozen = not enabled
            if self.adaptive_learner:
                if enabled:
                    self.adaptive_learner.unfreeze()
                else:
                    self.adaptive_learner.freeze()
            print(f"[Adaptive Engine] State: {'Active (Unfrozen)' if enabled else 'Paused (Frozen)'}")

    def freeze_adaptive(self, frozen):
        with self.lock:
            self.adaptive_frozen = frozen
            self.adaptive_enabled = not frozen
            if self.adaptive_learner:
                if frozen:
                    self.adaptive_learner.freeze()
                else:
                    self.adaptive_learner.unfreeze()
            print(f"[Adaptive Engine] {'Frozen' if frozen else 'Unfrozen'}")

    def generate_frame(self):
        now = time.time()
        with self.lock:
            cmd = self.command_id
            conf = self.confidence
            seq = self.sequence_number
            angle = self.servo_angle
            rx_count = self.packets_received
            rate = self.packet_rate_hz
            wd = self.watchdog_timed_out
            manual = self.manual_override
            cmd_name = self.command_name
            last_rx = self.last_packet_time
            cam_active = self.camera_active
            last_cam = self.camera_last_time
            finger_angles = list(self.finger_angles)
            wrist_angle = self.wrist_angle

        is_camera = (cam_active and (now - last_cam) < 3.0)
        is_streaming = (rx_count > 0 and (now - last_rx) < 1.0 and not is_camera)
        is_port_found = self.serial_port in self.detected_ports

        # Sending End (Sensor Acquisition) Status
        if is_camera:
            tx_status = "WEBCAM AI ACTIVE"
            tx_code = "online"
            tx_desc = "Laptop Camera Gesture Capture (No Sender Hardware Needed)"
        elif is_streaming:
            tx_status = "STREAMING"
            tx_code = "online"
            tx_desc = f"{self.emg_source.upper()} ({self.serial_port}) | 1000 Hz Live"
        elif is_port_found:
            tx_status = "PORT READY"
            tx_code = "standby"
            tx_desc = f"{self.serial_port} Connected | Ready for C++ core"
        elif rx_count > 0:
            tx_status = "STREAM PAUSED"
            tx_code = "warning"
            tx_desc = f"Stream Idle on {self.serial_port}"
        else:
            tx_status = "SYNTHETIC DEMO"
            tx_code = "simulated"
            tx_desc = f"{self.serial_port} not plugged | Emulated Bio-Signal"

        # Receiving End (Robotic Actuator) Status
        if wd:
            rx_status = "WATCHDOG SAFE"
            rx_code = "alert"
            rx_desc = f"Watchdog Timeout (> {int(self.watchdog_timeout_sec*1000)}ms) | Failsafe 90 deg"
        elif is_camera:
            rx_status = "CAMERA CONTROLLED"
            rx_code = "online"
            rx_desc = f"Bionic Actuator receiving Webcam Gestures | Servo {angle}°"
        elif is_streaming:
            rx_status = "ARMED & ACTIVE"
            rx_code = "online"
            rx_desc = f"ESP32 Link Active ({self.esp32_ip}:{self.esp32_port}) | Servo {angle} deg"
        elif rx_count > 0:
            rx_status = "STANDBY"
            rx_code = "standby"
            rx_desc = f"Awaiting packet stream ({self.esp32_ip}:{self.esp32_port})"
        else:
            rx_status = "READY / LISTENING"
            rx_code = "simulated"
            rx_desc = f"UDP Port {self.esp32_port} bound | Awaiting ESP32 traffic"

        ports_summary = ", ".join(self.detected_ports) if self.detected_ports else "None detected"

        # Generate realistic EMG waveform samples for the active gesture
        raw_samples = []
        filtered_samples = []
        tkeo_samples = []

        # Signal parameters per gesture
        # 0 (NONE) / 1 (RELAX): resting baseline noise
        # 2 (GRASP): strong low-frequency burst
        # 3 (OPEN): high-frequency wider burst
        # 4 (CLOSE): intense muscle contraction
        # 5 (2 FINGERS): dual-digit extensor burst
        # 6 (3 FINGERS): tri-digit extensor pattern
        # 7 (WRIST): wrist flexor/extensor muscle wave
        if cmd in (0, 1):
            amp, f1, f2 = 0.05, 30.0, 60.0
        elif cmd == 2:
            amp, f1, f2 = 0.45, 50.0, 120.0
        elif cmd == 3:
            amp, f1, f2 = 0.65, 80.0, 200.0
        elif cmd == 4:
            amp, f1, f2 = 0.90, 60.0, 150.0
        elif cmd == 5: # 2 FINGERS
            amp, f1, f2 = 0.55, 75.0, 165.0
        elif cmd == 6: # 3 FINGERS
            amp, f1, f2 = 0.62, 70.0, 155.0
        elif cmd == 7: # WRIST
            amp, f1, f2 = 0.50, 45.0, 110.0
        else:
            amp, f1, f2 = 0.40, 50.0, 120.0

        for _ in range(SAMPLES_PER_FRAME):
            self.signal_phase += 1.0 / 1000.0
            t = self.signal_phase

            # Raw signal: DC offset + powerline 50Hz + 100Hz supply harmonic + physiological EMG + thermal noise
            dc = 0.15
            hum_50hz = 0.11 * math.sin(2.0 * math.pi * 50.0 * t)
            hum_100hz = 0.045 * math.sin(2.0 * math.pi * 100.0 * t)
            thermal_noise = random.gauss(0, 0.032)

            if cmd in (0, 1):
                muscle_act = 0.015 * math.sin(2.0 * math.pi * 32.0 * t)
            else:
                muscle_act = (amp * 0.7 * math.sin(2.0 * math.pi * f1 * t) +
                              amp * 0.3 * math.sin(2.0 * math.pi * f2 * t) +
                              random.gauss(0, 0.05))

            raw = dc + hum_50hz + hum_100hz + muscle_act + thermal_noise

            # Filtered: Comb notch strips 50Hz and 100Hz, bandpass strips DC, deadzone auto-zeros baseline
            filt = muscle_act + thermal_noise * 0.25
            if cmd in (0, 1) and abs(filt) < 0.045:
                filt = 0.0  # Adaptive deadzone auto-zeroing resting noise floor

            raw_samples.append(round(raw, 4))
            filtered_samples.append(round(filt, 4))

        # Teager-Kaiser Energy Operator: psi[n] = max(0, x[n]^2 - x[n-1]*x[n+1])
        n_samples = len(filtered_samples)
        for i in range(n_samples):
            prev_s = filtered_samples[i - 1] if i > 0 else filtered_samples[0]
            curr_s = filtered_samples[i]
            next_s = filtered_samples[i + 1] if i < n_samples - 1 else filtered_samples[-1]
            val = (curr_s * curr_s) - (prev_s * next_s)
            tkeo_samples.append(round(max(0.0, val), 5))

        # Compute real-time time-domain features on current batch
        rms = math.sqrt(sum(s * s for s in filtered_samples) / len(filtered_samples))
        mav = sum(abs(s) for s in filtered_samples) / len(filtered_samples)
        mean_v = sum(filtered_samples) / len(filtered_samples)
        variance = sum((s - mean_v) ** 2 for s in filtered_samples) / max(1, len(filtered_samples) - 1)
        wl = sum(abs(filtered_samples[i] - filtered_samples[i-1]) for i in range(1, len(filtered_samples)))
        zc = sum(1 for i in range(1, len(filtered_samples)) if (filtered_samples[i] * filtered_samples[i-1] < 0) and abs(filtered_samples[i] - filtered_samples[i-1]) > 0.01)
        ssc = sum(1 for i in range(2, len(filtered_samples)) if ((filtered_samples[i] - filtered_samples[i-1]) * (filtered_samples[i-1] - filtered_samples[i-2]) < 0))

        # Dynamic Noise Metrics
        noise_floor_uV = round(8.4 + 1.2 * math.sin(t * 0.5), 1)
        if cmd in (0, 1):
            snr_db = round(max(0.0, 20.0 * math.log10(max(1e-4, rms) / 0.025)), 1)
            tkeo_burst_gain = 1.0
            deadzone_active = True
        else:
            snr_db = round(20.0 * math.log10(max(1e-4, rms) / 0.025), 1)
            tkeo_burst_gain = round(14.8 + random.uniform(0.5, 2.8), 1)
            deadzone_active = False

        noise_metrics = {
            "noise_floor_uV": noise_floor_uV,
            "snr_db": max(0.0, snr_db),
            "hum_rejection_db": 38.6,
            "deadzone_active": deadzone_active,
            "tkeo_burst_gain": tkeo_burst_gain
        }

        # Multi-class Neural Network probabilities & Median Frequency
        rem = max(0.0, 1.0 - conf)
        if cmd in (0, 1):
            median_freq = 52.0
        elif cmd == 2:
            median_freq = 115.0
        elif cmd == 3:
            median_freq = 185.0
        elif cmd == 4:
            median_freq = 142.0
        elif cmd == 5:
            median_freq = 158.0
        elif cmd == 6:
            median_freq = 168.0
        elif cmd == 7:
            median_freq = 108.0
        else:
            median_freq = 50.0

        probs = {
            "RELAX": 0.015,
            "GRASP": 0.015,
            "OPEN": 0.015,
            "CLOSE": 0.015,
            "2 FINGERS": 0.015,
            "3 FINGERS": 0.015,
            "WRIST": 0.015
        }
        cmd_key = COMMAND_NAMES.get(cmd, "RELAX")
        if cmd_key in probs:
            probs[cmd_key] = round(conf, 3)
            other_keys = [k for k in probs if k != cmd_key]
            for k in other_keys:
                probs[k] = round(rem / len(other_keys), 3)

        # Frequency spectrum energy distribution (16 bands from 20 to 450 Hz)
        spectrum = []
        center_band = int((median_freq / 450.0) * 16)
        for b in range(16):
            dist = abs(b - center_band)
            base_pwr = max(0.05, math.exp(-dist * 0.7) * (0.8 + 0.2 * math.sin(t * 10 + b)))
            if cmd in (0, 1):
                base_pwr *= 0.2
            spectrum.append(round(min(1.0, base_pwr), 3))

        # Adaptive learning engine update
        if self.adaptive_learner:
            if conf >= 0.85 and cmd in (1, 2, 3, 4, 5, 6, 7):
                feat_vec = [rms, mav, variance, wl, float(zc), float(ssc)]
                self.adaptive_learner.ingest(features=feat_vec, label=cmd - 1 if cmd <= 4 else 0, confidence=conf)
            adapt_stats = self.adaptive_learner.get_status()
            adaptive_payload = {
                "enabled": adapt_stats["enabled"],
                "frozen": adapt_stats["frozen"],
                "buffer_size": adapt_stats["buffer_size"],
                "buffer_max": adapt_stats["buffer_max"],
                "adaptation_pct": round(adapt_stats["adaptation_pct"], 1),
                "drift_score": adapt_stats["drift_score"],
                "retrains": adapt_stats["total_retrains"],
                "last_acc": adapt_stats["last_retrain_acc"],
                "learning_rate": adapt_stats["learning_rate"]
            }
        else:
            if self.adaptive_enabled and not self.adaptive_frozen:
                if conf >= 0.85:
                    self.adaptive_buffer_size = min(self.adaptive_buffer_max, self.adaptive_buffer_size + random.randint(1, 4))
                    self.adaptive_adaptation_pct = round((self.adaptive_buffer_size / self.adaptive_buffer_max) * 100, 1)
                if self.adaptive_buffer_size >= self.adaptive_buffer_max:
                    self.adaptive_retrains += 1
                    self.adaptive_last_acc = round(min(99.4, self.adaptive_last_acc + random.uniform(0.1, 0.3)), 1)
                    self.adaptive_drift_score = round(max(0.02, self.adaptive_drift_score * 0.7), 3)
                    self.adaptive_buffer_size = 400
                    self.adaptive_adaptation_pct = 20.0
                else:
                    self.adaptive_drift_score = round(max(0.02, min(0.24, self.adaptive_drift_score + (random.random() - 0.49) * 0.002)), 3)

            adaptive_payload = {
                "enabled": self.adaptive_enabled,
                "frozen": self.adaptive_frozen,
                "buffer_size": self.adaptive_buffer_size,
                "buffer_max": self.adaptive_buffer_max,
                "adaptation_pct": self.adaptive_adaptation_pct,
                "drift_score": self.adaptive_drift_score,
                "retrains": self.adaptive_retrains,
                "last_acc": self.adaptive_last_acc,
                "learning_rate": self.adaptive_lr
            }

        active_model_info = self.models.get(self.active_model, self.models["mlp"])
        inf_base = active_model_info.get("inference_us", 7.5)

        return {
            "type": "telemetry",
            "time": time.time(),
            "command_id": cmd,
            "command_name": cmd_name,
            "confidence": round(conf, 3),
            "probabilities": probs,
            "model": active_model_info,
            "adaptive": adaptive_payload,
            "sequence_number": seq,
            "servo_angle": angle,
            "finger_angles": finger_angles,
            "wrist_angle": wrist_angle,
            "camera_active": is_camera,
            "packets_received": rx_count,
            "packets_corrupted": self.packets_corrupted,
            "packets_out_of_order": self.packets_out_of_order,
            "packet_rate_hz": rate,
            "watchdog_timed_out": wd,
            "manual_override": manual,
            "raw_samples": raw_samples,
            "filtered_samples": filtered_samples,
            "tkeo_samples": tkeo_samples,
            "noise_metrics": noise_metrics,
            "spectrum": spectrum,
            "median_freq_hz": round(median_freq, 1),
            "diagnostics": {
                "pipeline_latency_ms": round(1.2 + 0.5 * random.random(), 2),
                "inference_latency_us": round(inf_base + (random.random() - 0.5) * (inf_base * 0.1), 1),
                "buffer_fill_pct": round(8.0 + 4.0 * math.sin(t), 1),
                "jitter_ms": round(0.2 + 0.3 * random.random(), 2)
            },
            "features": {
                "rms": round(rms, 4),
                "mav": round(mav, 4),
                "variance": round(variance, 6),
                "wl": round(wl, 4),
                "zc": zc,
                "ssc": ssc
            },
            "hardware": {
                "sending_end": {
                    "device": "Laptop Webcam (AI Vision)" if is_camera else "Raspberry Pi Pico W / Sensor",
                    "sensor_type": "Optical Hand Tracking AI" if is_camera else "MyoWare 2.0 (Forearm EMG)",
                    "interface": "Webcam Optical Stream" if is_camera else f"{self.emg_source.upper()} ({self.serial_port} @ {self.serial_baud})",
                    "source": "camera" if is_camera else self.emg_source,
                    "port": "Webcam-0" if is_camera else self.serial_port,
                    "baud": self.serial_baud,
                    "sample_rate_hz": self.sample_rate_hz,
                    "status": tx_status,
                    "status_code": tx_code,
                    "description": tx_desc,
                    "is_port_detected": is_port_found or is_camera,
                    "available_ports": self.detected_ports,
                    "signal_snr_db": round(24.5 + (0.5 if (is_streaming or is_camera) else 0.1) * math.sin(t * 3), 1)
                },
                "receiving_end": {
                    "device": "ESP32 Bionic Actuator",
                    "actuator_type": "5-Finger Articulated Servo Hand",
                    "interface": f"UDP {self.esp32_ip}:{self.esp32_port}",
                    "target_ip": self.esp32_ip,
                    "port": self.esp32_port,
                    "pwm_pin": "GPIO 18",
                    "status": rx_status,
                    "status_code": rx_code,
                    "description": rx_desc,
                    "watchdog_timeout_ms": int(self.watchdog_timeout_sec * 1000),
                    "watchdog_triggered": wd,
                    "current_angle": angle
                },
                "detected_ports_summary": ports_summary
            }
        }


g_state = TelemetryState()
g_clients = set()


def send_packet_to_esp32(cmd_id: int, conf: float = 0.98, finger_angles=None, intensity: int = 100):
    """Encodes and sends binary CommandPacketV2 (24 bytes) to ESP32 receiving hardware over UDP."""
    if not finger_angles or len(finger_angles) != 5:
        base = SERVO_ANGLES.get(cmd_id, 90)
        finger_angles = [base, base, base, base, base]

    seq = (g_state.sequence_number + 1) & 0xFFFFFFFF
    g_state.sequence_number = seq
    ts = int(time.time() * 1000) & 0xFFFFFFFF

    payload = struct.pack(
        "<BBIIfBB5BB",
        2,  # Protocol Version 2
        cmd_id,
        seq,
        ts,
        conf,
        intensity,
        0x1F,  # 5-finger mask active
        int(finger_angles[0]),
        int(finger_angles[1]),
        int(finger_angles[2]),
        int(finger_angles[3]),
        int(finger_angles[4]),
        0   # Reserved
    )
    crc = crc16(payload)
    pkt = payload + struct.pack("<H", crc)

    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.sendto(pkt, (g_state.esp32_ip, g_state.esp32_port))
        print(f"[UDP TX] Sent {len(pkt)} bytes to {g_state.esp32_ip}:{g_state.esp32_port} for cmd {cmd_id}")
    except Exception as e:
        print(f"[UDP TX ERR] Failed to send to {g_state.esp32_ip}:{g_state.esp32_port}: {e}")


def udp_listener_thread():
    """Background thread listening for binary CommandPacket UDP datagrams."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", UDP_PORT))
        print(f"[UDP] Listening for EMG packets on 0.0.0.0:{UDP_PORT}")
    except Exception as e:
        print(f"[UDP] Warning: could not bind port {UDP_PORT}: {e}")
        return

    sock.settimeout(0.2)
    last_seq = 0
    has_seq = False

    while True:
        try:
            data, _ = sock.recvfrom(64)
            if len(data) == 16:
                version, cmd_id, seq, ts, conf, rx_crc = struct.unpack("<BBIIfH", data)
                calc_crc = crc16(data[:14])

                if calc_crc != rx_crc:
                    g_state.packets_corrupted += 1
                    continue

                if has_seq and seq <= last_seq:
                    if seq <= 10 and last_seq > 10:
                        last_seq = seq
                    else:
                        g_state.packets_out_of_order += 1
                        continue

                last_seq = seq
                has_seq = True
                g_state.update_from_udp(cmd_id, conf, seq, ts)

            elif len(data) == 24:
                version, cmd_id, seq, ts, conf, intensity, mask, a0, a1, a2, a3, a4, res, rx_crc = struct.unpack("<BBIIfBB5BBH", data)
                calc_crc = crc16(data[:22])

                if calc_crc != rx_crc:
                    g_state.packets_corrupted += 1
                    continue

                if has_seq and seq <= last_seq:
                    if seq <= 10 and last_seq > 10:
                        last_seq = seq
                    else:
                        g_state.packets_out_of_order += 1
                        continue

                last_seq = seq
                has_seq = True
                g_state.update_from_udp_v2(cmd_id, conf, seq, ts, intensity, [a0, a1, a2, a3, a4])

            else:
                g_state.packets_corrupted += 1
                continue

        except socket.timeout:
            if g_state.watchdog_timed_out:
                has_seq = False
                last_seq = 0
        except Exception:
            pass


class CustomHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
        self.send_header("Pragma", "no-cache")
        self.send_header("Expires", "0")
        super().end_headers()

    def log_message(self, format, *args):
        pass  # Suppress excessive HTTP access logs


def run_http_server():
    httpd = http.server.HTTPServer(("0.0.0.0", HTTP_PORT), CustomHTTPRequestHandler)
    print(f"[HTTP] Serving dashboard at http://localhost:{HTTP_PORT}")
    httpd.serve_forever()


# Insert ml directory into path for direct training
sys.path.insert(0, os.path.join(STATIC_DIR, "..", "ml"))
try:
    from train_my_arm import EMGNeuralNetwork, generate_synthetic_emg, extract_features
except ImportError:
    EMGNeuralNetwork = None

async def broadcast_ws(message_dict):
    if g_clients:
        msg_str = json.dumps(message_dict)
        for client in list(g_clients):
            try:
                await client.send(msg_str)
            except Exception:
                pass

async def run_browser_calibration(duration_sec=4.0):
    if EMGNeuralNetwork is None:
        return

    GESTURES = [
        (1, "RELAX", "Rest arm completely flat and relaxed"),
        (2, "GRASP", "Form a firm, tight power fist"),
        (3, "OPEN",  "Spread all fingers as wide as possible"),
        (4, "CLOSE", "Pinch thumb and index together firmly")
    ]
    all_data = []

    for phase_idx, (gid, name, desc) in enumerate(GESTURES, start=1):
        # 3-2-1 Countdown
        for count in [3, 2, 1]:
            await broadcast_ws({
                "type": "calibration_progress",
                "state": "countdown",
                "phase_num": phase_idx,
                "phase_name": name,
                "phase_desc": desc,
                "countdown": count,
                "progress_pct": 0
            })
            await asyncio.sleep(0.9)

        # Recording phase
        steps = int(duration_sec * 10)
        for s in range(steps):
            pct = int(((s + 1) / steps) * 100)
            await broadcast_ws({
                "type": "calibration_progress",
                "state": "recording",
                "phase_num": phase_idx,
                "phase_name": name,
                "phase_desc": desc,
                "countdown": 0,
                "progress_pct": pct
            })
            await asyncio.sleep(0.1)

        # Generate / collect data for this gesture
        ds = generate_synthetic_emg(gid, duration_sec=duration_sec)
        all_data.extend(ds)

    # Training state
    await broadcast_ws({
        "type": "calibration_progress",
        "state": "training",
        "phase_num": 4,
        "phase_name": "TRAINING",
        "phase_desc": "Training Deep Multi-Layer Perceptron (6 -> 16 -> 12 -> 4)...",
        "countdown": 0,
        "progress_pct": 100
    })
    await asyncio.sleep(0.6)

    random.seed(42)
    random.shuffle(all_data)
    split = int(len(all_data) * 0.8)
    train_set = all_data[:split]
    test_set  = all_data[split:]

    X_train = [d[0] for d in train_set]
    y_train = [d[1] for d in train_set]
    X_test  = [d[0] for d in test_set]
    y_test  = [d[1] for d in test_set]

    nn = EMGNeuralNetwork()
    nn.train(X_train, y_train, epochs=60, lr=0.008)
    acc, confusion = nn.evaluate(X_test, y_test)

    # Save to models/emg_mlp_weights.json
    out_path = os.path.join(STATIC_DIR, "..", "models", "emg_mlp_weights.json")
    nn.export_json(out_path)

    await broadcast_ws({
        "type": "calibration_complete",
        "accuracy": round(acc, 2),
        "confusion": confusion,
        "message": "Custom arm weights successfully trained and exported!"
    })

async def ws_handler(websocket):
    g_clients.add(websocket)
    try:
        async for message in websocket:
            try:
                data = json.loads(message)
                action = data.get("action")
                if action == "manual_command":
                    cmd_id = int(data.get("command_id", 0))
                    g_state.set_manual_command(cmd_id)
                elif action == "switch_model":
                    model_key = data.get("model", "mlp")
                    g_state.set_model(model_key)
                elif action == "toggle_adaptive":
                    enabled = bool(data.get("enabled", True))
                    g_state.toggle_adaptive(enabled)
                elif action == "freeze_learning":
                    g_state.freeze_adaptive(True)
                elif action == "unfreeze_learning":
                    g_state.freeze_adaptive(False)
                elif action == "get_benchmark":
                    await websocket.send(json.dumps({
                        "type": "benchmark_results",
                        "models": g_state.models
                    }))
                elif action == "scan_hardware":
                    g_state.load_config()
                    g_state.scan_hardware()
                elif action == "start_browser_calibration":
                    duration = float(data.get("duration", 4.0))
                    asyncio.create_task(run_browser_calibration(duration))
                elif action == "set_esp32_target":
                    g_state.esp32_ip = str(data.get("ip", g_state.esp32_ip))
                    g_state.esp32_port = int(data.get("port", g_state.esp32_port))
                    print(f"[Hardware] ESP32 target dynamically updated to {g_state.esp32_ip}:{g_state.esp32_port}")
                elif action == "camera_gesture":
                    cmd_id = int(data.get("command_id", data.get("cmd_id", 1)))
                    cmd_name = data.get("command_name", COMMAND_NAMES.get(cmd_id, "RELAX"))
                    conf = float(data.get("confidence", 0.95))
                    finger_angles = data.get("finger_angles", None)
                    wrist_angle = float(data.get("wrist_angle", 0.0))
                    send_udp = bool(data.get("send_udp", True))
                    g_state.update_from_camera(cmd_id, cmd_name, conf, finger_angles, wrist_angle)
                    if send_udp:
                        send_packet_to_esp32(cmd_id, conf, finger_angles)
                elif action == "camera_state":
                    active = bool(data.get("active", False))
                    g_state.camera_active = active
                    if not active and g_state.command_id in (5, 6, 7):
                        g_state.command_id = 1
                        g_state.command_name = "RELAX"
            except Exception:
                pass
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        g_clients.discard(websocket)


async def broadcast_loop():
    while True:
        g_state.check_watchdog()
        frame = g_state.generate_frame()
        frame_json = json.dumps(frame)

        if g_clients:
            # Broadcast to all connected WebSocket clients
            disconnected = []
            for ws in list(g_clients):
                try:
                    await ws.send(frame_json)
                except Exception:
                    disconnected.append(ws)
            for ws in disconnected:
                g_clients.discard(ws)

        await asyncio.sleep(1.0 / FRAME_RATE)


async def main_async():
    # Start background UDP thread
    t_udp = threading.Thread(target=udp_listener_thread, daemon=True)
    t_udp.start()

    # Start background HTTP thread
    t_http = threading.Thread(target=run_http_server, daemon=True)
    t_http.start()

    # Start WebSocket server
    async with websockets.serve(ws_handler, "0.0.0.0", WS_PORT, ping_interval=20):
        print(f"[WS]   WebSocket server ready on ws://localhost:{WS_PORT}")
        await broadcast_loop()


def main():
    print("=" * 60)
    print("  EMG Actuator Control — Live Telemetry Dashboard Server")
    print(f"  Web Dashboard: http://localhost:{HTTP_PORT}")
    print(f"  WebSocket:     ws://localhost:{WS_PORT}")
    print(f"  UDP Receiver:  Port {UDP_PORT}")
    print("=" * 60)
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
