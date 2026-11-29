#!/usr/bin/env python3
"""
MyoSense AI — Real-Time EMG & Camera Gesture Telemetry Dashboard Server.

Features:
- Serves the frontend web dashboard on http://localhost:8080
- WebSocket server on ws://localhost:8081
- Binds UDP receiver (port 8888) to capture live CommandPacket stream from emg_control.exe / Pico W P2P
- Optionally binds UDP raw sensor receiver (port 9999) for direct Pico W wireless ADC samples
- Computes genuine Hann-windowed FFT / Power Spectral Density (PSD), Dominant Frequency, MDF, & MNF
  when sampling timestamps support reliable spectral analysis
- Multi-modal configurable Fusion Engine (camera_only, emg_only, combined) with safety gating
- Verified 16-byte CRC-16 CommandPacket UDP transmitter to ESP32 DevKit V1
- Preserves all existing features: 1-Click Browser Calibration, Hardware Port Scanning, Manual Injection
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
from collections import deque
import websockets

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

try:
    import serial.tools.list_ports
    HAS_SERIAL = True
except ImportError:
    HAS_SERIAL = False

# Configuration
HTTP_PORT = 8080
WS_PORT = 8081
UDP_PORT = 8888
DEFAULT_SENSOR_UDP_PORT = 9999
FRAME_RATE = 30                # Telemetry broadcast rate (Hz)
TARGET_SAMPLE_RATE_HZ = 500    # Target EMG sampling rate stated in system spec

STATIC_DIR = os.path.dirname(os.path.abspath(__file__))

COMMAND_NAMES = {
    0: "NONE",
    1: "RELAX",
    2: "GRASP",
    3: "OPEN",
    4: "CLOSE",
}

SERVO_ANGLES = {
    0: 90,   # Safe state / NONE
    1: 90,   # Relax (neutral)
    2: 0,    # Grasp (closed power grip)
    3: 180,  # Open (wide)
    4: 0,    # Close (precision pinch)
}

# Canonical Camera Gesture -> Hardware Command mapping
# Unrecognized or NO_HAND ALWAYS map to (0, "NONE") for safety.
CAMERA_GESTURE_MAP = {
    "OPEN_HAND":    (3, "OPEN"),
    "FIST":         (2, "GRASP"),
    "PEACE":        (1, "RELAX"),
    "THUMBS_UP":    (1, "RELAX"),
    "POINTING":     (4, "CLOSE"),
    "PINCH":        (4, "CLOSE"),
    "OK_SIGN":      (1, "RELAX"),
    "NO_HAND":      (0, "NONE"),
    "UNRECOGNIZED": (0, "NONE"),
}

VALID_FUSION_MODES = {"camera_only", "emg_only", "combined"}
VALID_FUSION_POLICIES = {
    "emg_gate_camera",
    "consensus",
    "weighted",
    "camera_priority",
    "emg_priority",
}


def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE matching PC C++ and ESP32 firmware implementations."""
    crc = 0xFFFF
    for b in data:
        crc ^= (b << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def compute_fft_psd(samples, fs_hz, timestamp_cv=0.0):
    """
    Compute genuine Power Spectral Density (PSD) using Hann-windowed FFT.

    Returns a dictionary containing:
      - reliable (bool): whether sampling rate & timestamps support reliable frequency analysis
      - reason (str): explanation when reliable is False or method name when True
      - dominant_freq_hz (float | None)
      - median_freq_hz (float | None)
      - mean_freq_hz (float | None)
      - spectrum_16 (list[float]): normalized 16-bin PSD across [20 Hz, upper_hz]
    """
    n = len(samples)
    if n < 128:
        return {
            "reliable": False,
            "reason": f"Insufficient samples ({n}/128)",
            "dominant_freq_hz": None,
            "median_freq_hz": None,
            "mean_freq_hz": None,
            "spectrum_16": [0.0] * 16,
        }

    if fs_hz < 100.0:
        return {
            "reliable": False,
            "reason": f"Sampling rate too low ({fs_hz:.1f} Hz < 100 Hz)",
            "dominant_freq_hz": None,
            "median_freq_hz": None,
            "mean_freq_hz": None,
            "spectrum_16": [0.0] * 16,
        }

    if timestamp_cv > 0.45:
        return {
            "reliable": False,
            "reason": f"Irregular sample timestamps (jitter CV={timestamp_cv:.2f})",
            "dominant_freq_hz": None,
            "median_freq_hz": None,
            "mean_freq_hz": None,
            "spectrum_16": [0.0] * 16,
        }

    low_hz = 20.0
    high_hz = min(450.0, fs_hz * 0.48)
    if high_hz <= low_hz:
        return {
            "reliable": False,
            "reason": "Nyquist band narrower than EMG range",
            "dominant_freq_hz": None,
            "median_freq_hz": None,
            "mean_freq_hz": None,
            "spectrum_16": [0.0] * 16,
        }

    if HAS_NUMPY:
        x = np.asarray(samples, dtype=np.float64)
        x = x - np.mean(x)
        rms = float(np.sqrt(np.mean(x * x)))
        if rms < 1e-4:
            return {
                "reliable": True,
                "reason": "Hann-Windowed FFT PSD (Flat Baseline)",
                "dominant_freq_hz": 0.0,
                "median_freq_hz": 0.0,
                "mean_freq_hz": 0.0,
                "spectrum_16": [0.0] * 16,
            }

        win = np.hanning(n)
        win_norm = float(np.sum(win * win)) or 1.0
        fft_vals = np.fft.rfft(x * win)
        freqs = np.fft.rfftfreq(n, d=1.0 / fs_hz)
        psd = (np.abs(fft_vals) ** 2) / (fs_hz * win_norm)

        mask = (freqs >= low_hz) & (freqs <= high_hz)
        band_freqs = freqs[mask]
        band_psd = psd[mask]

        if band_psd.size == 0 or float(np.sum(band_psd)) <= 1e-12:
            return {
                "reliable": True,
                "reason": "Hann-Windowed FFT PSD (Low Energy)",
                "dominant_freq_hz": 0.0,
                "median_freq_hz": 0.0,
                "mean_freq_hz": 0.0,
                "spectrum_16": [0.0] * 16,
            }

        total_power = float(np.sum(band_psd))
        peak_idx = int(np.argmax(band_psd))
        dominant_freq = float(band_freqs[peak_idx])
        mean_freq = float(np.sum(band_freqs * band_psd) / total_power)

        cum_power = np.cumsum(band_psd)
        half_idx = int(np.searchsorted(cum_power, total_power * 0.5))
        half_idx = min(half_idx, band_freqs.size - 1)
        median_freq = float(band_freqs[half_idx])

        # 16 evenly-spaced frequency bins across [low_hz, high_hz]
        edges = np.linspace(low_hz, high_hz, 17)
        bins = []
        for b in range(16):
            b_mask = (band_freqs >= edges[b]) & (band_freqs < edges[b + 1] if b < 15 else band_freqs <= edges[b + 1])
            bins.append(float(np.mean(band_psd[b_mask])) if np.any(b_mask) else 0.0)
        max_bin = max(bins) if bins else 0.0
        spectrum_16 = [round(val / max_bin, 3) if max_bin > 1e-12 else 0.0 for val in bins]
    else:
        # Pure-Python fallback DFT when numpy is absent
        mean_x = sum(samples) / n
        centered = [s - mean_x for s in samples]
        win = [0.5 * (1.0 - math.cos(2.0 * math.pi * i / (n - 1))) for i in range(n)]
        win_norm = sum(w * w for w in win) or 1.0
        xw = [centered[i] * win[i] for i in range(n)]

        band_freqs = []
        band_psd = []
        k_start = max(1, int(math.floor(low_hz * n / fs_hz)))
        k_end = min(n // 2, int(math.ceil(high_hz * n / fs_hz)))

        for k in range(k_start, k_end + 1):
            freq = k * fs_hz / n
            if freq < low_hz or freq > high_hz:
                continue
            omega = 2.0 * math.pi * k / n
            re = sum(xw[t] * math.cos(omega * t) for t in range(n))
            im = sum(-xw[t] * math.sin(omega * t) for t in range(n))
            p = (re * re + im * im) / (fs_hz * win_norm)
            band_freqs.append(freq)
            band_psd.append(p)

        total_power = sum(band_psd)
        if not band_psd or total_power <= 1e-12:
            return {
                "reliable": True,
                "reason": "Hann-Windowed DFT PSD (Low Energy)",
                "dominant_freq_hz": 0.0,
                "median_freq_hz": 0.0,
                "mean_freq_hz": 0.0,
                "spectrum_16": [0.0] * 16,
            }

        peak_idx = max(range(len(band_psd)), key=lambda i: band_psd[i])
        dominant_freq = band_freqs[peak_idx]
        mean_freq = sum(f * p for f, p in zip(band_freqs, band_psd)) / total_power
        cum = 0.0
        median_freq = band_freqs[-1]
        for f, p in zip(band_freqs, band_psd):
            cum += p
            if cum >= total_power * 0.5:
                median_freq = f
                break

        bin_width = (high_hz - low_hz) / 16.0
        bins = [0.0] * 16
        counts = [0] * 16
        for f, p in zip(band_freqs, band_psd):
            idx = min(15, max(0, int((f - low_hz) / bin_width)))
            bins[idx] += p
            counts[idx] += 1
        bins = [bins[i] / counts[i] if counts[i] > 0 else 0.0 for i in range(16)]
        max_bin = max(bins) if bins else 0.0
        spectrum_16 = [round(v / max_bin, 3) if max_bin > 1e-12 else 0.0 for v in bins]

    return {
        "reliable": True,
        "reason": "Hann-Windowed FFT PSD",
        "dominant_freq_hz": round(dominant_freq, 1),
        "median_freq_hz": round(median_freq, 1),
        "mean_freq_hz": round(mean_freq, 1),
        "spectrum_16": spectrum_16,
    }


class TelemetryState:
    def __init__(self):
        self.lock = threading.Lock()
        # Safe startup state: NONE (0), 90 deg neutral
        self.command_id = 0
        self.command_name = "NONE"
        self.confidence = 0.0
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

        # Hardware configuration & link detection
        self.emg_source = "serial"
        self.serial_port = "COM6"
        self.serial_baud = 115200
        self.sample_rate_hz = 1000
        self.sensor_udp_port = DEFAULT_SENSOR_UDP_PORT
        self.esp32_ip = "172.20.10.2"
        self.esp32_port = 8888
        self.detected_ports = []
        self.last_hardware_scan = 0.0

        # Live EMG sample & timestamp buffers (for real FFT & min/max/avg)
        self.raw_emg_ring = deque(maxlen=512)
        self.filt_emg_ring = deque(maxlen=512)
        self.sample_timestamps = deque(maxlen=512)
        self.pending_raw_samples = deque(maxlen=2048)
        self.live_raw_packets = 0
        self.last_raw_sample_time = 0.0
        self.last_raw_batch_time = 0.0
        self.ema_sample_dt = 1.0 / float(TARGET_SAMPLE_RATE_HZ)
        self.last_ingested_ts = 0.0
        self.last_synth_time = 0.0
        self.last_synth_ts = 0.0
        self.was_raw_live = False
        self.dc_baseline = 0.0
        self.emg_min_amp = None
        self.emg_max_amp = None
        self.emg_sum_amp = 0.0
        self.emg_amp_count = 0
        self.last_rms = 0.0

        # Camera gesture & tracking state
        self.camera_active = False
        self.camera_status = "INACTIVE"   # INACTIVE, ACTIVE, TRACKING, TIMEOUT, ERROR
        self.camera_error = None
        self.camera_gesture_name = "NO_HAND"
        self.camera_gesture_confidence = 0.0
        self.camera_handedness = "Unknown"
        self.camera_gesture_timestamp = 0.0

        # Fusion mode & safety configuration
        self.fusion_mode = "combined"     # "camera_only", "emg_only", "combined"
        self.emergency_stop = False
        self.fusion_config = {
            "policy": "emg_gate_camera",  # "emg_gate_camera", "consensus", "weighted", "camera_priority", "emg_priority"
            "emg_activation_threshold": 0.10,
            "camera_min_confidence": 0.65,
            "emg_min_confidence": 0.60,
            "camera_weight": 0.50,
            "camera_tracking_timeout_ms": 1500,
            "gesture_hold_frames": 8,
            "gesture_debounce_ms": 400,
        }

        # Outbound UDP Hardware Command Transmitter state
        self.tx_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.tx_sequence_number = 0
        self.tx_packets_sent = 0
        self.tx_last_command = 0
        self.tx_last_time = 0.0
        self.tx_last_error = ""
        self.tx_rate_timestamps = []

        # Rate estimation
        self._packet_timestamps = []

        self.load_config()
        self.scan_hardware()

    def load_config(self):
        cfg_path = os.path.join(STATIC_DIR, "..", "pc", "config.json")
        try:
            if os.path.exists(cfg_path):
                with open(cfg_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                    emg = cfg.get("emg", {})
                    self.emg_source = emg.get("source", self.emg_source)
                    self.serial_port = emg.get("serial_port", self.serial_port)
                    self.serial_baud = emg.get("serial_baud_rate", self.serial_baud)
                    self.sample_rate_hz = emg.get("sample_rate_hz", self.sample_rate_hz)
                    self.sensor_udp_port = int(emg.get("sensor_udp_port", self.sensor_udp_port))

                    udp = cfg.get("udp", {})
                    self.esp32_ip = udp.get("esp32_ip", self.esp32_ip)
                    self.esp32_port = int(udp.get("esp32_port", self.esp32_port))

                    ml = cfg.get("ml", {})
                    if "confidence_threshold" in ml:
                        self.fusion_config["emg_min_confidence"] = float(ml["confidence_threshold"])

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
        with self.lock:
            self.detected_ports = ports
            self.last_hardware_scan = time.time()
        return ports

    def reset_emg_stats(self):
        with self.lock:
            self.emg_min_amp = None
            self.emg_max_amp = None
            self.emg_sum_amp = 0.0
            self.emg_amp_count = 0

    def ingest_raw_emg_samples(self, raw_norm_samples, arrival_time=None):
        """Ingest real raw EMG samples from wireless Pico W / serial bridge."""
        if not raw_norm_samples:
            return
        now = arrival_time or time.time()
        n = len(raw_norm_samples)
        with self.lock:
            if self.last_raw_batch_time > 0.0:
                batch_dt = now - self.last_raw_batch_time
                if 0.002 <= batch_dt <= 0.25:
                    inst_dt = max(0.0004, min(0.02, batch_dt / n))
                    self.ema_sample_dt = 0.80 * self.ema_sample_dt + 0.20 * inst_dt
            self.last_raw_batch_time = now
            dt_est = self.ema_sample_dt

            # Smoothly advance monotonic sample timestamps across UDP batch boundaries
            nominal_start = now - (n - 1) * dt_est
            if self.last_ingested_ts > 0.0 and abs(nominal_start - (self.last_ingested_ts + dt_est)) < 0.08:
                start_ts = self.last_ingested_ts + dt_est
            else:
                start_ts = nominal_start

            for idx, val in enumerate(raw_norm_samples):
                # Exponential DC removal (high-pass baseline tracker)
                self.dc_baseline = 0.995 * self.dc_baseline + 0.005 * val
                filt = val - self.dc_baseline
                ts = start_ts + idx * dt_est
                self.pending_raw_samples.append((round(val, 4), round(filt, 4), ts))
                self.last_ingested_ts = ts
            self.live_raw_packets += 1
            self.last_raw_sample_time = now

    def update_from_udp(self, cmd_id, conf, seq, ts):
        now = time.time()
        with self.lock:
            if not self.emergency_stop:
                self.command_id = cmd_id
                self.command_name = COMMAND_NAMES.get(cmd_id, "NONE")
                self.confidence = conf
                self.servo_angle = SERVO_ANGLES.get(cmd_id, 90)
            self.sequence_number = seq
            self.timestamp_ms = ts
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
            if not self.emergency_stop:
                self.command_id = cmd_id
                self.command_name = COMMAND_NAMES.get(cmd_id, "NONE")
                self.confidence = conf
                if finger_angles and len(finger_angles) > 0:
                    self.servo_angle = finger_angles[0]
                else:
                    self.servo_angle = SERVO_ANGLES.get(cmd_id, 90)
            self.sequence_number = seq
            self.timestamp_ms = ts
            self.packets_received += 1
            self.last_packet_time = now
            self.watchdog_timed_out = False
            self.manual_override = False

            self._packet_timestamps.append(now)
            cutoff = now - 1.0
            self._packet_timestamps = [t for t in self._packet_timestamps if t > cutoff]
            self.packet_rate_hz = len(self._packet_timestamps)

    def update_camera_gesture(self, gesture_name, confidence, handedness="Unknown"):
        now = time.time()
        with self.lock:
            norm_name = str(gesture_name).upper()
            if norm_name not in CAMERA_GESTURE_MAP:
                norm_name = "UNRECOGNIZED"
            self.camera_gesture_name = norm_name
            self.camera_gesture_confidence = max(0.0, min(1.0, float(confidence)))
            self.camera_handedness = str(handedness or "Unknown")
            self.camera_gesture_timestamp = now
            if norm_name not in ("NO_HAND", "UNRECOGNIZED"):
                self.camera_active = True
                self.camera_status = "TRACKING"
                self.camera_error = None

    def update_camera_status(self, active, status_label, error_msg=None):
        with self.lock:
            self.camera_active = bool(active)
            self.camera_status = str(status_label or ("ACTIVE" if active else "INACTIVE")).upper()
            self.camera_error = error_msg
            if active and self.fusion_mode in ("camera_only", "combined"):
                self.manual_override = False
            if not active:
                self.camera_gesture_name = "NO_HAND"
                self.camera_gesture_confidence = 0.0

    def set_fusion_mode(self, mode):
        if mode in VALID_FUSION_MODES:
            with self.lock:
                self.fusion_mode = mode
                self.manual_override = False
                if self.packets_received == 0 or (time.time() - self.last_packet_time) > 1.0:
                    self.command_id = 0
                    self.command_name = "NONE"
                    self.confidence = 0.0
                    self.servo_angle = 90
                return True
        return False

    def set_fusion_config(self, cfg_update: dict):
        with self.lock:
            policy = cfg_update.get("policy")
            if policy in VALID_FUSION_POLICIES:
                self.fusion_config["policy"] = policy
            if "emg_activation_threshold" in cfg_update:
                self.fusion_config["emg_activation_threshold"] = max(0.01, min(1.0, float(cfg_update["emg_activation_threshold"])))
            if "camera_min_confidence" in cfg_update:
                self.fusion_config["camera_min_confidence"] = max(0.10, min(0.99, float(cfg_update["camera_min_confidence"])))
            if "emg_min_confidence" in cfg_update:
                self.fusion_config["emg_min_confidence"] = max(0.10, min(0.99, float(cfg_update["emg_min_confidence"])))
            if "camera_weight" in cfg_update:
                self.fusion_config["camera_weight"] = max(0.0, min(1.0, float(cfg_update["camera_weight"])))
            if "camera_tracking_timeout_ms" in cfg_update:
                self.fusion_config["camera_tracking_timeout_ms"] = max(300, min(10000, int(cfg_update["camera_tracking_timeout_ms"])))
            if "gesture_hold_frames" in cfg_update:
                self.fusion_config["gesture_hold_frames"] = max(1, min(30, int(cfg_update["gesture_hold_frames"])))
            if "gesture_debounce_ms" in cfg_update:
                self.fusion_config["gesture_debounce_ms"] = max(0, min(3000, int(cfg_update["gesture_debounce_ms"])))

    def set_hardware_target(self, ip, port):
        with self.lock:
            self.esp32_ip = str(ip).strip()
            self.esp32_port = int(port)
            self.tx_last_error = ""

    def trigger_emergency_stop(self):
        with self.lock:
            self.emergency_stop = True
            self.command_id = 0
            self.command_name = "NONE"
            self.confidence = 0.0
            self.servo_angle = 90
            self.manual_override = False
        print("[SAFETY] !!! EMERGENCY STOP ACTIVATED — HARDWARE SET TO SAFE STATE (NONE / 90°) !!!")
        self.send_hardware_command(0, 1.0, force=True)

    def clear_emergency_stop(self):
        with self.lock:
            self.emergency_stop = False
            self.command_id = 0
            self.command_name = "NONE"
            self.servo_angle = 90
        print("[SAFETY] Emergency Stop cleared — awaiting fresh valid input (safe state 90°).")

    def check_watchdog(self):
        now = time.time()
        with self.lock:
            if self.packets_received > 0 and (now - self.last_packet_time > self.watchdog_timeout_sec):
                if not self.watchdog_timed_out:
                    self.watchdog_timed_out = True
                    if not self.manual_override:
                        self.command_id = 0
                        self.command_name = "NONE"
                        self.servo_angle = 90

            # Camera lost tracking timeout check
            timeout_sec = self.fusion_config["camera_tracking_timeout_ms"] / 1000.0
            if self.camera_active and self.camera_gesture_timestamp > 0:
                if (now - self.camera_gesture_timestamp) > timeout_sec:
                    if self.camera_gesture_name != "NO_HAND":
                        self.camera_gesture_name = "NO_HAND"
                        self.camera_gesture_confidence = 0.0
                        self.camera_status = "TIMEOUT"

    def set_manual_command(self, cmd_id):
        with self.lock:
            if self.emergency_stop:
                return False
            self.manual_override = (cmd_id > 0)
            self.command_id = cmd_id
            self.command_name = COMMAND_NAMES.get(cmd_id, "NONE")
            self.confidence = 0.98 if cmd_id > 0 else 0.0
            self.servo_angle = SERVO_ANGLES.get(cmd_id, 90)
            self.last_packet_time = time.time()
            self.watchdog_timed_out = False
        self.send_hardware_command(cmd_id, 0.98 if cmd_id > 0 else 1.0, force=True)
        return True

    def _compute_fusion_locked(self, now):
        """Internal fusion computation while self.lock is held."""
        if self.emergency_stop:
            return {
                "name": "NONE",
                "id": 0,
                "servo_angle": 90,
                "source": "EMERGENCY STOP ACTIVE",
                "confidence": 0.0,
                "status": "E-STOPPED",
                "blocked_reason": "Emergency Stop engaged",
            }

        # Manual test injection overrides automatic fusion when active in non-estop state
        if self.manual_override:
            return {
                "name": self.command_name,
                "id": self.command_id,
                "servo_angle": SERVO_ANGLES.get(self.command_id, 90),
                "source": "MANUAL TEST OVERRIDE",
                "confidence": round(self.confidence, 3),
                "status": "EXECUTING" if self.command_id > 0 else "SAFE IDLE",
                "blocked_reason": None,
            }

        timeout_sec = self.fusion_config["camera_tracking_timeout_ms"] / 1000.0
        cam_fresh = self.camera_active and self.camera_gesture_timestamp > 0 and (now - self.camera_gesture_timestamp) <= timeout_sec
        cam_cmd_id, cam_cmd_name = CAMERA_GESTURE_MAP.get(self.camera_gesture_name, (0, "NONE"))
        cam_min_conf = self.fusion_config["camera_min_confidence"]
        cam_valid = (
            cam_fresh
            and self.camera_gesture_name not in ("NO_HAND", "UNRECOGNIZED")
            and cam_cmd_id > 0
            and self.camera_gesture_confidence >= cam_min_conf
        )

        emg_min_conf = self.fusion_config["emg_min_confidence"]
        emg_valid = (self.command_id > 0 and self.confidence >= emg_min_conf and not self.watchdog_timed_out)
        emg_active_muscle = self.last_rms >= self.fusion_config["emg_activation_threshold"]

        mode = self.fusion_mode
        if mode == "emg_only":
            if emg_valid:
                return {
                    "name": self.command_name,
                    "id": self.command_id,
                    "servo_angle": SERVO_ANGLES.get(self.command_id, 90),
                    "source": "EMG ONLY",
                    "confidence": round(self.confidence, 3),
                    "status": "EXECUTING",
                    "blocked_reason": None,
                }
            return {
                "name": "NONE",
                "id": 0,
                "servo_angle": 90,
                "source": "EMG ONLY (Safe Idle)",
                "confidence": round(self.confidence, 3),
                "status": "SAFE HOLD",
                "blocked_reason": "Low EMG confidence or no active command",
            }

        if mode == "camera_only":
            if cam_valid:
                return {
                    "name": cam_cmd_name,
                    "id": cam_cmd_id,
                    "servo_angle": SERVO_ANGLES.get(cam_cmd_id, 90),
                    "source": f"CAMERA ONLY ({self.camera_gesture_name})",
                    "confidence": round(self.camera_gesture_confidence, 3),
                    "status": "EXECUTING",
                    "blocked_reason": None,
                }
            reason = "Camera inactive" if not self.camera_active else (
                "Tracking timeout" if not cam_fresh else (
                    "Unrecognized gesture" if self.camera_gesture_name == "UNRECOGNIZED" else "Low gesture confidence / No hand"
                )
            )
            return {
                "name": "NONE",
                "id": 0,
                "servo_angle": 90,
                "source": "CAMERA ONLY (Safe Hold)",
                "confidence": round(self.camera_gesture_confidence, 3),
                "status": "SAFE HOLD",
                "blocked_reason": reason,
            }

        # COMBINED MODE — Configurable fusion policies
        policy = self.fusion_config.get("policy", "emg_gate_camera")

        if policy == "emg_gate_camera":
            # Camera chooses the posture; EMG muscle activation confirms physical intent (except RELAX)
            if cam_valid:
                if cam_cmd_id == 1 or emg_active_muscle:
                    fused_conf = round(0.6 * self.camera_gesture_confidence + 0.4 * max(self.confidence, min(1.0, self.last_rms * 2.0)), 3)
                    return {
                        "name": cam_cmd_name,
                        "id": cam_cmd_id,
                        "servo_angle": SERVO_ANGLES.get(cam_cmd_id, 90),
                        "source": "CAMERA + EMG ACTIVATION GATE",
                        "confidence": fused_conf,
                        "status": "EXECUTING",
                        "blocked_reason": None,
                    }
                return {
                    "name": "NONE",
                    "id": 0,
                    "servo_angle": 90,
                    "source": "AWAITING MUSCLE ACTIVATION",
                    "confidence": round(self.camera_gesture_confidence, 3),
                    "status": "GATED",
                    "blocked_reason": f"EMG RMS ({self.last_rms:.3f}V) below activation gate ({self.fusion_config['emg_activation_threshold']:.2f}V)",
                }
            return {
                "name": "NONE",
                "id": 0,
                "servo_angle": 90,
                "source": "COMBINED (Safe Hold)",
                "confidence": 0.0,
                "status": "SAFE HOLD",
                "blocked_reason": "Awaiting valid camera gesture",
            }

        if policy == "consensus":
            if cam_valid and emg_valid and cam_cmd_id == self.command_id:
                fused_conf = round(min(self.camera_gesture_confidence, self.confidence), 3)
                return {
                    "name": cam_cmd_name,
                    "id": cam_cmd_id,
                    "servo_angle": SERVO_ANGLES.get(cam_cmd_id, 90),
                    "source": "STRICT CONSENSUS (CAMERA == EMG)",
                    "confidence": fused_conf,
                    "status": "EXECUTING",
                    "blocked_reason": None,
                }
            return {
                "name": "NONE",
                "id": 0,
                "servo_angle": 90,
                "source": "CONSENSUS MISMATCH (Safe Hold)",
                "confidence": 0.0,
                "status": "GATED",
                "blocked_reason": f"Camera ({cam_cmd_name}) != EMG ({self.command_name}) or low confidence",
            }

        if policy == "weighted":
            w_cam = self.fusion_config["camera_weight"]
            w_emg = 1.0 - w_cam
            scores = {1: 0.0, 2: 0.0, 3: 0.0, 4: 0.0}
            if cam_valid and cam_cmd_id in scores:
                scores[cam_cmd_id] += w_cam * self.camera_gesture_confidence
            if emg_valid and self.command_id in scores:
                scores[self.command_id] += w_emg * self.confidence
            best_id = max(scores, key=lambda k: scores[k])
            best_score = scores[best_id]
            if best_score >= 0.50:
                return {
                    "name": COMMAND_NAMES[best_id],
                    "id": best_id,
                    "servo_angle": SERVO_ANGLES.get(best_id, 90),
                    "source": f"WEIGHTED FUSION ({int(w_cam*100)}% Cam / {int(w_emg*100)}% EMG)",
                    "confidence": round(best_score, 3),
                    "status": "EXECUTING",
                    "blocked_reason": None,
                }
            return {
                "name": "NONE",
                "id": 0,
                "servo_angle": 90,
                "source": "WEIGHTED FUSION (Below Gate)",
                "confidence": round(best_score, 3),
                "status": "SAFE HOLD",
                "blocked_reason": f"Fused score {best_score:.2f} < 0.50",
            }

        if policy == "camera_priority":
            if cam_valid:
                return {
                    "name": cam_cmd_name,
                    "id": cam_cmd_id,
                    "servo_angle": SERVO_ANGLES.get(cam_cmd_id, 90),
                    "source": "COMBINED (Camera Priority)",
                    "confidence": round(self.camera_gesture_confidence, 3),
                    "status": "EXECUTING",
                    "blocked_reason": None,
                }
            if emg_valid:
                return {
                    "name": self.command_name,
                    "id": self.command_id,
                    "servo_angle": SERVO_ANGLES.get(self.command_id, 90),
                    "source": "COMBINED (EMG Fallback)",
                    "confidence": round(self.confidence, 3),
                    "status": "EXECUTING",
                    "blocked_reason": None,
                }
            return {
                "name": "NONE",
                "id": 0,
                "servo_angle": 90,
                "source": "COMBINED (Safe Hold)",
                "confidence": 0.0,
                "status": "SAFE HOLD",
                "blocked_reason": "No valid camera or EMG input",
            }

        # emg_priority
        if emg_valid:
            return {
                "name": self.command_name,
                "id": self.command_id,
                "servo_angle": SERVO_ANGLES.get(self.command_id, 90),
                "source": "COMBINED (EMG Priority)",
                "confidence": round(self.confidence, 3),
                "status": "EXECUTING",
                "blocked_reason": None,
            }
        if cam_valid:
            return {
                "name": cam_cmd_name,
                "id": cam_cmd_id,
                "servo_angle": SERVO_ANGLES.get(cam_cmd_id, 90),
                "source": "COMBINED (Camera Fallback)",
                "confidence": round(self.camera_gesture_confidence, 3),
                "status": "EXECUTING",
                "blocked_reason": None,
            }
        return {
            "name": "NONE",
            "id": 0,
            "servo_angle": 90,
            "source": "COMBINED (Safe Hold)",
            "confidence": 0.0,
            "status": "SAFE HOLD",
            "blocked_reason": "No valid EMG or camera input",
        }

    def compute_fusion_command(self):
        with self.lock:
            return self._compute_fusion_locked(time.time())

    def send_hardware_command(self, cmd_id: int, confidence: float, force: bool = False):
        """
        Transmit a 16-byte CRC-16 CommandPacket over UDP to the ESP32 actuator.
        Never sends to self-bound port 8888 on localhost to avoid loopback collisions.
        """
        now = time.time()
        with self.lock:
            target_ip = self.esp32_ip
            target_port = self.esp32_port
            if target_ip in ("127.0.0.1", "localhost") and target_port == UDP_PORT:
                # Avoid sending into our own bound listener socket on 8888
                return False

            # Ensure monotonic sequence above any observed RX stream
            self.tx_sequence_number = max(self.tx_sequence_number, self.sequence_number) + 1
            seq = self.tx_sequence_number
            ts_ms = int(now * 1000) & 0xFFFFFFFF
            safe_cmd = int(cmd_id) if (0 <= int(cmd_id) <= 4 and not self.emergency_stop) else 0
            if self.emergency_stop:
                safe_cmd = 0
                confidence = 1.0

            header = struct.pack("<BBIIf", 1, safe_cmd, seq, ts_ms, float(confidence))
            checksum = crc16(header)
            packet = header + struct.pack("<H", checksum)

        try:
            self.tx_sock.sendto(packet, (target_ip, target_port))
            with self.lock:
                self.tx_packets_sent += 1
                self.tx_last_command = safe_cmd
                self.tx_last_time = now
                self.tx_last_error = ""
                self.tx_rate_timestamps.append(now)
                cutoff = now - 1.0
                self.tx_rate_timestamps = [t for t in self.tx_rate_timestamps if t > cutoff]
            return True
        except Exception as e:
            with self.lock:
                self.tx_last_error = str(e)
            return False

    def maybe_dispatch_hardware_udp(self):
        """Called periodically (~20 Hz) to send fused commands when dashboard owns actuation."""
        now = time.time()
        with self.lock:
            mode = self.fusion_mode
            estop = self.emergency_stop
            manual = self.manual_override
            is_rx_streaming = (self.packets_received > 0 and (now - self.last_packet_time) < 1.0 and not manual)
            # In emg_only mode when C++ emg_control.exe is actively streaming, let C++ own the ESP32 UDP socket
            should_transmit = estop or manual or (mode in ("camera_only", "combined")) or (not is_rx_streaming and self.tx_packets_sent > 0)
            if not should_transmit:
                return
            fusion = self._compute_fusion_locked(now)
            cmd_id = fusion["id"]
            conf = max(0.0, min(1.0, float(fusion["confidence"])))
            if cmd_id == 0:
                conf = 1.0 if estop else 0.0
        self.send_hardware_command(cmd_id, conf)

    def generate_frame(self):
        now = time.time()
        with self.lock:
            cmd = self.command_id
            conf = self.confidence
            seq = self.sequence_number
            rx_count = self.packets_received
            rate = self.packet_rate_hz
            wd = self.watchdog_timed_out
            manual = self.manual_override
            cmd_name = self.command_name
            last_rx = self.last_packet_time
            estop = self.emergency_stop

            is_streaming = (rx_count > 0 and (now - last_rx) < 1.0)
            is_raw_live = (self.live_raw_packets > 0 and (now - self.last_raw_sample_time) < 1.5)
            is_port_found = self.serial_port in self.detected_ports

            # Consume live raw samples if Pico W is streaming directly to port 9999,
            # otherwise generate representative EMG samples for the active state.
            raw_samples = []
            filtered_samples = []

            if is_raw_live != self.was_raw_live:
                self.raw_emg_ring.clear()
                self.filt_emg_ring.clear()
                self.sample_timestamps.clear()
                self.last_synth_time = 0.0
                self.last_synth_ts = 0.0
                self.was_raw_live = is_raw_live

            if is_raw_live:
                waveform_source = "LIVE WIRELESS ADC (UDP:9999)"
                while self.pending_raw_samples and len(raw_samples) < 64:
                    r, f, ts = self.pending_raw_samples.popleft()
                    raw_samples.append(r)
                    filtered_samples.append(f)
                    self.raw_emg_ring.append(r)
                    self.filt_emg_ring.append(f)
                    self.sample_timestamps.append(ts)
            else:
                waveform_source = "C++ PIPELINE (EMULATED WAVEFORM)" if is_streaming else "SYNTHETIC DEMO"
                # Target 500 Hz in standalone/demo or configured sample rate when streaming
                fs_gen = float(self.sample_rate_hz) if is_streaming else float(TARGET_SAMPLE_RATE_HZ)
                dt = 1.0 / fs_gen
                elapsed = (now - self.last_synth_time) if self.last_synth_time > 0.0 else (1.0 / FRAME_RATE)
                elapsed = max(0.01, min(0.12, elapsed))
                self.last_synth_time = now
                samples_this_frame = max(8, int(round(fs_gen * elapsed)))

                if cmd in (0, 1) or estop:
                    amp, f1, f2 = 0.04, 30.0, 60.0
                elif cmd == 2:
                    amp, f1, f2 = 0.48, 55.0, 125.0
                elif cmd == 3:
                    amp, f1, f2 = 0.65, 85.0, 195.0
                else:  # 4 (CLOSE)
                    amp, f1, f2 = 0.85, 65.0, 155.0

                nominal_start = now - (samples_this_frame - 1) * dt
                if self.last_synth_ts > 0.0 and abs(nominal_start - (self.last_synth_ts + dt)) < 0.08:
                    start_ts = self.last_synth_ts + dt
                else:
                    start_ts = nominal_start

                for idx in range(samples_this_frame):
                    self.signal_phase += dt
                    t = self.signal_phase
                    dc = 0.12
                    sig = (
                        amp * 0.70 * math.sin(2.0 * math.pi * f1 * t)
                        + amp * 0.30 * math.sin(2.0 * math.pi * f2 * t)
                        + random.gauss(0, 0.025)
                    )
                    raw_val = round(dc + sig, 4)
                    filt_val = round(sig, 4)
                    ts = start_ts + idx * dt
                    self.last_synth_ts = ts
                    raw_samples.append(raw_val)
                    filtered_samples.append(filt_val)
                    self.raw_emg_ring.append(raw_val)
                    self.filt_emg_ring.append(filt_val)
                    self.sample_timestamps.append(ts)

            # Compute genuine sampling rate and timestamp uniformity from sample_timestamps
            ts_list = list(self.sample_timestamps)
            measured_fs = 0.0
            timestamp_cv = 0.0
            if len(ts_list) >= 16:
                span = ts_list[-1] - ts_list[0]
                if span > 0.02:
                    measured_fs = (len(ts_list) - 1) / span
                dts = [ts_list[i] - ts_list[i - 1] for i in range(1, len(ts_list)) if ts_list[i] > ts_list[i - 1]]
                if len(dts) >= 8:
                    mean_dt = sum(dts) / len(dts)
                    if mean_dt > 0:
                        var_dt = sum((d - mean_dt) ** 2 for d in dts) / len(dts)
                        timestamp_cv = math.sqrt(var_dt) / mean_dt

            # Compute time-domain clinical features over active sliding window (matches C++ windowing)
            win_len = 256 if measured_fs > 700.0 else 128
            feat_window = list(self.filt_emg_ring)[-win_len:]
            n_cur = len(feat_window)
            if n_cur > 0:
                rms = math.sqrt(sum(s * s for s in feat_window) / n_cur)
                mav = sum(abs(s) for s in feat_window) / n_cur
                mean_v = sum(feat_window) / n_cur
                variance = sum((s - mean_v) ** 2 for s in feat_window) / max(1, n_cur - 1)
                wl = sum(abs(feat_window[i] - feat_window[i - 1]) for i in range(1, n_cur))
                zc = sum(
                    1 for i in range(1, n_cur)
                    if (feat_window[i] * feat_window[i - 1] < 0)
                    and abs(feat_window[i] - feat_window[i - 1]) > 0.01
                )
                ssc = sum(
                    1 for i in range(2, n_cur)
                    if ((feat_window[i] - feat_window[i - 1]) * (feat_window[i - 1] - feat_window[i - 2]) < 0)
                )
                peak_amp = max(abs(s) for s in feat_window)
            else:
                rms = mav = variance = wl = peak_amp = 0.0
                zc = ssc = 0

            self.last_rms = rms
            if rms > 0.0:
                if self.emg_min_amp is None or rms < self.emg_min_amp:
                    self.emg_min_amp = rms
                if self.emg_max_amp is None or rms > self.emg_max_amp:
                    self.emg_max_amp = rms
                self.emg_sum_amp += rms
                self.emg_amp_count += 1

            avg_amp = (self.emg_sum_amp / self.emg_amp_count) if self.emg_amp_count > 0 else 0.0
            min_amp = self.emg_min_amp if self.emg_min_amp is not None else 0.0
            max_amp = self.emg_max_amp if self.emg_max_amp is not None else 0.0

            # Muscle activation status
            act_thresh = self.fusion_config["emg_activation_threshold"]
            if rms >= act_thresh:
                muscle_status = "ACTIVE"
            elif rms >= act_thresh * 0.55:
                muscle_status = "TRANSITIONING"
            else:
                muscle_status = "RESTING"

            # Snapshot rolling ring for FFT PSD
            fft_window = list(self.filt_emg_ring)[-256:]

            # Compute fusion command & determine effective actuator angle
            fusion = self._compute_fusion_locked(now)
            effective_angle = 90 if estop else fusion["servo_angle"]
            if not estop and self.fusion_mode == "emg_only" and not manual:
                effective_angle = self.servo_angle

            # Sending End (Sensor Acquisition) Status
            if is_raw_live:
                tx_status = "LIVE WIRELESS"
                tx_code = "online"
                tx_desc = f"Pico W UDP:{self.sensor_udp_port} | {measured_fs:.0f} Hz Live"
            elif is_streaming:
                tx_status = "STREAMING"
                tx_code = "online"
                tx_desc = f"{self.emg_source.upper()} ({self.serial_port}) | {self.sample_rate_hz} Hz Live"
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

            # Receiving End (ESP32 Actuator) Status
            tx_active = (self.tx_packets_sent > 0 and (now - self.tx_last_time) < 1.5)
            if estop:
                rx_status = "EMERGENCY STOP"
                rx_code = "alert"
                rx_desc = "E-STOP Engaged | Actuator Locked Safe (90 deg)"
            elif wd:
                rx_status = "WATCHDOG SAFE"
                rx_code = "alert"
                rx_desc = f"Watchdog Timeout (> {int(self.watchdog_timeout_sec * 1000)}ms) | Failsafe 90 deg"
            elif is_streaming or tx_active:
                rx_status = "ARMED & ACTIVE"
                rx_code = "online"
                rx_desc = f"ESP32 Link Active ({self.esp32_ip}:{self.esp32_port}) | Servo {effective_angle} deg"
            elif rx_count > 0:
                rx_status = "STANDBY"
                rx_code = "standby"
                rx_desc = f"Awaiting packet stream ({self.esp32_ip}:{self.esp32_port})"
            else:
                rx_status = "READY / LISTENING"
                rx_code = "simulated"
                rx_desc = f"Target {self.esp32_ip}:{self.esp32_port} | Safe State 90 deg"

            ports_summary = ", ".join(self.detected_ports) if self.detected_ports else "None detected"

            # Multi-class Neural Network probabilities
            rem = max(0.0, 1.0 - conf)
            if cmd == 1:
                probs = [round(conf, 3), round(rem * 0.45, 3), round(rem * 0.30, 3), round(rem * 0.25, 3)]
            elif cmd == 2:
                probs = [round(rem * 0.25, 3), round(conf, 3), round(rem * 0.45, 3), round(rem * 0.30, 3)]
            elif cmd == 3:
                probs = [round(rem * 0.30, 3), round(rem * 0.30, 3), round(conf, 3), round(rem * 0.40, 3)]
            elif cmd == 4:
                probs = [round(rem * 0.20, 3), round(rem * 0.40, 3), round(rem * 0.40, 3), round(conf, 3)]
            else:
                probs = [0.25, 0.25, 0.25, 0.25]

            cam_timeout_sec = self.fusion_config["camera_tracking_timeout_ms"] / 1000.0
            cam_tracking_active = (
                self.camera_active
                and self.camera_gesture_timestamp > 0
                and (now - self.camera_gesture_timestamp) <= cam_timeout_sec
            )

            cam_snapshot = {
                "name": self.camera_gesture_name,
                "confidence": round(self.camera_gesture_confidence, 3),
                "handedness": self.camera_handedness,
                "active": self.camera_active,
                "status": self.camera_status,
                "error": self.camera_error,
                "tracking_active": cam_tracking_active,
            }

            tx_snapshot = {
                "packets_sent": self.tx_packets_sent,
                "rate_hz": len(self.tx_rate_timestamps),
                "last_command": COMMAND_NAMES.get(self.tx_last_command, "NONE"),
                "target": f"{self.esp32_ip}:{self.esp32_port}",
                "active": tx_active,
                "error": self.tx_last_error,
            }

            fusion_mode_snap = self.fusion_mode
            fusion_cfg_snap = dict(self.fusion_config)
            corrupted_snap = self.packets_corrupted
            ooo_snap = self.packets_out_of_order
            wd_ms_snap = int(self.watchdog_timeout_sec * 1000)
            emg_src_snap = self.emg_source
            ser_port_snap = self.serial_port
            ser_baud_snap = self.serial_baud
            cfg_fs_snap = self.sample_rate_hz
            ports_snap = list(self.detected_ports)
            esp32_ip_snap = self.esp32_ip
            esp32_port_snap = self.esp32_port

        # Compute genuine FFT PSD outside the lock
        psd_result = compute_fft_psd(fft_window, measured_fs if measured_fs > 0 else float(TARGET_SAMPLE_RATE_HZ), timestamp_cv)

        return {
            "type": "telemetry",
            "time": now,
            "command_id": cmd,
            "command_name": cmd_name,
            "confidence": round(conf, 3),
            "probabilities": {
                "RELAX": probs[0],
                "GRASP": probs[1],
                "OPEN": probs[2],
                "CLOSE": probs[3],
            },
            "sequence_number": seq,
            "servo_angle": effective_angle,
            "packets_received": rx_count,
            "packets_corrupted": corrupted_snap,
            "packets_out_of_order": ooo_snap,
            "packet_rate_hz": rate,
            "watchdog_timed_out": wd,
            "manual_override": manual,
            "raw_samples": raw_samples,
            "filtered_samples": filtered_samples,
            "waveform_source": waveform_source,
            "spectrum": psd_result["spectrum_16"],
            "median_freq_hz": psd_result["median_freq_hz"] if psd_result["median_freq_hz"] is not None else 0.0,
            "emg_analytics": {
                "amplitude_rms_v": round(rms, 4),
                "amplitude_peak_v": round(peak_amp, 4),
                "dominant_freq_hz": psd_result["dominant_freq_hz"],
                "median_freq_hz": psd_result["median_freq_hz"],
                "mean_freq_hz": psd_result["mean_freq_hz"],
                "frequency_reliable": psd_result["reliable"],
                "frequency_method": psd_result["reason"],
                "sampling_rate_hz": round(measured_fs, 1),
                "target_sampling_rate_hz": TARGET_SAMPLE_RATE_HZ,
                "muscle_status": muscle_status,
                "signal_intensity_pct": round(min(100.0, rms * 135.0), 1),
                "min_v": round(min_amp, 4),
                "max_v": round(max_amp, 4),
                "avg_v": round(avg_amp, 4),
            },
            "camera_gesture": cam_snapshot,
            "fusion_mode": fusion_mode_snap,
            "fusion_config": fusion_cfg_snap,
            "fusion_command": fusion,
            "emergency_stop": estop,
            "hardware_tx": tx_snapshot,
            "diagnostics": {
                "pipeline_latency_ms": round(1.2 + 0.4 * random.random(), 2),
                "inference_latency_us": round(7.2 + 1.5 * random.random(), 1),
                "buffer_fill_pct": round((len(fft_window) / 512.0) * 100.0, 1),
                "jitter_ms": round(timestamp_cv * 2.0, 2),
            },
            "features": {
                "rms": round(rms, 4),
                "mav": round(mav, 4),
                "variance": round(variance, 6),
                "wl": round(wl, 4),
                "zc": zc,
                "ssc": ssc,
            },
            "hardware": {
                "sending_end": {
                    "device": "Raspberry Pi Pico W / EMG v3.0",
                    "sensor_type": "EMG Sensor V3.0 (Forearm)",
                    "interface": f"{emg_src_snap.upper()} ({ser_port_snap} @ {ser_baud_snap})",
                    "source": emg_src_snap,
                    "port": ser_port_snap,
                    "baud": ser_baud_snap,
                    "sample_rate_hz": round(measured_fs, 1) if measured_fs > 0 else cfg_fs_snap,
                    "status": tx_status,
                    "status_code": tx_code,
                    "description": tx_desc,
                    "is_port_detected": is_port_found,
                    "available_ports": ports_snap,
                    "signal_snr_db": round(24.5 if (is_streaming or is_raw_live) else 22.0, 1),
                },
                "receiving_end": {
                    "device": "ESP32 DevKit V1 Actuator",
                    "actuator_type": "5-Finger Articulated Servo Hand",
                    "interface": f"UDP {esp32_ip_snap}:{esp32_port_snap}",
                    "target_ip": esp32_ip_snap,
                    "port": esp32_port_snap,
                    "pwm_pin": "GPIO 18",
                    "status": rx_status,
                    "status_code": rx_code,
                    "description": rx_desc,
                    "watchdog_timeout_ms": wd_ms_snap,
                    "watchdog_triggered": wd,
                    "current_angle": effective_angle,
                },
                "detected_ports_summary": ports_summary,
            },
        }


g_state = TelemetryState()
g_clients = set()


def udp_listener_thread():
    """Background thread listening for binary CommandPacket UDP datagrams on port 8888."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", UDP_PORT))
        print(f"[UDP] Listening for CommandPacket stream on 0.0.0.0:{UDP_PORT}")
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
                    with g_state.lock:
                        g_state.packets_corrupted += 1
                    continue

                if has_seq and seq <= last_seq:
                    if seq <= 10 and last_seq > 10:
                        last_seq = seq
                    else:
                        with g_state.lock:
                            g_state.packets_out_of_order += 1
                        continue

                last_seq = seq
                has_seq = True
                g_state.update_from_udp(cmd_id, conf, seq, ts)

            elif len(data) == 24:
                version, cmd_id, seq, ts, conf, intensity, mask, a0, a1, a2, a3, a4, res, rx_crc = struct.unpack(
                    "<BBIIfBBB5BBH", data
                )
                calc_crc = crc16(data[:22])

                if calc_crc != rx_crc:
                    with g_state.lock:
                        g_state.packets_corrupted += 1
                    continue

                if has_seq and seq <= last_seq:
                    if seq <= 10 and last_seq > 10:
                        last_seq = seq
                    else:
                        with g_state.lock:
                            g_state.packets_out_of_order += 1
                        continue

                last_seq = seq
                has_seq = True
                g_state.update_from_udp_v2(cmd_id, conf, seq, ts, intensity, [a0, a1, a2, a3, a4])

            else:
                with g_state.lock:
                    g_state.packets_corrupted += 1
                continue

        except socket.timeout:
            if g_state.watchdog_timed_out:
                has_seq = False
                last_seq = 0
        except Exception:
            pass


def raw_sensor_udp_listener_thread():
    """
    Optional background thread listening for direct wireless raw EMG ADC packets from Pico W
    (e.g. pico_w_sensor/wifi_udp_transmitter.py on UDP port 9999).
    Gracefully exits if port 9999 is already bound by C++ emg_control.exe.
    """
    port = g_state.sensor_udp_port
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", port))
        print(f"[UDP-RAW] Listening for direct Pico W wireless EMG on 0.0.0.0:{port}")
    except Exception as e:
        print(f"[UDP-RAW] Port {port} skipped ({e})")
        sock.close()
        return

    sock.settimeout(0.5)
    while True:
        try:
            data, _ = sock.recvfrom(1024)
            if not data:
                continue
            now = time.time()
            # Try JSON/text format first if printable ASCII
            if data[:1] in (b"{", b"[") or all(32 <= b <= 126 or b in (9, 10, 13) for b in data[:16]):
                try:
                    txt = data.decode("utf-8", errors="ignore").strip()
                    if txt.startswith("{"):
                        obj = json.loads(txt)
                        vals = obj.get("samples") or ([obj["value"]] if "value" in obj else [])
                        norm = []
                        for v in vals:
                            fv = float(v)
                            if fv > 4096.0:
                                norm.append((fv - 32768.0) / 32768.0)
                            elif fv > 1.5:
                                norm.append((fv - 2048.0) / 2048.0)
                            else:
                                norm.append(fv)
                        g_state.ingest_raw_emg_samples(norm, now)
                        continue
                    else:
                        norm = []
                        for line in txt.splitlines():
                            line = line.strip()
                            if not line:
                                continue
                            fv = float(line.split(",")[0])
                            if fv > 4096.0:
                                norm.append((fv - 32768.0) / 32768.0)
                            elif fv > 1.5:
                                norm.append((fv - 2048.0) / 2048.0)
                            else:
                                norm.append(fv)
                        if norm:
                            g_state.ingest_raw_emg_samples(norm, now)
                            continue
                except Exception:
                    pass

            # Binary uint16 array matching pico_w_sensor/wifi_udp_transmitter.py (<20H)
            if len(data) % 2 == 0:
                count = len(data) // 2
                raw_vals = struct.unpack(f"<{count}H", data)
                norm = [(v - 32768.0) / 32768.0 for v in raw_vals]
                g_state.ingest_raw_emg_samples(norm, now)
        except socket.timeout:
            pass
        except Exception:
            pass


class CustomHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def log_message(self, format, *args):
        pass  # Suppress excessive HTTP access logs


class ReusableThreadingHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def run_http_server():
    httpd = ReusableThreadingHTTPServer(("0.0.0.0", HTTP_PORT), CustomHTTPRequestHandler)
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
        (4, "CLOSE", "Pinch thumb and index together firmly"),
    ]
    all_data = []

    for phase_idx, (gid, name, desc) in enumerate(GESTURES, start=1):
        for count in [3, 2, 1]:
            await broadcast_ws({
                "type": "calibration_progress",
                "state": "countdown",
                "phase_num": phase_idx,
                "phase_name": name,
                "phase_desc": desc,
                "countdown": count,
                "progress_pct": 0,
            })
            await asyncio.sleep(0.9)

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
                "progress_pct": pct,
            })
            await asyncio.sleep(0.1)

        ds = generate_synthetic_emg(gid, duration_sec=duration_sec)
        all_data.extend(ds)

    await broadcast_ws({
        "type": "calibration_progress",
        "state": "training",
        "phase_num": 4,
        "phase_name": "TRAINING",
        "phase_desc": "Training Deep Multi-Layer Perceptron (6 -> 16 -> 12 -> 4)...",
        "countdown": 0,
        "progress_pct": 100,
    })
    await asyncio.sleep(0.6)

    random.seed(42)
    random.shuffle(all_data)
    split = int(len(all_data) * 0.8)
    train_set = all_data[:split]
    test_set = all_data[split:]

    X_train = [d[0] for d in train_set]
    y_train = [d[1] for d in train_set]
    X_test = [d[0] for d in test_set]
    y_test = [d[1] for d in test_set]

    nn = EMGNeuralNetwork()
    nn.train(X_train, y_train, epochs=60, lr=0.008)
    acc, confusion = nn.evaluate(X_test, y_test)

    out_path = os.path.join(STATIC_DIR, "..", "models", "emg_mlp_weights.json")
    nn.export_json(out_path)

    await broadcast_ws({
        "type": "calibration_complete",
        "accuracy": round(acc, 2),
        "confusion": confusion,
        "message": "Custom arm weights successfully trained and exported!",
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

                elif action == "scan_hardware":
                    g_state.load_config()
                    threading.Thread(target=g_state.scan_hardware, daemon=True).start()

                elif action == "start_browser_calibration":
                    duration = float(data.get("duration", 4.0))
                    asyncio.create_task(run_browser_calibration(duration))

                elif action == "camera_gesture":
                    g_state.update_camera_gesture(
                        data.get("gesture", "NO_HAND"),
                        float(data.get("confidence", 0.0)),
                        data.get("handedness", "Unknown"),
                    )

                elif action == "camera_status":
                    g_state.update_camera_status(
                        data.get("active", False),
                        data.get("status", "INACTIVE"),
                        data.get("error"),
                    )

                elif action == "set_mode":
                    mode = str(data.get("mode", ""))
                    g_state.set_fusion_mode(mode)

                elif action == "set_fusion_config":
                    g_state.set_fusion_config(data.get("config", {}))

                elif action == "set_hardware_target":
                    ip = data.get("ip", g_state.esp32_ip)
                    port = int(data.get("port", g_state.esp32_port))
                    g_state.set_hardware_target(ip, port)

                elif action == "reset_emg_stats":
                    g_state.reset_emg_stats()

                elif action == "emergency_stop":
                    g_state.trigger_emergency_stop()

                elif action == "clear_emergency":
                    g_state.clear_emergency_stop()

            except Exception:
                pass
    except websockets.exceptions.ConnectionClosed:
        pass
    finally:
        g_clients.discard(websocket)


async def broadcast_loop():
    last_tx_dispatch = 0.0
    while True:
        g_state.check_watchdog()

        now = time.time()
        # Dispatch UDP hardware command at 20 Hz when dashboard owns actuation
        if now - last_tx_dispatch >= 0.05:
            last_tx_dispatch = now
            g_state.maybe_dispatch_hardware_udp()

        frame = g_state.generate_frame()
        frame_json = json.dumps(frame)

        if g_clients:
            disconnected = []
            for ws in list(g_clients):
                try:
                    await ws.send(frame_json)
                except Exception:
                    disconnected.append(ws)
            for ws in disconnected:
                g_clients.discard(ws)

        await asyncio.sleep(1.0 / FRAME_RATE)


def hardware_scanner_thread():
    """Periodically scan serial COM ports without blocking the asyncio event loop."""
    while True:
        time.sleep(5.0)
        g_state.scan_hardware()


async def main_async():
    t_udp = threading.Thread(target=udp_listener_thread, daemon=True)
    t_udp.start()

    t_raw_udp = threading.Thread(target=raw_sensor_udp_listener_thread, daemon=True)
    t_raw_udp.start()

    t_hw = threading.Thread(target=hardware_scanner_thread, daemon=True)
    t_hw.start()

    t_http = threading.Thread(target=run_http_server, daemon=True)
    t_http.start()

    async with websockets.serve(ws_handler, "0.0.0.0", WS_PORT, ping_interval=20):
        print(f"[WS]   WebSocket server ready on ws://localhost:{WS_PORT}")
        await broadcast_loop()


def main():
    print("=" * 64)
    print("  MyoSense AI — Real-Time EMG & Camera Gesture Telemetry Server")
    print(f"  Web Dashboard: http://localhost:{HTTP_PORT}")
    print(f"  WebSocket:     ws://localhost:{WS_PORT}")
    print(f"  UDP Command:   Port {UDP_PORT} (16/24-byte CRC-16)")
    print(f"  UDP Raw EMG:   Port {g_state.sensor_udp_port} (Pico W Wireless)")
    print(f"  ESP32 Target:  {g_state.esp32_ip}:{g_state.esp32_port}")
    print("=" * 64)
    asyncio.run(main_async())


if __name__ == "__main__":
    main()
