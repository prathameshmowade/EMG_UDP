#!/usr/bin/env python3
"""
═══════════════════════════════════════════════════════════════════════════════
CYBER-VISION EMG GESTURE CONTROLLER — CAMERA TRANSMITTER (NO SENDER HARDWARE)
═══════════════════════════════════════════════════════════════════════════════
Captures hand gestures using your laptop webcam and converts them into real-time
simulated EMG bio-potential readings & frequency spectrum, while transmitting
UDP command packets directly to the Bionic Actuator (ESP32) and Web Dashboard!

Detected Gestures:
  1. RELAX        (Neutral resting hand, ~52 Hz EMG baseline)
  2. CLOSE / FIST (All fingers closed / tight power grip, ~142 Hz EMG burst)
  3. OPEN         (All 5 fingers extended wide, ~185 Hz EMG burst)
  4. 2 FINGERS    (Index + Middle extended / Peace sign, ~158 Hz EMG burst)
  5. 3 FINGERS    (Three fingers extended, ~168 Hz EMG burst)
  6. WRIST        (Wrist flexion / extension / tilt angle, ~108 Hz EMG burst)

UDP Protocol:
  - CommandPacket v1 (16 bytes): Version, Command, Seq, Timestamp, Conf, CRC16
  - CommandPacket v2 (24 bytes): Multi-finger servo angles [Th, Idx, Mid, Rng, Pnk]
═══════════════════════════════════════════════════════════════════════════════
"""

import argparse
import asyncio
import json
import math
import os
import random
import socket
import struct
import sys
import threading
import time
import cv2
import numpy as np

try:
    import websockets
    HAS_WEBSOCKETS = True
except ImportError:
    HAS_WEBSOCKETS = False

# Enable 1ms high-precision multimedia timer on Windows
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.winmm.timeBeginPeriod(1)
    except Exception:
        pass

# ── Protocol & Gestures ──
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
    0: 90,   # Safe
    1: 90,   # Relax
    2: 0,    # Grasp
    3: 180,  # Open
    4: 0,    # Close
    5: 140,  # 2 Fingers
    6: 120,  # 3 Fingers
    7: 45    # Wrist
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

GESTURE_EMG_PROFILES = {
    1: {"name": "RELAX",      "mdf": 52.0,  "amp": 0.05, "desc": "Resting Baseline Motor Units"},
    2: {"name": "GRASP",      "mdf": 115.0, "amp": 0.50, "desc": "Co-contraction Deep Flexors"},
    3: {"name": "OPEN",       "mdf": 185.0, "amp": 0.65, "desc": "Extensor Digitorum High-Freq"},
    4: {"name": "CLOSE",      "mdf": 142.0, "amp": 0.90, "desc": "Flexor Digitorum Profundus Peak"},
    5: {"name": "2 FINGERS",  "mdf": 158.0, "amp": 0.55, "desc": "Extensor Indicis + Digitorum"},
    6: {"name": "3 FINGERS",  "mdf": 168.0, "amp": 0.62, "desc": "Tri-Digit Coordinated Extensor"},
    7: {"name": "WRIST",      "mdf": 108.0, "amp": 0.50, "desc": "Flexor Carpi Radialis Wave"}
}


