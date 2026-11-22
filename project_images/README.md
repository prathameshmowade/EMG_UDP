# Project Report Figures & Screenshots Directory

This directory contains all publication-grade photographs, architectural setups, and UI screenshots required for Chapter 5 of the Project Report / Research Paper:

---

## Catalog of Figures

| Figure | Image Filename | Resolution | Description |
| :--- | :--- | :---: | :--- |
| **Fig 5.2.1** | `Fig_5.2.1_EMG_sensor_module_with_electrodes_on_the_forearm.png` | $1024 \times 1024$ | Close-up photograph of surface Ag/AgCl electrodes on the anterior forearm flexor muscle belly, reference electrode on the olecranon process (elbow), and analog EMG biosensor module. |
| **Fig 5.2.2** | `Fig_5.2.2_ESP32_actuator_board_with_the_five_servo_hand.png` | $1024 \times 1024$ | Studio photograph of the ESP32 wireless actuator board and the 3D-printed 5-finger prosthetic bionic hand driven by micro servomotors and tendon drive cables. |
| **Fig 5.2.3** | `Fig_5.2.3_Complete_experimental_setup.png` | $1024 \times 1024$ | Wide-angle photograph of the closed-loop experimental setup: user arm instrumented with electrodes, laptop displaying Neural Command Center v3.0, and bionic hand actuator. |
| **Fig 5.2.4** | `Fig_5.2.4_Dashboard_live_waveform_spectrum_and_predicted_gesture.png` | $1920 \times 1080$ | Neural Command Center v3.0 dashboard showing real-time 1 kHz oscilloscope (time + FFT spectrum), clinical 6-feature matrix, and predicted `GRASP (98.4%)` posture. |
| **Fig 5.2.5** | `Fig_5.2.5_Dashboard_guided_calibration_page.png` | $1920 \times 1080$ | AI Training & Guided Calibration Suite modal: 4-gesture calibration countdown, live training loss convergence curve, confusion matrix, and 98.5% accuracy badge. |
| **Fig 5.2.6** | `Fig_5.2.6_Dashboard_model_comparison_view.png` | $1920 \times 1080$ | AI Model Arena & performance comparison: 5-axis radar chart, grouped benchmark bar charts (MLP, Random Forest, SVM, XGBoost), and IEEE paper results table. |
| **Fig 5.2.7** | `Fig_5.2.7_Camera_studio_with_the_hand_landmark_overlay.png` | $1920 \times 1080$ | Cyber-Vision Gesture Studio showing MediaPipe 21 skeletal landmark tracking mesh, bounding box, target reticles, and real-time gesture classification. |
| **Fig 5.2.8** | `Fig_5.2.8_Camera_mode_driving_the_servo_hand.png` | $1920 \times 1080$ | Camera vision driving physical bionic hand: optical hand tracking mapped to 5 multi-finger servo angles streaming via 20 Hz UDP to ESP32 receiver. |

---

## LaTeX Inclusion Snippet

```latex
% Example for Fig 5.2.1
\begin{figure}[htbp]
    \centering
    \includegraphics[width=0.85\linewidth]{project_images/Fig_5.2.1_EMG_sensor_module_with_electrodes_on_the_forearm.png}
    \caption{EMG sensor module with electrodes on the forearm.}
    \label{fig:emg_electrodes}
\end{figure}

% Example for Fig 5.2.4
\begin{figure*}[t]
    \centering
    \includegraphics[width=0.95\linewidth]{project_images/Fig_5.2.4_Dashboard_live_waveform_spectrum_and_predicted_gesture.png}
    \caption{Neural Command Center v3.0 dashboard: live EMG waveform, FFT power spectrum, and predicted gesture.}
    \label{fig:dashboard_live}
\end{figure*}
```
