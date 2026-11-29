/**
 * MyoSense AI — Real-Time EMG & Camera Gesture Telemetry Client
 * Features:
 * - Real-time Webcam + MediaPipe 21-Landmark Hand Tracking & Rendering
 * - Rotation-Invariant Gesture Recognition with Multi-Frame Stability & Debounce
 * - 60 FPS Multi-Mode Oscilloscope (Time-Domain, Genuine FFT PSD Spectrum, Dual View)
 * - Separated EMG Amplitude, FFT Frequency (with Reliability Gate), Sampling Rate & Stats
 * - Configurable Multi-Modal Fusion Engine (Camera-Only, EMG-Only, Combined)
 * - Emergency STOP, Confidence Gating, Lost-Tracking Timeout & Safe Startup State
 * - Preserved: Deep MLP Softmax Visualizer, Articulated Bionic Hand, Calibration, CSV, Audio
 */

(() => {
    'use strict';

    // ============================================================
    // Existing DOM Elements (Preserved)
    // ============================================================
    const canvas = document.getElementById('emg-canvas');
    const ctx = canvas.getContext('2d');
    const wsDot = document.getElementById('ws-dot');
    const wsStatusText = document.getElementById('ws-status-text');
    const txDot = document.getElementById('tx-dot');
    const txStatusText = document.getElementById('tx-status-text');
    const rxDot = document.getElementById('rx-dot');
    const rxStatusText = document.getElementById('rx-status-text');
    const watchdogBadge = document.getElementById('watchdog-badge');
    const watchdogDot = document.getElementById('watchdog-dot');
    const watchdogText = document.getElementById('watchdog-text');
    const sessionClock = document.getElementById('session-clock');

    // Hardware Topology Panel elements
    const deckOverallStatus = document.getElementById('deck-overall-status');
    const deckPortsSummary = document.getElementById('deck-ports-summary');
    const btnScanPorts = document.getElementById('btn-scan-ports');

    const txCardDevice = document.getElementById('tx-card-device');
    const txCardPill = document.getElementById('tx-card-pill');
    const txCardDot = document.getElementById('tx-card-dot');
    const txCardStatus = document.getElementById('tx-card-status');
    const txCardSensor = document.getElementById('tx-card-sensor');
    const txCardInterface = document.getElementById('tx-card-interface');
    const txCardSampling = document.getElementById('tx-card-sampling');
    const txCardHealth = document.getElementById('tx-card-health');

    const coreCardLatency = document.getElementById('core-card-latency');

    const rxCardDevice = document.getElementById('rx-card-device');
    const rxCardPill = document.getElementById('rx-card-pill');
    const rxCardDot = document.getElementById('rx-card-dot');
    const rxCardStatus = document.getElementById('rx-card-status');
    const rxCardMotor = document.getElementById('rx-card-motor');
    const rxCardInterface = document.getElementById('rx-card-interface');
    const rxCardPwm = document.getElementById('rx-card-pwm');
    const rxCardWatchdog = document.getElementById('rx-card-watchdog');

    const gestureBadge = document.getElementById('gesture-badge');
    const gestureName = document.getElementById('gesture-name');
    const gestureIcon = document.getElementById('gesture-icon');
    const gestureSafePill = document.getElementById('gesture-safe-pill');
    const confPct = document.getElementById('conf-pct');
    const confFill = document.getElementById('conf-fill');
    const streamTag = document.getElementById('stream-tag');

    // Softmax elements
    const smItems = {
        RELAX: { el: document.getElementById('sm-item-relax'), val: document.getElementById('sm-val-relax'), fill: document.getElementById('sm-fill-relax') },
        GRASP: { el: document.getElementById('sm-item-grasp'), val: document.getElementById('sm-val-grasp'), fill: document.getElementById('sm-fill-grasp') },
        OPEN:  { el: document.getElementById('sm-item-open'),  val: document.getElementById('sm-val-open'),  fill: document.getElementById('sm-fill-open') },
        CLOSE: { el: document.getElementById('sm-item-close'), val: document.getElementById('sm-val-close'), fill: document.getElementById('sm-fill-close') }
    };

    const servoAngleDisplay = document.getElementById('servo-angle-display');
    const gaugeNeedle = document.getElementById('gauge-needle');
    const gaugeActiveArc = document.getElementById('gauge-active-arc');
    const bionicHand = document.getElementById('bionic-hand');
    const handStateText = document.getElementById('hand-state-text');

    const statPackets = document.getElementById('stat-packets');
    const statRate = document.getElementById('stat-rate');
    const statSeq = document.getElementById('stat-seq');
    const statCrc = document.getElementById('stat-crc');
    const statLatency = document.getElementById('stat-latency');
    const statInference = document.getElementById('stat-inference');
    const statWatchdog = document.getElementById('stat-watchdog');

    const hudPeakV = document.getElementById('hud-peak-v');
    const hudMdf = document.getElementById('hud-mdf');
    const legendSpec = document.getElementById('legend-spec');
    const btnPause = document.getElementById('btn-pause-scope');

    // Tabs
    const tabTime = document.getElementById('tab-time');
    const tabSpectrum = document.getElementById('tab-spectrum');
    const tabDual = document.getElementById('tab-dual');

    // Modals & Action buttons
    const btnOpenTrain = document.getElementById('btn-open-train');
    const modalTrain = document.getElementById('modal-train');
    const btnCloseModal = document.getElementById('btn-close-modal');
    const btnCloseModalDone = document.getElementById('btn-close-modal-done');
    const btnCopyTrainCmd = document.getElementById('btn-copy-train-cmd');
    const trainCmdText = document.getElementById('train-cmd-text');

    // In-Browser Live Calibration Elements
    const btnStartCalib = document.getElementById('btn-start-calibration');
    const calibPanel = document.getElementById('calib-panel');
    const calibPhasePill = document.getElementById('calib-phase-pill');
    const calibStatePill = document.getElementById('calib-state-pill');
    const calibCountNumber = document.getElementById('calib-count-number');
    const calibCountLabel = document.getElementById('calib-count-label');
    const calibGestureIcon = document.getElementById('calib-gesture-icon');
    const calibGestureTitle = document.getElementById('calib-gesture-title');
    const calibGestureDesc = document.getElementById('calib-gesture-desc');
    const calibProgressPhase = document.getElementById('calib-progress-phase');
    const calibProgressPct = document.getElementById('calib-progress-pct');
    const calibProgressFill = document.getElementById('calib-progress-fill');
    const calibCompletePanel = document.getElementById('calib-complete-panel');
    const calibCompleteMsg = document.getElementById('calib-complete-msg');
    const calibAccBadge = document.getElementById('calib-acc-badge');
    const calibConfusionGrid = document.getElementById('calib-confusion-grid');

    const btnExportCsv = document.getElementById('btn-export-csv');
    const btnToggleScanlines = document.getElementById('btn-toggle-scanlines');
    const screenScanlines = document.getElementById('screen-scanlines');
    const btnToggleAudio = document.getElementById('btn-toggle-audio');
    const audioIcon = document.getElementById('audio-icon');

    // Feature element map
    const featuresMap = {
        rms:      { val: document.getElementById('feat-rms'), bar: document.getElementById('meter-rms'), max: 1.0 },
        mav:      { val: document.getElementById('feat-mav'), bar: document.getElementById('meter-mav'), max: 0.8 },
        variance: { val: document.getElementById('feat-var'), bar: document.getElementById('meter-var'), max: 0.25 },
        wl:       { val: document.getElementById('feat-wl'),  bar: document.getElementById('meter-wl'),  max: 15.0 },
        zc:       { val: document.getElementById('feat-zc'),  bar: document.getElementById('meter-zc'),  max: 40 },
        ssc:      { val: document.getElementById('feat-ssc'), bar: document.getElementById('meter-ssc'), max: 40 }
    };

    // ============================================================
    // New Camera, Enhanced EMG, Fusion, Safety & Status DOM Elements
    // ============================================================
    const btnEmergencyStop = document.getElementById('btn-emergency-stop');
    const emergencyStatusPill = document.getElementById('emergency-status-pill');
    const emergencyStatusDot = document.getElementById('emergency-status-dot');
    const emergencyStatusText = document.getElementById('emergency-status-text');

    const modeButtons = document.querySelectorAll('.mode-btn');
    const fusionModeBadge = document.getElementById('fusion-mode-badge');
    const connTxCore = document.getElementById('conn-tx-core');
    const connCoreRx = document.getElementById('conn-core-rx');

    // Camera Panel
    const cameraPanel = document.getElementById('camera-panel');
    const cameraVideo = document.getElementById('camera-video');
    const cameraCanvas = document.getElementById('camera-canvas');
    const btnStartCamera = document.getElementById('btn-start-camera');
    const btnStopCamera = document.getElementById('btn-stop-camera');
    const cameraStatusOverlay = document.getElementById('camera-status-overlay');
    const cameraStatusDot = document.getElementById('camera-status-dot');
    const cameraStatusText = document.getElementById('camera-status-text');
    const cameraGestureIcon = document.getElementById('camera-gesture-icon');
    const cameraGestureName = document.getElementById('camera-gesture-name');
    const cameraGestureCmdHint = document.getElementById('camera-gesture-cmd-hint');
    const cameraGatePill = document.getElementById('camera-gate-pill');
    const cameraConfidenceVal = document.getElementById('camera-confidence-val');
    const cameraConfidenceFill = document.getElementById('camera-confidence-fill');
    const cameraThresholdMarker = document.getElementById('camera-threshold-marker');
    const cameraGateLabel = document.getElementById('camera-gate-label');
    const cameraHandDetected = document.getElementById('camera-hand-detected');
    const cameraFpsEl = document.getElementById('camera-fps');
    const cameraHudHandedness = document.getElementById('camera-hud-handedness');
    const cameraStabilityBadge = document.getElementById('camera-stability-badge');

    // Enhanced EMG Panel
    const emgPanel = document.getElementById('emg-panel');
    const emgWaveformCaption = document.getElementById('emg-waveform-caption');
    const emgLiveAmplitude = document.getElementById('emg-live-amplitude');
    const emgPeakAmplitude = document.getElementById('emg-peak-amplitude');
    const emgDominantFreq = document.getElementById('emg-dominant-freq');
    const emgFreqMethod = document.getElementById('emg-freq-method');
    const emgSamplingRate = document.getElementById('emg-sampling-rate');
    const emgTargetRate = document.getElementById('emg-target-rate');
    const emgMuscleDot = document.getElementById('emg-muscle-status-dot');
    const emgMuscleText = document.getElementById('emg-muscle-status-text');
    const emgActivationThreshLabel = document.getElementById('emg-activation-thresh-label');
    const emgSignalIntensityPct = document.getElementById('emg-signal-intensity-pct');
    const emgSignalIntensityFill = document.getElementById('emg-signal-intensity-fill');
    const emgMinVal = document.getElementById('emg-min-val');
    const emgMaxVal = document.getElementById('emg-max-val');
    const emgAvgVal = document.getElementById('emg-avg-val');
    const emgSourceLabel = document.getElementById('emg-source-label');
    const emgMedianFreqVal = document.getElementById('emg-median-freq-val');
    const btnResetEmgStats = document.getElementById('btn-reset-emg-stats');

    // Command & Fusion Panel
    const cmdCameraGestureIcon = document.getElementById('cmd-camera-gesture-icon');
    const cmdCameraGestureText = document.getElementById('cmd-camera-gesture-text');
    const cmdCameraMeta = document.getElementById('cmd-camera-meta');
    const cmdEmgStatusIcon = document.getElementById('cmd-emg-status-icon');
    const cmdEmgStatusText = document.getElementById('cmd-emg-status-text');
    const cmdEmgMeta = document.getElementById('cmd-emg-meta');
    const cmdFusionBadge = document.getElementById('cmd-fusion-badge');
    const cmdFinalIcon = document.getElementById('cmd-final-icon');
    const cmdFinalCommand = document.getElementById('cmd-final-command');
    const cmdFinalSource = document.getElementById('cmd-final-source');
    const cmdExecutionDot = document.getElementById('cmd-execution-dot');
    const cmdExecutionText = document.getElementById('cmd-execution-text');
    const cmdBlockedReason = document.getElementById('cmd-blocked-reason');

    const fusionPolicySelect = document.getElementById('fusion-policy-select');
    const sliderEmgThresh = document.getElementById('slider-emg-thresh');
    const valEmgThresh = document.getElementById('val-emg-thresh');
    const sliderCamConf = document.getElementById('slider-cam-conf');
    const valCamConf = document.getElementById('val-cam-conf');
    const sliderHoldFrames = document.getElementById('slider-hold-frames');
    const valHoldFrames = document.getElementById('val-hold-frames');
    const sliderTrackTimeout = document.getElementById('slider-track-timeout');
    const valTrackTimeout = document.getElementById('val-track-timeout');
    const inputEsp32Ip = document.getElementById('input-esp32-ip');
    const inputEsp32Port = document.getElementById('input-esp32-port');
    const btnApplyTarget = document.getElementById('btn-apply-target');
    const cmdTxCounter = document.getElementById('cmd-tx-counter');

    // System Status Panel
    const sysEsp32Dot = document.getElementById('sys-esp32-dot');
    const sysEsp32Text = document.getElementById('sys-esp32-text');
    const sysEsp32Sub = document.getElementById('sys-esp32-sub');
    const sysEmgDot = document.getElementById('sys-emg-dot');
    const sysEmgText = document.getElementById('sys-emg-text');
    const sysEmgSub = document.getElementById('sys-emg-sub');
    const sysCameraDot = document.getElementById('sys-camera-dot');
    const sysCameraText = document.getElementById('sys-camera-text');
    const sysCameraSub = document.getElementById('sys-camera-sub');
    const sysDataDot = document.getElementById('sys-data-dot');
    const sysDataText = document.getElementById('sys-data-text');
    const sysDataSub = document.getElementById('sys-data-sub');
    const sysModeDot = document.getElementById('sys-mode-dot');
    const sysModeText = document.getElementById('sys-mode-text');
    const sysModeSub = document.getElementById('sys-mode-sub');

    // ============================================================
    // Constants, Vector Icons & Shared State
    // ============================================================
    const ICON_SVGS = {
        OPEN: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M18 11V6a2 2 0 0 0-2-2 2 2 0 0 0-2 2"/><path d="M14 10V4a2 2 0 0 0-2-2 2 2 0 0 0-2 2v6"/><path d="M10 10.5V6a2 2 0 0 0-2-2 2 2 0 0 0-2 2v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.8 0-4.5-.86-5.99-2.34l-3.6-3.6a2 2 0 0 1 2.83-2.82L7 15"/></svg>',
        GRASP: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="6" y="7" width="12" height="11" rx="4"/><path d="M9 7V5a1 1 0 0 1 2 0v2"/><path d="M12 7V5a1 1 0 0 1 2 0v2"/><path d="M15 7V6a1 1 0 0 1 2 0v2"/><path d="M6 12h8"/></svg>',
        CLOSE: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12h8"/><path d="M12 8v8"/></svg>',
        RELAX: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M8 12h8"/></svg>',
        POINTING: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12"/><polyline points="8 7 12 3 16 7"/><rect x="7" y="15" width="10" height="6" rx="2"/></svg>',
        PEACE: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 12L7 4"/><path d="M15 12l2-8"/><rect x="7" y="12" width="10" height="8" rx="3"/></svg>',
        THUMBS_UP: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/></svg>',
        NONE: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><line x1="9" y1="9" x2="15" y2="15"/><line x1="15" y1="9" x2="9" y2="15"/></svg>',
        UNRECOGNIZED: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
        ESTOP: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2"/><rect x="9" y="9" width="6" height="6"/></svg>',
        VOL_ON: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>',
        VOL_OFF: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><line x1="23" y1="9" x2="17" y2="15"/><line x1="17" y1="9" x2="23" y2="15"/></svg>'
    };

    const GESTURE_CONFIG = {
        0: { name: 'NONE',  icon: ICON_SVGS.NONE,  desc: 'Safe State / Motor Neutral (90°)', cls: 'gesture-NONE' },
        1: { name: 'RELAX', icon: ICON_SVGS.RELAX, desc: 'Resting Muscle / Neutral (90°)',   cls: 'gesture-RELAX' },
        2: { name: 'GRASP', icon: ICON_SVGS.GRASP, desc: 'Closed Power Grip (0°)',          cls: 'gesture-GRASP' },
        3: { name: 'OPEN',  icon: ICON_SVGS.OPEN,  desc: 'Full Hand Open (180°)',           cls: 'gesture-OPEN' },
        4: { name: 'CLOSE', icon: ICON_SVGS.CLOSE, desc: 'Precision Pinch Grip (0°)',       cls: 'gesture-CLOSE' }
    };

    const CAMERA_GESTURES = {
        OPEN_HAND:    { icon: ICON_SVGS.OPEN,         cmdId: 3, cmdName: 'OPEN',  label: 'OPEN HAND',    hint: 'Mapped Action: OPEN (180°)' },
        FIST:         { icon: ICON_SVGS.GRASP,        cmdId: 2, cmdName: 'GRASP', label: 'CLOSED FIST',  hint: 'Mapped Action: GRASP (0°)' },
        PINCH:        { icon: ICON_SVGS.CLOSE,        cmdId: 4, cmdName: 'CLOSE', label: 'PINCH',        hint: 'Mapped Action: CLOSE / Pinch (0°)' },
        POINTING:     { icon: ICON_SVGS.POINTING,     cmdId: 4, cmdName: 'CLOSE', label: 'POINTING',     hint: 'Mapped Action: CLOSE / Point (0°)' },
        PEACE:        { icon: ICON_SVGS.PEACE,        cmdId: 1, cmdName: 'RELAX', label: 'PEACE SIGN',   hint: 'Mapped Action: RELAX (90°)' },
        THUMBS_UP:    { icon: ICON_SVGS.THUMBS_UP,    cmdId: 1, cmdName: 'RELAX', label: 'THUMBS UP',    hint: 'Mapped Action: RELAX (90°)' },
        OK_SIGN:      { icon: ICON_SVGS.RELAX,        cmdId: 1, cmdName: 'RELAX', label: 'OK SIGN',      hint: 'Mapped Action: RELAX (90°)' },
        UNRECOGNIZED: { icon: ICON_SVGS.UNRECOGNIZED, cmdId: 0, cmdName: 'NONE',  label: 'UNRECOGNIZED', hint: 'Blocked: Unrecognized gesture (Safe 90°)' },
        NO_HAND:      { icon: ICON_SVGS.NONE,         cmdId: 0, cmdName: 'NONE',  label: 'NO HAND',      hint: 'Mapped Action: NONE (Safe Neutral)' }
    };

    // Oscilloscope Buffers
    const MAX_BUFFER = 600;
    const rawBuffer = new Float32Array(MAX_BUFFER);
    const filteredBuffer = new Float32Array(MAX_BUFFER);
    let spectrumData = new Float32Array(16);
    const fftPeakHold = new Float32Array(16);
    let bufferIndex = 0;
    let isPaused = false;
    let scopeMode = 'time';
    let currentAngle = 90;
    let targetAngle = 90;
    let currentPoseCmdId = 0;
    let currentSampleRateHz = 500;
    let ws = null;
    let audioEnabled = false;
    let audioCtx = null;
    let sonificationOsc = null;
    let sonificationGain = null;
    let lastCmd = 0;
    let lastFusionBadgeKey = '';
    let cmdChangePulseTimer = null;
    let peakV = 0.0;
    const sessionStartTime = Date.now();

    // Camera & Vision State
    let cameraStream = null;
    let cameraActive = false;
    let cameraStateLabel = 'INACTIVE';
    let cameraErrorMsg = null;
    let mediapipeHands = null;
    let isProcessingFrame = false;
    let cameraAnimFrameId = null;
    let lastHandSeenTime = 0;
    let lastCommittedGesture = 'NO_HAND';
    let lastCommittedTime = 0;
    let cameraGestureConfidence = 0;
    let lastHandednessLabel = '—';
    let gestureStabilityBuffer = [];
    let gestureConfBuffer = [];
    let smoothedLandmarks = null;
    let lastSmoothTimestampMs = 0;
    let lastClassificationDetails = null;
    let cameraFpsCounter = 0;
    let cameraFpsTimestamp = Date.now();
    let cameraProcessingFps = 0;
    let lastWsCameraSendTime = 0;
    let lastWsSentGesture = 'NO_HAND';

    // Fusion & Safety State
    let fusionMode = 'combined';
    let emergencyStop = false;
    let targetIpEdited = false;
    const fusionConfig = {
        policy: 'emg_gate_camera',
        emg_activation_threshold: 0.10,
        camera_min_confidence: 0.65,
        emg_min_confidence: 0.60,
        camera_weight: 0.50,
        camera_tracking_timeout_ms: 1500,
        gesture_hold_frames: 8,
        gesture_debounce_ms: 400
    };

    // History for CSV Export
    const telemetryHistory = [];
    const MAX_CSV_HISTORY = 1000;

    // ============================================================
    // Oscilloscope Canvas Setup & 60 FPS Render Loop
    // ============================================================
    function resizeCanvas() {
        const rect = canvas.parentElement.getBoundingClientRect();
        const dpr = window.devicePixelRatio || 1;
        canvas.width = Math.max(1, Math.floor(rect.width * dpr));
        canvas.height = Math.max(1, Math.floor(rect.height * dpr));
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    window.addEventListener('resize', resizeCanvas);
    resizeCanvas();

    function ensureAudioContext() {
        if (!audioCtx) {
            const AudioContextClass = window.AudioContext || window.webkitAudioContext;
            if (AudioContextClass) audioCtx = new AudioContextClass();
        }
        if (audioCtx && audioCtx.state === 'suspended') {
            audioCtx.resume();
        }
        return audioCtx;
    }

    function playBeep(freq = 440, duration = 0.05, type = 'sine') {
        if (!audioEnabled) return;
        try {
            const actx = ensureAudioContext();
            if (!actx) return;
            const osc = actx.createOscillator();
            const gain = actx.createGain();
            osc.type = type;
            osc.frequency.setValueAtTime(freq, actx.currentTime);
            gain.gain.setValueAtTime(0.07, actx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.0001, actx.currentTime + duration);
            osc.connect(gain);
            gain.connect(actx.destination);
            osc.start();
            osc.stop(actx.currentTime + duration);
        } catch (e) {
            // AudioContext policy
        }
    }

    function updateAudioSonification(rms) {
        if (!audioEnabled) {
            if (sonificationOsc) {
                try {
                    sonificationGain.gain.setValueAtTime(0, audioCtx.currentTime);
                    sonificationOsc.stop();
                    sonificationOsc.disconnect();
                } catch (e) {}
                sonificationOsc = null;
            }
            return;
        }
        try {
            const actx = ensureAudioContext();
            if (!actx) return;
            if (!sonificationOsc) {
                sonificationOsc = actx.createOscillator();
                sonificationGain = actx.createGain();
                sonificationOsc.type = 'triangle';
                sonificationGain.gain.setValueAtTime(0.0001, actx.currentTime);
                sonificationOsc.connect(sonificationGain);
                sonificationGain.connect(actx.destination);
                sonificationOsc.start();
            }
            const clampedRms = Math.min(1.0, Math.max(0.0, rms));
            const targetFreq = 140 + clampedRms * 520;
            const targetVol = clampedRms > 0.08 ? Math.min(0.04, clampedRms * 0.05) : 0.0001;
            sonificationOsc.frequency.setTargetAtTime(targetFreq, actx.currentTime, 0.04);
            sonificationGain.gain.setTargetAtTime(targetVol, actx.currentTime, 0.04);
        } catch (e) {}
    }

    // Session Clock Timer
    setInterval(() => {
        const elapsed = Math.floor((Date.now() - sessionStartTime) / 1000);
        const hrs = String(Math.floor(elapsed / 3600)).padStart(2, '0');
        const mins = String(Math.floor((elapsed % 3600) / 60)).padStart(2, '0');
        const secs = String(elapsed % 60).padStart(2, '0');
        sessionClock.textContent = `${hrs}:${mins}:${secs}`;
    }, 1000);

    function drawTimeDomain(xStart, yStart, w, h) {
        const midY = yStart + h / 2;

        ctx.strokeStyle = 'rgba(148, 163, 184, 0.22)';
        ctx.lineWidth = 1;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.moveTo(xStart, midY);
        ctx.lineTo(xStart + w, midY);
        ctx.stroke();
        ctx.setLineDash([]);

        const step = w / MAX_BUFFER;
        const scale = h * 0.42;

        // Soft emerald clinical fill beneath filtered waveform
        ctx.beginPath();
        for (let i = 0; i < MAX_BUFFER; i++) {
            const idx = (bufferIndex + i) % MAX_BUFFER;
            const x = xStart + (i * step);
            const y = midY - (filteredBuffer[idx] * scale);
            if (i === 0) ctx.moveTo(x, midY);
            ctx.lineTo(x, y);
        }
        ctx.lineTo(xStart + (MAX_BUFFER - 1) * step, midY);
        ctx.closePath();
        ctx.fillStyle = 'rgba(16, 185, 129, 0.09)';
        ctx.fill();

        // Raw Signal
        ctx.strokeStyle = 'rgba(56, 189, 248, 0.78)';
        ctx.lineWidth = 1.1;
        ctx.beginPath();
        let lastRawX = xStart;
        let lastRawY = midY;
        for (let i = 0; i < MAX_BUFFER; i++) {
            const idx = (bufferIndex + i) % MAX_BUFFER;
            const x = xStart + (i * step);
            const y = midY - (rawBuffer[idx] * scale);
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
            lastRawX = x;
            lastRawY = y;
        }
        ctx.stroke();

        // Filtered Signal
        ctx.strokeStyle = '#10B981';
        ctx.lineWidth = 2.0;
        ctx.beginPath();
        let lastFiltX = xStart;
        let lastFiltY = midY;
        for (let i = 0; i < MAX_BUFFER; i++) {
            const idx = (bufferIndex + i) % MAX_BUFFER;
            const x = xStart + (i * step);
            const y = midY - (filteredBuffer[idx] * scale);
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
            lastFiltX = x;
            lastFiltY = y;
        }
        ctx.stroke();

        // Live Phosphor Sweep Cursor Dots
        ctx.beginPath();
        ctx.arc(lastRawX, lastRawY, 2.2, 0, Math.PI * 2);
        ctx.fillStyle = '#38BDF8';
        ctx.fill();

        ctx.beginPath();
        ctx.arc(lastFiltX, lastFiltY, 5.5, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(16, 185, 129, 0.25)';
        ctx.fill();

        ctx.beginPath();
        ctx.arc(lastFiltX, lastFiltY, 2.8, 0, Math.PI * 2);
        ctx.fillStyle = '#6EE7B7';
        ctx.fill();
    }

    function drawSpectrum(xStart, yStart, w, h) {
        const numBars = spectrumData.length;
        const barWidth = (w / numBars) * 0.72;
        const barGap = (w / numBars) * 0.28;
        const upperHz = Math.min(450, Math.max(60, Math.round(currentSampleRateHz * 0.48)));

        const grad = ctx.createLinearGradient(0, yStart + h, 0, yStart);
        grad.addColorStop(0, '#0284C7');
        grad.addColorStop(1, '#38BDF8');

        for (let i = 0; i < numBars; i++) {
            const pwr = spectrumData[i] || 0.0;
            if (pwr >= fftPeakHold[i]) {
                fftPeakHold[i] = pwr;
            } else {
                fftPeakHold[i] = Math.max(pwr, fftPeakHold[i] * 0.986 - 0.0015);
            }

            const usableH = h - 28;
            const barH = Math.max(2, pwr * usableH);
            const peakH = Math.max(2, fftPeakHold[i] * usableH);
            const x = xStart + i * (barWidth + barGap) + 8;
            const y = (yStart + h) - barH - 16;
            const peakY = (yStart + h) - peakH - 16;

            ctx.fillStyle = grad;
            ctx.fillRect(x, y, barWidth, barH);

            // Animated peak-hold float cap
            ctx.fillStyle = fftPeakHold[i] > 0.06 ? '#E0F2FE' : 'rgba(148, 163, 184, 0.45)';
            ctx.fillRect(x, peakY - 3, barWidth, 2);

            if (i % 4 === 0 || i === numBars - 1) {
                const freq = Math.round(20 + (i / Math.max(1, numBars - 1)) * (upperHz - 20));
                ctx.fillStyle = '#94A3B8';
                ctx.font = '9px JetBrains Mono';
                ctx.fillText(`${freq}Hz`, x, yStart + h - 3);
            }
        }
    }

    function applyBionicHandPose(roundedAngle) {
        if (!bionicHand) return;
        bionicHand.classList.remove(
            'hand-grip-closed', 'hand-grip-open',
            'hand-pose-open', 'hand-pose-fist', 'hand-pose-pinch',
            'hand-pose-point', 'hand-pose-peace', 'hand-pose-thumbsup',
            'hand-pose-relax', 'hand-pose-estop'
        );

        if (emergencyStop) {
            bionicHand.classList.add('hand-pose-estop');
            if (handStateText) handStateText.textContent = `E-STOP LOCKED SAFE (${roundedAngle}°)`;
            return;
        }

        const camPose = (cameraActive && cameraStateLabel === 'TRACKING') ? lastCommittedGesture : 'NO_HAND';
        if (camPose === 'PINCH' && (currentPoseCmdId === 4 || roundedAngle <= 25)) {
            bionicHand.classList.add('hand-grip-closed', 'hand-pose-pinch');
            if (handStateText) handStateText.textContent = `Precision Pinch Grip (${roundedAngle}°)`;
        } else if (camPose === 'POINTING' && (currentPoseCmdId === 4 || roundedAngle <= 25)) {
            bionicHand.classList.add('hand-grip-closed', 'hand-pose-point');
            if (handStateText) handStateText.textContent = `Index Point Posture (${roundedAngle}°)`;
        } else if (camPose === 'PEACE' && currentPoseCmdId === 1) {
            bionicHand.classList.add('hand-pose-peace');
            if (handStateText) handStateText.textContent = `Neutral Peace Cue (${roundedAngle}°)`;
        } else if (camPose === 'THUMBS_UP' && currentPoseCmdId === 1) {
            bionicHand.classList.add('hand-pose-thumbsup');
            if (handStateText) handStateText.textContent = `Neutral Thumbs-Up Cue (${roundedAngle}°)`;
        } else if (roundedAngle <= 25) {
            bionicHand.classList.add('hand-grip-closed', 'hand-pose-fist');
            if (handStateText) handStateText.textContent = `Closed Power Grip (${roundedAngle}°)`;
        } else if (roundedAngle >= 155) {
            bionicHand.classList.add('hand-grip-open', 'hand-pose-open');
            if (handStateText) handStateText.textContent = `Extended Hand Open (${roundedAngle}°)`;
        } else {
            bionicHand.classList.add('hand-pose-relax');
            if (handStateText) handStateText.textContent = `Neutral Safe Posture (${roundedAngle}°)`;
        }
    }

    function tickActuatorAnimation() {
        const diff = targetAngle - currentAngle;
        if (Math.abs(diff) < 0.05) {
            currentAngle = targetAngle;
        } else {
            currentAngle += diff * 0.18;
        }

        const rounded = Math.round(currentAngle);
        if (servoAngleDisplay) servoAngleDisplay.textContent = rounded;

        const rotDeg = currentAngle - 90;
        if (gaugeNeedle) gaugeNeedle.setAttribute('transform', `rotate(${rotDeg.toFixed(2)} 100 98)`);
        if (gaugeActiveArc) {
            const arcLen = 238.76;
            const frac = Math.max(0, Math.min(1, currentAngle / 180));
            gaugeActiveArc.setAttribute('stroke-dashoffset', (arcLen * (1 - frac)).toFixed(2));
        }

        applyBionicHandPose(rounded);
    }

    function renderScreen() {
        requestAnimationFrame(renderScreen);
        tickActuatorAnimation();
        if (isPaused) return;

        const w = canvas.parentElement.clientWidth;
        const h = canvas.parentElement.clientHeight;
        ctx.clearRect(0, 0, w, h);

        if (scopeMode === 'time') {
            drawTimeDomain(0, 0, w, h);
        } else if (scopeMode === 'spectrum') {
            drawSpectrum(0, 0, w, h);
        } else if (scopeMode === 'dual') {
            const splitH = h / 2;
            drawTimeDomain(0, 0, w, splitH);
            drawSpectrum(0, splitH, w, splitH);

            ctx.strokeStyle = 'rgba(148, 163, 184, 0.25)';
            ctx.lineWidth = 1;
            ctx.beginPath();
            ctx.moveTo(0, splitH);
            ctx.lineTo(w, splitH);
            ctx.stroke();
        }
    }
    requestAnimationFrame(renderScreen);

    // ============================================================
    // Smooth Servo Gauge & Articulated Bionic Hand Animator
    // ============================================================
    function updateServoGauge(angle, poseCmdId = currentPoseCmdId) {
        targetAngle = angle;
        currentPoseCmdId = poseCmdId;
        tickActuatorAnimation();
    }

    // ============================================================
    // Real-Time 3D Camera & MediaPipe Hand Gesture Recognition
    // ============================================================
    function clamp01(val) {
        return Math.max(0, Math.min(1, val));
    }

    function dist3D(a, b) {
        return Math.hypot(a.x - b.x, a.y - b.y, (a.z || 0) - (b.z || 0));
    }

    function sub3D(a, b) {
        return { x: a.x - b.x, y: a.y - b.y, z: (a.z || 0) - (b.z || 0) };
    }

    function vecDotNorm3D(u, v) {
        const mu = Math.hypot(u.x, u.y, u.z);
        const mv = Math.hypot(v.x, v.y, v.z);
        if (mu < 1e-6 || mv < 1e-6) return 0;
        return Math.max(-1, Math.min(1, (u.x * v.x + u.y * v.y + u.z * v.z) / (mu * mv)));
    }

    function jointAngle3D(a, b, c) {
        const cosTheta = vecDotNorm3D(sub3D(a, b), sub3D(c, b));
        return Math.acos(cosTheta) * (180 / Math.PI);
    }

    function smoothLandmarks3D(rawLm, nowMs = performance.now()) {
        if (!Array.isArray(rawLm) || rawLm.length !== 21) return rawLm;
        if (!smoothedLandmarks || smoothedLandmarks.length !== 21) {
            smoothedLandmarks = rawLm.map(p => ({ x: p.x, y: p.y, z: p.z || 0 }));
            lastSmoothTimestampMs = nowMs;
            return smoothedLandmarks;
        }

        let deltaSum = 0;
        for (let i = 0; i < 21; i++) {
            deltaSum += dist3D(rawLm[i], smoothedLandmarks[i]);
        }
        const meanDelta = deltaSum / 21;
        const dtMs = nowMs - lastSmoothTimestampMs;
        lastSmoothTimestampMs = nowMs;

        // Fast-switch or burst-test pass-through avoids blurring rapid gesture changes
        const alpha = (dtMs < 2.0 || meanDelta > 0.045)
            ? 1.0
            : Math.max(0.30, Math.min(0.92, 0.30 + meanDelta * 15.0));

        for (let i = 0; i < 21; i++) {
            const p = smoothedLandmarks[i];
            const r = rawLm[i];
            p.x += (r.x - p.x) * alpha;
            p.y += (r.y - p.y) * alpha;
            p.z += ((r.z || 0) - p.z) * alpha;
        }
        return smoothedLandmarks;
    }

    function computeFingerExtensionScore(geom, mcpIdx, pipIdx, dipIdx, tipIdx) {
        const angPip = jointAngle3D(geom[mcpIdx], geom[pipIdx], geom[tipIdx]);
        const angDistal = 0.5 * jointAngle3D(geom[mcpIdx], geom[pipIdx], geom[dipIdx])
                        + 0.5 * jointAngle3D(geom[pipIdx], geom[dipIdx], geom[tipIdx]);
        const wristToMcp = Math.max(1e-5, dist3D(geom[0], geom[mcpIdx]));
        const wristToTip = dist3D(geom[0], geom[tipIdx]);
        const reachRatio = wristToTip / wristToMcp;
        const outwardDot = vecDotNorm3D(sub3D(geom[tipIdx], geom[mcpIdx]), sub3D(geom[mcpIdx], geom[0]));

        const sPip = clamp01((angPip - 108) / 62);
        const sDistal = clamp01((angDistal - 112) / 58);
        const sReach = clamp01((reachRatio - 1.05) / 0.65);
        const sDir = clamp01((outwardDot + 0.10) / 0.85);
        return clamp01(0.32 * sPip + 0.23 * sDistal + 0.27 * sReach + 0.18 * sDir);
    }

    function classifyHandGesture(landmarks, handednessScore = 0.9, worldLandmarks = null) {
        if (!Array.isArray(landmarks) || landmarks.length < 21) {
            return { gesture: 'UNRECOGNIZED', confidence: 0.0 };
        }

        const useWorld = Array.isArray(worldLandmarks) && worldLandmarks.length === 21;
        const geom = useWorld ? worldLandmarks : landmarks;
        const palmSize = dist3D(geom[0], geom[9]);
        const screenPalm = dist3D(landmarks[0], landmarks[9]);
        if (palmSize < 1e-4 || screenPalm < 0.02) {
            return { gesture: 'UNRECOGNIZED', confidence: 0.0 };
        }

        // Continuous [0..1] anatomical finger extension scores (3D invariant)
        const extI = computeFingerExtensionScore(geom, 5, 6, 7, 8);
        const extM = computeFingerExtensionScore(geom, 9, 10, 11, 12);
        const extR = computeFingerExtensionScore(geom, 13, 14, 15, 16);
        const extP = computeFingerExtensionScore(geom, 17, 18, 19, 20);

        const curlI = 1.0 - extI;
        const curlM = 1.0 - extM;
        const curlR = 1.0 - extR;
        const curlP = 1.0 - extP;

        // 3D thumb posture scores
        const thumbAngle = jointAngle3D(geom[2], geom[3], geom[4]);
        const thumbSpread = dist3D(geom[4], geom[17]) / Math.max(1e-5, dist3D(geom[3], geom[17]));
        const thumbIdxMcpRatio = dist3D(geom[4], geom[5]) / palmSize;
        const thumbExtScore = clamp01(
            0.40 * clamp01((thumbAngle - 115) / 55) +
            0.32 * clamp01((thumbSpread - 0.96) / 0.22) +
            0.28 * clamp01((thumbIdxMcpRatio - 0.34) / 0.36)
        );

        // World/image vertical check for thumbs-up
        const upLiftNorm = (landmarks[2].y - landmarks[4].y) / screenPalm;
        const upAlignDot = vecDotNorm3D(
            { x: landmarks[4].x - landmarks[2].x, y: landmarks[4].y - landmarks[2].y, z: 0 },
            { x: 0, y: -1, z: 0 }
        );
        const thumbUpScore = (thumbExtScore > 0.55 && upLiftNorm > 0.12 && upAlignDot > 0.45)
            ? clamp01(thumbExtScore * 0.50 + clamp01((upLiftNorm - 0.12) / 0.35) * 0.28 + clamp01((upAlignDot - 0.45) / 0.50) * 0.22)
            : 0.0;

        // Precision 3D pinch distance normalized by palm scale
        const pinchRatio = dist3D(geom[4], geom[8]) / palmSize;
        const indexForwardRatio = dist3D(geom[0], geom[8]) / Math.max(1e-5, dist3D(geom[0], geom[5]));
        const indexForwardScore = clamp01((indexForwardRatio - 1.06) / 0.22);
        const pinchContactScore = clamp01((0.38 - pinchRatio) / 0.24);
        const vSpreadRatio = dist3D(geom[8], geom[12]) / palmSize;
        const peaceSpreadScore = clamp01((vSpreadRatio - 0.12) / 0.24);

        // Multi-template likelihood scoring with structural feasibility gates & anatomical deadband [0.34..0.58]
        const scores = {
            PINCH: (pinchRatio < 0.36 && indexForwardRatio > 1.06 && extM < 0.36 && extR < 0.36 && extP < 0.36)
                ? clamp01(0.36 * pinchContactScore + 0.19 * indexForwardScore + 0.15 * (curlM + curlR + curlP))
                : 0.0,
            OK_SIGN: (pinchRatio < 0.40 && indexForwardRatio > 1.06 && extM > 0.56 && extR > 0.56 && extP > 0.56)
                ? clamp01(0.34 * pinchContactScore + 0.12 * indexForwardScore + 0.18 * (extM + extR + extP))
                : 0.0,
            OPEN_HAND: (extI > 0.58 && extM > 0.58 && extR > 0.58 && extP > 0.58 && pinchRatio > 0.36)
                ? clamp01(0.21 * (extI + extM + extR + extP) + 0.16 * clamp01(thumbExtScore + 0.32))
                : 0.0,
            FIST: (extI < 0.30 && extM < 0.30 && extR < 0.30 && extP < 0.30 && thumbUpScore < 0.28 && thumbExtScore < 0.55)
                ? clamp01(0.20 * (curlI + curlM + curlR + curlP) + 0.20 * (1.0 - thumbExtScore * 0.7))
                : 0.0,
            THUMBS_UP: (thumbUpScore > 0.44 && extI < 0.34 && extM < 0.34 && extR < 0.34 && extP < 0.34)
                ? clamp01(0.42 * thumbUpScore + 0.145 * (curlI + curlM + curlR + curlP))
                : 0.0,
            PEACE: (extI > 0.58 && extM > 0.58 && extR < 0.34 && extP < 0.34)
                ? clamp01(0.22 * extI + 0.22 * extM + 0.20 * curlR + 0.20 * curlP + 0.16 * Math.max(0.45, peaceSpreadScore))
                : 0.0,
            POINTING: (extI > 0.60 && extM < 0.34 && extR < 0.34 && extP < 0.34 && (pinchRatio > 0.35 || indexForwardRatio <= 1.06))
                ? clamp01(0.31 * extI + 0.23 * (curlM + curlR + curlP))
                : 0.0
        };

        let bestGesture = 'UNRECOGNIZED';
        let bestScore = 0.0;
        let secondScore = 0.0;
        for (const [name, s] of Object.entries(scores)) {
            if (s > bestScore) {
                secondScore = bestScore;
                bestScore = s;
                bestGesture = name;
            } else if (s > secondScore) {
                secondScore = s;
            }
        }

        const margin = bestScore - secondScore;
        let gesture = 'UNRECOGNIZED';
        let rawConf = 0.35;
        if (bestScore >= 0.62 && margin >= 0.08) {
            gesture = bestGesture;
            rawConf = bestScore;
        } else {
            rawConf = clamp01(bestScore * 0.52);
        }

        lastClassificationDetails = {
            extScores: [thumbExtScore, extI, extM, extR, extP],
            pinchRatio,
            bestScore,
            margin
        };

        const blendedConf = clamp01(rawConf * 0.78 + handednessScore * 0.22);
        return { gesture, confidence: blendedConf };
    }

    function drawHandLandmarks(canvasCtx, landmarks, w, h, gesture) {
        const HAND_CONNECTIONS = [
            [0,1],[1,2],[2,3],[3,4],
            [0,5],[5,6],[6,7],[7,8],
            [0,9],[9,10],[10,11],[11,12],
            [0,13],[13,14],[14,15],[15,16],
            [0,17],[17,18],[18,19],[19,20],
            [5,9],[9,13],[13,17]
        ];

        const pulsePhase = 0.5 + 0.5 * Math.sin(performance.now() * 0.0065);
        const isUnrec = gesture === 'UNRECOGNIZED';
        const lineColor = isUnrec ? 'rgba(217, 119, 6, 0.90)' : 'rgba(16, 185, 129, 0.92)';
        const fillMesh = isUnrec ? 'rgba(217, 119, 6, 0.06)' : 'rgba(16, 185, 129, 0.07)';

        // Subtle anatomical palm mesh polygon
        const palmPoly = [0, 1, 2, 5, 9, 13, 17];
        canvasCtx.beginPath();
        palmPoly.forEach((idx, k) => {
            const px = landmarks[idx].x * w;
            const py = landmarks[idx].y * h;
            if (k === 0) canvasCtx.moveTo(px, py);
            else canvasCtx.lineTo(px, py);
        });
        canvasCtx.closePath();
        canvasCtx.fillStyle = fillMesh;
        canvasCtx.fill();

        canvasCtx.lineCap = 'round';
        canvasCtx.lineJoin = 'round';
        canvasCtx.strokeStyle = lineColor;
        canvasCtx.lineWidth = 2.0;

        for (const [i, j] of HAND_CONNECTIONS) {
            canvasCtx.beginPath();
            canvasCtx.moveTo(landmarks[i].x * w, landmarks[i].y * h);
            canvasCtx.lineTo(landmarks[j].x * w, landmarks[j].y * h);
            canvasCtx.stroke();
        }

        // Dynamic pinch proximity caliper between thumb tip (4) & index tip (8)
        const pinchDistRatio = lastClassificationDetails ? lastClassificationDetails.pinchRatio : 1.0;
        if (pinchDistRatio < 0.72) {
            const x4 = landmarks[4].x * w, y4 = landmarks[4].y * h;
            const x8 = landmarks[8].x * w, y8 = landmarks[8].y * h;
            const isLockedPinch = pinchDistRatio < 0.36;
            canvasCtx.save();
            canvasCtx.setLineDash([4, 3]);
            canvasCtx.strokeStyle = isLockedPinch ? '#38BDF8' : 'rgba(56, 189, 248, 0.65)';
            canvasCtx.lineWidth = isLockedPinch ? 2.0 : 1.4;
            canvasCtx.beginPath();
            canvasCtx.moveTo(x4, y4);
            canvasCtx.lineTo(x8, y8);
            canvasCtx.stroke();
            canvasCtx.setLineDash([]);

            const mx = (x4 + x8) * 0.5;
            const my = (y4 + y8) * 0.5;
            canvasCtx.beginPath();
            canvasCtx.arc(mx, my, isLockedPinch ? 5 + pulsePhase * 2.5 : 3.5, 0, Math.PI * 2);
            canvasCtx.strokeStyle = isLockedPinch ? '#10B981' : '#38BDF8';
            canvasCtx.stroke();
            canvasCtx.restore();
        }

        const fingerTips = [4, 8, 12, 16, 20];
        const fingerTipSet = new Set(fingerTips);
        const extArr = lastClassificationDetails ? lastClassificationDetails.extScores : [0.5, 0.5, 0.5, 0.5, 0.5];

        for (let i = 0; i < landmarks.length; i++) {
            const x = landmarks[i].x * w;
            const y = landmarks[i].y * h;
            const isTip = fingerTipSet.has(i);
            const tipSlot = isTip ? fingerTips.indexOf(i) : -1;
            const isActiveTip = isTip && extArr[tipSlot] > 0.55;

            if (i === 0 || isActiveTip) {
                canvasCtx.beginPath();
                canvasCtx.arc(x, y, (i === 0 ? 7.5 : 6.0) + pulsePhase * 3.0, 0, 2 * Math.PI);
                canvasCtx.strokeStyle = isUnrec
                    ? `rgba(217, 119, 6, ${(0.22 + pulsePhase * 0.25).toFixed(2)})`
                    : `rgba(56, 189, 248, ${(0.25 + pulsePhase * 0.30).toFixed(2)})`;
                canvasCtx.lineWidth = 1.2;
                canvasCtx.stroke();
            }

            const radius = (i === 0) ? 5 : (isTip ? 4 : 3);
            canvasCtx.beginPath();
            canvasCtx.arc(x, y, radius, 0, 2 * Math.PI);
            canvasCtx.fillStyle = isTip ? '#38BDF8' : '#10B981';
            canvasCtx.fill();
            canvasCtx.strokeStyle = '#0F172A';
            canvasCtx.lineWidth = 1.2;
            canvasCtx.stroke();
        }
    }

    function getMostFrequentWithCount(arr) {
        if (!arr.length) return { item: 'NO_HAND', count: 0 };
        const counts = {};
        let bestItem = arr[0];
        let bestCount = 0;
        for (const v of arr) {
            counts[v] = (counts[v] || 0) + 1;
            if (counts[v] > bestCount) {
                bestCount = counts[v];
                bestItem = v;
            }
        }
        return { item: bestItem, count: bestCount };
    }

    function sendWsMessage(payload) {
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify(payload));
        }
    }

    function sendCameraGestureThrottled(gesture, confidence, handedness = lastHandednessLabel, force = false) {
        const now = Date.now();
        if (force || gesture !== lastWsSentGesture || (now - lastWsCameraSendTime) >= 120) {
            lastWsSentGesture = gesture;
            lastWsCameraSendTime = now;
            sendWsMessage({
                action: 'camera_gesture',
                gesture,
                confidence: Number(confidence.toFixed(3)),
                handedness
            });
        }
    }

    function updateCameraGestureUI(gesture, confidence, stabilityRatio = 0, isHoldState = false) {
        const info = CAMERA_GESTURES[gesture] || CAMERA_GESTURES.NO_HAND;
        const pct = Math.round(confidence * 100);
        const minPct = Math.round(fusionConfig.camera_min_confidence * 100);

        if (cameraGestureIcon) cameraGestureIcon.innerHTML = info.icon;
        if (cameraGestureName) cameraGestureName.textContent = info.label;
        if (cameraGestureCmdHint) cameraGestureCmdHint.textContent = info.hint;
        if (cameraConfidenceVal) cameraConfidenceVal.textContent = `${pct}%`;
        if (cameraConfidenceFill) cameraConfidenceFill.style.width = `${pct}%`;
        if (cameraStabilityBadge) {
            const req = fusionConfig.gesture_hold_frames;
            const cur = Math.round(stabilityRatio * req);
            cameraStabilityBadge.textContent = `STABILITY: ${cur}/${req}`;
        }

        if (cameraGatePill) {
            if (!cameraActive) {
                cameraGatePill.textContent = 'INACTIVE';
                cameraGatePill.style.color = 'var(--text-muted)';
                cameraGatePill.style.borderColor = 'var(--border-hairline)';
            } else if (gesture === 'UNRECOGNIZED') {
                cameraGatePill.textContent = 'UNRECOGNIZED (BLOCKED)';
                cameraGatePill.style.color = 'var(--accent-amber)';
                cameraGatePill.style.borderColor = 'rgba(217, 119, 6, 0.45)';
            } else if (gesture === 'NO_HAND') {
                cameraGatePill.textContent = isHoldState ? 'TRACKING LOST' : 'NO HAND';
                cameraGatePill.style.color = 'var(--accent-red)';
                cameraGatePill.style.borderColor = 'rgba(220, 38, 38, 0.35)';
            } else if (confidence >= fusionConfig.camera_min_confidence) {
                cameraGatePill.textContent = `STABLE GATE PASS (≥${minPct}%)`;
                cameraGatePill.style.color = 'var(--accent-emerald)';
                cameraGatePill.style.borderColor = 'rgba(16, 185, 129, 0.45)';
            } else {
                cameraGatePill.textContent = `LOW CONF (<${minPct}%)`;
                cameraGatePill.style.color = 'var(--accent-red)';
                cameraGatePill.style.borderColor = 'rgba(220, 38, 38, 0.45)';
            }
        }
    }

    function updateCameraStatusUI(status, message = '') {
        cameraStateLabel = status;
        if (cameraPanel) {
            cameraPanel.classList.toggle('is-active', status === 'ACTIVE' || status === 'TRACKING');
            cameraPanel.classList.toggle('is-tracking', status === 'TRACKING');
            cameraPanel.classList.toggle('is-timeout', status === 'TIMEOUT');
        }
        if (status === 'ACTIVE' || status === 'TRACKING') {
            if (cameraStatusDot) cameraStatusDot.className = 'badge-dot dot-online';
            if (cameraStatusText) cameraStatusText.textContent = status;
            if (cameraStatusOverlay) cameraStatusOverlay.classList.add('hidden');
            if (btnStartCamera) btnStartCamera.disabled = true;
            if (btnStopCamera) btnStopCamera.disabled = false;
            if (sysCameraDot) sysCameraDot.className = 'badge-dot dot-online';
            if (sysCameraText) sysCameraText.textContent = status;
            if (sysCameraSub) sysCameraSub.textContent = status === 'TRACKING' ? `Hand Tracked (${lastHandednessLabel})` : 'Webcam Streaming';
        } else if (status === 'TIMEOUT') {
            if (cameraStatusDot) cameraStatusDot.className = 'badge-dot dot-warning';
            if (cameraStatusText) cameraStatusText.textContent = 'TRACKING LOST';
            if (cameraStatusOverlay) cameraStatusOverlay.classList.add('hidden');
            if (sysCameraDot) sysCameraDot.className = 'badge-dot dot-warning';
            if (sysCameraText) sysCameraText.textContent = 'TRACKING TIMEOUT';
            if (sysCameraSub) sysCameraSub.textContent = 'Safe hold engaged';
        } else if (status === 'ERROR') {
            if (cameraStatusDot) cameraStatusDot.className = 'badge-dot dot-offline';
            if (cameraStatusText) cameraStatusText.textContent = 'ERROR';
            if (cameraStatusOverlay) {
                cameraStatusOverlay.classList.remove('hidden');
                cameraStatusOverlay.innerHTML = `
                    <div class="cam-overlay-content">
                        <span class="cam-overlay-title">Camera Access Error</span>
                        <span class="cam-overlay-desc error">${message || 'Permission denied or camera unavailable.'}</span>
                    </div>`;
            }
            if (btnStartCamera) btnStartCamera.disabled = false;
            if (btnStopCamera) btnStopCamera.disabled = true;
            if (sysCameraDot) sysCameraDot.className = 'badge-dot dot-offline';
            if (sysCameraText) sysCameraText.textContent = 'ERROR';
            if (sysCameraSub) sysCameraSub.textContent = message || 'Camera error';
        } else {
            if (cameraStatusDot) cameraStatusDot.className = 'badge-dot dot-offline';
            if (cameraStatusText) cameraStatusText.textContent = 'INACTIVE';
            if (cameraStatusOverlay) {
                cameraStatusOverlay.classList.remove('hidden');
                cameraStatusOverlay.innerHTML = `
                    <div class="cam-overlay-content">
                        <span class="cam-overlay-title">Camera Standby</span>
                        <span class="cam-overlay-desc">Select <strong>Start Camera</strong> or press <code>C</code> to initialize webcam hand tracking.</span>
                    </div>`;
            }
            if (btnStartCamera) btnStartCamera.disabled = false;
            if (btnStopCamera) btnStopCamera.disabled = true;
            if (sysCameraDot) sysCameraDot.className = 'badge-dot dot-offline';
            if (sysCameraText) sysCameraText.textContent = 'INACTIVE';
            if (sysCameraSub) sysCameraSub.textContent = 'Click Start Camera';
        }
    }

    function onHandResults(results) {
        if (!cameraActive || !cameraCanvas || !cameraVideo) return;

        const w = cameraVideo.videoWidth || 640;
        const h = cameraVideo.videoHeight || 480;
        if (cameraCanvas.width !== w || cameraCanvas.height !== h) {
            cameraCanvas.width = w;
            cameraCanvas.height = h;
        }

        const cctx = cameraCanvas.getContext('2d');
        cctx.clearRect(0, 0, w, h);

        const now = Date.now();
        const landmarksList = results && results.multiHandLandmarks;

        if (landmarksList && landmarksList.length > 0) {
            const rawLandmarks = landmarksList[0];
            const rawWorld = (results.multiHandWorldLandmarks && results.multiHandWorldLandmarks[0]) || null;
            const landmarks = smoothLandmarks3D(rawLandmarks, performance.now());
            const handedness = results.multiHandedness && results.multiHandedness[0];
            const handScore = handedness ? (handedness.score || 0.9) : 0.9;
            // Mirrored display flips Left/Right label visually; show raw MediaPipe label clearly
            lastHandednessLabel = handedness ? `${handedness.label.toUpperCase()} (${Math.round(handScore * 100)}%)` : 'DETECTED';
            if (cameraHudHandedness) cameraHudHandedness.textContent = `HAND: ${lastHandednessLabel}`;

            lastHandSeenTime = now;
            if (cameraStateLabel !== 'TRACKING') {
                updateCameraStatusUI('TRACKING');
                sendWsMessage({ action: 'camera_status', active: true, status: 'TRACKING' });
            }

            const { gesture, confidence } = classifyHandGesture(landmarks, handScore, rawWorld);
            drawHandLandmarks(cctx, landmarks, w, h, gesture);

            // Multi-frame stability filter
            gestureStabilityBuffer.push(gesture);
            gestureConfBuffer.push(confidence);
            while (gestureStabilityBuffer.length > fusionConfig.gesture_hold_frames) {
                gestureStabilityBuffer.shift();
                gestureConfBuffer.shift();
            }

            const { item: dominantGesture, count: dominantCount } = getMostFrequentWithCount(gestureStabilityBuffer);
            const stabilityRatio = dominantCount / gestureStabilityBuffer.length;
            const isBufferFull = gestureStabilityBuffer.length >= Math.min(4, fusionConfig.gesture_hold_frames);

            // Average confidence across matching frames in buffer so single noisy frame doesn't dip confidence
            let matchingConfSum = 0;
            for (let i = 0; i < gestureStabilityBuffer.length; i++) {
                if (gestureStabilityBuffer[i] === dominantGesture) {
                    matchingConfSum += gestureConfBuffer[i];
                }
            }
            const smoothedConf = dominantCount > 0 ? (matchingConfSum / dominantCount) : confidence;

            if (isBufferFull && stabilityRatio >= 0.70) {
                const isNew = dominantGesture !== lastCommittedGesture;
                const debounceElapsed = (now - lastCommittedTime) >= fusionConfig.gesture_debounce_ms;

                if (dominantGesture === 'UNRECOGNIZED') {
                    // Never allow unrecognized gesture to hold/execute
                    lastCommittedGesture = 'UNRECOGNIZED';
                    cameraGestureConfidence = smoothedConf;
                } else if (!isNew || debounceElapsed || lastCommittedGesture === 'NO_HAND' || lastCommittedGesture === 'UNRECOGNIZED') {
                    if (isNew) {
                        lastCommittedTime = now;
                    }
                    lastCommittedGesture = dominantGesture;
                    cameraGestureConfidence = smoothedConf;
                }
            }

            if (cameraHandDetected) cameraHandDetected.textContent = 'TRACKING';
            updateCameraGestureUI(lastCommittedGesture, cameraGestureConfidence, stabilityRatio, false);
            sendCameraGestureThrottled(
                lastCommittedGesture,
                cameraGestureConfidence,
                lastHandednessLabel,
                lastCommittedGesture === 'UNRECOGNIZED' || lastCommittedGesture === 'NO_HAND'
            );
        } else {
            // No hand in current frame — apply lost-tracking timeout before clearing state
            if (cameraHudHandedness) cameraHudHandedness.textContent = 'HAND: —';
            const lostElapsed = lastHandSeenTime > 0 ? (now - lastHandSeenTime) : fusionConfig.camera_tracking_timeout_ms;

            if (lostElapsed >= fusionConfig.camera_tracking_timeout_ms) {
                lastCommittedGesture = 'NO_HAND';
                cameraGestureConfidence = 0;
                gestureStabilityBuffer = [];
                gestureConfBuffer = [];
                smoothedLandmarks = null;
                lastClassificationDetails = null;
                if (cameraHandDetected) cameraHandDetected.textContent = 'NO HAND (TIMEOUT)';
                if (cameraStateLabel === 'TRACKING') {
                    updateCameraStatusUI('TIMEOUT');
                    sendWsMessage({ action: 'camera_status', active: true, status: 'TIMEOUT' });
                }
                updateCameraGestureUI('NO_HAND', 0, 0, false);
                sendCameraGestureThrottled('NO_HAND', 0, '—');
            } else {
                const remainMs = Math.max(0, fusionConfig.camera_tracking_timeout_ms - lostElapsed);
                if (cameraHandDetected) cameraHandDetected.textContent = `LOST (${(remainMs / 1000).toFixed(1)}s)`;
                updateCameraGestureUI(lastCommittedGesture, cameraGestureConfidence * 0.85, 0, true);
            }
        }
    }

    async function processCameraFrame() {
        if (!cameraActive) return;

        if (!isProcessingFrame && mediapipeHands && cameraVideo && cameraVideo.readyState >= 2) {
            isProcessingFrame = true;
            try {
                await mediapipeHands.send({ image: cameraVideo });
            } catch (e) {
                // Skip individual frame errors without halting stream
            } finally {
                isProcessingFrame = false;
            }

            cameraFpsCounter++;
            const now = Date.now();
            if (now - cameraFpsTimestamp >= 1000) {
                cameraProcessingFps = cameraFpsCounter;
                cameraFpsCounter = 0;
                cameraFpsTimestamp = now;
                if (cameraFpsEl) cameraFpsEl.innerHTML = `${cameraProcessingFps} <small>fps</small>`;
            }
        }

        cameraAnimFrameId = requestAnimationFrame(processCameraFrame);
    }

    async function startCamera() {
        if (cameraActive) return;
        cameraErrorMsg = null;

        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            cameraErrorMsg = 'Webcam API unavailable (requires localhost or HTTPS).';
            updateCameraStatusUI('ERROR', cameraErrorMsg);
            sendWsMessage({ action: 'camera_status', active: false, status: 'ERROR', error: cameraErrorMsg });
            return;
        }

        if (typeof window.Hands === 'undefined') {
            cameraErrorMsg = 'MediaPipe Hands library failed to load. Check internet connection.';
            updateCameraStatusUI('ERROR', cameraErrorMsg);
            sendWsMessage({ action: 'camera_status', active: false, status: 'ERROR', error: cameraErrorMsg });
            return;
        }

        try {
            if (cameraStatusText) cameraStatusText.textContent = 'STARTING...';
            cameraStream = await navigator.mediaDevices.getUserMedia({
                video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: 'user' },
                audio: false
            });

            cameraVideo.srcObject = cameraStream;
            await cameraVideo.play();

            if (!mediapipeHands) {
                mediapipeHands = new window.Hands({
                    locateFile: (file) => `https://cdn.jsdelivr.net/npm/@mediapipe/hands@0.4.1675469240/${file}`
                });
                mediapipeHands.setOptions({
                    maxNumHands: 1,
                    modelComplexity: 1,
                    minDetectionConfidence: 0.65,
                    minTrackingConfidence: 0.60
                });
                mediapipeHands.onResults(onHandResults);
            }

            cameraActive = true;
            lastHandSeenTime = Date.now();
            gestureStabilityBuffer = [];
            lastCommittedGesture = 'NO_HAND';
            cameraGestureConfidence = 0;
            updateCameraStatusUI('ACTIVE');
            updateCameraGestureUI('NO_HAND', 0, 0, false);
            sendWsMessage({ action: 'camera_status', active: true, status: 'ACTIVE' });

            cameraAnimFrameId = requestAnimationFrame(processCameraFrame);
        } catch (err) {
            let friendly = err && err.message ? err.message : 'Unable to access camera.';
            if (err && (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError')) {
                friendly = 'Camera permission denied. Please allow webcam access in browser settings.';
            } else if (err && (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError')) {
                friendly = 'No camera device detected. Connect a webcam and retry.';
            } else if (err && (err.name === 'NotReadableError' || err.name === 'TrackStartError')) {
                friendly = 'Camera is currently in use by another application.';
            }
            cameraErrorMsg = friendly;
            updateCameraStatusUI('ERROR', friendly);
            sendWsMessage({ action: 'camera_status', active: false, status: 'ERROR', error: friendly });
        }
    }

    function stopCamera() {
        cameraActive = false;
        isProcessingFrame = false;
        if (cameraAnimFrameId) {
            cancelAnimationFrame(cameraAnimFrameId);
            cameraAnimFrameId = null;
        }
        if (cameraStream) {
            cameraStream.getTracks().forEach(track => track.stop());
            cameraStream = null;
        }
        if (cameraVideo) cameraVideo.srcObject = null;
        if (cameraCanvas) {
            const cctx = cameraCanvas.getContext('2d');
            cctx.clearRect(0, 0, cameraCanvas.width, cameraCanvas.height);
        }

        lastCommittedGesture = 'NO_HAND';
        cameraGestureConfidence = 0;
        lastHandednessLabel = '—';
        gestureStabilityBuffer = [];
        gestureConfBuffer = [];
        smoothedLandmarks = null;
        lastClassificationDetails = null;
        cameraProcessingFps = 0;
        if (cameraFpsEl) cameraFpsEl.innerHTML = '0 <small>fps</small>';
        if (cameraHandDetected) cameraHandDetected.textContent = 'NO HAND';
        if (cameraHudHandedness) cameraHudHandedness.textContent = 'HAND: —';

        updateCameraStatusUI('INACTIVE');
        updateCameraGestureUI('NO_HAND', 0, 0, false);
        sendCameraGestureThrottled('NO_HAND', 0, '—', true);
        sendWsMessage({ action: 'camera_status', active: false, status: 'INACTIVE' });
    }

    // Periodic lost-tracking watchdog (handles frozen/zero-frame edge cases cleanly)
    setInterval(() => {
        if (!cameraActive || lastHandSeenTime === 0) return;
        const elapsed = Date.now() - lastHandSeenTime;
        if (elapsed >= fusionConfig.camera_tracking_timeout_ms && lastCommittedGesture !== 'NO_HAND') {
            lastCommittedGesture = 'NO_HAND';
            cameraGestureConfidence = 0;
            gestureStabilityBuffer = [];
            gestureConfBuffer = [];
            smoothedLandmarks = null;
            lastClassificationDetails = null;
            updateCameraStatusUI('TIMEOUT');
            updateCameraGestureUI('NO_HAND', 0, 0, false);
            sendCameraGestureThrottled('NO_HAND', 0, '—', true);
            sendWsMessage({ action: 'camera_status', active: true, status: 'TIMEOUT' });
        }
    }, 250);

    // ============================================================
    // Enhanced EMG Analytics, Fusion & System Status Updaters
    // ============================================================
    function updateEmgAnalyticsUI(frame) {
        const emg = frame.emg_analytics || {};
        const rms = emg.amplitude_rms_v !== undefined ? emg.amplitude_rms_v : (frame.features ? frame.features.rms : 0);
        const peak = emg.amplitude_peak_v || 0;
        const fsMeasured = emg.sampling_rate_hz || 0;
        const fsTarget = emg.target_sampling_rate_hz || 500;
        if (fsMeasured > 20) currentSampleRateHz = fsMeasured;

        if (emgLiveAmplitude) emgLiveAmplitude.textContent = `${rms.toFixed(4)} V`;
        if (emgPeakAmplitude) emgPeakAmplitude.textContent = `Peak: ${peak.toFixed(4)} V`;

        // Strict separation of Amplitude vs FFT Frequency
        if (emg.frequency_reliable && emg.dominant_freq_hz !== null && emg.dominant_freq_hz !== undefined) {
            if (emgDominantFreq) emgDominantFreq.textContent = `${emg.dominant_freq_hz.toFixed(1)} Hz`;
            if (emgFreqMethod) emgFreqMethod.textContent = `${emg.frequency_method}`;
            if (hudMdf) hudMdf.textContent = `${emg.median_freq_hz.toFixed(1)} Hz`;
            if (emgMedianFreqVal) emgMedianFreqVal.textContent = `${emg.median_freq_hz.toFixed(1)} Hz`;
        } else {
            if (emgDominantFreq) emgDominantFreq.textContent = 'N/A (Amp Only)';
            if (emgFreqMethod) emgFreqMethod.textContent = emg.frequency_method || 'Timestamps unreliable for FFT';
            if (hudMdf) hudMdf.textContent = 'N/A';
            if (emgMedianFreqVal) emgMedianFreqVal.textContent = 'N/A';
        }

        if (emgSamplingRate) emgSamplingRate.textContent = `${Math.round(fsMeasured)} Hz`;
        if (emgTargetRate) emgTargetRate.textContent = `Target: ${fsTarget} Hz`;
        if (emgWaveformCaption) {
            emgWaveformCaption.textContent = `${Math.round(fsMeasured)} Hz (Target ${fsTarget} Hz) • IIR 20–450 Hz • FFT`;
        }

        // Muscle Activation Status
        const mStatus = emg.muscle_status || 'RESTING';
        if (emgPanel) emgPanel.classList.toggle('is-muscle-active', mStatus === 'ACTIVE');
        if (emgMuscleDot && emgMuscleText) {
            emgMuscleText.textContent = mStatus;
            if (mStatus === 'ACTIVE') emgMuscleDot.className = 'badge-dot dot-online';
            else if (mStatus === 'TRANSITIONING') emgMuscleDot.className = 'badge-dot dot-warning';
            else emgMuscleDot.className = 'badge-dot dot-simulated';
        }
        if (emgActivationThreshLabel) {
            emgActivationThreshLabel.textContent = `Gate: ≥ ${fusionConfig.emg_activation_threshold.toFixed(2)} V`;
        }

        // Signal Intensity Indicator
        const intensity = emg.signal_intensity_pct !== undefined ? emg.signal_intensity_pct : Math.min(100, rms * 135);
        if (emgSignalIntensityPct) emgSignalIntensityPct.textContent = `${Math.round(intensity)}%`;
        if (emgSignalIntensityFill) emgSignalIntensityFill.style.width = `${Math.min(100, intensity)}%`;

        // Min / Max / Avg
        if (emgMinVal) emgMinVal.textContent = `${(emg.min_v || 0).toFixed(4)} V`;
        if (emgMaxVal) emgMaxVal.textContent = `${(emg.max_v || 0).toFixed(4)} V`;
        if (emgAvgVal) emgAvgVal.textContent = `${(emg.avg_v || 0).toFixed(4)} V`;
        if (emgSourceLabel) {
            const src = frame.waveform_source || 'DEMO';
            emgSourceLabel.textContent = src.includes('LIVE') ? 'LIVE WIRELESS ADC (UDP:9999)' : (src.includes('C++') ? 'C++ PIPELINE' : 'SYNTHETIC DEMO');
        }
    }

    function updateCommandPanelUI(frame) {
        const camInfo = CAMERA_GESTURES[lastCommittedGesture] || CAMERA_GESTURES.NO_HAND;
        if (cmdCameraGestureIcon) cmdCameraGestureIcon.innerHTML = camInfo.icon;
        if (cmdCameraGestureText) cmdCameraGestureText.textContent = camInfo.label;
        if (cmdCameraMeta) {
            const pct = Math.round(cameraGestureConfidence * 100);
            cmdCameraMeta.textContent = cameraActive ? `${pct}% conf • ${cameraStateLabel}` : 'Camera Inactive';
        }

        const emgCmdId = frame.command_id || 0;
        const emgConf = frame.confidence || 0;
        const emgG = GESTURE_CONFIG[emgCmdId] || GESTURE_CONFIG[0];
        const mStatus = frame.emg_analytics ? frame.emg_analytics.muscle_status : 'RESTING';
        const rms = frame.features ? (frame.features.rms || 0) : 0;
        if (cmdEmgStatusIcon) cmdEmgStatusIcon.innerHTML = emgG.icon;
        if (cmdEmgStatusText) cmdEmgStatusText.textContent = `${emgG.name} (${mStatus})`;
        if (cmdEmgMeta) cmdEmgMeta.textContent = `${rms.toFixed(3)} V • ${Math.round(emgConf * 100)}% conf`;

        const fusion = frame.fusion_command || { name: 'NONE', id: 0, source: 'SAFE STARTUP', status: 'SAFE HOLD', blocked_reason: null };
        const finalG = GESTURE_CONFIG[fusion.id] || GESTURE_CONFIG[0];

        if (cmdFinalIcon) cmdFinalIcon.innerHTML = emergencyStop ? ICON_SVGS.ESTOP : finalG.icon;
        if (cmdFinalCommand) cmdFinalCommand.textContent = fusion.name;
        if (cmdFinalSource) cmdFinalSource.textContent = `${fusion.source} • Servo ${frame.servo_angle !== undefined ? frame.servo_angle : 90}°`;

        if (cmdFusionBadge) {
            cmdFusionBadge.classList.remove('fusion-executing', 'fusion-estop');
            if (emergencyStop) cmdFusionBadge.classList.add('fusion-estop');
            else if (fusion.id > 0) cmdFusionBadge.classList.add('fusion-executing');

            const nextBadgeKey = `${emergencyStop ? 1 : 0}:${fusion.name}:${fusion.status}`;
            if (lastFusionBadgeKey && nextBadgeKey !== lastFusionBadgeKey) {
                cmdFusionBadge.classList.remove('cmd-changed');
                void cmdFusionBadge.offsetWidth;
                cmdFusionBadge.classList.add('cmd-changed');
                clearTimeout(cmdChangePulseTimer);
                cmdChangePulseTimer = setTimeout(() => {
                    if (cmdFusionBadge) cmdFusionBadge.classList.remove('cmd-changed');
                }, 460);
            }
            lastFusionBadgeKey = nextBadgeKey;
        }

        if (cmdExecutionDot && cmdExecutionText) {
            cmdExecutionText.textContent = fusion.status || (fusion.id > 0 ? 'EXECUTING' : 'SAFE HOLD');
            if (emergencyStop) {
                cmdExecutionDot.className = 'badge-dot dot-alert';
            } else if (fusion.id > 0) {
                cmdExecutionDot.className = 'badge-dot dot-online';
            } else if (fusion.status === 'GATED') {
                cmdExecutionDot.className = 'badge-dot dot-warning';
            } else {
                cmdExecutionDot.className = 'badge-dot dot-simulated';
            }
        }

        if (cmdBlockedReason) {
            if (fusion.blocked_reason) {
                cmdBlockedReason.style.display = 'block';
                cmdBlockedReason.textContent = `Safety Gate: ${fusion.blocked_reason}`;
            } else {
                cmdBlockedReason.style.display = 'none';
            }
        }

        if (cmdTxCounter && frame.hardware_tx) {
            cmdTxCounter.textContent = `TX: ${frame.hardware_tx.packets_sent || 0} pkts (${frame.hardware_tx.rate_hz || 0} Hz)`;
            if (!targetIpEdited && inputEsp32Ip && inputEsp32Port && frame.hardware_tx.target) {
                const [ip, port] = frame.hardware_tx.target.split(':');
                if (ip && document.activeElement !== inputEsp32Ip) inputEsp32Ip.value = ip;
                if (port && document.activeElement !== inputEsp32Port) inputEsp32Port.value = port;
            }
        }
    }

    function updateSystemStatusPanelUI(frame) {
        const hw = frame.hardware || {};
        const tx = hw.sending_end || {};
        const rx = hw.receiving_end || {};
        const txNet = frame.hardware_tx || {};

        if (sysEsp32Dot) sysEsp32Dot.className = `badge-dot dot-${rx.status_code || 'simulated'}`;
        if (sysEsp32Text) sysEsp32Text.textContent = rx.status || 'READY';
        if (sysEsp32Sub) sysEsp32Sub.textContent = rx.interface || 'UDP 172.20.10.2:8888';

        if (sysEmgDot) sysEmgDot.className = `badge-dot dot-${tx.status_code || 'simulated'}`;
        if (sysEmgText) sysEmgText.textContent = tx.status || 'SIMULATED';
        if (sysEmgSub) sysEmgSub.textContent = tx.description || 'Pico W • EMG V3.0';

        if (sysDataDot && sysDataText) {
            const wsOpen = ws && ws.readyState === WebSocket.OPEN;
            if (!wsOpen) {
                sysDataDot.className = 'badge-dot dot-offline';
                sysDataText.textContent = 'DISCONNECTED';
            } else if (txNet.error) {
                sysDataDot.className = 'badge-dot dot-warning';
                sysDataText.textContent = 'TX WARNING';
            } else {
                sysDataDot.className = 'badge-dot dot-online';
                sysDataText.textContent = 'ACTIVE';
            }
        }
        if (sysDataSub) {
            sysDataSub.textContent = `WS:8081 • UDP TX: ${txNet.packets_sent || 0} • RX: ${frame.packets_received || 0}`;
        }

        const modeNames = { camera_only: 'CAMERA ONLY', emg_only: 'EMG ONLY', combined: 'COMBINED FUSION' };
        if (sysModeText) sysModeText.textContent = modeNames[fusionMode] || 'COMBINED FUSION';
        if (sysModeDot) sysModeDot.className = emergencyStop ? 'badge-dot dot-alert' : 'badge-dot dot-online';
        if (sysModeSub) {
            if (emergencyStop) {
                sysModeSub.textContent = 'EMERGENCY STOP ACTIVE';
            } else if (fusionMode === 'combined') {
                sysModeSub.textContent = `Policy: ${fusionConfig.policy.replace(/_/g, ' ')}`;
            } else {
                sysModeSub.textContent = fusionMode === 'camera_only' ? 'Vision Exclusive' : 'Original EMG Pipeline';
            }
        }
    }

    function applyEmergencyUI(isActive) {
        emergencyStop = Boolean(isActive);
        if (btnEmergencyStop) {
            if (emergencyStop) {
                btnEmergencyStop.classList.add('active');
                btnEmergencyStop.innerHTML = `${ICON_SVGS.ESTOP}<span>Clear E-Stop</span>`;
            } else {
                btnEmergencyStop.classList.remove('active');
                btnEmergencyStop.innerHTML = `${ICON_SVGS.ESTOP}<span>Emergency Stop</span>`;
            }
        }
        if (emergencyStatusPill) {
            emergencyStatusPill.classList.toggle('emergency-active', emergencyStop);
        }
        if (emergencyStatusDot) {
            emergencyStatusDot.className = emergencyStop ? 'badge-dot dot-alert' : 'badge-dot dot-online';
        }
        if (emergencyStatusText) {
            emergencyStatusText.textContent = emergencyStop
                ? 'EMERGENCY STOP ENGAGED • ACTUATOR SAFE (90°)'
                : 'SYSTEM NOMINAL • SAFETY WATCHDOG ARMED';
        }
    }

    function syncModeButtons(mode) {
        fusionMode = mode;
        modeButtons.forEach(b => {
            b.classList.toggle('active', b.getAttribute('data-mode') === mode);
        });
        const labels = { camera_only: 'CAMERA ONLY', emg_only: 'EMG ONLY', combined: 'COMBINED' };
        if (fusionModeBadge) fusionModeBadge.textContent = labels[mode] || 'COMBINED';
    }

    // ============================================================
    // Telemetry Frame Processor (Preserved + Extended)
    // ============================================================
    function onTelemetryFrame(frame) {
        // Sync server emergency & mode flags
        if (frame.emergency_stop !== undefined && frame.emergency_stop !== emergencyStop) {
            applyEmergencyUI(frame.emergency_stop);
        }
        if (frame.fusion_mode && frame.fusion_mode !== fusionMode) {
            syncModeButtons(frame.fusion_mode);
        }

        // 1. Oscilloscope Samples
        const raw = frame.raw_samples || [];
        const filt = frame.filtered_samples || [];
        let maxV = 0.0;
        for (let i = 0; i < raw.length; i++) {
            rawBuffer[bufferIndex] = raw[i];
            filteredBuffer[bufferIndex] = filt[i] || 0;
            const absF = Math.abs(filt[i] || 0);
            if (absF > maxV) maxV = absF;
            bufferIndex = (bufferIndex + 1) % MAX_BUFFER;
        }

        peakV = peakV * 0.92 + maxV * 0.08;
        hudPeakV.textContent = `±${peakV.toFixed(2)} V`;

        // 2. Frequency Spectrum & Analytics
        if (frame.spectrum) {
            for (let i = 0; i < frame.spectrum.length && i < 16; i++) {
                spectrumData[i] = frame.spectrum[i];
            }
        }
        updateEmgAnalyticsUI(frame);

        // 3. Clinical Features
        const feat = frame.features || {};
        if (feat.rms !== undefined) {
            featuresMap.rms.val.textContent = feat.rms.toFixed(4);
            featuresMap.rms.bar.style.width = Math.min(100, (feat.rms / featuresMap.rms.max) * 100) + '%';
        }
        if (feat.mav !== undefined) {
            featuresMap.mav.val.textContent = feat.mav.toFixed(4);
            featuresMap.mav.bar.style.width = Math.min(100, (feat.mav / featuresMap.mav.max) * 100) + '%';
        }
        if (feat.variance !== undefined) {
            featuresMap.variance.val.textContent = feat.variance.toFixed(6);
            featuresMap.variance.bar.style.width = Math.min(100, (feat.variance / featuresMap.variance.max) * 100) + '%';
        }
        if (feat.wl !== undefined) {
            featuresMap.wl.val.textContent = feat.wl.toFixed(4);
            featuresMap.wl.bar.style.width = Math.min(100, (feat.wl / featuresMap.wl.max) * 100) + '%';
        }
        if (feat.zc !== undefined) {
            featuresMap.zc.val.textContent = feat.zc;
            featuresMap.zc.bar.style.width = Math.min(100, (feat.zc / featuresMap.zc.max) * 100) + '%';
        }
        if (feat.ssc !== undefined) {
            featuresMap.ssc.val.textContent = feat.ssc;
            featuresMap.ssc.bar.style.width = Math.min(100, (feat.ssc / featuresMap.ssc.max) * 100) + '%';
        }

        // 4. Gesture Classification & Audio Trigger
        const cmdId = frame.command_id || 0;
        const gConf = GESTURE_CONFIG[cmdId] || GESTURE_CONFIG[0];
        const fusedCmdId = frame.fusion_command ? frame.fusion_command.id : cmdId;
        if (fusedCmdId !== lastCmd) {
            const cueFreqs = { 0: 260, 1: 380, 2: 680, 3: 880, 4: 760 };
            playBeep(cueFreqs[fusedCmdId] || 520, 0.05);
            lastCmd = fusedCmdId;
        }

        updateAudioSonification(feat.rms || 0);

        gestureName.textContent = gConf.name;
        gestureIcon.innerHTML = gConf.icon;
        gestureBadge.className = 'gesture-badge ' + gConf.cls;

        const conf = frame.confidence || 0.0;
        const pct = Math.round(conf * 100);
        confPct.textContent = pct + '%';
        confFill.style.width = pct + '%';

        if (cmdId === 0) {
            gestureSafePill.textContent = 'SAFE IDLE';
            gestureSafePill.style.color = 'var(--text-muted)';
            gestureSafePill.style.borderColor = 'var(--border-hairline)';
        } else if (conf >= 0.60) {
            gestureSafePill.textContent = 'GATE PASS (≥60%)';
            gestureSafePill.style.color = 'var(--accent-green)';
            gestureSafePill.style.borderColor = 'rgba(52, 211, 153, 0.4)';
        } else {
            gestureSafePill.textContent = 'CONFIDENCE FAIL (<60%)';
            gestureSafePill.style.color = 'var(--accent-red)';
            gestureSafePill.style.borderColor = 'rgba(244, 63, 94, 0.4)';
        }

        // 5. Softmax Multi-Class Probability
        const probs = frame.probabilities || {
            RELAX: cmdId === 1 ? conf : 0.25,
            GRASP: cmdId === 2 ? conf : 0.25,
            OPEN:  cmdId === 3 ? conf : 0.25,
            CLOSE: cmdId === 4 ? conf : 0.25
        };

        const activeName = gConf.name;
        for (const [key, item] of Object.entries(smItems)) {
            const p = (probs[key] !== undefined ? probs[key] : 0.0) * 100;
            item.val.textContent = p.toFixed(1) + '%';
            item.fill.style.width = Math.min(100, Math.max(1, p)) + '%';
            if (key === activeName) item.el.classList.add('active-class');
            else item.el.classList.remove('active-class');
        }

        // 6. Actuator Gauge & Hand
        updateServoGauge(frame.servo_angle !== undefined ? frame.servo_angle : 90, fusedCmdId);

        // Toggle animated hardware pipeline flow indicators
        if (connTxCore) {
            const txActive = (frame.hardware && frame.hardware.sending_end && frame.hardware.sending_end.status_code === 'online')
                || (frame.packets_received || 0) > 0
                || cameraActive;
            connTxCore.classList.toggle('is-flowing', Boolean(txActive && !emergencyStop));
        }
        if (connCoreRx) {
            const rxActive = !emergencyStop && (fusedCmdId > 0 || (frame.hardware_tx && (frame.hardware_tx.rate_hz || 0) > 0));
            connCoreRx.classList.toggle('is-flowing', Boolean(rxActive));
        }

        // 7. Telemetry & Diagnostic Metrics
        statPackets.textContent = frame.packets_received || 0;
        statRate.innerHTML = (frame.packet_rate_hz || 0).toFixed(1) + ' <small>Hz</small>';
        statSeq.textContent = frame.sequence_number || 0;

        if (frame.diagnostics) {
            statLatency.innerHTML = `${frame.diagnostics.pipeline_latency_ms} <small>ms</small>`;
            statInference.innerHTML = `${frame.diagnostics.inference_latency_us} <small>µs</small>`;
        }

        if (statCrc) {
            const rx = frame.packets_received || 0;
            const corrupt = frame.packets_corrupted || 0;
            const total = rx + corrupt;
            if (total > 0) {
                const validPct = Math.round((rx / total) * 100);
                statCrc.textContent = `${validPct}% VALID`;
                statCrc.className = corrupt > 0 ? 'stat-value status-bad' : 'stat-value status-good';
            } else {
                statCrc.textContent = '100% VALID';
                statCrc.className = 'stat-value status-good';
            }
        }

        if (frame.manual_override) {
            streamTag.textContent = 'MANUAL INJECTION';
            streamTag.style.color = 'var(--accent-amber)';
        } else if (frame.packets_received > 0) {
            streamTag.textContent = 'LIVE UDP STREAM';
            streamTag.style.color = 'var(--accent-green)';
        } else if (frame.waveform_source && frame.waveform_source.includes('LIVE')) {
            streamTag.textContent = 'LIVE WIRELESS ADC';
            streamTag.style.color = 'var(--accent-green)';
        } else {
            streamTag.textContent = cmdId === 0 ? 'SAFE IDLE' : 'SIMULATED DEMO';
            streamTag.style.color = 'var(--accent-cyan)';
        }

        // 8. Watchdog state
        if (frame.watchdog_timed_out) {
            watchdogBadge.classList.add('watchdog-alert');
            watchdogDot.className = 'badge-dot dot-offline';
            watchdogText.textContent = 'WATCHDOG: TIMEOUT (SAFE 90°)';
            statWatchdog.textContent = 'TRIGGERED (SAFE)';
            statWatchdog.className = 'stat-value status-bad';
        } else {
            watchdogBadge.classList.remove('watchdog-alert');
            watchdogDot.className = 'badge-dot dot-online';
            watchdogText.textContent = 'SAFETY WATCHDOG: ARMED';
            statWatchdog.textContent = 'ACTIVE (500ms)';
            statWatchdog.className = 'stat-value status-good';
        }

        // 9. Hardware Connection Status (Sending & Receiving Ends)
        if (frame.hardware) {
            const tx = frame.hardware.sending_end;
            const rx = frame.hardware.receiving_end;

            if (tx) {
                if (txDot) txDot.className = `badge-dot dot-${tx.status_code || 'simulated'}`;
                if (txStatusText) txStatusText.textContent = `TX SENSOR: ${tx.status || 'READY'}`;
                if (txCardDevice) txCardDevice.textContent = tx.device || 'Raspberry Pi Pico W';
                if (txCardStatus) txCardStatus.textContent = tx.status || 'READY';
                if (txCardDot) txCardDot.className = `badge-dot dot-${tx.status_code || 'simulated'}`;
                if (txCardPill) txCardPill.className = `hw-status-pill pill-${tx.status_code || 'simulated'}`;
                if (txCardSensor) txCardSensor.textContent = tx.sensor_type || 'EMG Sensor V3.0';
                if (txCardInterface) txCardInterface.textContent = tx.interface || 'Serial COM6';
                if (txCardSampling) txCardSampling.textContent = `${tx.sample_rate_hz || 500} Hz (Target 500 Hz)`;
                if (txCardHealth) txCardHealth.textContent = `SNR ${tx.signal_snr_db || 24.5} dB (${tx.status_code === 'online' ? 'Live Stream' : 'Emulated'})`;
            }

            if (rx) {
                if (rxDot) rxDot.className = `badge-dot dot-${rx.status_code || 'simulated'}`;
                if (rxStatusText) rxStatusText.textContent = `RX ACTUATOR: ${rx.status || 'READY'}`;
                if (rxCardDevice) rxCardDevice.textContent = rx.device || 'ESP32 DevKit V1 Actuator';
                if (rxCardStatus) rxCardStatus.textContent = rx.status || 'READY';
                if (rxCardDot) rxCardDot.className = `badge-dot dot-${rx.status_code || 'simulated'}`;
                if (rxCardPill) rxCardPill.className = `hw-status-pill pill-${rx.status_code || 'simulated'}`;
                if (rxCardMotor) rxCardMotor.textContent = rx.actuator_type || '5-Finger Prosthetic Servo';
                if (rxCardInterface) rxCardInterface.textContent = rx.interface || 'UDP 172.20.10.2:8888';
                if (rxCardPwm) rxCardPwm.textContent = `${rx.pwm_pin || 'GPIO 18'} • 50 Hz PWM`;
                if (rxCardWatchdog) {
                    rxCardWatchdog.textContent = rx.watchdog_triggered
                        ? 'TRIGGERED (Failsafe 90° Safe Position)'
                        : `ARMED (${rx.watchdog_timeout_ms || 500} ms Safe State)`;
                    rxCardWatchdog.className = rx.watchdog_triggered ? 'prop-val val-bad' : 'prop-val val-good';
                }
            }

            if (deckPortsSummary) {
                deckPortsSummary.textContent = `DETECTED COM PORTS: ${frame.hardware.detected_ports_summary || 'None'}`;
            }

            if (deckOverallStatus) {
                if (emergencyStop) {
                    deckOverallStatus.textContent = 'EMERGENCY STOP ACTIVE';
                    deckOverallStatus.className = 'deck-badge badge-alert';
                } else if (rx && rx.watchdog_triggered) {
                    deckOverallStatus.textContent = 'WATCHDOG FAILSAFE TRIGGERED';
                    deckOverallStatus.className = 'deck-badge badge-alert';
                } else if (tx && tx.status_code === 'online' && rx && rx.status_code === 'online') {
                    deckOverallStatus.textContent = 'HARDWARE FULLY SYNCHRONIZED';
                    deckOverallStatus.className = 'deck-badge badge-online';
                } else {
                    deckOverallStatus.textContent = 'HARDWARE LINK READY';
                    deckOverallStatus.className = 'deck-badge';
                }
            }
        }

        if (coreCardLatency && frame.diagnostics) {
            coreCardLatency.textContent = `< ${frame.diagnostics.pipeline_latency_ms} ms pipeline`;
        }

        // 10. Command Fusion & System Status Panels
        updateCommandPanelUI(frame);
        updateSystemStatusPanelUI(frame);

        // 11. Store for CSV Export
        if (telemetryHistory.length < MAX_CSV_HISTORY) {
            telemetryHistory.push({
                timestamp: new Date().toISOString(),
                seq: frame.sequence_number || 0,
                mode: fusionMode,
                camera_gesture: lastCommittedGesture,
                camera_conf: Number(cameraGestureConfidence.toFixed(3)),
                emg_command: gConf.name,
                final_command: frame.fusion_command ? frame.fusion_command.name : gConf.name,
                confidence: conf,
                servo_angle: frame.servo_angle,
                rms: feat.rms || 0,
                mav: feat.mav || 0,
                var: feat.variance || 0,
                wl: feat.wl || 0,
                zc: feat.zc || 0,
                ssc: feat.ssc || 0
            });
        }
    }

    // ============================================================
    // WebSocket Connection
    // ============================================================
    function connectWS() {
        const host = window.location.hostname || 'localhost';
        const wsUrl = `ws://${host}:8081`;

        ws = new WebSocket(wsUrl);

        ws.onopen = () => {
            wsDot.className = 'badge-dot dot-online';
            wsStatusText.textContent = 'CONNECTED';
            if (sysDataDot) sysDataDot.className = 'badge-dot dot-online';
            if (sysDataText) sysDataText.textContent = 'ACTIVE';

            // Push client fusion configuration and active camera state upon reconnect
            sendWsMessage({ action: 'set_mode', mode: fusionMode });
            sendWsMessage({ action: 'set_fusion_config', config: fusionConfig });
            if (cameraActive) {
                sendWsMessage({ action: 'camera_status', active: true, status: cameraStateLabel });
            }
        };

        ws.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                if (data.type === 'telemetry') {
                    onTelemetryFrame(data);
                } else if (data.type === 'calibration_progress') {
                    onCalibrationProgress(data);
                } else if (data.type === 'calibration_complete') {
                    onCalibrationComplete(data);
                }
            } catch (err) {
                console.error('Telemetry frame decode error:', err);
            }
        };

        ws.onclose = () => {
            wsDot.className = 'badge-dot dot-offline';
            wsStatusText.textContent = 'RECONNECTING...';
            if (sysDataDot) sysDataDot.className = 'badge-dot dot-offline';
            if (sysDataText) sysDataText.textContent = 'RECONNECTING';
            setTimeout(connectWS, 1200);
        };

        ws.onerror = () => {
            ws.close();
        };
    }

    // ============================================================
    // Event Listeners & UI Controls
    // ============================================================
    if (btnStartCamera) btnStartCamera.addEventListener('click', startCamera);
    if (btnStopCamera) btnStopCamera.addEventListener('click', stopCamera);

    // Operating Mode Buttons
    modeButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const mode = btn.getAttribute('data-mode');
            if (!mode) return;
            syncModeButtons(mode);
            sendWsMessage({ action: 'set_mode', mode });
        });
    });

    // Emergency Stop Toggle
    function toggleEmergencyStop() {
        applyEmergencyUI(!emergencyStop);
        if (emergencyStop) {
            sendWsMessage({ action: 'emergency_stop' });
            playBeep(220, 0.18, 'sawtooth');
        } else {
            sendWsMessage({ action: 'clear_emergency' });
            playBeep(520, 0.08, 'sine');
        }
    }

    if (btnEmergencyStop) {
        btnEmergencyStop.addEventListener('click', toggleEmergencyStop);
    }

    // Configurable Fusion Controls
    function pushFusionConfig() {
        sendWsMessage({ action: 'set_fusion_config', config: fusionConfig });
    }

    if (fusionPolicySelect) {
        fusionPolicySelect.addEventListener('change', () => {
            fusionConfig.policy = fusionPolicySelect.value;
            pushFusionConfig();
        });
    }

    if (sliderEmgThresh) {
        sliderEmgThresh.addEventListener('input', () => {
            const v = parseFloat(sliderEmgThresh.value);
            fusionConfig.emg_activation_threshold = v;
            if (valEmgThresh) valEmgThresh.textContent = `${v.toFixed(2)} V`;
            if (emgActivationThreshLabel) emgActivationThreshLabel.textContent = `Gate: ≥ ${v.toFixed(2)} V`;
            pushFusionConfig();
        });
    }

    if (sliderCamConf) {
        sliderCamConf.addEventListener('input', () => {
            const pct = parseInt(sliderCamConf.value, 10);
            fusionConfig.camera_min_confidence = pct / 100.0;
            if (valCamConf) valCamConf.textContent = `${pct}%`;
            if (cameraThresholdMarker) cameraThresholdMarker.style.left = `${pct}%`;
            if (cameraGateLabel) cameraGateLabel.textContent = `Min Confidence Gate (${pct}%)`;
            pushFusionConfig();
        });
    }

    if (sliderHoldFrames) {
        sliderHoldFrames.addEventListener('input', () => {
            const n = parseInt(sliderHoldFrames.value, 10);
            fusionConfig.gesture_hold_frames = n;
            if (valHoldFrames) valHoldFrames.textContent = `${n} frames`;
            pushFusionConfig();
        });
    }

    if (sliderTrackTimeout) {
        sliderTrackTimeout.addEventListener('input', () => {
            const ms = parseInt(sliderTrackTimeout.value, 10);
            fusionConfig.camera_tracking_timeout_ms = ms;
            if (valTrackTimeout) valTrackTimeout.textContent = `${ms} ms`;
            pushFusionConfig();
        });
    }

    if (inputEsp32Ip) inputEsp32Ip.addEventListener('input', () => { targetIpEdited = true; });
    if (inputEsp32Port) inputEsp32Port.addEventListener('input', () => { targetIpEdited = true; });

    if (btnApplyTarget) {
        btnApplyTarget.addEventListener('click', () => {
            const ip = (inputEsp32Ip ? inputEsp32Ip.value.trim() : '172.20.10.2') || '172.20.10.2';
            const port = parseInt(inputEsp32Port ? inputEsp32Port.value : '8888', 10) || 8888;
            targetIpEdited = false;
            sendWsMessage({ action: 'set_hardware_target', ip, port });
            btnApplyTarget.textContent = 'UPDATED';
            setTimeout(() => { btnApplyTarget.textContent = 'APPLY TARGET'; }, 1200);
        });
    }

    if (btnResetEmgStats) {
        btnResetEmgStats.addEventListener('click', () => {
            peakV = 0.0;
            sendWsMessage({ action: 'reset_emg_stats' });
        });
    }

    // Oscilloscope Pause & Mode Tabs
    btnPause.addEventListener('click', () => {
        isPaused = !isPaused;
        btnPause.textContent = isPaused ? 'Resume' : 'Pause';
        btnPause.style.color = isPaused ? 'var(--accent-red)' : 'var(--text-primary)';
    });

    function setScopeMode(mode) {
        scopeMode = mode;
        [tabTime, tabSpectrum, tabDual].forEach(t => t.classList.remove('active'));
        if (mode === 'time') tabTime.classList.add('active');
        else if (mode === 'spectrum') tabSpectrum.classList.add('active');
        else if (mode === 'dual') tabDual.classList.add('active');
        legendSpec.style.display = (mode === 'spectrum' || mode === 'dual') ? 'inline-flex' : 'none';
    }
    tabTime.addEventListener('click', () => setScopeMode('time'));
    tabSpectrum.addEventListener('click', () => setScopeMode('spectrum'));
    tabDual.addEventListener('click', () => setScopeMode('dual'));

    // Manual Gesture Buttons
    function sendManualCommand(cmdId) {
        if (emergencyStop && cmdId !== 0) {
            return; // Safety: ignore actuation injection during Emergency Stop
        }
        sendWsMessage({ action: 'manual_command', command_id: cmdId });
    }

    document.querySelectorAll('.btn-gesture').forEach(btn => {
        btn.addEventListener('click', () => {
            const cmdId = parseInt(btn.getAttribute('data-cmd'), 10);
            sendManualCommand(cmdId);
        });
    });

    // Training Modal
    btnOpenTrain.addEventListener('click', () => modalTrain.classList.add('open'));
    btnCloseModal.addEventListener('click', () => modalTrain.classList.remove('open'));
    btnCloseModalDone.addEventListener('click', () => modalTrain.classList.remove('open'));
    modalTrain.addEventListener('click', (e) => {
        if (e.target === modalTrain) modalTrain.classList.remove('open');
    });

    btnCopyTrainCmd.addEventListener('click', () => {
        navigator.clipboard.writeText(trainCmdText.textContent).then(() => {
            btnCopyTrainCmd.textContent = 'COPIED!';
            setTimeout(() => { btnCopyTrainCmd.textContent = 'COPY'; }, 1500);
        });
    });

    // Hardware Port Re-Scan Trigger
    if (btnScanPorts) {
        btnScanPorts.addEventListener('click', () => {
            btnScanPorts.textContent = 'Scanning...';
            sendWsMessage({ action: 'scan_hardware' });
            setTimeout(() => { btnScanPorts.textContent = 'Re-scan'; }, 800);
        });
    }

    // 1-Click Calibration Suite Controller
    const CALIB_GESTURE_ICONS = {
        RELAX: ICON_SVGS.RELAX,
        GRASP: ICON_SVGS.GRASP,
        OPEN: ICON_SVGS.OPEN,
        CLOSE: ICON_SVGS.CLOSE,
        TRAINING: ICON_SVGS.UNRECOGNIZED
    };

    if (btnStartCalib) {
        btnStartCalib.addEventListener('click', () => {
            if (ws && ws.readyState === WebSocket.OPEN) {
                btnStartCalib.disabled = true;
                btnStartCalib.textContent = 'CALIBRATION IN PROGRESS...';
                if (calibCompletePanel) calibCompletePanel.style.display = 'none';
                if (calibPanel) calibPanel.style.display = 'flex';
                sendWsMessage({ action: 'start_browser_calibration', duration: 4.0 });
            } else {
                alert('Telemetry server WebSocket is not connected! Please start server.py.');
            }
        });
    }

    function onCalibrationProgress(data) {
        if (!calibPanel) return;
        calibPanel.style.display = 'flex';
        if (calibCompletePanel) calibCompletePanel.style.display = 'none';

        if (calibPhasePill) calibPhasePill.textContent = `PHASE ${data.phase_num} / 4`;
        if (calibGestureTitle) calibGestureTitle.textContent = data.phase_name;
        if (calibGestureDesc) calibGestureDesc.textContent = data.phase_desc;
        if (calibGestureIcon) calibGestureIcon.innerHTML = CALIB_GESTURE_ICONS[data.phase_name] || ICON_SVGS.OPEN;

        if (data.state === 'countdown') {
            if (calibStatePill) {
                calibStatePill.textContent = 'COUNTDOWN';
                calibStatePill.style.color = 'var(--accent-amber)';
            }
            if (calibCountNumber) {
                calibCountNumber.textContent = data.countdown;
                calibCountNumber.style.color = 'var(--text-primary)';
            }
            if (calibCountLabel) calibCountLabel.textContent = 'HOLD POSITION';
            if (calibProgressPhase) calibProgressPhase.textContent = `Get ready for ${data.phase_name}...`;
            if (calibProgressPct) calibProgressPct.textContent = '0%';
            if (calibProgressFill) calibProgressFill.style.width = '0%';
            if (audioEnabled) playBeep(440, 0.04);
        } else if (data.state === 'recording') {
            if (calibStatePill) {
                calibStatePill.textContent = 'RECORDING';
                calibStatePill.style.color = 'var(--accent-emerald)';
            }
            if (calibCountNumber) {
                calibCountNumber.textContent = '●';
                calibCountNumber.style.color = 'var(--accent-red)';
            }
            if (calibCountLabel) calibCountLabel.textContent = 'ACTIVE EMG';
            if (calibProgressPhase) calibProgressPhase.textContent = `Recording ${data.phase_name} muscle activity...`;
            if (calibProgressPct) calibProgressPct.textContent = `${data.progress_pct}%`;
            if (calibProgressFill) calibProgressFill.style.width = `${data.progress_pct}%`;
        } else if (data.state === 'training') {
            if (calibStatePill) {
                calibStatePill.textContent = 'TRAINING';
                calibStatePill.style.color = 'var(--accent-cyan)';
            }
            if (calibCountNumber) {
                calibCountNumber.textContent = '⚙';
                calibCountNumber.style.color = 'var(--accent-cyan)';
            }
            if (calibCountLabel) calibCountLabel.textContent = 'DEEP MLP';
            if (calibProgressPhase) calibProgressPhase.textContent = 'Training Deep Multi-Layer Perceptron (6 → 16 → 12 → 4)...';
            if (calibProgressPct) calibProgressPct.textContent = '100%';
            if (calibProgressFill) calibProgressFill.style.width = '100%';
        }
    }

    function onCalibrationComplete(data) {
        if (calibPanel) calibPanel.style.display = 'none';
        if (calibCompletePanel) calibCompletePanel.style.display = 'flex';
        if (btnStartCalib) {
            btnStartCalib.disabled = false;
            btnStartCalib.textContent = 'Re-calibrate Arm';
        }

        if (calibAccBadge) calibAccBadge.textContent = `${data.accuracy}% ACCURACY`;
        if (calibCompleteMsg) calibCompleteMsg.textContent = data.message || 'Custom arm weights trained and exported!';

        if (calibConfusionGrid && data.confusion && data.confusion.length === 4) {
            calibConfusionGrid.innerHTML = '';
            const labels = ['RELAX', 'GRASP', 'OPEN', 'CLOSE'];
            for (let r = 0; r < 4; r++) {
                for (let c = 0; c < 4; c++) {
                    const cell = document.createElement('div');
                    const isDiag = (r === c);
                    cell.className = `matrix-cell ${isDiag ? 'diagonal' : ''}`;
                    cell.innerHTML = `
                        <span class="cell-label">${labels[r]}→${labels[c]}</span>
                        <span class="cell-val">${data.confusion[r][c]}</span>
                    `;
                    calibConfusionGrid.appendChild(cell);
                }
            }
        }

        if (audioEnabled) {
            playBeep(587, 0.08);
            setTimeout(() => playBeep(880, 0.15), 100);
        }
    }

    // CSV Exporter
    btnExportCsv.addEventListener('click', () => {
        if (telemetryHistory.length === 0) {
            alert('No telemetry samples collected yet!');
            return;
        }
        const headers = [
            'timestamp', 'sequence', 'mode', 'camera_gesture', 'camera_conf',
            'emg_command', 'final_command', 'confidence', 'servo_angle',
            'rms', 'mav', 'variance', 'wl', 'zc', 'ssc'
        ];
        const csvRows = [headers.join(',')];
        for (const row of telemetryHistory) {
            csvRows.push([
                row.timestamp, row.seq, row.mode, row.camera_gesture, row.camera_conf,
                row.emg_command, row.final_command, row.confidence, row.servo_angle,
                row.rms, row.mav, row.var, row.wl, row.zc, row.ssc
            ].join(','));
        }
        const blob = new Blob([csvRows.join('\n')], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `myosense_telemetry_${Date.now()}.csv`;
        a.click();
        URL.revokeObjectURL(url);
    });

    // Scanlines Toggle
    btnToggleScanlines.addEventListener('click', () => {
        const isShown = screenScanlines.style.display !== 'none';
        screenScanlines.style.display = isShown ? 'none' : 'block';
    });

    // Audio Feedback Toggle
    btnToggleAudio.addEventListener('click', () => {
        audioEnabled = !audioEnabled;
        audioIcon.innerHTML = audioEnabled ? ICON_SVGS.VOL_ON : ICON_SVGS.VOL_OFF;
        if (audioEnabled) {
            ensureAudioContext();
            playBeep(520, 0.08);
        } else {
            updateAudioSonification(0);
        }
    });

    // Global Keyboard Shortcuts
    window.addEventListener('keydown', (e) => {
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
        if (e.key === '1') sendManualCommand(1);
        else if (e.key === '2') sendManualCommand(2);
        else if (e.key === '3') sendManualCommand(3);
        else if (e.key === '4') sendManualCommand(4);
        else if (e.code === 'Space') {
            e.preventDefault();
            sendManualCommand(0);
        } else if (e.key === 'p' || e.key === 'P') {
            btnPause.click();
        } else if (e.key === 't' || e.key === 'T') {
            modalTrain.classList.toggle('open');
        } else if (e.key === 'c' || e.key === 'C') {
            if (cameraActive) stopCamera();
            else startCamera();
        } else if (e.key === 'm' || e.key === 'M') {
            const order = ['camera_only', 'emg_only', 'combined'];
            const next = order[(order.indexOf(fusionMode) + 1) % order.length];
            syncModeButtons(next);
            sendWsMessage({ action: 'set_mode', mode: next });
        } else if (e.key === 'Escape') {
            toggleEmergencyStop();
        }
    });

    // Boot
    syncModeButtons('combined');
    applyEmergencyUI(false);
    connectWS();

    // Expose read/test inspection interface for automated E2E verification
    window.__myosense = {
        classifyHandGesture,
        processSyntheticHandResults: (results) => onHandResults(results),
        getState: () => ({
            cameraActive,
            cameraStateLabel,
            lastCommittedGesture,
            cameraGestureConfidence,
            fusionMode,
            emergencyStop,
            currentSampleRateHz,
            targetAngle,
            telemetryCount: telemetryHistory.length
        }),
        setCameraActiveForTest: (active) => {
            cameraActive = Boolean(active);
            if (active) {
                lastHandSeenTime = Date.now();
                updateCameraStatusUI('ACTIVE');
                sendWsMessage({ action: 'camera_status', active: true, status: 'ACTIVE' });
            } else {
                updateCameraStatusUI('INACTIVE');
                sendWsMessage({ action: 'camera_status', active: false, status: 'INACTIVE' });
            }
        }
    };
})();
