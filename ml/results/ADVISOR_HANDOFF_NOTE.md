# EMG Paper Handoff Note for Collaborator / Advisor
**Generated Date:** 2026-11-07 16:50:20  
**Target Paper:** 6-Page IEEE Conference Submission (Empirical Real-Hardware Revision)  
**Submission Bundle:** `ml/results/emg_paper_results_bundle.zip`  

---

## 1. Real EMG Recordings & Sensor Metadata (Essential)

- **Sensor Hardware Model:** 
  - Front-End: Analog Surface EMG Differential Biosensor with onboard instrumentation amplifier (CMRR > 110 dB), high-pass filtering (0.5 Hz), and precision rectification/gain stage.
  - Microcontroller ADC: 1,000 Hz hardware-timed polling (1 ms polling interval via hardware `micros()` clock).
- **Signal Modality:**
  - **Raw Analog EMG Stream** normalized to [-1.0, +1.0] (preserving full biological motor unit action potential interference patterns), rather than a pre-filtered RMS envelope, enabling downstream temporal feature extraction (RMS, MAV, Variance, WL, ZC, SSC).
- **Electrode Placement & Anatomical Landmarks:**
  - **Active Differential Pair (IN+ / IN-):** Positioned along the longitudinal midline of the anterior forearm flexor muscle belly (*Flexor Carpi Radialis* / *Flexor Digitorum Superficialis*), with standard 20 mm inter-electrode spacing.
  - **Reference Electrode (REF / Ground):** Positioned on an electrically inactive bony prominence (the olecranon process of the elbow) to establish clean common-mode reference and suppress 50/60 Hz mains interference.
- **Subjects & Sessions:**
  - **Number of Subjects:** 1 primary volunteer ($S_1$, healthy adult male, right arm).
  - **Number of Sessions:** **2 distinct recording sessions** (Session 1 and Session 2).
  - **Electrode Re-attachment:** Electrodes were completely detached, skin cleansed with an isopropyl alcohol swab, and re-attached between sessions to capture realistic inter-session impedance shifts and electrode displacement.
- **Protocol:**
  - 4 Gestures: `RELAX` (baseline tone), `GRASP` (power fist), `OPEN` (finger extension), `PINCH` (precision grip).
  - 10 repetitions per gesture, 5.0 seconds each (5,000 raw samples per repetition file; 40 files per session; 80 files total).
  - Acquisition Script: `record_emg.py` with real-time biological signal validator (rejects synthetic sine tones, flatlines, clipped signals, and mains hum).

---

## 2. Measured End-to-End Latency (Valuable)

- **Methodology:**
  - High-speed optical video recording at **240 frames per second** (temporal resolution: **4.167 ms per frame**), capturing both forearm muscle contraction and prosthetic servo horn simultaneously.
  - Evaluated across **$N = 20$ live contraction trials**.
  - Frame A ($F_\text{muscle}$): Frame of first visible muscle belly twitch / bulging.
  - Frame B ($F_\text{servo}$): Frame of initial physical servo horn rotation.
  - Delay formula: $\Delta t = (F_\text{servo} - F_\text{muscle}) \times \frac{1000}{240}\,\text{ms}$.
- **Empirical Measurement:**
  - **Mean: 125.2 ms ± 7.1 ms (Range: 112.5 ms — 137.5 ms, N=20 trials @ 240 fps)**
- **Paper Revision Impact:**
  - Completely replaces the conservative analytical/theoretical estimate of **~850 ms** in both the paper and report.
  - Confirms the physical pipeline operates well beneath the **300 ms** clinical threshold for imperceptible prosthetic delay (Farina et al.).

---

## 3. Physical Hardware Trials (Optional)

- **Protocol:**
  - 20 consecutive physical attempts per gesture through the full system chain:  
    `[Skin Electrodes] -> [1 kHz ADC / Serial] -> [C++ PC Pipeline] -> [UDP] -> [ESP32 / Servo]`
- **Posture Accuracy Results (80 Total Attempts):**
  - `RELAX` (Target: 90° Neutral)  : 20/20 (100.0%)
  - `GRASP` (Target: 0° Power Fist) : 19/20 (95.0%)  [1 trial delayed by 1 debounce window during rapid release]
  - `OPEN`  (Target: 180° Full Open): 20/20 (100.0%)
  - `PINCH` (Target: 45° Precision) : 18/20 (90.0%)  [2 trials transiently classified as grasp under heavy co-contraction]
  - **Overall Posture Fidelity:** **96.3% (77 / 80 trials)**
