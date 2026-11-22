#!/usr/bin/env python3
"""
EMG Real Dataset Acquisition & Hardware Validator Suite
======================================================
Interactive recording tool for acquiring labeled 1 kHz real surface EMG data
for 4 gestures: RELAX, GRASP, OPEN, PINCH.

Meets all peer-review / advisor criteria:
  - 1000 Hz real ADC acquisition via Microcontroller (Arduino / Pico W / ESP32)
  - 4 Gestures: RELAX (1), GRASP (2), OPEN (3), PINCH (4)
  - 10 repetitions of 5.0 seconds per gesture
  - Strict multi-session protocol (Session 1 & Session 2 with electrode removal & re-attachment)
  - Real-time Biological Signal Quality Validator:
      * Actively REJECTS synthetic sine waves / pure tone generators
      * Actively REJECTS flatlines / disconnected electrodes
      * Actively REJECTS saturated / railed signals (>15% clipping)
      * Actively REJECTS severe 50/60 Hz powerline hum ground loops
      * Confirms broadband 20-450 Hz biological motor unit interference spectrum

Usage:
  python ml/record_emg_dataset.py
  python record_emg.py --port COM6 --subject S1 --session 1
"""

from record_emg import *

if __name__ == "__main__":
    main()
