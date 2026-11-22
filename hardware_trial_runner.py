#!/usr/bin/env python3
"""
EMG End-to-End Hardware Trial Runner
====================================
Tracks 20 physical attempts per gesture through the full system chain:
  [EMG Sensor] -> [1 kHz ADC / Serial] -> [C++ PC Pipeline] -> [UDP] -> [ESP32 / Servo]
"""
from ml.hardware_trial_runner import *

if __name__ == "__main__":
    main()

