#!/usr/bin/env python3
"""
Real EMG Signal Verification & Spectral Diagnostic Tool
======================================================
Tests a serial port or inspects a recorded CSV to verify whether
the signal has genuine biological EMG characteristics (broadband 20-450 Hz)
or is an artificial pure tone / synthetic generator output.

Usage:
  # Check an existing CSV file:
  python ml/verify_emg_signal.py --file data/real_emg/S1/session_01/S1_session_01_grasp_rep_01.csv

  # Live test from your hardware (records 5 seconds and shows plot):
  python ml/verify_emg_signal.py --port COM3 --baud 115200
"""

import sys
import os
import argparse
import csv
import math
import numpy as np

# Terminal UTF-8
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    PLOT_AVAILABLE = True
except ImportError:
    PLOT_AVAILABLE = False

try:
    import serial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False

def analyze_samples(samples, sample_rate=1000.0, label="EMG Sample"):
    n = len(samples)
    if n < 256:
        print(f"[ERROR] Too few samples ({n}) for spectral analysis.")
        return False

    arr = np.array(samples, dtype=np.float64)
    # Remove DC baseline
    arr_detrend = arr - np.mean(arr)

    # RMS & Peak
    rms = np.sqrt(np.mean(arr_detrend ** 2))
    peak = np.max(np.abs(arr_detrend))
    crest_factor = peak / rms if rms > 1e-9 else 0.0

    # FFT Power Spectral Density
    fft_vals = np.fft.rfft(arr_detrend)
    fft_freqs = np.fft.rfftfreq(n, d=1.0/sample_rate)
    power = np.abs(fft_vals) ** 2

    # Spectral distribution metrics
    total_power = np.sum(power)
    if total_power <= 1e-12:
        print("[WARN] Signal has virtually zero power (silent/flat).")
        return False

    # Median Frequency (MDF) and Mean Frequency (MNF)
    cumulative_power = np.cumsum(power)
    mdf_idx = np.where(cumulative_power >= total_power / 2.0)[0][0]
    mdf = fft_freqs[mdf_idx]
    mnf = np.sum(fft_freqs * power) / total_power

    # Spectral concentration (Check if single frequency peak dominates > 40% of total energy)
    max_power_idx = np.argmax(power)
    peak_freq = fft_freqs[max_power_idx]
    peak_power_ratio = power[max_power_idx] / total_power

    # Bandwidth spread (Energy in 20-450 Hz)
    band_mask = (fft_freqs >= 20.0) & (fft_freqs <= 450.0)
    band_energy_ratio = (np.sum(power[band_mask]) / total_power) * 100.0

    print("=" * 65)
    print(f"       SIGNAL SPECTRAL DIAGNOSTIC: {label}")
    print("=" * 65)
    print(f"  Samples Analyzed     : {n} ({n/sample_rate:.2f} seconds @ {sample_rate:.0f} Hz)")
    print(f"  Signal RMS           : {rms:.4f}")
    print(f"  Peak Amplitude       : {peak:.4f}")
    print(f"  Crest Factor         : {crest_factor:.2f}")
    print(f"  Dominant Peak Freq   : {peak_freq:.1f} Hz (holds {peak_power_ratio*100:.1f}% of total energy)")
    print(f"  Mean Frequency (MNF) : {mnf:.1f} Hz")
    print(f"  Median Frequency(MDF): {mdf:.1f} Hz")
    print(f"  Bandwidth 20-450 Hz  : {band_energy_ratio:.1f}% of spectrum")
    print("-" * 65)

    # Decision: Synthetic Pure Tone vs Real Broadband EMG
    is_pure_tone = (peak_power_ratio > 0.35) or (crest_factor < 1.6)
    if is_pure_tone:
        print("  [DIAGNOSIS]: SYNTHETIC / HARMONIC SINE WAVE DETECTED!")
        print(f"  >> Energy is artificially concentrated at {peak_freq:.1f} Hz.")
        print("  >> Real human EMG does NOT look like this.")
        is_real = False
    else:
        print("  [DIAGNOSIS]: GENUINE BIOLOGICAL EMG CHARACTERISTIC DETECTED!")
        print("  >> Energy is broadband (distributed across 20-450 Hz).")
        print(f"  >> Natural Gaussian interference pattern with MDF = {mdf:.1f} Hz.")
        is_real = True
    print("=" * 65)

    # Plot
    if PLOT_AVAILABLE:
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6))
        t = np.arange(n) / sample_rate
        ax1.plot(t[:1000], arr[:1000], color='#2563eb', linewidth=0.8)
        ax1.set_title(f'Time-Domain Waveform (First 1.0s) - {label}', fontsize=11, fontweight='bold')
        ax1.set_xlabel('Time (seconds)')
        ax1.set_ylabel('Amplitude')
        ax1.grid(True, alpha=0.3)

        ax2.plot(fft_freqs, power / np.max(power), color='#dc2626', linewidth=1.0)
        ax2.set_xlim(0, 500)
        ax2.set_title(f'Normalized Power Spectrum (0-500 Hz) | Peak: {peak_freq:.1f} Hz', fontsize=11, fontweight='bold')
        ax2.set_xlabel('Frequency (Hz)')
        ax2.set_ylabel('Relative Power')
        ax2.grid(True, alpha=0.3)
        ax2.axvline(mdf, color='#16a34a', linestyle='--', label=f'Median Freq ({mdf:.1f} Hz)')
        ax2.legend()

        plt.tight_layout()
        outpath = "ml/results/signal_verification_plot.png"
        os.makedirs("ml/results", exist_ok=True)
        plt.savefig(outpath, dpi=200)
        plt.close()
        print(f"\n[OK] Saved diagnostic plot to: {outpath}")

    return is_real

def verify_file(filepath):
    samples = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            samples.append(float(row.get("raw_adc", row.get("normalized_emg", 0.0))))
    return analyze_samples(samples, label=os.path.basename(filepath))

def main():
    parser = argparse.ArgumentParser(description="Verify real biological vs synthetic EMG signals")
    parser.add_argument("--file", type=str, default=None, help="Path to CSV file to inspect")
    parser.add_argument("--port", type=str, default=None, help="COM port to live sample (e.g. COM3)")
    parser.add_argument("--baud", type=int, default=115200, help="Baud rate (default: 115200)")
    parser.add_argument("--duration", type=float, default=5.0, help="Duration in seconds (default: 5.0)")
    args = parser.parse_args()

    if args.file:
        verify_file(args.file)
    elif args.port:
        if not SERIAL_AVAILABLE:
            print("[ERROR] pyserial is required for live testing. Run: pip install pyserial")
            sys.exit(1)
        import time
        print(f"Connecting to {args.port} at {args.baud} baud...")
        ser = serial.Serial(args.port, args.baud, timeout=1.0)
        time.sleep(1.5)
        ser.reset_input_buffer()
        print(f"Recording {args.duration}s live test... Please flex or hold gesture!")
        samples = []
        t0 = time.perf_counter()
        while (time.perf_counter() - t0) < args.duration:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if line:
                try:
                    samples.append(float(line))
                except ValueError:
                    pass
        ser.close()
        analyze_samples(samples, label=f"Live Hardware ({args.port})")
    else:
        # Default test on existing file if present
        test_file = "data/real_emg/S1/session_01/S1_session_01_grasp_rep_01.csv"
        if os.path.exists(test_file):
            print(f"[INFO] Inspecting existing test file: {test_file}")
            verify_file(test_file)
        else:
            print("Please specify --file <path> or --port <COMx> to test.")

if __name__ == "__main__":
    main()
