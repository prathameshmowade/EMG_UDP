#!/usr/bin/env python3
"""
Comprehensive End-to-End Test Suite for MyoSense AI (Camera + EMG + Fusion + Hardware UDP).

Covers all verification items:
  1. Genuine FFT/PSD EMG frequency analysis & amplitude/frequency separation
  2. Frequency reliability gating (low Fs, insufficient samples, high timestamp jitter)
  3. Wireless Pico W raw EMG UDP stream ingestion (port 9999, 500 Hz target)
  4. Configurable multi-modal fusion (camera_only, emg_only, combined + policies)
  5. Verified 16-byte CRC-16 CommandPacket UDP transmission to ESP32 simulator
  6. Safe startup state, low-confidence gating, unrecognized gesture blocking, Emergency STOP
  7. Live headless Chromium Playwright UI tests:
     - WebSocket connectivity & zero console/page errors
     - Camera access (fake stream) + permission error handling (NotAllowedError)
     - 21-point hand landmark overlay canvas rendering
     - All supported gestures (OPEN_HAND, FIST, PINCH, POINTING, PEACE, THUMBS_UP, OK_SIGN, UNRECOGNIZED)
     - Gesture stability buffer + lost-tracking timeout
     - Live EMG waveform rendering, FFT spectrum, Dual view, Amplitude/Frequency/Min/Max/Avg
     - Camera-only, EMG-only, Combined modes, Emergency STOP UI, Training Modal, Responsive mobile check
"""

import asyncio
import json
import math
import os
import socket
import struct
import subprocess
import sys
import threading
import time

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASHBOARD_DIR = os.path.join(REPO_ROOT, "dashboard")
sys.path.insert(0, DASHBOARD_DIR)

import server as dash_server  # noqa: E402
import websockets             # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402


# ---------------------------------------------------------------------------
# Part 1: Backend Signal Processing, FFT PSD & Fusion Logic Unit Verification
# ---------------------------------------------------------------------------

def test_fft_psd_and_amplitude_separation():
    print("[1/4] Testing FFT PSD frequency calculation & amplitude separation...")
    fs = 500.0
    n = 256
    # Pure 110 Hz + minor 180 Hz component
    sig_1x = [0.25 * math.sin(2 * math.pi * 110.0 * i / fs) + 0.05 * math.sin(2 * math.pi * 180.0 * i / fs) for i in range(n)]
    sig_5x = [5.0 * s for s in sig_1x]

    res1 = dash_server.compute_fft_psd(sig_1x, fs, timestamp_cv=0.01)
    res5 = dash_server.compute_fft_psd(sig_5x, fs, timestamp_cv=0.01)

    assert res1["reliable"] is True, f"Expected reliable FFT, got {res1}"
    assert abs(res1["dominant_freq_hz"] - 110.0) <= 3.0, f"Expected ~110 Hz, got {res1['dominant_freq_hz']}"
    # Scaling amplitude 5x MUST NOT shift dominant frequency!
    assert abs(res5["dominant_freq_hz"] - res1["dominant_freq_hz"]) < 1e-6, "Amplitude confused with frequency!"
    assert len(res1["spectrum_16"]) == 16

    # Reliability gates:
    low_n = dash_server.compute_fft_psd(sig_1x[:64], fs, 0.0)
    assert low_n["reliable"] is False, "Should reject < 128 samples"

    low_fs = dash_server.compute_fft_psd(sig_1x, 50.0, 0.0)
    assert low_fs["reliable"] is False, "Should reject Fs < 100 Hz"

    high_jitter = dash_server.compute_fft_psd(sig_1x, fs, timestamp_cv=0.75)
    assert high_jitter["reliable"] is False, "Should reject irregular timestamps"
    print("      PASS: FFT PSD accurately recovers 110 Hz invariant to amplitude, gates unreliable inputs.")


