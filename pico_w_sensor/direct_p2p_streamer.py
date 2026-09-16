"""
=============================================================================
Raspberry Pi Pico W — Direct Standalone P2P Wireless Wearable Streamer
=============================================================================
True Standalone Wearable Mode:
- No PC laptop required!
- Directly samples GP26 at 1000 Hz.
- Computes MAV / RMS muscle contraction energy on the RP2040 microcontroller.
- Formats exact 16-byte CommandPacket with CRC-16/CCITT-FALSE.
- Transmits directly to ESP32 IP on port 8888 over Wi-Fi.

Hardware Wiring (Pico W):
  - EMG Sensor SIG / Signal -> GP26 (Physical Pin 31 / ADC0)
  - EMG Sensor VCC (or +)   -> 3V3(OUT) (Physical Pin 36)
  - EMG Sensor GND (or -)   -> GND (Physical Pin 38)
"""

import network
import socket
import struct
import machine
import utime
import math

# ==========================================
# 1. NETWORK CONFIGURATION
# ==========================================
WIFI_SSID     = "YOUR_WIFI_SSID"
WIFI_PASSWORD = "YOUR_WIFI_PASSWORD"
ESP32_IP      = "172.20.10.2"  # Target ESP32 IP Address on hotspot network (172.20.10.x)
UDP_PORT      = 8888

# Sampling and Windowing
SAMPLE_RATE_HZ = 1000
SAMPLE_INTERVAL_US = 1000  # 1 ms per sample
WINDOW_SIZE = 128          # 128 ms window for feature extraction
STEP_SIZE   = 32           # Slide every 32 ms (~31 Hz packet rate)

# Calibration Thresholds (0.0 to 1.0 normalized)
RELAX_THRESHOLD = 0.12     # Baseline noise ceiling
GRASP_THRESHOLD = 0.28     # Muscle flex activation threshold

# ==========================================
# 2. PROTOCOL & CRC-16 (Matches PC & ESP32)
# ==========================================
CMD_NONE  = 0
CMD_RELAX = 1
CMD_GRASP = 2
CMD_OPEN  = 3
CMD_CLOSE = 4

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

# ==========================================
# 3. HARDWARE SETUP
# ==========================================
emg_adc = machine.ADC(26)
led = machine.Pin("LED", machine.Pin.OUT)

def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    print(f"[WiFi] Connecting to '{WIFI_SSID}'...")

    attempts = 0
    while not wlan.isconnected() and attempts < 30:
        led.toggle()
        utime.sleep(0.5)
        print(".", end="")
        attempts += 1

    if wlan.isconnected():
        led.on()
        print("\n[WiFi] Connected! Pico W IP:", wlan.ifconfig()[0])
        return True
    else:
        led.off()
        print("\n[WiFi] Connection failed! Check credentials.")
        return False

# ==========================================
# 4. MAIN STANDALONE PROCESSING LOOP
# ==========================================
def run_standalone():
    if not connect_wifi():
        return

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    dest_addr = (ESP32_IP, UDP_PORT)
    print(f"[P2P] Streaming direct bionic commands to {ESP32_IP}:{UDP_PORT}...")

    window = []
    sequence_number = 0
    start_ms = utime.ticks_ms()
    samples_since_last_step = 0
    next_sample_time = utime.ticks_us()

    while True:
        now = utime.ticks_us()
        if utime.ticks_diff(now, next_sample_time) >= 0:
            next_sample_time = utime.ticks_add(next_sample_time, SAMPLE_INTERVAL_US)

            # Read raw 16-bit ADC (0 to 65535) and center to [-1.0, 1.0]
            raw_val = emg_adc.read_u16()
            norm_val = (raw_val - 32768) / 32768.0
            window.append(norm_val)
            samples_since_last_step += 1

            # Keep window size bounded
            if len(window) > WINDOW_SIZE:
                window.pop(0)

            # Process every STEP_SIZE samples (~31 Hz)
            if len(window) >= WINDOW_SIZE and samples_since_last_step >= STEP_SIZE:
                samples_since_last_step = 0

                # 1. Onboard Feature Extraction (RMS & MAV)
                sum_sq = 0.0
                sum_abs = 0.0
                for s in window:
                    sum_sq += s * s
                    sum_abs += abs(s)

                rms = math.sqrt(sum_sq / len(window))
                mav = sum_abs / len(window)

                # 2. Decision Logic
                if rms < RELAX_THRESHOLD:
                    cmd = CMD_RELAX
                    confidence = 0.95
                    led.off()
                elif rms >= GRASP_THRESHOLD:
                    cmd = CMD_GRASP
                    confidence = min(1.0, 0.70 + (rms - GRASP_THRESHOLD) * 1.5)
                    led.on()
                else:
                    cmd = CMD_NONE
                    confidence = 0.50
                    led.off()

                # 3. Pack 16-byte CommandPacket
                sequence_number += 1
                timestamp_ms = utime.ticks_diff(utime.ticks_ms(), start_ms) & 0xFFFFFFFF

                # Pack fields 0-13: version(1B), command(1B), seq(4B), ts(4B), conf(4B)
                payload_header = struct.pack('<BBIIf', 1, cmd, sequence_number, timestamp_ms, confidence)
                checksum = crc16(payload_header)
                full_packet = payload_header + struct.pack('<H', checksum)

                # 4. Transmit directly to ESP32
                try:
                    sock.sendto(full_packet, dest_addr)
                except Exception as e:
                    print("[P2P] Send error:", e)

if __name__ == "__main__":
    run_standalone()