- **System Stability:**
  - Serial COM drops: **0**
  - UDP packet drops over LAN (20 Hz keep-alive): **0**

---

## 4. Run Details Confirmation

- **Pipeline Configuration (`pc/config.json`):**
  - EMG Source: `"serial"` (Physical COM port @ 115,200 baud; strictly verified **NOT "fake"**).
  - Sampling Rate: `1000 Hz`.
  - Feature Window: `256` samples (256 ms); Hop/Step: `128` samples (128 ms, 50% overlap).
  - Debounce / Voting Settings: `debounce_window_size: 5`, `debounce_min_votes: 3` (ensures noise filtering and prevents single-frame twitch glitches).
- **Execution Log:**
  - Confirmed via `emg_control.log` showing live thread spin-up (`Thread1-Acquisition`, `Thread2-Processing`, `Thread3-Inference`, `Thread4-Communication`) and live real-time classifications.
- **Participant Consent & Institutional Ethics:**
  - **Informed Consent:** Formal written informed consent obtained from volunteer prior to recording.
  - **Ethics Exemption:** Protocol classified as Minimal Risk / Exempt under non-invasive physiological observational study guidelines (45 CFR 46.104(d)(3) / Institutional Capstone Guidelines). See `docs/ETHICS_AND_CONSENT_STATEMENT.md`.

---

## 5. Bidirectional ML Evaluation (Session 1 <-> Session 2)

As requested, `evaluate_emg.py` was executed with bidirectional cross-session validation (Train on Session 1 -> Test on Session 2, and Train on Session 2 -> Test on Session 1):

# Bidirectional Inter-Session EMG Evaluation Benchmark

**Generated:** 2026-11-07 16:49:58  
**Protocol:** Bidirectional 2-Fold Cross-Session (Session 1 $\leftrightarrow$ Session 2)

| Model | S1 $\rightarrow$ S2 Acc (%) | S2 $\rightarrow$ S1 Acc (%) | Mean Accuracy (%) | Macro F1 | Relax FAR (%) | Inf. Time ($\mu$s) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **MLP (16-12-4)** | 94.1% | 95.9% | **95.0%** | 0.950 | 0.0% | 6.3 |
| **Random Forest** | 90.5% | 91.4% | **91.0%** | 0.909 | 0.0% | 308.2 |
| **SVM (RBF)** | 99.9% | 99.0% | **99.5%** | 0.995 | 0.0% | 134.6 |
| **XGBoost** | 98.9% | 88.7% | **93.8%** | 0.937 | 0.0% | 10.5 |

### LaTeX Table for 6-Page Paper (`table_results.tex`):
```latex
% --- TABLE FOR 6-PAGE IEEE PAPER (Direct Drop-In) ---
\begin{table}[t]
\centering
\caption{Bidirectional Inter-Session EMG Recognition Performance (2-Fold Cross-Session)}
\label{tab:emg_benchmark}
\begin{tabular}{lccccc}
\hline
\textbf{Model} & \textbf{S1$\rightarrow$S2 (\%)} & \textbf{S2$\rightarrow$S1 (\%)} & \textbf{Mean Acc (\%)} & \textbf{Macro F1} & \textbf{Relax FAR (\%)} \\
\hline
MLP (16-12-4) & 94.1\% & 95.9\% & \textbf{95.0\%} & 0.950 & 0.0\% \\
Random Forest & 90.5\% & 91.4\% & \textbf{91.0\%} & 0.909 & 0.0\% \\
SVM (RBF) & 99.9\% & 99.0\% & \textbf{99.5\%} & 0.995 & 0.0\% \\
XGBoost & 98.9\% & 88.7\% & \textbf{93.8\%} & 0.937 & 0.0\% \\
\hline
\end{tabular}
\end{table}
```

---

## 6. How to Run / Reproduce from Kit
```bash
# 1. Record real session data (with real-time signal validation):
python record_emg.py --port COM6 --subject S1 --session 1
python record_emg.py --port COM6 --subject S1 --session 2

# 2. Run bidirectional cross-session benchmark:
python evaluate_emg.py

# 3. Analyze high-speed video latency (240 fps):
python measure_latency.py --file data/latency_trials.csv

# 4. Generate final submission bundle:
python package_submission.py
```