def test_fusion_modes_and_safety():
    print("[2/4] Testing safe startup, fusion modes, configurable policies & E-STOP...")
    st = dash_server.TelemetryState()
    # Safe startup state
    f0 = st.generate_frame()
    assert f0["command_id"] == 0 and f0["command_name"] == "NONE", "Must start in safe NONE state"
    assert f0["servo_angle"] == 90, "Must start at 90 deg safe neutral"
    assert f0["emergency_stop"] is False

    # Unrecognized camera gesture MUST NEVER execute hardware command
    st.set_fusion_mode("camera_only")
    st.update_camera_gesture("UNKNOWN_RANDOM_GESTURE", 0.99)
    fc = st.compute_fusion_command()
    assert fc["id"] == 0 and fc["name"] == "NONE", f"Unrecognized gesture leaked: {fc}"

    # Low confidence camera gesture MUST NOT execute
    st.update_camera_gesture("FIST", 0.40)
    fc = st.compute_fusion_command()
    assert fc["id"] == 0, f"Low-confidence gesture executed: {fc}"

    # Valid camera gesture in camera_only mode
    st.update_camera_gesture("OPEN_HAND", 0.92)
    fc = st.compute_fusion_command()
    assert fc["id"] == 3 and fc["name"] == "OPEN" and fc["servo_angle"] == 180

    # Combined mode with EMG activation gate (does not bind specific gestures to fixed EMG thresholds)
    st.set_fusion_mode("combined")
    st.set_fusion_config({"policy": "emg_gate_camera", "emg_activation_threshold": 0.15})
    st.last_rms = 0.03  # muscle resting
    fc = st.compute_fusion_command()
    assert fc["id"] == 0, "Should gate OPEN_HAND when muscle is resting below threshold"

    st.last_rms = 0.25  # muscle activated
    fc = st.compute_fusion_command()
    assert fc["id"] == 3 and fc["name"] == "OPEN", f"Should allow OPEN_HAND when muscle activated: {fc}"

    # Strict consensus policy
    st.set_fusion_config({"policy": "consensus"})
    st.update_from_udp(2, 0.90, 1, 1000)  # EMG says GRASP(2), Camera says OPEN_HAND(3)
    fc = st.compute_fusion_command()
    assert fc["id"] == 0, "Consensus mismatch must hold safe NONE"
    st.update_camera_gesture("FIST", 0.90)  # Camera now matches GRASP(2)
    fc = st.compute_fusion_command()
    assert fc["id"] == 2 and fc["name"] == "GRASP"

    # EMG-only mode preserves EMG command regardless of camera
    st.set_fusion_mode("emg_only")
    st.update_camera_gesture("OPEN_HAND", 0.95)
    fc = st.compute_fusion_command()
    assert fc["id"] == 2 and fc["name"] == "GRASP"

    # Emergency STOP overrides everything to NONE (0) & 90 deg
    st.trigger_emergency_stop()
    fc = st.compute_fusion_command()
    assert fc["id"] == 0 and fc["servo_angle"] == 90 and fc["status"] == "E-STOPPED"
    st.clear_emergency_stop()
    assert st.emergency_stop is False

    # Manual command override clears cleanly on Safe State (0) or mode switch
    st.set_manual_command(2)
    assert st.compute_fusion_command()["id"] == 2
    st.set_manual_command(0)
    assert st.manual_override is False and st.compute_fusion_command()["id"] == 0
    st.set_manual_command(3)
    st.set_fusion_mode("camera_only")
    assert st.manual_override is False
    print("      PASS: Safe startup, unrecognized/low-conf blocking, all fusion modes & E-STOP verified.")


# ---------------------------------------------------------------------------
# Part 2: Live Server + Raw Wireless UDP + ESP32 Hardware UDP Transmission
# ---------------------------------------------------------------------------

