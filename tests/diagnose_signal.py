#!/usr/bin/env python3
"""
EMG Sensor Hardware Diagnostic Tool.
Live real-time inspection of raw ADC values from Raspberry Pi Pico W on COM6.
"""

import sys
import time
import serial
import numpy as np

def diagnose(port="COM6", baud=115200, duration_sec=15):
    print("=" * 65)
    print(f"  EMG SENSOR LIVE HARDWARE DIAGNOSTIC ({port})")
    print("=" * 65)
    print(f"Connecting to {port} @ {baud} baud...")

    try:
        ser = serial.Serial(port, baud, timeout=1.0)
    except Exception as e:
        print(f"\n[ERROR] Could not open {port}: {e}")
        print("Make sure 'emg_control.exe' and Thonny are STOPPED first!\n")
        return

    print("Connected! Streaming live readings for 15 seconds.")
    print("-> Try relaxing your arm for 3 seconds, then CLENCH YOUR FIST tightly!\n")
    print(f"{'Time':^8} | {'Raw ADC (0..65535)':^18} | {'Voltage (V)':^12} | {'Pk-Pk (Vpp)':^12} | {'Activity Meter':^20}")
    print("-" * 80)

    start_time = time.time()
    last_print = time.time()
    window = []

    try:
        while time.time() - start_time < duration_sec:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if not line:
                continue

            try:
                val = float(line)
            except ValueError:
                continue

            window.append(val)

            # Every 250ms, analyze the window
            now = time.time()
            if now - last_print >= 0.25 and len(window) >= 50:
                elapsed = now - start_time
                arr = np.array(window)
                raw_mean = np.mean(arr)
                raw_min = np.min(arr)
                raw_max = np.max(arr)
                raw_vpp = raw_max - raw_min

                # Pico 16-bit ADC: 0..65535 -> 0..3.3V
                volt_mean = (raw_mean / 65535.0) * 3.3
                volt_vpp  = (raw_vpp  / 65535.0) * 3.3

                # Visual meter (0.0 to 1.5 Vpp scale)
                bars = int(min(20, (volt_vpp / 1.0) * 20))
                meter = "[" + "#" * bars + " " * (20 - bars) + "]"

                state = "FLEX / ACTIVE" if volt_vpp > 0.15 else "RELAX / FLAT"
                print(f"{elapsed:6.1f}s | {raw_mean:7.0f} ({raw_min:5.0f}..{raw_max:5.0f}) | {volt_mean:6.3f} V    | {volt_vpp:6.3f} Vpp  | {meter} {state}")

                window.clear()
                last_print = now

    except KeyboardInterrupt:
        print("\nStopped by user.")
    finally:
        ser.close()

    print("\n" + "=" * 65)
    print("DIAGNOSTIC SUMMARY:")
    print("  * If 'Pk-Pk (Vpp)' stays < 0.05 V even when flexing:")
    print("    -> GP26 is reading flat/floating line. Check wiring to Pin 31.")
    print("    -> Check electrode pads: remove plastic film, place firmly on muscle.")
    print("    -> Turn the gain potentiometer clockwise on the EMG module.")
    print("  * If 'Pk-Pk (Vpp)' increases to > 0.20 V when flexing:")
    print("    -> Hardware is working! Calibrate model via Web Dashboard (press 'T').")
    print("=" * 65)

if __name__ == "__main__":
    port_arg = sys.argv[1] if len(sys.argv) > 1 else "COM6"
    diagnose(port_arg)
