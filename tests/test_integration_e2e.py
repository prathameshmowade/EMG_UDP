#!/usr/bin/env python3
"""
Automated End-to-End Integration Test:
PC emg_control.exe -> UDP Socket -> Simulated ESP32 Receiver
"""

import socket
import struct
import subprocess
import time
import sys
import os
import json

def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= (b << 8)
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc

def main():
    test_port = 8889
    print("==================================================")
    print("  EMG Control System — End-to-End Integration Test")
    print("==================================================")

    # 1. Bind UDP receiver on test port
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("127.0.0.1", test_port))
    sock.settimeout(0.5)

    # 2. Prepare test config.json
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    test_config_path = os.path.join(repo_root, "pc", "build", "test_e2e_config.json")
    os.makedirs(os.path.dirname(test_config_path), exist_ok=True)
    base_config_path = os.path.join(repo_root, "pc", "config.json")
    # Load base config, set source to fake and target to localhost
    with open(base_config_path, "r") as f:
        config_data = json.load(f)

    config_data.setdefault("emg", {})["source"] = "fake"
    config_data.setdefault("udp", {})["esp32_ip"] = "127.0.0.1"
    config_data.setdefault("udp", {})["esp32_port"] = test_port

    with open(test_config_path, "w") as f:
        json.dump(config_data, f, indent=4)

    # 3. Launch emg_control.exe as a subprocess
    exe_candidates = [
        os.path.join(repo_root, "build", "Release", "emg_control.exe"),
        os.path.join(repo_root, "build", "emg_control.exe"),
        os.path.join(repo_root, "pc", "build", "Release", "emg_control.exe"),
        os.path.join(repo_root, "pc", "build", "emg_control.exe")
    ]
    exe_path = next((p for p in exe_candidates if os.path.isfile(p)), exe_candidates[0])
    env = os.environ.copy()

    proc = subprocess.Popen([exe_path, test_config_path], env=env)
    print(f"[TEST] Spawned emg_control ({exe_path}) PID {proc.pid}")

    received_packets = []
    start_time = time.time()

    try:
        # Collect packets for ~3 seconds
        while time.time() - start_time < 3.0:
            try:
                data, _ = sock.recvfrom(64)
                if len(data) == 16:
                    version, cmd_id, seq, ts, conf, rx_crc = struct.unpack("<BBIIfH", data)
                    calc_crc = crc16(data[:14])
                    assert calc_crc == rx_crc, f"CRC mismatch: expected {calc_crc}, got {rx_crc}"
                    received_packets.append({
                        "version": version,
                        "command": cmd_id,
                        "seq": seq,
                        "timestamp": ts,
                        "conf": conf
                    })
                elif len(data) == 24:
                    version, cmd_id, seq, ts, conf, intensity, mask, a0, a1, a2, a3, a4, res, rx_crc = struct.unpack("<BBIIfBBB5BBH", data)
                    calc_crc = crc16(data[:22])
                    assert calc_crc == rx_crc, f"CRC v2 mismatch: expected {calc_crc}, got {rx_crc}"
                    received_packets.append({
                        "version": version,
                        "command": cmd_id,
                        "seq": seq,
                        "timestamp": ts,
                        "conf": conf,
                        "intensity": intensity,
                        "finger_angles": [a0, a1, a2, a3, a4]
                    })
            except socket.timeout:
                pass
    finally:
        # Terminate emg_control
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
        sock.close()

    print(f"[TEST] Received {len(received_packets)} valid UDP command packets")
    assert len(received_packets) >= 5, f"Expected at least 5 packets, got {len(received_packets)}"

    # Verify sequence monotonicity
    seqs = [p["seq"] for p in received_packets]
    for i in range(1, len(seqs)):
        assert seqs[i] > seqs[i-1], f"Sequence numbers not monotonic: {seqs[i-1]} -> {seqs[i]}"

    # Verify commands and confidence values
    for p in received_packets:
        assert p["version"] == 1, f"Expected version 1, got {p['version']}"
        assert 0 <= p["command"] <= 4, f"Invalid command ID {p['command']}"
        assert 0.0 <= p["conf"] <= 1.0, f"Confidence out of range: {p['conf']}"

    print("[TEST] Sequence monotonicity: VERIFIED")
    print("[TEST] CRC-16 integrity on all packets: VERIFIED")
    print("[TEST] Command & confidence values: VERIFIED")
    print("==================================================")
    print("  ALL INTEGRATION CHECKS PASSED!")
    print("==================================================")
    return 0

if __name__ == "__main__":
    sys.exit(main())