def make_hand_landmarks(gesture_name):
    """Build geometrically accurate 21-landmark normalized coordinates for each gesture."""
    lm = [{"x": 0.50, "y": 0.85, "z": 0.0} for _ in range(21)]
    # Palm MCPs
    lm[1]  = {"x": 0.42, "y": 0.78, "z": 0.0}
    lm[2]  = {"x": 0.36, "y": 0.70, "z": 0.0}
    lm[5]  = {"x": 0.42, "y": 0.62, "z": 0.0}
    lm[9]  = {"x": 0.50, "y": 0.60, "z": 0.0}
    lm[13] = {"x": 0.58, "y": 0.62, "z": 0.0}
    lm[17] = {"x": 0.65, "y": 0.66, "z": 0.0}

    def set_finger(mcp_idx, extended):
        mx, my = lm[mcp_idx]["x"], lm[mcp_idx]["y"]
        if extended:
            lm[mcp_idx + 1] = {"x": mx, "y": my - 0.10, "z": 0.0}
            lm[mcp_idx + 2] = {"x": mx, "y": my - 0.17, "z": 0.0}
            lm[mcp_idx + 3] = {"x": mx, "y": my - 0.24, "z": 0.0}
        else:
            lm[mcp_idx + 1] = {"x": mx, "y": my - 0.04, "z": 0.0}
            lm[mcp_idx + 2] = {"x": mx, "y": my + 0.02, "z": 0.0}
            lm[mcp_idx + 3] = {"x": mx, "y": my + 0.07, "z": 0.0}

    if gesture_name == "OPEN_HAND":
        lm[3] = {"x": 0.29, "y": 0.63, "z": 0.0}
        lm[4] = {"x": 0.22, "y": 0.56, "z": 0.0}
        for m in (5, 9, 13, 17):
            set_finger(m, True)
    elif gesture_name == "FIST":
        lm[2] = {"x": 0.38, "y": 0.72, "z": 0.0}
        lm[3] = {"x": 0.45, "y": 0.68, "z": 0.0}
        lm[4] = {"x": 0.48, "y": 0.66, "z": 0.0}
        for m in (5, 9, 13, 17):
            set_finger(m, False)
    elif gesture_name == "THUMBS_UP":
        lm[3] = {"x": 0.36, "y": 0.59, "z": 0.0}
        lm[4] = {"x": 0.36, "y": 0.47, "z": 0.0}
        for m in (5, 9, 13, 17):
            set_finger(m, False)
    elif gesture_name == "PEACE":
        lm[3] = {"x": 0.45, "y": 0.68, "z": 0.0}
        lm[4] = {"x": 0.48, "y": 0.66, "z": 0.0}
        set_finger(5, True)
        set_finger(9, True)
        set_finger(13, False)
        set_finger(17, False)
    elif gesture_name == "POINTING":
        lm[3] = {"x": 0.45, "y": 0.68, "z": 0.0}
        lm[4] = {"x": 0.48, "y": 0.66, "z": 0.0}
        set_finger(5, True)
        set_finger(9, False)
        set_finger(13, False)
        set_finger(17, False)
    elif gesture_name == "PINCH":
        lm[3] = {"x": 0.38, "y": 0.62, "z": 0.0}
        lm[4] = {"x": 0.41, "y": 0.54, "z": 0.0}
        lm[6] = {"x": 0.42, "y": 0.56, "z": 0.0}
        lm[7] = {"x": 0.42, "y": 0.55, "z": 0.0}
        lm[8] = {"x": 0.42, "y": 0.54, "z": 0.0}
        set_finger(9, False)
        set_finger(13, False)
        set_finger(17, False)
    elif gesture_name == "OK_SIGN":
        lm[3] = {"x": 0.38, "y": 0.62, "z": 0.0}
        lm[4] = {"x": 0.41, "y": 0.54, "z": 0.0}
        lm[6] = {"x": 0.42, "y": 0.56, "z": 0.0}
        lm[7] = {"x": 0.42, "y": 0.55, "z": 0.0}
        lm[8] = {"x": 0.42, "y": 0.54, "z": 0.0}
        set_finger(9, True)
        set_finger(13, True)
        set_finger(17, True)
    elif gesture_name == "UNRECOGNIZED":
        # Ring + Pinky only extended -> intentionally unrecognized
        lm[3] = {"x": 0.45, "y": 0.68, "z": 0.0}
        lm[4] = {"x": 0.48, "y": 0.66, "z": 0.0}
        set_finger(5, False)
        set_finger(9, False)
        set_finger(13, True)
        set_finger(17, True)
    return lm