def crc16(data: bytes) -> int:
    """CRC-16/CCITT-FALSE matching PC and ESP32 firmware."""
    crc = 0xFFFF
    for b in data:
        crc ^= (b << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


# ── Embedded WebSocket Broadcaster for Live Dashboard Feed ──
ws_clients = set()
ws_latest_frame = None
ws_lock = threading.Lock()

async def ws_telemetry_handler(websocket):
    ws_clients.add(websocket)
    try:
        async for _ in websocket:
            pass
    except Exception:
        pass
    finally:
        ws_clients.discard(websocket)

async def ws_broadcast_loop():
    while True:
        if ws_clients:
            with ws_lock:
                frame_data = ws_latest_frame
            if frame_data:
                msg = json.dumps(frame_data)
                dead = []
                for client in list(ws_clients):
                    try:
                        await client.send(msg)
                    except Exception:
                        dead.append(client)
                for d in dead:
                    ws_clients.discard(d)
        await asyncio.sleep(0.015)

def start_embedded_ws_server(port=8081):
    if not HAS_WEBSOCKETS:
        return
    def runner():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            server = websockets.serve(ws_telemetry_handler, "0.0.0.0", port)
            loop.run_until_complete(server)
            print(f"[WS Broadcaster] Live web dashboard bridge active on ws://localhost:{port}")
            loop.run_until_complete(ws_broadcast_loop())
        except OSError:
            print(f"[WS Broadcaster] Port {port} in use by dashboard server. Telemetry routing via UDP 8888.")
        except Exception:
            pass
    t = threading.Thread(target=runner, daemon=True)
    t.start()


class HandVisionEngine:
    """High-precision computer vision engine with Google MediaPipe AI 3D Hand Tracking."""

    def __init__(self):
        self.history_cmd = 1
        self.history_count = 0
        self.smooth_conf = 0.95
        self.vote_history = []
        self.use_mediapipe = False
        self.detector = None
        self.mp = None

        model_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_landmarker.task")
        if not os.path.exists(model_path):
            model_path = "hand_landmarker.task"

        if os.path.exists(model_path):
            try:
                import mediapipe as mp
                from mediapipe.tasks import python
                from mediapipe.tasks.python import vision
                base_options = python.BaseOptions(model_asset_path=model_path)
                options = vision.HandLandmarkerOptions(base_options=base_options, num_hands=1)
                self.detector = vision.HandLandmarker.create_from_options(options)
                self.mp = mp
                self.use_mediapipe = True
                print("[Vision Engine] MediaPipe AI 3D Hand Tracking initialized.")
            except Exception as e:
                print(f"[Vision Engine] MediaPipe init notice ({e}), will use fallback.")
                self.detector = None

    def analyze_frame(self, frame):
        h, w = frame.shape[:2]
        landmarks = {
            "detected": False,
            "cmd_id": 1,
            "cmd_name": "RELAX",
            "confidence": 0.90,
            "finger_count": 0,
            "wrist_angle": 0.0,
            "finger_angles": [90, 90, 90, 90, 90],
            "finger_pcts": {"thumb": 50, "index": 50, "middle": 50, "ring": 50, "pinky": 50},
            "fingertips": [],
            "palm_center": (w // 2, h // 2),
            "skeletal_points": [],
            "hull_points": None,
            "contour": None,
            "roi_box": (0, 0, w, h)
        }

        if self.use_mediapipe and self.detector is not None:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
            try:
                res = self.detector.detect(mp_image)
            except Exception:
                res = None

            if res and res.hand_landmarks and len(res.hand_landmarks) > 0:
                raw_lm = res.hand_landmarks[0]
                landmarks["detected"] = True
                pts = [(int(pt.x * w), int(pt.y * h), pt.z) for pt in raw_lm]
                landmarks["skeletal_points"] = pts

                # 1. Palm Orientation Vector (Wrist 0 -> Middle MCP Knuckle 9)
                p0 = pts[0]
                p9 = pts[9]
                palm_x = p9[0] - p0[0]
                palm_y = p9[1] - p0[1]
                palm_len = math.hypot(palm_x, palm_y) or 1.0
                u_palm_x = palm_x / palm_len
                u_palm_y = palm_y / palm_len

                # Wrist tilt angle relative to vertical (upwards is negative Y in pixel space)
                wrist_deg = round(math.atan2(palm_x, -palm_y) * (180.0 / math.pi), 1)
                landmarks["wrist_angle"] = wrist_deg
                abs_wrist = abs(wrist_deg)
                palm_w = math.hypot(pts[17][0] - pts[5][0], pts[17][1] - pts[5][1]) or 1.0
                palm_ratio = palm_len / palm_w

                # 2. Local Palm Axis-Invariant Finger Extension
                def calc_ext(tip_idx, pip_idx, mcp_idx):
                    v_tip_x = pts[tip_idx][0] - pts[mcp_idx][0]
                    v_tip_y = pts[tip_idx][1] - pts[mcp_idx][1]
                    v_pip_x = pts[pip_idx][0] - pts[mcp_idx][0]
                    v_pip_y = pts[pip_idx][1] - pts[mcp_idx][1]
                    len_pip = math.hypot(v_pip_x, v_pip_y) or 1.0

                    proj = (v_tip_x * u_palm_x + v_tip_y * u_palm_y) / len_pip
                    d_tip = math.hypot(v_tip_x, v_tip_y)
                    ratio = d_tip / len_pip
                    score = (proj * 0.6) + (ratio * 0.4)
                    pct = max(0, min(100, int(((score - 0.65) / 1.35) * 100)))
                    return pct

                idx_pct = calc_ext(8, 6, 5)
                mid_pct = calc_ext(12, 10, 9)
                rng_pct = calc_ext(16, 14, 13)
                pnk_pct = calc_ext(20, 18, 17)

                # Thumb calculation
                d_th_idx = math.hypot(pts[4][0] - pts[5][0], pts[4][1] - pts[5][1])
                d_mcp_idx = math.hypot(pts[2][0] - pts[5][0], pts[2][1] - pts[5][1]) or 1.0
                thm_ratio = d_th_idx / d_mcp_idx
                thm_pct = max(0, min(100, int(((thm_ratio - 0.85) / 0.75) * 100)))

                landmarks["finger_pcts"] = {
                    "thumb": thm_pct,
                    "index": idx_pct,
                    "middle": mid_pct,
                    "ring": rng_pct,
                    "pinky": pnk_pct
                }

                # Count extended fingers
                ext_count = (1 if thm_pct >= 50 else 0) + (1 if idx_pct >= 50 else 0) + \
                            (1 if mid_pct >= 50 else 0) + (1 if rng_pct >= 50 else 0) + \
                            (1 if pnk_pct >= 50 else 0)
                landmarks["finger_count"] = ext_count

                # Proportional Servo Angles (0° to 180°)
                finger_angles = [
                    int((thm_pct / 100.0) * 180),
                    int((idx_pct / 100.0) * 180),
                    int((mid_pct / 100.0) * 180),
                    int((rng_pct / 100.0) * 180),
                    int((pnk_pct / 100.0) * 180)
                ]
                landmarks["finger_angles"] = finger_angles

                # Fingertip coordinates for HUD
                landmarks["fingertips"] = [
                    (pts[4][0], pts[4][1]),
                    (pts[8][0], pts[8][1]),
                    (pts[12][0], pts[12][1]),
                    (pts[16][0], pts[16][1]),
                    (pts[20][0], pts[20][1])
                ]
                landmarks["palm_center"] = (p9[0], p9[1])

                # 3. Robust Dual-Invariant Gesture Classification
                avg_non_thumb = (idx_pct + mid_pct + rng_pct + pnk_pct) / 4.0
                diff_peace = (idx_pct + mid_pct) / 2.0 - (rng_pct + pnk_pct) / 2.0

                def dist_to_wrist_ratio(tip_idx, pip_idx):
                    d_tip = math.hypot(pts[tip_idx][0] - pts[0][0], pts[tip_idx][1] - pts[0][1])
                    d_pip = math.hypot(pts[pip_idx][0] - pts[0][0], pts[pip_idx][1] - pts[0][1])
                    return d_tip / (d_pip or 1.0)

                is_idx_open = (idx_pct >= 42) or (dist_to_wrist_ratio(8, 6) > 1.02)
                is_mid_open = (mid_pct >= 42) or (dist_to_wrist_ratio(12, 10) > 1.02)
                is_rng_open = (rng_pct >= 38) or (dist_to_wrist_ratio(16, 14) > 1.03)
                is_pnk_open = (pnk_pct >= 46) or (dist_to_wrist_ratio(20, 18) > 1.04)

                is_rng_closed = not is_rng_open or rng_pct <= 44
                is_pnk_closed = (pnk_pct <= 44) or (not is_pnk_open and pnk_pct < 48)

                # Intentional wrist tilt: sideways angle >= 22° OR forward flexion (palm foreshortened < 0.70)
                is_wrist_tilted = (abs_wrist >= 22.0) or (palm_ratio < 0.70)

                cmd_id = 1
                conf = 0.91

                # Tier 1: CLOSE / FIST — All 4 non-thumb fingers curled
                if (not is_idx_open and not is_mid_open and not is_rng_open and not is_pnk_open) or avg_non_thumb <= 32 or (idx_pct <= 35 and mid_pct <= 35 and rng_pct <= 35 and pnk_pct <= 35):
                    cmd_id = 4  # CLOSE
                    conf = 0.99
                # Tier 2: 2 FINGERS (PEACE / VICTORY SIGN) — Index + Middle UP, Ring + Pinky curled
                elif (is_idx_open or idx_pct >= 38) and (is_mid_open or mid_pct >= 38) and \
                     (is_rng_closed or rng_pct <= 44) and (is_pnk_closed or pnk_pct <= 48):
                    cmd_id = 5  # 2 FINGERS
                    conf = 0.99
                # Tier 3: 3 FINGERS (TRI-DIGIT / SCOUT SIGN) — Index + Middle + Ring UP, Pinky strictly curled (<= 44%)
                elif (is_idx_open or idx_pct >= 38) and (is_mid_open or mid_pct >= 38) and (is_rng_open or rng_pct >= 38) and \
                     (is_pnk_closed and pnk_pct <= 44):
                    cmd_id = 6  # 3 FINGERS
                    conf = 0.99
                # Tier 4: WRIST TILT — Deliberate mechanical tilt (>= 22°) or forward flexion
                elif is_wrist_tilted:
                    cmd_id = 7  # WRIST
                    conf = 0.98
                # Tier 5: OPEN HAND — All 4 fingers clearly extended (Pinky extended >= 46%)
                elif (is_idx_open and is_mid_open and is_rng_open and (is_pnk_open or pnk_pct >= 46)) or \
                     (avg_non_thumb >= 54 and idx_pct >= 38 and mid_pct >= 38 and rng_pct >= 38 and pnk_pct >= 45):
                    cmd_id = 3  # OPEN
                    conf = 0.99
                # Tier 6: RELAX — Resting / neutral baseline
                else:
                    cmd_id = 1  # RELAX
                    conf = 0.91

                # 4. Fast-Response Filter: Instant for High Confidence, 3-Frame Window for Transitions
                if conf >= 0.94:
                    self.vote_history = [cmd_id]
                else:
                    self.vote_history.append(cmd_id)
                    if len(self.vote_history) > 3:
                        self.vote_history.pop(0)

                    best_cmd = max(set(self.vote_history), key=self.vote_history.count)
                    if self.vote_history.count(best_cmd) >= 2:
                        cmd_id = best_cmd

                landmarks["cmd_id"] = cmd_id
                landmarks["cmd_name"] = COMMAND_NAMES.get(cmd_id, "RELAX")
                landmarks["confidence"] = conf
                return landmarks

        # Default / Standby when no hand is in frame (NEVER tracks face or clothing)
        return landmarks


class SimulatedEMGWave:
    """Generates 1000 Hz synchronized synthetic EMG waveforms matching gestures."""

    def __init__(self):
        self.phase = 0.0
        self.buffer_len = 160
        self.raw_history = [0.0] * self.buffer_len
        self.filt_history = [0.0] * self.buffer_len

    def update(self, cmd_id):
        prof = GESTURE_EMG_PROFILES.get(cmd_id, GESTURE_EMG_PROFILES[1])
        amp = prof["amp"]
        mdf = prof["mdf"]

        # Generate batch of 8 samples per camera frame (~30 FPS = ~250-1000 Hz feel)
        for _ in range(8):
            self.phase += 1.0 / 1000.0
            t = self.phase
            hum = 0.12 * math.sin(2.0 * math.pi * 50.0 * t) + 0.05 * math.sin(2.0 * math.pi * 100.0 * t)
            noise = random.gauss(0, 0.03)

            if cmd_id in (0, 1):
                muscle = 0.015 * math.sin(2.0 * math.pi * 35.0 * t)
            else:
                muscle = (amp * 0.7 * math.sin(2.0 * math.pi * (mdf * 0.7) * t) +
                          amp * 0.3 * math.sin(2.0 * math.pi * (mdf * 1.3) * t) +
                          random.gauss(0, 0.05 * amp))

            raw = 0.15 + hum + muscle + noise
            filt = muscle + noise * 0.25
            if cmd_id in (0, 1) and abs(filt) < 0.04:
                filt = 0.0

            self.raw_history.pop(0)
            self.raw_history.append(raw)
            self.filt_history.pop(0)
            self.filt_history.append(filt)

        return prof["mdf"], prof["amp"]


def draw_cyber_hud(frame, landmarks, emg_wave, packets_sent, esp32_ip, esp32_port, relay_state=False):
    """Renders a futuristic Dark Cyberpunk HUD overlay on top of the webcam feed."""
    h, w = frame.shape[:2]

    # Draw dark tint on edges for high contrast
    overlay = frame.copy()

    # Draw ROI Guide Box
    rx1, ry1, rx2, ry2 = landmarks["roi_box"]
    cv2.rectangle(frame, (rx1, ry1), (rx2, ry2), (0, 240, 255), 1)

    # Cyber corner brackets
    c_len = 25
    corners = [(rx1, ry1), (rx2, ry1), (rx1, ry2), (rx2, ry2)]
    for cx, cy in corners:
        dx = c_len if cx == rx1 else -c_len
        dy = c_len if cy == ry1 else -c_len
        cv2.line(frame, (cx, cy), (cx + dx, cy), (0, 255, 136), 2)
        cv2.line(frame, (cx, cy), (cx, cy + dy), (0, 255, 136), 2)

    # Hand contours and skeleton
    HAND_BONES = [
        (0, 1), (1, 2), (2, 3), (3, 4),        # Thumb
        (0, 5), (5, 6), (6, 7), (7, 8),        # Index
        (0, 9), (9, 10), (10, 11), (11, 12),   # Middle
        (0, 13), (13, 14), (14, 15), (15, 16), # Ring
        (0, 17), (17, 18), (18, 19), (19, 20), # Pinky
        (5, 9), (9, 13), (13, 17)              # Palm Knuckles
    ]

    if landmarks["detected"]:
        if landmarks.get("skeletal_points"):
            pts = landmarks["skeletal_points"]
            # Draw bones
            for p1, p2 in HAND_BONES:
                cv2.line(frame, (pts[p1][0], pts[p1][1]), (pts[p2][0], pts[p2][1]), (0, 240, 255), 2)
            # Draw joints
            for idx, pt in enumerate(pts):
                is_tip = idx in (4, 8, 12, 16, 20)
                color = (0, 255, 136) if is_tip else (0, 240, 255)
                radius = 6 if is_tip else 3
                cv2.circle(frame, (pt[0], pt[1]), radius, color, -1)
                cv2.circle(frame, (pt[0], pt[1]), radius + 2, (255, 255, 255), 1)

            # Draw wrist vector
            p0 = pts[0]
            p9 = pts[9]
            cv2.line(frame, (p0[0], p0[1]), (p9[0], p9[1]), (0, 170, 255), 3)
            tilt_txt = f"WRIST: {landmarks['wrist_angle']:+.1f} deg"
            cv2.putText(frame, tilt_txt, (max(10, p0[0] - 50), min(h - 20, p0[1] + 25)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 170, 255), 2)
        else:
            if landmarks["contour"] is not None:
                cv2.drawContours(frame, [landmarks["contour"]], -1, (0, 240, 255), 1)
            pcx, pcy = landmarks["palm_center"]
            cv2.circle(frame, (pcx, pcy), 8, (0, 255, 136), -1)
            for fx, fy in landmarks["fingertips"]:
                cv2.line(frame, (pcx, pcy), (fx, fy), (0, 240, 255), 1)
                cv2.circle(frame, (fx, fy), 6, (0, 255, 136), -1)
    else:
        # Guidance prompt when hand is not in view
        cv2.putText(frame, "HOLD HAND IN FRONT OF CAMERA TO TRACK", (w // 2 - 240, h // 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.68, (0, 240, 255), 2)
        cv2.putText(frame, "(Open, Close/Fist, 2-Fingers, 3-Fingers, Wrist Tilt)", (w // 2 - 210, h // 2 + 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.50, (148, 163, 184), 1)

    # Top Cyber Header Bar
    cv2.rectangle(frame, (0, 0), (w, 58), (10, 14, 26), -1)
    cv2.line(frame, (0, 58), (w, 58), (0, 240, 255), 1)

    # Title
    cv2.putText(frame, "CYBER-VISION EMG CAMERA SENDER", (16, 26),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 240, 255), 2)
    cv2.putText(frame, "Webcam AI -> 1000Hz Bio-Signal Synthesis -> UDP Actuator", (16, 48),
                cv2.FONT_HERSHEY_SIMPLEX, 0.48, (148, 163, 184), 1)

    # Status Pills
    pill_x = w - 340
    cv2.rectangle(frame, (pill_x, 12), (w - 15, 45), (16, 26, 48), -1)
    cv2.rectangle(frame, (pill_x, 12), (w - 15, 45), (0, 255, 136), 1)
    status_text = f"TX UDP: {packets_sent} PKTS | 30 FPS"
    cv2.putText(frame, status_text, (pill_x + 10, 33),
                cv2.FONT_HERSHEY_SIMPLEX, 0.50, (0, 255, 136), 1)

    # Left Overlay: Active Gesture Badge
    cmd_name = landmarks["cmd_name"]
    conf = landmarks["confidence"]
    prof = GESTURE_EMG_PROFILES.get(landmarks["cmd_id"], GESTURE_EMG_PROFILES[1])
    mdf = prof["mdf"]

    badge_y = 75
    badge_h = 160
    cv2.rectangle(frame, (15, badge_y), (310, badge_y + badge_h), (12, 20, 38), -1)
    cv2.rectangle(frame, (15, badge_y), (310, badge_y + badge_h), (0, 240, 255), 1)

    cv2.putText(frame, "CAPTURED GESTURE", (25, badge_y + 22),
                cv2.FONT_HERSHEY_SIMPLEX, 0.48, (148, 163, 184), 1)
    cv2.putText(frame, f"{cmd_name}", (25, badge_y + 56),
                cv2.FONT_HERSHEY_SIMPLEX, 1.05, (0, 255, 136), 2)

    cv2.putText(frame, f"Conf: {conf * 100:.1f}%  |  Fingers: {landmarks['finger_count']}", (25, badge_y + 82),
                cv2.FONT_HERSHEY_SIMPLEX, 0.50, (226, 232, 240), 1)
    cv2.putText(frame, f"Wrist Angle: {landmarks['wrist_angle']} deg", (25, badge_y + 106),
                cv2.FONT_HERSHEY_SIMPLEX, 0.50, (0, 240, 255), 1)

    # 1-Channel Relay Module (JQC-3F-05VDC-C) Status Badge
    relay_color = (0, 255, 136) if relay_state else (100, 116, 139)
    relay_txt = f"RELAY (JQC-3F): {'[ON]' if relay_state else '[OFF]'} (2-Fingers)"
    cv2.rectangle(frame, (25, badge_y + 120), (298, badge_y + 148), (18, 32, 54) if relay_state else (15, 23, 42), -1)
    cv2.rectangle(frame, (25, badge_y + 120), (298, badge_y + 148), relay_color, 1)
    cv2.putText(frame, relay_txt, (32, badge_y + 139),
                cv2.FONT_HERSHEY_SIMPLEX, 0.46, relay_color, 1)

    # Bottom Mini-Oscilloscope Waveform Display
    scope_h = 105
    scope_w = 380
    scope_x = w - scope_w - 15
    scope_y = h - scope_h - 15

    cv2.rectangle(frame, (scope_x, scope_y), (scope_x + scope_w, scope_y + scope_h), (10, 14, 26), -1)
    cv2.rectangle(frame, (scope_x, scope_y), (scope_x + scope_w, scope_y + scope_h), (0, 240, 255), 1)

    cv2.putText(frame, f"SYNTHETIC EMG FREQUENCY: {mdf:.1f} Hz", (scope_x + 10, scope_y + 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.50, (0, 240, 255), 1)
    cv2.putText(frame, f"{prof['desc']}", (scope_x + 10, scope_y + 38),
                cv2.FONT_HERSHEY_SIMPLEX, 0.44, (148, 163, 184), 1)

    # Draw grid line
    mid_y = scope_y + 70
    cv2.line(frame, (scope_x, mid_y), (scope_x + scope_w, mid_y), (30, 41, 59), 1)

    # Draw EMG waveform curve
    filt_pts = emg_wave.filt_history
    step = scope_w / len(filt_pts)
    prev_pt = None
    for i, val in enumerate(filt_pts):
        px = int(scope_x + i * step)
        py = int(mid_y - (val * 35.0))
        py = max(scope_y + 40, min(scope_y + scope_h - 4, py))
        if prev_pt is not None:
            cv2.line(frame, prev_pt, (px, py), (0, 255, 136), 1)
        prev_pt = (px, py)

    # Footer instructions
    cv2.putText(frame, "[Q] Quit | [M] Mirror | [1-7] Force Test | Target: " + esp32_ip, (16, h - 14),
                cv2.FONT_HERSHEY_SIMPLEX, 0.46, (148, 163, 184), 1)

    return frame


def main():
    parser = argparse.ArgumentParser(description="Laptop Camera Gesture EMG Sender")
    parser.add_argument("--cam", type=int, default=0, help="Camera device index (default 0)")
    parser.add_argument("--esp32-ip", type=str, default="127.0.0.1", help="Target IP (127.0.0.1 for local, or ESP32 IP)")
    parser.add_argument("--esp32-port", type=int, default=8888, help="Target UDP port (default 8888)")
    parser.add_argument("--no-mirror", action="store_true", help="Disable horizontal flip")
    args = parser.parse_args()

    print("=" * 65)
    print("  CYBER-VISION GESTURE SENDER — LAPTOP CAMERA CONTROLLER")
    print(f"  Target UDP:  {args.esp32_ip}:{args.esp32_port}")
    print(f"  Camera Index: {args.cam}")
    print("=" * 65)

    # Initialize UDP Socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    # Initialize OpenCV Webcam
    cap = cv2.VideoCapture(args.cam, cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY)
    if not cap.isOpened():
        print(f"[Error] Could not open camera {args.cam}. Trying default backend...")
        cap = cv2.VideoCapture(args.cam)

    if not cap.isOpened():
        print("[Error] No camera available! Please check webcam permissions or device connection.")
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    cap.set(cv2.CAP_PROP_FPS, 30)

    vision = HandVisionEngine()
    emg_wave = SimulatedEMGWave()

    mirror = not args.no_mirror
    seq = 0
    packets_sent = 0
    last_tx_time = 0.0
    relay_state = False
    prev_cmd_id = 1
    override_cmd = None
    override_expire = 0.0

    cv2.namedWindow("Cyber-Vision EMG Gesture Studio", cv2.WINDOW_AUTOSIZE)

    # Launch embedded WebSocket server so web dashboard connects directly
    start_embedded_ws_server(8081)

    print("\n[Vision Active] Hold your hand in front of the laptop camera:")
    print("  - OPEN HAND    -> OPEN gesture (185 Hz EMG burst)")
    print("  - FIST / CLOSE -> CLOSE gesture (142 Hz EMG burst)")
    print("  - 2 FINGERS    -> ✌️ 2 FINGERS / Peace sign (TOGGLES 1-CH RELAY JQC-3F ON/OFF!)")
    print("  - 3 FINGERS    -> 3 FINGERS / Victory sign (168 Hz EMG burst)")
    print("  - WRIST TILT   -> WRIST gesture (108 Hz EMG wave)")
    print("  - RELAX        -> Neutral resting hand (52 Hz baseline)")
    print("\nPress [R] to manually toggle relay, [1-7] for gesture injection, [0/Space] to resume auto-cam, [Q] to exit.\n")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.01)
                continue

            if mirror:
                frame = cv2.flip(frame, 1)

            # Analyze hand gestures
            landmarks = vision.analyze_frame(frame)

            # Apply manual key override if active
            if override_cmd is not None:
                if time.time() < override_expire:
                    landmarks["cmd_id"] = override_cmd
                    landmarks["cmd_name"] = COMMAND_NAMES.get(override_cmd, "RELAX")
                    landmarks["finger_angles"] = DEFAULT_FINGER_ANGLES.get(override_cmd, [90, 90, 90, 90, 90])
                    landmarks["confidence"] = 0.99
                else:
                    override_cmd = None

            cmd_id = landmarks["cmd_id"]
            conf = landmarks["confidence"]
            angles = landmarks["finger_angles"]

            # Track 1-Channel Relay (GPIO 26) & Status LED (GPIO 19) Toggle on '2 FINGERS' (Rising edge)
            if cmd_id == 5 and prev_cmd_id != 5:
                relay_state = not relay_state
                print(f"\n[⚡ RELAY & LED] ✌️ '2 FINGERS' DETECTED -> Relay (GPIO 26) & LED (GPIO 19) {'>>> ON [ENERGIZED] <<<' if relay_state else '>>> OFF [STANDBY] <<<'}\n")
            prev_cmd_id = cmd_id

            # Update simulated EMG wave
            mdf, amp = emg_wave.update(cmd_id)

            # Send UDP CommandPacketV2 at ~30 Hz
            now = time.time()
            if now - last_tx_time >= 0.033:
                last_tx_time = now
                seq = (seq + 1) & 0xFFFFFFFF
                ts_ms = int(now * 1000) & 0xFFFFFFFF

                # Construct 24-byte CommandPacketV2
                payload = struct.pack(
                    "<BBIIfBB5BB",
                    2,  # version
                    cmd_id,
                    seq,
                    ts_ms,
                    conf,
                    100,  # intensity
                    0x1F, # 5-finger mask
                    int(angles[0]),
                    int(angles[1]),
                    int(angles[2]),
                    int(angles[3]),
                    int(angles[4]),
                    0    # reserved
                )
                crc = crc16(payload)
                pkt = payload + struct.pack("<H", crc)

                # Send to both specified target (e.g. ESP32 or Dashboard) and local dashboard
                try:
                    sock.sendto(pkt, (args.esp32_ip, args.esp32_port))
                    if args.esp32_ip != "127.0.0.1":
                        sock.sendto(pkt, ("127.0.0.1", 8888))
                    packets_sent += 1
                except Exception:
                    pass

                # Update live WebSocket telemetry frame for instant browser dashboard reflection
                servo_deg = SERVO_ANGLES.get(cmd_id, 90)
                probs = {
                    "RELAX": float(conf) if cmd_id == 1 else 0.04,
                    "GRASP": float(conf) if cmd_id == 2 else 0.04,
                    "OPEN": float(conf) if cmd_id == 3 else 0.04,
                    "CLOSE": float(conf) if cmd_id == 4 else 0.04,
                    "2 FINGERS": float(conf) if cmd_id == 5 else 0.04,
                    "3 FINGERS": float(conf) if cmd_id == 6 else 0.04,
                    "WRIST": float(conf) if cmd_id == 7 else 0.04
                }
                with ws_lock:
                    ws_latest_frame = {
                        "type": "telemetry",
                        "time": now,
                        "command_id": cmd_id,
                        "command_name": landmarks.get("cmd_name", COMMAND_NAMES.get(cmd_id, "RELAX")),
                        "confidence": round(float(conf), 3),
                        "servo_angle": servo_deg,
                        "finger_angles": [int(a) for a in angles],
                        "wrist_angle": round(float(landmarks.get("wrist_angle", 0.0)), 1),
                        "raw_samples": [round(float(s), 4) for s in emg_wave.raw_history[-33:]],
                        "filtered_samples": [round(float(s), 4) for s in emg_wave.filt_history[-33:]],
                        "median_freq_hz": round(float(mdf), 1),
                        "relay_state": relay_state,
                        "probabilities": probs,
                        "features": {
                            "rms": round(float(amp * 0.72), 4),
                            "mav": round(float(amp * 0.58), 4),
                            "variance": round(float(amp * amp * 0.35), 6),
                            "wl": round(float(amp * 0.95), 4),
                            "zc": 8 if cmd_id == 1 else 42,
                            "ssc": 12 if cmd_id == 1 else 55
                        }
                    }

            # Draw HUD
            hud_frame = draw_cyber_hud(frame, landmarks, emg_wave, packets_sent, args.esp32_ip, args.esp32_port, relay_state=relay_state)
            cv2.imshow("Cyber-Vision EMG Gesture Studio", hud_frame)

            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord('q'), ord('Q')):
                break
            elif key in (ord('m'), ord('M')):
                mirror = not mirror
            elif key in (ord('r'), ord('R')):
                relay_state = not relay_state
                print(f"[Manual Override] ⚡ Relay toggled: {'ON' if relay_state else 'OFF'}")
            elif key in [ord(str(i)) for i in range(1, 8)]:
                forced_cmd = int(chr(key))
                override_cmd = forced_cmd
                override_expire = time.time() + 3.5
                if forced_cmd == 5 and prev_cmd_id != 5:
                    relay_state = not relay_state
                    print(f"\n[⚡ RELAY JQC-3F] ✌️ '2 FINGERS' Injected -> Relay Toggled {'ON' if relay_state else 'OFF'}\n")
                prev_cmd_id = forced_cmd
                print(f"[Manual Override] Injected Gesture: {COMMAND_NAMES.get(forced_cmd, 'RELAX')} (Broadcasting for 3.5s)")
            elif key in (ord('0'), ord(' ')):
                override_cmd = None
                print("[Manual Override] Reset to continuous camera vision tracking.")

    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        cv2.destroyAllWindows()
        sock.close()
        print(f"\n[Exited] Camera released. Total packets sent: {packets_sent}")


if __name__ == "__main__":
    main()