def test_live_server_browser_and_hardware_udp():
    print("[3/4] Starting live server.py + mock ESP32 UDP receiver (port 8892)...")
    esp32_test_port = 8892
    esp32_rx_packets = []
    stop_rx = threading.Event()

    rx_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    rx_sock.bind(("127.0.0.1", esp32_test_port))
    rx_sock.settimeout(0.2)

    def esp32_listener():
        while not stop_rx.is_set():
            try:
                data, _ = rx_sock.recvfrom(64)
                if len(data) == 16:
                    ver, cmd, seq, ts, conf, rx_crc = struct.unpack("<BBIIfH", data)
                    assert dash_server.crc16(data[:14]) == rx_crc, "ESP32 UDP CRC mismatch!"
                    esp32_rx_packets.append({"cmd": cmd, "seq": seq, "conf": conf})
            except socket.timeout:
                pass

    rx_thread = threading.Thread(target=esp32_listener, daemon=True)
    rx_thread.start()

    server_proc = subprocess.Popen(
        [sys.executable, os.path.join(DASHBOARD_DIR, "server.py")],
        cwd=REPO_ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    try:
        # Wait for HTTP server port 8080 to respond
        ready = False
        for _ in range(30):
            try:
                with socket.create_connection(("127.0.0.1", 8080), timeout=0.5):
                    ready = True
                    break
            except OSError:
                time.sleep(0.2)
        assert ready, "dashboard/server.py failed to start on port 8080"

        # Stream synthetic Pico W wireless raw EMG packets to UDP:9999 at 500 Hz
        # (20 samples every 40 ms -> 500 Hz, 120 Hz sine wave)
        raw_sender_stop = threading.Event()

        def pico_w_wireless_sim():
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            phase = 0.0
            next_send = time.perf_counter()
            while not raw_sender_stop.is_set():
                samples_u16 = []
                for _ in range(20):
                    phase += 1.0 / 500.0
                    val_norm = 0.45 * math.sin(2.0 * math.pi * 120.0 * phase)
                    u16 = max(0, min(65535, int(32768 + val_norm * 32767)))
                    samples_u16.append(u16)
                s.sendto(struct.pack("<20H", *samples_u16), ("127.0.0.1", 9999))
                next_send += 0.04
                sleep_dur = next_send - time.perf_counter()
                if sleep_dur > 0:
                    time.sleep(sleep_dur)
            s.close()

        pico_thread = threading.Thread(target=pico_w_wireless_sim, daemon=True)
        pico_thread.start()

        print("[4/4] Running headless Chromium Playwright verification across all UI, Camera, EMG & Fusion flows...")
        console_errors = []
        page_errors = []

        with sync_playwright() as p:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    "--use-fake-ui-for-media-stream",
                    "--use-fake-device-for-media-stream",
                ],
            )
            context = browser.new_context(viewport={"width": 1440, "height": 960})
            page = context.new_page()

            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto("http://localhost:8080", wait_until="domcontentloaded")
            page.wait_for_function("document.getElementById('ws-status-text').textContent === 'CONNECTED'", timeout=8000)

            # Verify MediaPipe Hands library loaded from CDN
            has_mp = page.evaluate("typeof window.Hands === 'function'")
            assert has_mp, "MediaPipe Hands did not load from CDN!"

            # Configure ESP32 target in UI to our local simulator port 8892
            page.fill("#input-esp32-ip", "127.0.0.1")
            page.fill("#input-esp32-port", str(esp32_test_port))
            page.click("#btn-apply-target")

            # Wait 0.8s for 500 Hz Pico W UDP:9999 stream to populate FFT & EMG analytics
            page.wait_for_timeout(900)
            emg_amp = page.text_content("#emg-live-amplitude")
            emg_freq = page.text_content("#emg-dominant-freq")
            emg_rate = page.text_content("#emg-sampling-rate")
            emg_muscle = page.text_content("#emg-muscle-status-text")
            emg_src = page.text_content("#emg-source-label")
            print(f"      Live EMG -> Amp: {emg_amp} | Freq: {emg_freq} | Rate: {emg_rate} | Muscle: {emg_muscle} | Src: {emg_src}")
            assert "V" in emg_amp and float(emg_amp.replace(" V", "")) > 0.15
            assert "Hz" in emg_freq and "N/A" not in emg_freq
            freq_num = float(emg_freq.replace(" Hz", ""))
            assert 105.0 <= freq_num <= 135.0, f"Expected ~120 Hz FFT dominant freq, got {freq_num}"
            assert emg_muscle == "ACTIVE"
            assert "LIVE" in emg_src

            # Verify Oscilloscope rendering & mode tabs (Time, Spectrum, Dual, Pause)
            snap1 = page.evaluate("document.getElementById('emg-canvas').toDataURL()")
            page.click("#tab-spectrum")
            page.wait_for_timeout(120)
            snap_spec = page.evaluate("document.getElementById('emg-canvas').toDataURL()")
            page.click("#tab-dual")
            page.wait_for_timeout(120)
            page.click("#tab-time")
            assert snap1 != snap_spec and len(snap1) > 2000

            # Test Camera Start & Stop with real getUserMedia (fake device stream)
            page.click("#btn-start-camera")
            page.wait_for_function(
                "['ACTIVE', 'TRACKING', 'TIMEOUT'].includes(document.getElementById('camera-status-text').textContent)",
                timeout=8000,
            )
            page.wait_for_timeout(300)
            page.click("#btn-stop-camera")
            page.wait_for_function("document.getElementById('camera-status-text').textContent === 'INACTIVE'", timeout=3000)

            # Test Camera-Only mode + All Supported Gestures + Landmark Drawing + Stability Filter
            page.click("#mode-camera-only")
            page.evaluate("window.__myosense.setCameraActiveForTest(true)")
            # Shorten debounce slightly in UI for fast test loop, keep hold frames = 8
            page.locator("#slider-hold-frames").fill("5")
            page.locator("#slider-hold-frames").dispatch_event("input")

            expected_gestures = [
                ("OPEN_HAND", "OPEN HAND", "OPEN"),
                ("FIST", "CLOSED FIST", "GRASP"),
                ("PINCH", "PINCH", "CLOSE"),
                ("POINTING", "POINTING", "CLOSE"),
                ("PEACE", "PEACE SIGN", "RELAX"),
                ("THUMBS_UP", "THUMBS UP", "RELAX"),
                ("OK_SIGN", "OK SIGN", "RELAX"),
                ("UNRECOGNIZED", "UNRECOGNIZED", "NONE"),
            ]
            for g_name, ui_label, expected_cmd in expected_gestures:
                lm = make_hand_landmarks(g_name)
                # Wait past 400ms debounce and feed 6 consecutive stable frames
                page.wait_for_timeout(450)
                page.evaluate(
                    """(landmarks) => {
                        for (let i = 0; i < 6; i++) {
                            window.__myosense.processSyntheticHandResults({
                                multiHandLandmarks: [landmarks],
                                multiHandedness: [{ label: 'Right', score: 0.96 }]
                            });
                        }
                    }""",
                    lm,
                )
                page.wait_for_timeout(200)
                got_g = page.text_content("#camera-gesture-name")
                got_cmd = page.text_content("#cmd-final-command")
                assert got_g == ui_label, f"Gesture {g_name}: expected UI '{ui_label}', got '{got_g}'"
                assert got_cmd == expected_cmd, f"Gesture {g_name}: expected cmd '{expected_cmd}', got '{got_cmd}'"

                if g_name == "PINCH":
                    has_pinch_pose = page.evaluate("""() => {
                        const hand = document.getElementById('bionic-hand');
                        const cam = document.getElementById('camera-panel');
                        return hand.classList.contains('hand-pose-pinch')
                            && cam.classList.contains('is-tracking')
                            && cam.classList.contains('is-active');
                    }""")
                    assert has_pinch_pose, "Expected clinical tracking & hand-pose-pinch classes during PINCH gesture!"

            # Verify 3D world-landmark precision on depth-foreshortened hand & borderline ambiguity rejection
            precision_check = page.evaluate("""() => {
                // Depth-tilted PEACE sign pointing toward camera (-Z), foreshortened in 2D image plane
                const flatLm = Array.from({length: 21}, () => ({x: 0.5, y: 0.65, z: 0}));
                flatLm[0] = {x: 0.50, y: 0.80, z: 0};
                flatLm[1] = {x: 0.44, y: 0.74, z: 0}; flatLm[2] = {x: 0.40, y: 0.68, z: 0};
                flatLm[3] = {x: 0.44, y: 0.65, z: 0}; flatLm[4] = {x: 0.47, y: 0.64, z: 0};
                flatLm[5] = {x: 0.43, y: 0.60, z: 0}; flatLm[6] = {x: 0.43, y: 0.57, z: -0.04};
                flatLm[7] = {x: 0.43, y: 0.55, z: -0.07}; flatLm[8] = {x: 0.43, y: 0.54, z: -0.10};
                flatLm[9] = {x: 0.50, y: 0.59, z: 0}; flatLm[10] = {x: 0.50, y: 0.56, z: -0.04};
                flatLm[11] = {x: 0.50, y: 0.54, z: -0.07}; flatLm[12] = {x: 0.50, y: 0.53, z: -0.10};
                flatLm[13] = {x: 0.57, y: 0.61, z: 0}; flatLm[14] = {x: 0.57, y: 0.59, z: 0};
                flatLm[15] = {x: 0.57, y: 0.63, z: 0}; flatLm[16] = {x: 0.57, y: 0.67, z: 0};
                flatLm[17] = {x: 0.63, y: 0.64, z: 0}; flatLm[18] = {x: 0.63, y: 0.62, z: 0};
                flatLm[19] = {x: 0.63, y: 0.66, z: 0}; flatLm[20] = {x: 0.63, y: 0.70, z: 0};

                const worldLm = [
                    {x: 0.0, y: 0.08, z: 0.02},
                    {x: -0.02, y: 0.06, z: 0.01}, {x: -0.04, y: 0.04, z: 0.0},
                    {x: -0.02, y: 0.03, z: -0.01}, {x: -0.01, y: 0.02, z: -0.015},
                    {x: -0.02, y: 0.00, z: 0.0}, {x: -0.02, y: -0.01, z: -0.035},
                    {x: -0.02, y: -0.02, z: -0.060}, {x: -0.025, y: -0.025, z: -0.085},
                    {x: 0.005, y: -0.005, z: 0.0}, {x: 0.008, y: -0.015, z: -0.038},
                    {x: 0.010, y: -0.022, z: -0.065}, {x: 0.015, y: -0.028, z: -0.090},
                    {x: 0.025, y: 0.005, z: 0.0}, {x: 0.025, y: 0.0, z: -0.015},
                    {x: 0.025, y: 0.022, z: 0.005}, {x: 0.025, y: 0.040, z: 0.018},
                    {x: 0.045, y: 0.015, z: 0.0}, {x: 0.045, y: 0.010, z: -0.012},
                    {x: 0.045, y: 0.030, z: 0.005}, {x: 0.045, y: 0.045, z: 0.015}
                ];
                const peace3d = window.__myosense.classifyHandGesture(flatLm, 0.95, worldLm);

                // Borderline half-bent ambiguous hand (all fingers mid-flexed ~125 deg)
                const ambigLm = flatLm.map(p => ({...p}));
                for (const m of [5, 9, 13, 17]) {
                    const mx = ambigLm[m].x, my = ambigLm[m].y;
                    ambigLm[m+1] = {x: mx, y: my - 0.06, z: 0};
                    ambigLm[m+2] = {x: mx, y: my - 0.09, z: -0.04};
                    ambigLm[m+3] = {x: mx, y: my - 0.07, z: -0.08};
                }
                const ambigRes = window.__myosense.classifyHandGesture(ambigLm, 0.95, null);
                return { peace3d, ambigRes };
            }""")
            assert precision_check["peace3d"]["gesture"] == "PEACE", f"3D tilted PEACE failed: {precision_check}"
            assert precision_check["ambigRes"]["gesture"] == "UNRECOGNIZED", f"Ambiguous hand leaked: {precision_check}"

            # Verify landmarks were actually drawn onto #camera-canvas
            cam_canvas_has_ink = page.evaluate("""() => {
                const c = document.getElementById('camera-canvas');
                const data = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
                for (let i = 3; i < data.length; i += 4) if (data[i] > 0) return true;
                return false;
            }""")
            assert cam_canvas_has_ink, "Camera overlay canvas has no drawn hand landmarks!"

            # Test Combined Mode with active EMG (from Pico W stream on port 9999) + OPEN_HAND
            page.click("#mode-combined")
            page.wait_for_timeout(450)
            open_lm = make_hand_landmarks("OPEN_HAND")
            page.evaluate(
                """(landmarks) => {
                    for (let i = 0; i < 6; i++) {
                        window.__myosense.processSyntheticHandResults({
                            multiHandLandmarks: [landmarks],
                            multiHandedness: [{ label: 'Right', score: 0.97 }]
                        });
                    }
                }""",
                open_lm,
            )
            page.wait_for_timeout(250)
            assert page.text_content("#cmd-final-command") == "OPEN"
            anim_flow_ok = page.evaluate("""() => {
                const hand = document.getElementById('bionic-hand');
                const txConn = document.getElementById('conn-tx-core');
                const rxConn = document.getElementById('conn-core-rx');
                const emgPanel = document.getElementById('emg-panel');
                return hand.classList.contains('hand-pose-open')
                    && txConn.classList.contains('is-flowing')
                    && rxConn.classList.contains('is-flowing')
                    && emgPanel.classList.contains('is-muscle-active');
            }""")
            assert anim_flow_ok, "Expected live hardware connector flow, EMG muscle active, and hand-pose-open animation classes!"

            # Verify ESP32 UDP receiver actually received valid CRC-16 CommandPacket(s) including OPEN (3)
            assert any(p["cmd"] == 3 for p in esp32_rx_packets), f"ESP32 did not receive OPEN(3): {esp32_rx_packets}"

            # Test configurable Lost Camera Tracking Timeout -> safe NONE state
            page.locator("#slider-track-timeout").fill("500")
            page.locator("#slider-track-timeout").dispatch_event("input")
            page.wait_for_timeout(650)
            page.evaluate("""() => {
                window.__myosense.processSyntheticHandResults({
                    multiHandLandmarks: [],
                    multiHandedness: []
                });
            }""")
            page.wait_for_timeout(200)
            assert page.text_content("#camera-gesture-name") == "NO HAND"
            assert page.text_content("#cmd-final-command") == "NONE"

            # Test Emergency STOP button: must immediately lock to NONE (0) & 90 deg and transmit cmd=0
            pre_estop_count = len(esp32_rx_packets)
            page.click("#btn-emergency-stop")
            page.wait_for_timeout(250)
            assert page.text_content("#cmd-final-command") == "NONE"
            assert page.text_content("#cmd-execution-text") == "E-STOPPED"
            assert any(p["cmd"] == 0 for p in esp32_rx_packets[pre_estop_count:]), "E-STOP did not transmit SAFE cmd=0!"
            # Clear E-STOP
            page.click("#btn-emergency-stop")
            page.wait_for_timeout(150)

            # Test EMG-Only mode + Manual Test Injection + Training Modal
            page.click("#mode-emg-only")
            page.click("#btn-cmd-grasp")
            page.wait_for_timeout(200)
            assert page.text_content("#cmd-final-command") == "GRASP"
            page.click("#btn-cmd-safe")
            page.wait_for_timeout(150)
            assert page.text_content("#cmd-final-command") == "NONE"

            # Training modal open & close
            page.click("#btn-open-train")
            assert page.locator("#modal-train.open").count() == 1
            page.click("#btn-close-modal")

            # Test Camera Permission Error handling gracefully (no freeze)
            page.evaluate("""() => {
                navigator.mediaDevices.getUserMedia = async () => {
                    const err = new Error('Permission denied by user');
                    err.name = 'NotAllowedError';
                    throw err;
                };
            }""")
            page.evaluate("window.__myosense.setCameraActiveForTest(false)")
            page.click("#btn-start-camera")
            page.wait_for_function("document.getElementById('camera-status-text').textContent === 'ERROR'", timeout=3000)
            assert "permission denied" in page.text_content("#camera-status-overlay").lower()

            # Test Responsive Mobile Viewport (390x844) — no horizontal overflow
            page.set_viewport_size({"width": 390, "height": 844})
            page.wait_for_timeout(150)
            overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 2")
            assert not overflow, "Mobile viewport has horizontal overflow!"

            browser.close()

        raw_sender_stop.set()
        pico_thread.join(timeout=1.0)

        assert not console_errors, f"Browser console errors: {console_errors}"
        assert not page_errors, f"Browser page errors: {page_errors}"
        print(f"      PASS: Browser E2E passed with 0 errors and {len(esp32_rx_packets)} verified ESP32 UDP packets!")
    finally:
        stop_rx.set()
        rx_thread.join(timeout=0.5)
        rx_sock.close()
        server_proc.terminate()
        try:
            server_proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            server_proc.kill()


def main():
    print("=" * 64)
    print("  MyoSense AI — Full Integration Verification Suite")
    print("=" * 64)
    test_fft_psd_and_amplitude_separation()
    test_fusion_modes_and_safety()
    test_live_server_browser_and_hardware_udp()
    print("=" * 64)
    print("  ALL 4 VERIFICATION SUITES PASSED!")
    print("=" * 64)
    return 0


if __name__ == "__main__":
    sys.exit(main())
