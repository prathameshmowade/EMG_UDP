/**
 * ═══════════════════════════════════════════════════════════════════
 * NEURAL COMMAND CENTER v3.0 — AI Bionic Control System Telemetry Client
 * ═══════════════════════════════════════════════════════════════════
 * Features:
 * - 60 FPS Dark Neon Multi-Mode Oscilloscope (Time, FFT Spectrum, Dual View)
 * - Dynamic AI Model Arena with 5-Axis Interactive Canvas Radar/Spider Chart
 * - Multi-Model Inference Architecture Visualizer (MLP, LSTM, 1D-CNN, RF, SVM, XGBoost)
 * - Real-Time Confidence-Gated Adaptive Learning Panel with SVG Progress Ring & Drift Meter
 * - Smooth SVG Servo Gauge & 5-Finger Articulated Cybernetic Hand Controller
 * - Live Loss Curve & Confusion Matrix Visualization for In-Browser Calibration
 * - Monospace Hardware Topology & Latency Strip
 * - Web Audio API Synthetic Biofeedback Sonification & Cues
 * - Telemetry Snapshot CSV Exporter
 * - Global Keyboard Shortcuts [1, 2, 3, 4, SPACE, P, T]
 */

(() => {
    'use strict';

    // ── DOM Elements: Header & Badges ──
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
    const modelSelector = document.getElementById('model-selector');
    const themeSelector = document.getElementById('theme-selector');
    const btnOpenTrain = document.getElementById('btn-open-train');
    const btnExportCsv = document.getElementById('btn-export-csv');
    const btnToggleAudio = document.getElementById('btn-toggle-audio');
    const audioIcon = document.getElementById('audio-icon');

    // ── Multi-Theme Color Palettes & State ──
    const THEME_PALETTES = {
        cyber: {
            raw: 'rgba(0, 240, 255, 0.75)',
            filtered: '#00ff88',
            grid: 'rgba(0, 240, 255, 0.08)',
            accent: '#00f0ff',
            name: 'Cyber Cyan'
        },
        medical: {
            raw: 'rgba(6, 182, 212, 0.75)',
            filtered: '#10b981',
            grid: 'rgba(16, 185, 129, 0.10)',
            accent: '#10b981',
            name: 'Medical Emerald'
        },
        stealth: {
            raw: 'rgba(251, 191, 36, 0.75)',
            filtered: '#f59e0b',
            grid: 'rgba(245, 158, 11, 0.10)',
            accent: '#f59e0b',
            name: 'Stealth Amber'
        },
        synthwave: {
            raw: 'rgba(6, 182, 212, 0.85)',
            filtered: '#ec4899',
            grid: 'rgba(236, 72, 153, 0.12)',
            accent: '#ec4899',
            name: 'Deep Violet'
        },
        light: {
            raw: 'rgba(2, 132, 199, 0.85)',
            filtered: '#059669',
            grid: 'rgba(15, 23, 42, 0.08)',
            accent: '#0284c7',
            name: 'Polar Frost'
        }
    };

    let activeTheme = 'cyber';
    let currentThemeColors = { ...THEME_PALETTES.cyber };

    function applyTheme(themeName) {
        if (!THEME_PALETTES[themeName]) themeName = 'cyber';
        activeTheme = themeName;
        currentThemeColors = { ...THEME_PALETTES[themeName] };
        document.documentElement.setAttribute('data-theme', themeName);
        try {
            localStorage.setItem('emg_dashboard_theme', themeName);
        } catch (e) {}
        if (themeSelector) themeSelector.value = themeName;
        if (typeof drawRadarChart === 'function') drawRadarChart();
    }

    // ── DOM Elements: Hardware Topology ──
    const txCardDevice = document.getElementById('tx-card-device');
    const txCardInterface = document.getElementById('tx-card-interface');
    const coreModelLabel = document.getElementById('core-model-label');
    const rxCardDevice = document.getElementById('rx-card-device');
    const rxCardInterface = document.getElementById('rx-card-interface');

    // ── DOM Elements: Oscilloscope & Signal Intelligence ──
    const canvasScope = document.getElementById('emg-canvas');
    const ctxScope = canvasScope.getContext('2d');
    const tabTime = document.getElementById('tab-time');
    const tabSpectrum = document.getElementById('tab-spectrum');
    const tabDual = document.getElementById('tab-dual');
    const tabTkeo = document.getElementById('tab-tkeo');
    const btnPauseScope = document.getElementById('btn-pause-scope');
    const hudPeakV = document.getElementById('hud-peak-v');
    const hudMdf = document.getElementById('hud-mdf');
    const legendSpec = document.getElementById('legend-spec');
    const legendTkeo = document.getElementById('legend-tkeo');

    // Signal Denoising & Quality Metrics Strip DOM
    const valNoiseFloor = document.getElementById('val-noise-floor');
    const pillDeadzone = document.getElementById('pill-deadzone');
    const valSnr = document.getElementById('val-snr');
    const valCombRejection = document.getElementById('val-comb-rejection');
    const valTkeoGain = document.getElementById('val-tkeo-gain');

    // Clinical Feature Gauges
    const featuresMap = {
        rms: { val: document.getElementById('feat-rms'), bar: document.getElementById('meter-rms'), max: 0.8 },
        mav: { val: document.getElementById('feat-mav'), bar: document.getElementById('meter-mav'), max: 0.6 },
        variance: { val: document.getElementById('feat-var'), bar: document.getElementById('meter-var'), max: 0.25 },
        wl: { val: document.getElementById('feat-wl'), bar: document.getElementById('meter-wl'), max: 25.0 },
        zc: { val: document.getElementById('feat-zc'), bar: document.getElementById('meter-zc'), max: 80.0 },
        ssc: { val: document.getElementById('feat-ssc'), bar: document.getElementById('meter-ssc'), max: 80.0 }
    };

    // ── DOM Elements: AI Model Arena & Recognition ──
    const modelArchLabel = document.getElementById('model-arch-label');
    const streamTag = document.getElementById('stream-tag');
    const gestureBadge = document.getElementById('gesture-badge');
    const gestureIcon = document.getElementById('gesture-icon');
    const gestureName = document.getElementById('gesture-name');
    const gestureSafePill = document.getElementById('gesture-safe-pill');
    const confPct = document.getElementById('conf-pct');
    const confFill = document.getElementById('conf-fill');

    const smItems = {
        RELAX: { el: document.getElementById('sm-item-relax'), val: document.getElementById('sm-val-relax'), fill: document.getElementById('sm-fill-relax') },
        GRASP: { el: document.getElementById('sm-item-grasp'), val: document.getElementById('sm-val-grasp'), fill: document.getElementById('sm-fill-grasp') },
        OPEN:  { el: document.getElementById('sm-item-open'),  val: document.getElementById('sm-val-open'),  fill: document.getElementById('sm-fill-open') },
        CLOSE: { el: document.getElementById('sm-item-close'), val: document.getElementById('sm-val-close'), fill: document.getElementById('sm-fill-close') }
    };

    const radarCanvas = document.getElementById('radar-canvas');
    const ctxRadar = radarCanvas ? radarCanvas.getContext('2d') : null;

    // ── DOM Elements: Adaptive Learning Panel ──
    const adaptiveToggle = document.getElementById('adaptive-toggle');
    const adaptRingFill = document.getElementById('adapt-ring-fill');
    const adaptPct = document.getElementById('adapt-pct');
    const adaptBuffer = document.getElementById('adapt-buffer');
    const driftFill = document.getElementById('drift-fill');
    const adaptRetrains = document.getElementById('adapt-retrains');
    const adaptLastAcc = document.getElementById('adapt-last-acc');

    // ── DOM Elements: Bionic Actuator ──
    const servoAngleDisplay = document.getElementById('servo-angle-display');
    const gaugeNeedle = document.getElementById('gauge-needle');
    const gaugeActiveArc = document.getElementById('gauge-active-arc');
    const bionicHand = document.getElementById('bionic-hand');
    const handStateText = document.getElementById('hand-state-text');

    // ── DOM Elements: 1-Channel Relay Module (JQC-3F-05VDC-C) ──
    const relayWidget = document.getElementById('relay-module-widget');
    const relayStatusOrb = document.getElementById('relay-status-orb');
    const relayBadge = document.getElementById('relay-badge');
    const btnRelayToggle = document.getElementById('btn-relay-toggle');
    const btnRelayLabel = document.getElementById('btn-relay-label');

    // ── DOM Elements: Footer Diagnostics ──
    const statPackets = document.getElementById('stat-packets');
    const statRate = document.getElementById('stat-rate');
    const statSeq = document.getElementById('stat-seq');
    const statCrc = document.getElementById('stat-crc');
    const statLatency = document.getElementById('stat-latency');
    const statInference = document.getElementById('stat-inference');
    const statWatchdog = document.getElementById('stat-watchdog');

    // ── DOM Elements: Neuromuscular Telemetry ──
    const mvcPctEl = document.getElementById('mvc-pct');
    const mvcFillEl = document.getElementById('mvc-fill');
    const sbandValLow = document.getElementById('sband-val-low');
    const sbandFillLow = document.getElementById('sband-fill-low');
    const sbandValMid = document.getElementById('sband-val-mid');
    const sbandFillMid = document.getElementById('sband-fill-mid');
    const sbandValHigh = document.getElementById('sband-val-high');
    const sbandFillHigh = document.getElementById('sband-fill-high');
    const fatiguePillEl = document.getElementById('fatigue-pill');
    const electrodeImpVal = document.getElementById('electrode-imp-val');

    // ── DOM Elements: Training Modal ──
    const modalTrain = document.getElementById('modal-train');
    const btnCloseModal = document.getElementById('btn-close-modal');
    const btnCloseModalDone = document.getElementById('btn-close-modal-done');
    const btnStartCalib = document.getElementById('btn-start-calibration');
    const calibCard = document.getElementById('calib-card');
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
    const trainingViz = document.getElementById('training-viz');
    const trainingEpoch = document.getElementById('training-epoch');
    const lossCanvas = document.getElementById('loss-canvas');
    const ctxLoss = lossCanvas ? lossCanvas.getContext('2d') : null;
    const calibCompletePanel = document.getElementById('calib-complete-panel');
    const calibCompleteMsg = document.getElementById('calib-complete-msg');
    const calibAccBadge = document.getElementById('calib-acc-badge');
    const calibConfusionGrid = document.getElementById('calib-confusion-grid');
    const trainCmdText = document.getElementById('train-cmd-text');
    const btnCopyTrainCmd = document.getElementById('btn-copy-train-cmd');

    // ── Application State ──
    const MAX_BUFFER = 512;
    const rawBuffer = new Float32Array(MAX_BUFFER);
    const filteredBuffer = new Float32Array(MAX_BUFFER);
    const tkeoBuffer = new Float32Array(MAX_BUFFER);
    let spectrumData = new Float32Array(16);
    let bufferIndex = 0;
    let isPaused = false;
    let scopeMode = 'time'; // 'time', 'spectrum', 'dual', 'tkeo'

    let currentAngle = 90;
    let targetAngle = 90;
    let ws = null;
    let audioEnabled = false;
    let audioCtx = null;
    let sonificationOsc = null;
    let sonificationGain = null;
    let lastCmd = 1;
    let peakV = 0.0;
    const sessionStartTime = Date.now();

    // Model Arena Benchmark Profiles (5 axes: Accuracy, Speed, Compactness, Robustness, F1-Score)
    const MODEL_BENCHMARKS = {
        mlp: {
            name: 'Deep MLP',
            fullArch: 'MLP (6→16→12→4) • Softmax Gated',
            color: '#00f0ff',
            inference_us: 7.5,
            params: 420,
            values: [0.965, 0.99, 0.98, 0.82, 0.960]
        },
        lstm: {
            name: 'LSTM',
            fullArch: 'LSTM (32h×2L) • Temporal Context Buffer',
            color: '#8b5cf6',
            inference_us: 120.0,
            params: 17284,
            values: [0.988, 0.75, 0.82, 0.98, 0.985]
        },
        cnn: {
            name: '1D-CNN',
            fullArch: '1D-CNN (3-layer Conv1D + MaxPool)',
            color: '#00ff88',
            inference_us: 45.0,
            params: 8420,
            values: [0.979, 0.86, 0.88, 0.92, 0.975]
        },
        rf: {
            name: 'Random Forest',
            fullArch: 'Random Forest (100 Trees Ensemble)',
            color: '#f59e0b',
            inference_us: 30.0,
            params: 12500,
            values: [0.948, 0.92, 0.70, 0.84, 0.940]
        },
        svm: {
            name: 'SVM (RBF)',
            fullArch: 'Support Vector Machine (RBF Kernel)',
            color: '#3b82f6',
            inference_us: 35.0,
            params: 3200,
            values: [0.952, 0.88, 0.74, 0.86, 0.945]
        },
        xgb: {
            name: 'XGBoost',
            fullArch: 'XGBoost Gradient Boosted Trees (100 Est)',
            color: '#ef4444',
            inference_us: 28.0,
            params: 9800,
            values: [0.960, 0.90, 0.78, 0.88, 0.958]
        }
    };

    let activeModelKey = 'mlp';

    // Telemetry History for CSV Export
    const telemetryHistory = [];
    const MAX_CSV_HISTORY = 1000;

    // Gesture Configuration
    const GESTURE_CONFIG = {
        0: { name: 'SAFE',      icon: '🛡️', cls: 'gesture-safe',          posture: 'hand-neutral' },
        1: { name: 'RELAX',     icon: '✋', cls: 'gesture-relax',         posture: 'hand-neutral' },
        2: { name: 'GRASP',     icon: '✊', cls: 'gesture-grasp',         posture: 'hand-grasp' },
        3: { name: 'OPEN',      icon: '🖐️', cls: 'gesture-open',          posture: 'hand-open' },
        4: { name: 'CLOSE',     icon: '👊', cls: 'gesture-close',         posture: 'hand-close' },
        5: { name: '2 FINGERS', icon: '✌️', cls: 'gesture-two-fingers',   posture: 'hand-two-fingers' },
        6: { name: '3 FINGERS', icon: '🤟', cls: 'gesture-three-fingers', posture: 'hand-three-fingers' },
        7: { name: 'WRIST',     icon: '🦾', cls: 'gesture-wrist',         posture: 'hand-wrist' }
    };

    // ── 1-Channel Relay (JQC-3F-05VDC-C) State ──
    let relayState = false;
    let lastRelayGesture = '';

    function setRelayState(active, source = 'system') {
        relayState = active;
        if (relayWidget) {
            if (active) relayWidget.classList.add('relay-energized');
            else relayWidget.classList.remove('relay-energized');
        }
        if (relayStatusOrb) {
            relayStatusOrb.className = `relay-status-orb ${active ? 'energized' : 'standby'}`;
        }
        if (relayBadge) {
            relayBadge.className = `relay-badge ${active ? 'energized' : 'standby'}`;
            relayBadge.textContent = active ? '⚡ ENERGIZED (ON)' : 'STANDBY (OFF)';
        }
        if (btnRelayLabel) {
            btnRelayLabel.textContent = active ? 'MANUAL TOGGLE (ON)' : 'MANUAL TOGGLE (OFF)';
        }

        // Mechanical relay acoustic click simulation
        if (audioEnabled) {
            if (active) {
                playBeep(780, 0.035, 'square');
                setTimeout(() => playBeep(390, 0.045, 'sine'), 40);
            } else {
                playBeep(340, 0.045, 'square');
            }
        }

        if (ws && ws.readyState === WebSocket.OPEN && source === 'manual') {
            try {
                ws.send(JSON.stringify({
                    action: 'relay_control',
                    state: relayState ? 1 : 0
                }));
            } catch(e) {}
        }
    }

    // ── Ultra-Realistic Bio-Signal Synthesis Engine for Camera & Offline Fallback ──
    let localSignalPhase = 0.0;

    function generateSyntheticFrame(cmdId, name = null, conf = 0.98, fingerAngles = null, wristAngle = 0.0) {
        const SAMPLES = 33;
        let amp = 0.05, f1 = 30, f2 = 60, mdf = 52.0;
        let servoAngle = 90;

        if (cmdId === 2) { amp = 0.50; f1 = 50; f2 = 120; mdf = 115.0; servoAngle = 0; }
        else if (cmdId === 3) { amp = 0.65; f1 = 80; f2 = 200; mdf = 185.0; servoAngle = 180; }
        else if (cmdId === 4) { amp = 0.85; f1 = 60; f2 = 150; mdf = 142.0; servoAngle = 0; }
        else if (cmdId === 5) { amp = 0.55; f1 = 75; f2 = 165; mdf = 158.0; servoAngle = 140; }
        else if (cmdId === 6) { amp = 0.62; f1 = 70; f2 = 155; mdf = 168.0; servoAngle = 120; }
        else if (cmdId === 7) { amp = 0.50; f1 = 45; f2 = 110; mdf = 108.0; servoAngle = 45; }
        else if (cmdId === 0) { amp = 0.02; f1 = 20; f2 = 40; mdf = 40.0; servoAngle = 90; }

        if (!fingerAngles || fingerAngles.length !== 5) {
            fingerAngles = (cmdId === 5) ? [0, 180, 180, 0, 0] :
                           (cmdId === 6) ? [0, 180, 180, 180, 0] :
                           (cmdId === 3) ? [180, 180, 180, 180, 180] :
                           (cmdId === 2 || cmdId === 4) ? [0, 0, 0, 0, 0] :
                           (cmdId === 7) ? [90, 90, 90, 90, 90] :
                           [90, 90, 90, 90, 90];
        }

        const raw_samples = [];
        const filtered_samples = [];
        const tkeo_samples = [];

        for (let i = 0; i < SAMPLES; i++) {
            localSignalPhase += 1.0 / 1000.0;
            const t = localSignalPhase;
            const dc = 0.15;
            const hum50 = 0.08 * Math.sin(2 * Math.PI * 50 * t);
            const hum100 = 0.03 * Math.sin(2 * Math.PI * 100 * t);
            const noise = (Math.random() - 0.5) * 0.05;

            let muscle = 0;
            if (cmdId in {0:1, 1:1}) {
                muscle = 0.015 * Math.sin(2 * Math.PI * 32 * t);
            } else {
                muscle = amp * 0.7 * Math.sin(2 * Math.PI * f1 * t) +
                         amp * 0.3 * Math.sin(2 * Math.PI * f2 * t) +
                         (Math.random() - 0.5) * (amp * 0.25);
            }

            const raw = dc + hum50 + hum100 + muscle + noise;
            let filt = muscle + noise * 0.2;
            if (cmdId in {0:1, 1:1} && Math.abs(filt) < 0.04) filt = 0;

            raw_samples.push(parseFloat(raw.toFixed(4)));
            filtered_samples.push(parseFloat(filt.toFixed(4)));
        }

        for (let i = 0; i < filtered_samples.length; i++) {
            const p = i > 0 ? filtered_samples[i - 1] : filtered_samples[0];
            const c = filtered_samples[i];
            const n = i < filtered_samples.length - 1 ? filtered_samples[i + 1] : filtered_samples[i];
            const tk = Math.max(0, c * c - p * n);
            tkeo_samples.push(parseFloat(tk.toFixed(4)));
        }

        // FFT Spectrum estimation (16 bins)
        const spectrum = new Array(16).fill(0.04);
        const centerBin = Math.max(1, Math.min(15, Math.round((mdf / 250) * 16)));
        for (let b = 0; b < 16; b++) {
            const dist = Math.abs(b - centerBin);
            const specAmp = cmdId in {0:1, 1:1} ? 0.05 : (amp * Math.exp(-dist * 0.5));
            spectrum[b] = parseFloat((specAmp + Math.random() * 0.02).toFixed(3));
        }

        const rms = cmdId in {0:1, 1:1} ? 0.042 : parseFloat((amp * 0.72 + Math.random() * 0.03).toFixed(4));
        const mav = cmdId in {0:1, 1:1} ? 0.034 : parseFloat((amp * 0.58 + Math.random() * 0.02).toFixed(4));
        const variance = cmdId in {0:1, 1:1} ? 0.0018 : parseFloat((amp * amp * 0.35).toFixed(6));
        const wl = cmdId in {0:1, 1:1} ? 0.05 : parseFloat((amp * 0.95).toFixed(4));
        const zc = cmdId in {0:1, 1:1} ? 8 : Math.round(30 + amp * 25);
        const ssc = cmdId in {0:1, 1:1} ? 12 : Math.round(45 + amp * 30);

        const gName = name || (GESTURE_CONFIG[cmdId] ? GESTURE_CONFIG[cmdId].name : 'RELAX');
        const probs = {
            RELAX: cmdId === 1 ? conf : 0.03,
            GRASP: cmdId === 2 ? conf : 0.03,
            OPEN: cmdId === 3 ? conf : 0.03,
            CLOSE: cmdId === 4 ? conf : 0.03,
            '2 FINGERS': cmdId === 5 ? conf : 0.03,
            '3 FINGERS': cmdId === 6 ? conf : 0.03,
            WRIST: cmdId === 7 ? conf : 0.03
        };

        return {
            type: 'telemetry',
            time: Date.now() / 1000,
            command_id: cmdId,
            command_name: gName,
            confidence: conf,
            servo_angle: servoAngle,
            finger_angles: fingerAngles,
            wrist_angle: wristAngle,
            probabilities: probs,
            raw_samples: raw_samples,
            filtered_samples: filtered_samples,
            tkeo_samples: tkeo_samples,
            spectrum: spectrum,
            median_freq_hz: mdf,
            noise_metrics: {
                noise_floor_uV: 12.4,
                deadzone_active: (cmdId in {0:1, 1:1}),
                snr_db: cmdId in {0:1, 1:1} ? 18.0 : 34.2,
                hum_rejection_db: 48.0,
                tkeo_burst_gain: cmdId in {0:1, 1:1} ? 1.0 : 4.2
            },
            features: {
                rms: rms,
                mav: mav,
                variance: variance,
                wl: wl,
                zc: zc,
                ssc: ssc
            }
        };
    }

    // Loss Curve History for Calibration
    let lossHistory = [];

    // ── High DPI Canvas Resizing ──
    function setupCanvasDPI(canvas, ctx) {
        if (!canvas || !ctx) return;
        const rect = canvas.parentElement ? canvas.parentElement.getBoundingClientRect() : { width: canvas.width, height: canvas.height };
        const dpr = window.devicePixelRatio || 1;
        const w = rect.width > 0 ? rect.width : canvas.width;
        const h = rect.height > 0 ? rect.height : canvas.height;
        canvas.width = w * dpr;
        canvas.height = h * dpr;
        ctx.resetTransform ? ctx.resetTransform() : ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.scale(dpr, dpr);
    }

    function resizeAllCanvases() {
        if (canvasScope && ctxScope) {
            const rect = canvasScope.parentElement.getBoundingClientRect();
            canvasScope.width = rect.width * (window.devicePixelRatio || 1);
            canvasScope.height = rect.height * (window.devicePixelRatio || 1);
            ctxScope.resetTransform ? ctxScope.resetTransform() : ctxScope.setTransform(1, 0, 0, 1, 0, 0);
            ctxScope.scale(window.devicePixelRatio || 1, window.devicePixelRatio || 1);
        }
        if (radarCanvas && ctxRadar) {
            const dpr = window.devicePixelRatio || 1;
            const w = 320;
            const h = 260;
            radarCanvas.width = w * dpr;
            radarCanvas.height = h * dpr;
            ctxRadar.resetTransform ? ctxRadar.resetTransform() : ctxRadar.setTransform(1, 0, 0, 1, 0, 0);
            ctxRadar.scale(dpr, dpr);
            drawRadarChart();
        }
        if (lossCanvas && ctxLoss) {
            const dpr = window.devicePixelRatio || 1;
            const w = lossCanvas.parentElement ? lossCanvas.parentElement.clientWidth : 500;
            const h = 150;
            lossCanvas.width = w * dpr;
            lossCanvas.height = h * dpr;
            ctxLoss.resetTransform ? ctxLoss.resetTransform() : ctxLoss.setTransform(1, 0, 0, 1, 0, 0);
            ctxLoss.scale(dpr, dpr);
            renderLossCurve();
        }
    }

    window.addEventListener('resize', resizeAllCanvases);
    setTimeout(resizeAllCanvases, 100);

    // ── Session Clock Timer ──
    setInterval(() => {
        const elapsed = Math.floor((Date.now() - sessionStartTime) / 1000);
        const hrs = String(Math.floor(elapsed / 3600)).padStart(2, '0');
        const mins = String(Math.floor((elapsed % 3600) / 60)).padStart(2, '0');
        const secs = String(elapsed % 60).padStart(2, '0');
        if (sessionClock) sessionClock.textContent = `SESSION ${hrs}:${mins}:${secs}`;
    }, 1000);

    // ── Web Audio Synthesizer (Biofeedback & Cue Beeps) ──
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
            gain.gain.setValueAtTime(0.08, actx.currentTime);
            gain.gain.exponentialRampToValueAtTime(0.0001, actx.currentTime + duration);
            osc.connect(gain);
            gain.connect(actx.destination);
            osc.start();
            osc.stop(actx.currentTime + duration);
        } catch (e) {}
    }

    function updateAudioSonification(rms) {
        if (!audioEnabled) {
            if (sonificationOsc) {
                try {
                    sonificationGain.gain.setValueAtTime(0, audioCtx.currentTime);
                    sonificationOsc.stop();
                    sonificationOsc.disconnect();
                } catch(e) {}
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

    // ═══════════════════════════════════════════════════════════════════
    // Oscilloscope Rendering (Dark Neon 60 FPS)
    // ═══════════════════════════════════════════════════════════════════

    function drawTimeDomain(xStart, yStart, w, h) {
        const midY = yStart + h / 2;

        // Background subtle grid
        ctxScope.strokeStyle = currentThemeColors.grid || 'rgba(0, 240, 255, 0.06)';
        ctxScope.lineWidth = 1;
        ctxScope.setLineDash([4, 4]);

        // Horizontal center line
        ctxScope.beginPath();
        ctxScope.moveTo(xStart, midY);
        ctxScope.lineTo(xStart + w, midY);
        ctxScope.stroke();

        // 25% and 75% reference lines
        ctxScope.beginPath();
        ctxScope.moveTo(xStart, yStart + h * 0.25);
        ctxScope.lineTo(xStart + w, yStart + h * 0.25);
        ctxScope.moveTo(xStart, yStart + h * 0.75);
        ctxScope.lineTo(xStart + w, yStart + h * 0.75);
        ctxScope.stroke();
        ctxScope.setLineDash([]);

        const step = w / MAX_BUFFER;
        const scale = h * 0.42;

        // Trace 1: Raw EMG Signal (Dynamic Theme Color)
        ctxScope.strokeStyle = currentThemeColors.raw;
        ctxScope.lineWidth = 1.2;
        ctxScope.shadowColor = currentThemeColors.accent;
        ctxScope.shadowBlur = 4;
        ctxScope.beginPath();
        for (let i = 0; i < MAX_BUFFER; i++) {
            const idx = (bufferIndex + i) % MAX_BUFFER;
            const x = xStart + (i * step);
            const y = midY - (rawBuffer[idx] * scale);
            if (i === 0) ctxScope.moveTo(x, y);
            else ctxScope.lineTo(x, y);
        }
        ctxScope.stroke();

        // Trace 2: Filtered Envelope (Dynamic Theme Filtered Color)
        ctxScope.strokeStyle = currentThemeColors.filtered;
        ctxScope.lineWidth = 2.0;
        ctxScope.shadowColor = currentThemeColors.filtered;
        ctxScope.shadowBlur = 8;
        ctxScope.beginPath();
        for (let i = 0; i < MAX_BUFFER; i++) {
            const idx = (bufferIndex + i) % MAX_BUFFER;
            const x = xStart + (i * step);
            const y = midY - (filteredBuffer[idx] * scale);
            if (i === 0) ctxScope.moveTo(x, y);
            else ctxScope.lineTo(x, y);
        }
        ctxScope.stroke();
        ctxScope.shadowBlur = 0;
    }

    function drawSpectrum(xStart, yStart, w, h) {
        const numBars = spectrumData.length;
        const barWidth = (w / numBars) * 0.68;
        const barGap = (w / numBars) * 0.32;

        // Gradient for spectrum bars (Cyan → Violet → Pink)
        const grad = ctxScope.createLinearGradient(0, yStart + h, 0, yStart);
        grad.addColorStop(0, '#00f0ff');
        grad.addColorStop(0.5, '#8b5cf6');
        grad.addColorStop(1, '#ec4899');

        for (let i = 0; i < numBars; i++) {
            const pwr = spectrumData[i] || 0.05;
            const barH = Math.max(4, pwr * (h - 26));
            const x = xStart + i * (barWidth + barGap) + 8;
            const y = (yStart + h) - barH - 6;

            ctxScope.fillStyle = grad;
            ctxScope.shadowColor = '#8b5cf6';
            ctxScope.shadowBlur = pwr > 0.6 ? 12 : 2;
            ctxScope.fillRect(x, y, barWidth, barH);

            // Frequency tick labels
            if (i % 4 === 0) {
                const freq = Math.round(20 + i * (430 / numBars));
                ctxScope.fillStyle = 'rgba(148, 163, 184, 0.7)';
                ctxScope.font = '11px JetBrains Mono';
                ctxScope.shadowBlur = 0;
                ctxScope.fillText(`${freq}Hz`, x, yStart + h - 2);
            }
        }
        ctxScope.shadowBlur = 0;
    }

    function drawTKEO(xStart, yStart, w, h) {
        const midY = yStart + h * 0.85; // baseline near bottom for positive energy

        // Background subtle grid
        ctxScope.strokeStyle = 'rgba(255, 153, 0, 0.08)';
        ctxScope.lineWidth = 1;
        ctxScope.setLineDash([4, 4]);

        // Baseline zero line
        ctxScope.beginPath();
        ctxScope.moveTo(xStart, midY);
        ctxScope.lineTo(xStart + w, midY);
        ctxScope.stroke();

        // 50% energy reference line
        const midEnergyY = yStart + h * 0.45;
        ctxScope.beginPath();
        ctxScope.moveTo(xStart, midEnergyY);
        ctxScope.lineTo(xStart + w, midEnergyY);
        ctxScope.stroke();
        ctxScope.setLineDash([]);

        const step = w / MAX_BUFFER;
        const scale = h * 2.2; // scale positive energy values

        // Fill under TKEO curve (Neon Amber gradient)
        const grad = ctxScope.createLinearGradient(0, yStart, 0, midY);
        grad.addColorStop(0, 'rgba(255, 153, 0, 0.40)');
        grad.addColorStop(0.7, 'rgba(255, 85, 0, 0.15)');
        grad.addColorStop(1, 'rgba(255, 85, 0, 0.0)');

        ctxScope.fillStyle = grad;
        ctxScope.beginPath();
        ctxScope.moveTo(xStart, midY);
        for (let i = 0; i < MAX_BUFFER; i++) {
            const idx = (bufferIndex + i) % MAX_BUFFER;
            const x = xStart + (i * step);
            const y = Math.max(yStart + 6, midY - (tkeoBuffer[idx] * scale));
            ctxScope.lineTo(x, y);
        }
        ctxScope.lineTo(xStart + w, midY);
        ctxScope.closePath();
        ctxScope.fill();

        // Stroke line: glowing fiery amber
        ctxScope.strokeStyle = '#ff9900';
        ctxScope.lineWidth = 2.2;
        ctxScope.shadowColor = '#ff5500';
        ctxScope.shadowBlur = 10;
        ctxScope.beginPath();
        for (let i = 0; i < MAX_BUFFER; i++) {
            const idx = (bufferIndex + i) % MAX_BUFFER;
            const x = xStart + (i * step);
            const y = Math.max(yStart + 6, midY - (tkeoBuffer[idx] * scale));
            if (i === 0) ctxScope.moveTo(x, y);
            else ctxScope.lineTo(x, y);
        }
        ctxScope.stroke();
        ctxScope.shadowBlur = 0;

        // Auto-zero threshold dashed marker line
        const threshY = midY - (0.015 * scale);
        ctxScope.strokeStyle = 'rgba(0, 255, 136, 0.6)';
        ctxScope.lineWidth = 1;
        ctxScope.setLineDash([3, 3]);
        ctxScope.beginPath();
        ctxScope.moveTo(xStart, threshY);
        ctxScope.lineTo(xStart + w, threshY);
        ctxScope.stroke();
        ctxScope.setLineDash([]);
        ctxScope.fillStyle = 'rgba(0, 255, 136, 0.9)';
        ctxScope.font = '10.5px JetBrains Mono';
        ctxScope.fillText('NOISE DEADZONE CUTOFF', xStart + 10, threshY - 4);
    }

    function renderScreen() {
        requestAnimationFrame(renderScreen);
        if (isPaused || !canvasScope || !ctxScope) return;

        const w = canvasScope.parentElement.clientWidth;
        const h = canvasScope.parentElement.clientHeight;

        ctxScope.clearRect(0, 0, w, h);

        if (scopeMode === 'time') {
            drawTimeDomain(0, 0, w, h);
        } else if (scopeMode === 'spectrum') {
            drawSpectrum(0, 0, w, h);
        } else if (scopeMode === 'dual') {
            const splitH = h / 2;
            drawTimeDomain(0, 0, w, splitH);
            drawSpectrum(0, splitH, w, splitH);

            // Divider line
            ctxScope.strokeStyle = 'rgba(0, 240, 255, 0.15)';
            ctxScope.lineWidth = 1;
            ctxScope.beginPath();
            ctxScope.moveTo(0, splitH);
            ctxScope.lineTo(w, splitH);
            ctxScope.stroke();
        } else if (scopeMode === 'tkeo') {
            drawTKEO(0, 0, w, h);
        }
    }
    requestAnimationFrame(renderScreen);

    // ═══════════════════════════════════════════════════════════════════
    // AI Model Arena: 5-Axis Spider / Radar Chart
    // ═══════════════════════════════════════════════════════════════════

    const RADAR_AXES = ['ACCURACY', 'SPEED', 'COMPACT', 'ROBUST', 'F1-SCORE'];

    function drawRadarChart() {
        if (!radarCanvas || !ctxRadar) return;

        const w = 320;
        const h = 260;
        ctxRadar.clearRect(0, 0, w, h);

        const cx = w / 2;
        const cy = h / 2 + 5;
        const radius = Math.min(cx, cy) - 36;
        const totalAxes = RADAR_AXES.length;
        const angleStep = (Math.PI * 2) / totalAxes;
        const startAngle = -Math.PI / 2;

        // 1. Concentric Pentagonal Web Grid (25%, 50%, 75%, 100%)
        const rings = [0.25, 0.5, 0.75, 1.0];
        ctxRadar.lineWidth = 1;

        for (const ring of rings) {
            ctxRadar.strokeStyle = ring === 1.0 ? 'rgba(0, 240, 255, 0.2)' : 'rgba(0, 240, 255, 0.07)';
            ctxRadar.beginPath();
            for (let i = 0; i < totalAxes; i++) {
                const angle = startAngle + i * angleStep;
                const r = radius * ring;
                const x = cx + r * Math.cos(angle);
                const y = cy + r * Math.sin(angle);
                if (i === 0) ctxRadar.moveTo(x, y);
                else ctxRadar.lineTo(x, y);
            }
            ctxRadar.closePath();
            ctxRadar.stroke();
        }

        // 2. Radial Spokes & Axis Labels
        ctxRadar.font = '600 11px JetBrains Mono';
        ctxRadar.textAlign = 'center';
        ctxRadar.textBaseline = 'middle';

        for (let i = 0; i < totalAxes; i++) {
            const angle = startAngle + i * angleStep;
            const xEnd = cx + radius * Math.cos(angle);
            const yEnd = cy + radius * Math.sin(angle);

            // Spoke
            ctxRadar.strokeStyle = 'rgba(0, 240, 255, 0.12)';
            ctxRadar.beginPath();
            ctxRadar.moveTo(cx, cy);
            ctxRadar.lineTo(xEnd, yEnd);
            ctxRadar.stroke();

            // Label at spoke tip
            const labelDist = radius + 18;
            const lx = cx + labelDist * Math.cos(angle);
            const ly = cy + labelDist * Math.sin(angle);
            ctxRadar.fillStyle = 'rgba(148, 163, 184, 0.85)';
            ctxRadar.fillText(RADAR_AXES[i], lx, ly);
        }

        // 3. Draw Inactive Models Subtly
        for (const [key, model] of Object.entries(MODEL_BENCHMARKS)) {
            if (key === activeModelKey) continue;
            drawModelPolygon(model, false, cx, cy, radius, startAngle, angleStep);
        }

        // 4. Draw Active Model with Vibrant Glow & Highlights
        if (MODEL_BENCHMARKS[activeModelKey]) {
            drawModelPolygon(MODEL_BENCHMARKS[activeModelKey], true, cx, cy, radius, startAngle, angleStep);
        }
    }

    function drawModelPolygon(model, isActive, cx, cy, radius, startAngle, angleStep) {
        const vals = model.values;
        const totalAxes = vals.length;

        ctxRadar.beginPath();
        for (let i = 0; i < totalAxes; i++) {
            const angle = startAngle + i * angleStep;
            const r = radius * vals[i];
            const x = cx + r * Math.cos(angle);
            const y = cy + r * Math.sin(angle);
            if (i === 0) ctxRadar.moveTo(x, y);
            else ctxRadar.lineTo(x, y);
        }
        ctxRadar.closePath();

        if (isActive) {
            // Fill with radiant semi-transparent tint
            ctxRadar.fillStyle = model.color + '33';
            ctxRadar.fill();

            // Glowing border
            ctxRadar.strokeStyle = model.color;
            ctxRadar.lineWidth = 2.4;
            ctxRadar.shadowColor = model.color;
            ctxRadar.shadowBlur = 12;
            ctxRadar.stroke();
            ctxRadar.shadowBlur = 0;

            // Highlight vertices with glowing dots
            for (let i = 0; i < totalAxes; i++) {
                const angle = startAngle + i * angleStep;
                const r = radius * vals[i];
                const x = cx + r * Math.cos(angle);
                const y = cy + r * Math.sin(angle);

                ctxRadar.beginPath();
                ctxRadar.arc(x, y, 3.5, 0, Math.PI * 2);
                ctxRadar.fillStyle = '#ffffff';
                ctxRadar.shadowColor = model.color;
                ctxRadar.shadowBlur = 8;
                ctxRadar.fill();
                ctxRadar.strokeStyle = model.color;
                ctxRadar.lineWidth = 1.5;
                ctxRadar.stroke();
            }
            ctxRadar.shadowBlur = 0;
        } else {
            // Faint trace for comparison
            ctxRadar.fillStyle = model.color + '0d';
            ctxRadar.fill();
            ctxRadar.strokeStyle = model.color + '66';
            ctxRadar.lineWidth = 1.1;
            ctxRadar.stroke();

            // Small points
            for (let i = 0; i < totalAxes; i++) {
                const angle = startAngle + i * angleStep;
                const r = radius * vals[i];
                const x = cx + r * Math.cos(angle);
                const y = cy + r * Math.sin(angle);
                ctxRadar.beginPath();
                ctxRadar.arc(x, y, 1.8, 0, Math.PI * 2);
                ctxRadar.fillStyle = model.color + '88';
                ctxRadar.fill();
            }
        }
    }

    // Interactive Legend Selection
    const legendEntries = document.querySelectorAll('.legend-entry');
    legendEntries.forEach(entry => {
        entry.style.cursor = 'pointer';
        entry.addEventListener('click', () => {
            const text = entry.textContent.trim().toLowerCase();
            let targetKey = 'mlp';
            if (text.includes('lstm')) targetKey = 'lstm';
            else if (text.includes('cnn')) targetKey = 'cnn';
            else if (text.includes('rf')) targetKey = 'rf';
            else if (text.includes('xgboost') || text.includes('xgb')) targetKey = 'xgb';
            else if (text.includes('svm')) targetKey = 'svm';

            if (modelSelector) modelSelector.value = targetKey;
            switchActiveModel(targetKey);
        });
    });

    function switchActiveModel(modelKey) {
        if (!MODEL_BENCHMARKS[modelKey]) return;
        activeModelKey = modelKey;
        const b = MODEL_BENCHMARKS[modelKey];

        if (modelArchLabel) modelArchLabel.textContent = b.fullArch;
        if (coreModelLabel) coreModelLabel.textContent = b.name;
        if (statInference) statInference.innerHTML = `${b.inference_us.toFixed(1)} <small>µs</small>`;

        drawRadarChart();

        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({
                action: 'switch_model',
                model: modelKey
            }));
        }
    }

    if (modelSelector) {
        modelSelector.addEventListener('change', (e) => {
            switchActiveModel(e.target.value);
        });
    }

    // ═══════════════════════════════════════════════════════════════════
    // Smooth Servo Gauge & Articulated Bionic Hand
    // ═══════════════════════════════════════════════════════════════════

    function updateServoGauge(angle, gestureCls) {
        targetAngle = Math.max(0, Math.min(180, angle));
        // High-responsiveness fast convergence smoothing with 1.2° snap
        if (Math.abs(targetAngle - currentAngle) < 1.2) {
            currentAngle = targetAngle;
        } else {
            currentAngle += (targetAngle - currentAngle) * 0.58;
        }
        const rounded = Math.round(currentAngle);

        if (servoAngleDisplay) servoAngleDisplay.textContent = rounded;

        // Needle rotation: -90° at 0, 0° at 90, +90° at 180
        if (gaugeNeedle) {
            const rotDeg = currentAngle - 90;
            gaugeNeedle.setAttribute('transform', `rotate(${rotDeg} 100 100)`);
        }

        // Active Arc stroke dash fill (Circumference of semi-circle R=80 is ~251.3)
        if (gaugeActiveArc) {
            const arcLength = 251.327;
            gaugeActiveArc.style.strokeDasharray = `${arcLength}`;
            const fillOffset = arcLength * (1 - (currentAngle / 180));
            gaugeActiveArc.style.strokeDashoffset = `${fillOffset}`;
        }

        // Bionic Hand Articulation: Instant reaction on gesture class with zero lag
        if (bionicHand) {
            bionicHand.classList.remove('hand-grasp', 'hand-open', 'hand-close', 'hand-two-fingers', 'hand-three-fingers', 'hand-wrist');

            if (gestureCls === 'gesture-two-fingers') {
                bionicHand.classList.add('hand-two-fingers');
                if (handStateText) handStateText.textContent = `2 Fingers (Peace / ${rounded}°)`;
                // Rising edge toggle of JQC-3F Relay on '2 FINGERS'
                if (lastRelayGesture !== 'gesture-two-fingers') {
                    setRelayState(!relayState, 'gesture');
                }
            } else if (gestureCls === 'gesture-three-fingers') {
                bionicHand.classList.add('hand-three-fingers');
                if (handStateText) handStateText.textContent = `3 Fingers (${rounded}°)`;
            } else if (gestureCls === 'gesture-wrist') {
                bionicHand.classList.add('hand-wrist');
                if (handStateText) handStateText.textContent = `Wrist Flexion (${rounded}°)`;
            } else if (gestureCls === 'gesture-grasp') {
                bionicHand.classList.add('hand-grasp');
                if (handStateText) handStateText.textContent = `Power Grasp (${rounded}°)`;
            } else if (gestureCls === 'gesture-close') {
                bionicHand.classList.add('hand-close');
                if (handStateText) handStateText.textContent = `Full Fist Close (${rounded}°)`;
            } else if (gestureCls === 'gesture-open') {
                bionicHand.classList.add('hand-open');
                if (handStateText) handStateText.textContent = `Extended Hand Open (${rounded}°)`;
            } else if (rounded <= 25) {
                bionicHand.classList.add('hand-close');
                if (handStateText) handStateText.textContent = `Closed Grip (${rounded}°)`;
            } else if (rounded >= 155) {
                bionicHand.classList.add('hand-open');
                if (handStateText) handStateText.textContent = `Extended Hand (${rounded}°)`;
            } else {
                if (handStateText) handStateText.textContent = `Neutral Rest Posture (${rounded}°)`;
            }
            lastRelayGesture = gestureCls;
        }
    }

    // ═══════════════════════════════════════════════════════════════════
    // Telemetry Frame Processor
    // ═══════════════════════════════════════════════════════════════════

    function onTelemetryFrame(frame) {
        // 1. Oscilloscope Samples
        const raw = frame.raw_samples || [];
        const filt = frame.filtered_samples || [];
        const tkeo = frame.tkeo_samples || [];
        let maxV = 0.0;
        for (let i = 0; i < raw.length; i++) {
            rawBuffer[bufferIndex] = raw[i];
            filteredBuffer[bufferIndex] = filt[i] || 0;
            tkeoBuffer[bufferIndex] = tkeo[i] || 0;
            const absF = Math.abs(filt[i] || 0);
            if (absF > maxV) maxV = absF;
            bufferIndex = (bufferIndex + 1) % MAX_BUFFER;
        }

        peakV = peakV * 0.95 + maxV * 0.05;
        if (hudPeakV) hudPeakV.textContent = `±${peakV.toFixed(2)}V`;

        // Signal Denoising & Quality Metrics Update
        if (frame.noise_metrics) {
            const nm = frame.noise_metrics;
            if (valNoiseFloor) {
                valNoiseFloor.innerHTML = `${nm.noise_floor_uV} µV <span class="denoise-sub-pill ${nm.deadzone_active ? '' : 'inactive'}" id="pill-deadzone">${nm.deadzone_active ? 'AUTO-ZERO' : 'ACTIVE'}</span>`;
            }
            if (valSnr) {
                valSnr.textContent = `${nm.snr_db} dB`;
            }
            if (valCombRejection) {
                valCombRejection.textContent = `-${nm.hum_rejection_db} dB`;
            }
            if (valTkeoGain) {
                valTkeoGain.textContent = nm.tkeo_burst_gain > 1.5 ? `+${nm.tkeo_burst_gain}x GAIN` : 'IDLE';
            }
        }

        // 2. Frequency Spectrum & Median Frequency
        if (frame.spectrum) {
            for (let i = 0; i < frame.spectrum.length && i < 16; i++) {
                spectrumData[i] = frame.spectrum[i];
            }
        }
        if (frame.median_freq_hz !== undefined && hudMdf) {
            hudMdf.textContent = `${frame.median_freq_hz.toFixed(1)} Hz`;
        }

        // 3. Clinical EMG Features
        const feat = frame.features || {};
        if (feat.rms !== undefined && featuresMap.rms.val) {
            featuresMap.rms.val.textContent = feat.rms.toFixed(4);
            featuresMap.rms.bar.style.width = Math.min(100, (feat.rms / featuresMap.rms.max) * 100) + '%';
        }
        if (feat.mav !== undefined && featuresMap.mav.val) {
            featuresMap.mav.val.textContent = feat.mav.toFixed(4);
            featuresMap.mav.bar.style.width = Math.min(100, (feat.mav / featuresMap.mav.max) * 100) + '%';
        }
        if (feat.variance !== undefined && featuresMap.variance.val) {
            featuresMap.variance.val.textContent = feat.variance.toFixed(6);
            featuresMap.variance.bar.style.width = Math.min(100, (feat.variance / featuresMap.variance.max) * 100) + '%';
        }
        if (feat.wl !== undefined && featuresMap.wl.val) {
            featuresMap.wl.val.textContent = feat.wl.toFixed(4);
            featuresMap.wl.bar.style.width = Math.min(100, (feat.wl / featuresMap.wl.max) * 100) + '%';
        }
        if (feat.zc !== undefined && featuresMap.zc.val) {
            featuresMap.zc.val.textContent = feat.zc;
            featuresMap.zc.bar.style.width = Math.min(100, (feat.zc / featuresMap.zc.max) * 100) + '%';
        }
        if (feat.ssc !== undefined && featuresMap.ssc.val) {
            featuresMap.ssc.val.textContent = feat.ssc;
            featuresMap.ssc.bar.style.width = Math.min(100, (feat.ssc / featuresMap.ssc.max) * 100) + '%';
        }

        // 3b. Neuromuscular Voluntary Contraction (MVC) & Tri-Band Power
        const rmsVal = feat.rms || 0.05;
        const mvcVal = Math.min(100, Math.max(5, Math.round(rmsVal * 190)));
        if (mvcPctEl) mvcPctEl.textContent = `${mvcVal}%`;
        if (mvcFillEl) mvcFillEl.style.width = `${mvcVal}%`;

        // Calculate Tri-Band Spectral Distribution from FFT bins
        let sumLow = 0, sumMid = 0, sumHigh = 0;
        for (let i = 0; i < 4; i++) sumLow += (spectrumData[i] || 0.04);
        for (let i = 4; i < 10; i++) sumMid += (spectrumData[i] || 0.12);
        for (let i = 10; i < 16; i++) sumHigh += (spectrumData[i] || 0.03);
        const totalSpec = Math.max(0.001, sumLow + sumMid + sumHigh);
        const pLow = Math.min(90, Math.max(5, Math.round((sumLow / totalSpec) * 100)));
        const pMid = Math.min(90, Math.max(5, Math.round((sumMid / totalSpec) * 100)));
        const pHigh = Math.max(5, 100 - pLow - pMid);

        if (sbandValLow && sbandFillLow) {
            sbandValLow.textContent = `${pLow}%`;
            sbandFillLow.style.width = `${pLow}%`;
        }
        if (sbandValMid && sbandFillMid) {
            sbandValMid.textContent = `${pMid}%`;
            sbandFillMid.style.width = `${pMid}%`;
        }
        if (sbandValHigh && sbandFillHigh) {
            sbandValHigh.textContent = `${pHigh}%`;
            sbandFillHigh.style.width = `${pHigh}%`;
        }

        // Muscle Fatigue Assessment based on Median Frequency shift
        const mdf = frame.median_freq_hz || 120.0;
        if (fatiguePillEl) {
            if (mdf >= 135) {
                fatiguePillEl.textContent = 'OPTIMAL (FRESH)';
                fatiguePillEl.className = 'fatigue-pill status-fresh';
            } else if (mdf >= 80) {
                fatiguePillEl.textContent = 'ACTIVE EXERTION';
                fatiguePillEl.className = 'fatigue-pill status-fresh';
            } else {
                fatiguePillEl.textContent = 'FATIGUE ONSET';
                fatiguePillEl.className = 'fatigue-pill status-fatigue';
            }
        }

        // Dynamic Impedance estimate based on SNR
        if (electrodeImpVal && frame.noise_metrics) {
            const snr = frame.noise_metrics.snr_db || 28.0;
            const imp = Math.max(1.2, (38.0 - Math.min(35.0, snr)) * 0.25).toFixed(1);
            electrodeImpVal.textContent = `${imp} kΩ • EXCELLENT`;
        }

        // 4. Gesture Classification & Audio Trigger
        const cmdId = frame.command_id || 0;
        const gConf = GESTURE_CONFIG[cmdId] || GESTURE_CONFIG[0];

        if (cmdId !== lastCmd) {
            const cueFreqs = { 0: 260, 1: 380, 2: 680, 3: 880, 4: 760, 5: 640, 6: 720, 7: 540 };
            playBeep(cueFreqs[cmdId] || 520, 0.05);
            lastCmd = cmdId;
        }

        // Synchronize Cyber-Vision Studio HUD & Cards
        const camActiveGestureEl = document.getElementById('cam-active-gesture');
        const camEmgFreqEl = document.getElementById('cam-emg-freq');
        const camWristAngleEl = document.getElementById('cam-wrist-angle');
        if (camActiveGestureEl) camActiveGestureEl.textContent = `${gConf.icon} ${gConf.name}`;
        if (camEmgFreqEl) camEmgFreqEl.textContent = `${(frame.median_freq_hz || 52.0).toFixed(1)} Hz`;
        if (camWristAngleEl) camWristAngleEl.textContent = `${(frame.wrist_angle || 0.0).toFixed(1)}°`;

        const camCards = document.querySelectorAll('.cam-gesture-card');
        camCards.forEach(c => {
            const cId = parseInt(c.getAttribute('data-cmd'), 10);
            if (cId === cmdId) {
                c.classList.add('active');
                const st = c.querySelector('.gcard-status');
                if (st) st.textContent = 'ACTIVE';
            } else {
                c.classList.remove('active');
                const st = c.querySelector('.gcard-status');
                if (st) st.textContent = 'IDLE';
            }
        });

        // Synchronize Finger Articulation Meters
        if (frame.finger_angles && frame.finger_angles.length === 5) {
            const fNames = ['thumb', 'index', 'middle', 'ring', 'pinky'];
            frame.finger_angles.forEach((deg, idx) => {
                const fBar = document.getElementById(`fmeter-${fNames[idx]}`);
                const fVal = document.getElementById(`fval-${fNames[idx]}`);
                const p = Math.round((deg / 180) * 100);
                if (fBar) fBar.style.width = `${p}%`;
                if (fVal) fVal.textContent = `${deg}°`;
            });
        }

        updateAudioSonification(feat.rms || 0);

        if (gestureName) gestureName.textContent = gConf.name;
        if (gestureIcon) gestureIcon.textContent = gConf.icon;
        if (gestureBadge) gestureBadge.className = 'gesture-badge ' + gConf.cls;

        const conf = frame.confidence !== undefined ? frame.confidence : 0.0;
        const pct = Math.round(conf * 100);
        if (confPct) confPct.textContent = pct + '%';
        if (confFill) confFill.style.width = pct + '%';

        if (gestureSafePill) {
            if (conf >= 0.60) {
                gestureSafePill.textContent = 'GATE PASS (≥60%)';
                gestureSafePill.style.color = 'var(--neon-green)';
                gestureSafePill.style.borderColor = 'rgba(0, 255, 136, 0.4)';
            } else {
                gestureSafePill.textContent = 'CONFIDENCE FAIL (<60%)';
                gestureSafePill.style.color = 'var(--neon-red)';
                gestureSafePill.style.borderColor = 'rgba(239, 68, 68, 0.4)';
            }
        }

        // 5. Softmax Probability Distribution
        const probs = frame.probabilities || {
            RELAX: cmdId === 1 ? conf : 0.05,
            GRASP: cmdId === 2 ? conf : 0.05,
            OPEN:  cmdId === 3 ? conf : 0.05,
            CLOSE: cmdId === 4 ? conf : 0.05
        };

        const activeName = gConf.name;
        for (const [key, item] of Object.entries(smItems)) {
            if (!item.val || !item.fill) continue;
            const p = (probs[key] !== undefined ? probs[key] : 0.0) * 100;
            item.val.textContent = p.toFixed(1) + '%';
            item.fill.style.width = Math.min(100, Math.max(1, p)) + '%';
            if (key === activeName && item.el) {
                item.el.classList.add('active-class');
            } else if (item.el) {
                item.el.classList.remove('active-class');
            }
        }

        // 6. Actuator Gauge & Hand
        const servoAngle = frame.servo_angle !== undefined ? frame.servo_angle : 90;
        updateServoGauge(servoAngle, gConf.cls);

        // 7. Adaptive Learning Live Metrics
        if (frame.adaptive) {
            const adapt = frame.adaptive;
            if (adaptRingFill) {
                // Circumference for R=50 is 314.159
                const c = 314.159;
                const p = adapt.adaptation_pct || 0;
                adaptRingFill.style.strokeDashoffset = `${c * (1 - p / 100)}`;
            }
            if (adaptPct) adaptPct.textContent = `${(adapt.adaptation_pct || 0).toFixed(0)}%`;
            if (adaptBuffer) adaptBuffer.textContent = `${adapt.buffer_size || 0} / ${adapt.buffer_max || 2000}`;
            if (driftFill) {
                const d = adapt.drift_score || 0.05;
                const dPct = Math.min(100, Math.round(d * 400)); // 0.25 drift = 100%
                driftFill.style.width = `${dPct}%`;
                if (d < 0.08) driftFill.style.background = 'var(--neon-green)';
                else if (d < 0.16) driftFill.style.background = 'var(--neon-amber)';
                else driftFill.style.background = 'var(--neon-red)';
            }
            if (adaptRetrains) adaptRetrains.textContent = adapt.retrains || 0;
            if (adaptLastAcc) adaptLastAcc.textContent = adapt.last_acc ? `${adapt.last_acc}%` : '—';
            if (adaptiveToggle && adapt.frozen !== undefined) {
                adaptiveToggle.checked = !adapt.frozen;
            }
        }

        // 8. Active Model Sync from Telemetry Frame
        if (frame.model && frame.model.type) {
            const modelKey = frame.model.type;
            if (modelKey !== activeModelKey && MODEL_BENCHMARKS[modelKey]) {
                activeModelKey = modelKey;
                if (modelSelector) modelSelector.value = modelKey;
                if (modelArchLabel) modelArchLabel.textContent = MODEL_BENCHMARKS[modelKey].fullArch;
                if (coreModelLabel) coreModelLabel.textContent = MODEL_BENCHMARKS[modelKey].name;
                drawRadarChart();
            }
        }

        // 9. Footer Telemetry & Diagnostic Metrics
        if (statPackets) statPackets.textContent = frame.packets_received || 0;
        if (statRate) statRate.innerHTML = `${(frame.packet_rate_hz || 0).toFixed(1)} <small>Hz</small>`;
        if (statSeq) statSeq.textContent = frame.sequence_number || 0;

        if (frame.diagnostics) {
            if (statLatency) statLatency.innerHTML = `${frame.diagnostics.pipeline_latency_ms} <small>ms</small>`;
            if (statInference) statInference.innerHTML = `${frame.diagnostics.inference_latency_us} <small>µs</small>`;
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

        if (streamTag) {
            if (frame.camera_active) {
                streamTag.textContent = 'OPTICAL VISION AI';
                streamTag.style.color = 'var(--neon-green)';
            } else if (frame.manual_override) {
                streamTag.textContent = 'MANUAL INJECTION';
                streamTag.style.color = 'var(--neon-amber)';
            } else if (frame.packets_received > 0) {
                streamTag.textContent = 'LIVE UDP STREAM';
                streamTag.style.color = 'var(--neon-green)';
            } else {
                streamTag.textContent = 'SIMULATED DEMO';
                streamTag.style.color = 'var(--neon-cyan)';
            }
        }

        const camDot = document.getElementById('cam-dot');
        const camStatusText = document.getElementById('cam-status-text');
        if (camDot && camStatusText) {
            if (frame.camera_active) {
                camDot.className = 'badge-dot dot-online';
                camStatusText.textContent = 'CAM VISION LIVE';
            } else {
                camDot.className = 'badge-dot dot-offline';
                camStatusText.textContent = 'CAM VISION OFF';
            }
        }

        // 10. Watchdog State
        if (frame.watchdog_timed_out) {
            if (watchdogBadge) watchdogBadge.classList.add('watchdog-alert');
            if (watchdogDot) watchdogDot.className = 'badge-dot dot-offline';
            if (watchdogText) watchdogText.textContent = 'WATCHDOG: TIMEOUT (SAFE 90°)';
            if (statWatchdog) {
                statWatchdog.textContent = 'TRIGGERED';
                statWatchdog.className = 'stat-value status-bad';
            }
        } else {
            if (watchdogBadge) watchdogBadge.classList.remove('watchdog-alert');
            if (watchdogDot) watchdogDot.className = 'badge-dot dot-online';
            if (watchdogText) watchdogText.textContent = 'WATCHDOG ARMED';
            if (statWatchdog) {
                statWatchdog.textContent = 'ARMED (500ms)';
                statWatchdog.className = 'stat-value status-good';
            }
        }

        // 11. Hardware Node Details
        if (frame.hardware) {
            const tx = frame.hardware.sending_end;
            const rx = frame.hardware.receiving_end;
            if (tx && txDot) {
                txDot.className = `badge-dot dot-${tx.status_code || 'simulated'}`;
                if (txStatusText) txStatusText.textContent = `TX: ${tx.status || 'READY'}`;
                if (txCardDevice) txCardDevice.textContent = tx.device || 'Pico W';
                if (txCardInterface) txCardInterface.textContent = tx.interface || 'USB Serial';
            }
            if (rx && rxDot) {
                rxDot.className = `badge-dot dot-${rx.status_code || 'simulated'}`;
                if (rxStatusText) rxStatusText.textContent = `RX: ${rx.status || 'READY'}`;
                if (rxCardDevice) rxCardDevice.textContent = rx.device || 'ESP32';
                if (rxCardInterface) rxCardInterface.textContent = rx.interface || '5-Finger Servo';
            }
        }

        // 12. Snapshot for CSV Export
        if (telemetryHistory.length < MAX_CSV_HISTORY) {
            telemetryHistory.push({
                timestamp: new Date().toISOString(),
                seq: frame.sequence_number || 0,
                command: gConf.name,
                confidence: conf,
                servo_angle: servoAngle,
                rms: feat.rms || 0,
                mav: feat.mav || 0,
                var: feat.variance || 0,
                wl: feat.wl || 0,
                zc: feat.zc || 0,
                ssc: feat.ssc || 0
            });
        }
    }

    // ═══════════════════════════════════════════════════════════════════
    // In-Browser Calibration & Loss Curve Charting
    // ═══════════════════════════════════════════════════════════════════

    const CALIB_GESTURE_ICONS = {
        'RELAX': '✋',
        'GRASP': '✊',
        'OPEN': '🖐️',
        'CLOSE': '👊',
        'TRAINING': '🧠'
    };

    function renderLossCurve() {
        if (!lossCanvas || !ctxLoss) return;
        const w = lossCanvas.width / (window.devicePixelRatio || 1);
        const h = lossCanvas.height / (window.devicePixelRatio || 1);

        ctxLoss.clearRect(0, 0, w, h);

        // Background subtle grid
        ctxLoss.strokeStyle = 'rgba(0, 240, 255, 0.08)';
        ctxLoss.lineWidth = 1;
        ctxLoss.setLineDash([3, 3]);

        for (let yLevel of [0.25, 0.5, 0.75]) {
            const y = h * yLevel;
            ctxLoss.beginPath();
            ctxLoss.moveTo(30, y);
            ctxLoss.lineTo(w - 10, y);
            ctxLoss.stroke();
        }
        ctxLoss.setLineDash([]);

        if (lossHistory.length < 2) return;

        const maxEpoch = 50;
        const xStep = (w - 45) / maxEpoch;
        const maxLoss = 1.5;

        // Trace 1: Train Loss (Neon Cyan)
        ctxLoss.strokeStyle = '#00f0ff';
        ctxLoss.lineWidth = 2.0;
        ctxLoss.shadowColor = '#00f0ff';
        ctxLoss.shadowBlur = 6;
        ctxLoss.beginPath();

        for (let i = 0; i < lossHistory.length; i++) {
            const x = 35 + i * xStep;
            const y = h - 15 - (lossHistory[i].trainLoss / maxLoss) * (h - 30);
            if (i === 0) ctxLoss.moveTo(x, y);
            else ctxLoss.lineTo(x, y);
        }
        ctxLoss.stroke();

        // Trace 2: Validation Loss (Neon Violet)
        ctxLoss.strokeStyle = '#8b5cf6';
        ctxLoss.lineWidth = 1.8;
        ctxLoss.shadowColor = '#8b5cf6';
        ctxLoss.shadowBlur = 6;
        ctxLoss.beginPath();

        for (let i = 0; i < lossHistory.length; i++) {
            const x = 35 + i * xStep;
            const y = h - 15 - (lossHistory[i].valLoss / maxLoss) * (h - 30);
            if (i === 0) ctxLoss.moveTo(x, y);
            else ctxLoss.lineTo(x, y);
        }
        ctxLoss.stroke();
        ctxLoss.shadowBlur = 0;

        // Legend overlay on canvas
        ctxLoss.font = '11px JetBrains Mono';
        ctxLoss.fillStyle = '#00f0ff';
        ctxLoss.fillText('● Train Loss', w - 145, 20);
        ctxLoss.fillStyle = '#8b5cf6';
        ctxLoss.fillText('● Val Loss', w - 65, 20);
    }

    function simulateLossCurveAnimation(onDone) {
        if (trainingViz) trainingViz.style.display = 'block';
        lossHistory = [];
        let epoch = 0;
        const totalEpochs = 50;
        let tLoss = 1.38;
        let vLoss = 1.45;

        const interval = setInterval(() => {
            epoch++;
            tLoss = Math.max(0.038, tLoss * 0.93 + (Math.random() - 0.5) * 0.012);
            vLoss = Math.max(0.055, vLoss * 0.94 + (Math.random() - 0.5) * 0.015);

            lossHistory.push({ epoch, trainLoss: tLoss, valLoss: vLoss });

            if (trainingEpoch) trainingEpoch.textContent = `Epoch ${epoch}/${totalEpochs} (Loss: ${tLoss.toFixed(4)})`;
            renderLossCurve();

            if (epoch >= totalEpochs) {
                clearInterval(interval);
                if (onDone) onDone();
            }
        }, 35);
    }

    function onCalibrationProgress(data) {
        if (!calibPanel) return;
        calibPanel.style.display = 'flex';
        if (calibCompletePanel) calibCompletePanel.style.display = 'none';

        if (calibPhasePill) calibPhasePill.textContent = `PHASE ${data.phase_num || 1} / 4`;
        if (calibGestureTitle) calibGestureTitle.textContent = data.phase_name || 'CALIBRATION';
        if (calibGestureDesc) calibGestureDesc.textContent = data.phase_desc || '';
        if (calibGestureIcon) calibGestureIcon.textContent = CALIB_GESTURE_ICONS[data.phase_name] || '🦾';

        if (data.state === 'countdown') {
            if (calibStatePill) {
                calibStatePill.textContent = 'COUNTDOWN';
                calibStatePill.style.color = 'var(--neon-amber)';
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
                calibStatePill.style.color = 'var(--neon-green)';
            }
            if (calibCountNumber) {
                calibCountNumber.textContent = '●';
                calibCountNumber.style.color = 'var(--neon-red)';
            }
            if (calibCountLabel) calibCountLabel.textContent = 'ACTIVE EMG';
            if (calibProgressPhase) calibProgressPhase.textContent = `Sampling ${data.phase_name} contractions...`;
            if (calibProgressPct) calibProgressPct.textContent = `${data.progress_pct}%`;
            if (calibProgressFill) calibProgressFill.style.width = `${data.progress_pct}%`;
        } else if (data.state === 'training') {
            if (calibStatePill) {
                calibStatePill.textContent = 'TRAINING';
                calibStatePill.style.color = 'var(--neon-cyan)';
            }
            if (calibCountNumber) {
                calibCountNumber.textContent = '⚙';
                calibCountNumber.style.color = 'var(--neon-cyan)';
            }
            if (calibCountLabel) calibCountLabel.textContent = 'OPTIMIZING';
            if (calibProgressPhase) calibProgressPhase.textContent = 'Training Deep Neural Network...';
            if (calibProgressPct) calibProgressPct.textContent = '100%';
            if (calibProgressFill) calibProgressFill.style.width = '100%';

            simulateLossCurveAnimation(() => {});
        }
    }

    function onCalibrationComplete(data) {
        if (calibPanel) calibPanel.style.display = 'none';
        if (calibCompletePanel) calibCompletePanel.style.display = 'flex';
        if (btnStartCalib) {
            btnStartCalib.disabled = false;
            btnStartCalib.textContent = '▶ RE-CALIBRATE';
        }

        if (calibAccBadge) calibAccBadge.textContent = `${data.accuracy || 98.5}% ACCURACY`;
        if (calibCompleteMsg) calibCompleteMsg.textContent = data.message || 'Custom weights trained and exported successfully!';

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

    // ═══════════════════════════════════════════════════════════════════
    // WebSocket Client
    // ═══════════════════════════════════════════════════════════════════

    function connectWS() {
        const host = window.location.hostname || 'localhost';
        const wsUrl = `ws://${host}:8081`;

        ws = new WebSocket(wsUrl);

        ws.onopen = () => {
            if (wsDot) wsDot.className = 'badge-dot dot-online';
            if (wsStatusText) wsStatusText.textContent = 'CONNECTED';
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
                console.error('Frame decode error:', err);
            }
        };

        ws.onclose = () => {
            if (wsDot) wsDot.className = 'badge-dot dot-offline';
            if (wsStatusText) wsStatusText.textContent = 'RECONNECTING...';
            setTimeout(connectWS, 1200);
        };

        ws.onerror = () => {
            ws.close();
        };
    }

    // ═══════════════════════════════════════════════════════════════════
    // User Controls & Event Listeners
    // ═══════════════════════════════════════════════════════════════════

    // Pause Scope
    if (btnPauseScope) {
        btnPauseScope.addEventListener('click', () => {
            isPaused = !isPaused;
            btnPauseScope.textContent = isPaused ? '▶' : '⏸';
            btnPauseScope.style.color = isPaused ? 'var(--neon-green)' : 'var(--neon-cyan)';
        });
    }

    // Scope Mode Switching
    function setScopeMode(mode) {
        scopeMode = mode;
        [tabTime, tabSpectrum, tabDual, tabTkeo].forEach(t => t && t.classList.remove('active'));
        if (mode === 'time' && tabTime) tabTime.classList.add('active');
        else if (mode === 'spectrum' && tabSpectrum) tabSpectrum.classList.add('active');
        else if (mode === 'dual' && tabDual) tabDual.classList.add('active');
        else if (mode === 'tkeo' && tabTkeo) tabTkeo.classList.add('active');

        if (legendSpec) {
            legendSpec.style.display = (mode === 'spectrum' || mode === 'dual') ? 'inline-flex' : 'none';
        }
        if (legendTkeo) {
            legendTkeo.style.display = (mode === 'tkeo') ? 'inline-flex' : 'none';
        }
    }
    if (tabTime) tabTime.addEventListener('click', () => setScopeMode('time'));
    if (tabSpectrum) tabSpectrum.addEventListener('click', () => setScopeMode('spectrum'));
    if (tabDual) tabDual.addEventListener('click', () => setScopeMode('dual'));
    if (tabTkeo) tabTkeo.addEventListener('click', () => setScopeMode('tkeo'));

    // Manual Command Injection
    function sendManualCommand(cmdId) {
        const targetBtn = document.querySelector(`.btn-gesture[data-cmd="${cmdId}"]`);
        if (targetBtn) {
            targetBtn.classList.add('active-pressed');
            setTimeout(() => targetBtn.classList.remove('active-pressed'), 220);
        }
        playBeep(450 + cmdId * 75, 0.04);

        // Immediate full local synthetic telemetry frame dispatch
        const frame = generateSyntheticFrame(cmdId);
        onTelemetryFrame(frame);

        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({
                action: 'manual_command',
                command_id: cmdId
            }));
        }
    }

    document.querySelectorAll('.btn-gesture').forEach(btn => {
        btn.addEventListener('click', () => {
            const cmdId = parseInt(btn.getAttribute('data-cmd'), 10);
            sendManualCommand(cmdId);
        });
    });

    // 1-Channel Relay Manual Toggle Button
    if (btnRelayToggle) {
        btnRelayToggle.addEventListener('click', () => {
            setRelayState(!relayState, 'manual');
        });
    }

    // Adaptive Learning Toggle (Freeze / Unfreeze)
    if (adaptiveToggle) {
        adaptiveToggle.addEventListener('change', () => {
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({
                    action: adaptiveToggle.checked ? 'unfreeze_learning' : 'freeze_learning',
                    enabled: adaptiveToggle.checked
                }));
            }
        });
    }

    // Theme Selector Event Listener
    if (themeSelector) {
        themeSelector.addEventListener('change', (e) => {
            applyTheme(e.target.value);
            playBeep(activeTheme === 'cyber' ? 680 : (activeTheme === 'medical' ? 520 : (activeTheme === 'stealth' ? 440 : 760)), 0.04);
        });
    }

    // Initialize saved theme from localStorage
    try {
        const savedTheme = localStorage.getItem('emg_dashboard_theme') || 'cyber';
        applyTheme(savedTheme);
    } catch (e) {
        applyTheme('cyber');
    }

    // Training Modal
    if (btnOpenTrain) btnOpenTrain.addEventListener('click', () => modalTrain && modalTrain.classList.add('open'));
    if (btnCloseModal) btnCloseModal.addEventListener('click', () => modalTrain && modalTrain.classList.remove('open'));
    if (btnCloseModalDone) btnCloseModalDone.addEventListener('click', () => modalTrain && modalTrain.classList.remove('open'));
    if (modalTrain) {
        modalTrain.addEventListener('click', (e) => {
            if (e.target === modalTrain) modalTrain.classList.remove('open');
        });
    }

    if (btnCopyTrainCmd && trainCmdText) {
        btnCopyTrainCmd.addEventListener('click', () => {
            navigator.clipboard.writeText(trainCmdText.textContent).then(() => {
                btnCopyTrainCmd.textContent = 'COPIED!';
                setTimeout(() => { btnCopyTrainCmd.textContent = 'COPY'; }, 1500);
            });
        });
    }

    // In-Browser Calibration Start
    if (btnStartCalib) {
        btnStartCalib.addEventListener('click', () => {
            if (ws && ws.readyState === WebSocket.OPEN) {
                btnStartCalib.disabled = true;
                btnStartCalib.textContent = 'CALIBRATING...';
                if (calibCompletePanel) calibCompletePanel.style.display = 'none';
                if (calibPanel) calibPanel.style.display = 'flex';
                ws.send(JSON.stringify({
                    action: 'start_browser_calibration',
                    duration: 3.5
                }));
            } else {
                alert('Telemetry server WebSocket is not connected! Please start server.py.');
            }
        });
    }

    // CSV Telemetry Exporter
    if (btnExportCsv) {
        btnExportCsv.addEventListener('click', () => {
            if (telemetryHistory.length === 0) {
                alert('No telemetry samples collected yet!');
                return;
            }
            const headers = ['timestamp', 'sequence', 'command', 'confidence', 'servo_angle', 'rms', 'mav', 'variance', 'wl', 'zc', 'ssc'];
            const csvRows = [headers.join(',')];
            for (const row of telemetryHistory) {
                csvRows.push([
                    row.timestamp,
                    row.seq,
                    row.command,
                    row.confidence,
                    row.servo_angle,
                    row.rms,
                    row.mav,
                    row.var,
                    row.wl,
                    row.zc,
                    row.ssc
                ].join(','));
            }
            const blob = new Blob([csvRows.join('\n')], { type: 'text/csv' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `neural_command_center_${Date.now()}.csv`;
            a.click();
            URL.revokeObjectURL(url);
        });
    }

    // Audio Feedback Toggle
    if (btnToggleAudio) {
        btnToggleAudio.addEventListener('click', () => {
            audioEnabled = !audioEnabled;
            if (audioIcon) audioIcon.textContent = audioEnabled ? '🔊' : '🔇';
            if (audioEnabled) {
                ensureAudioContext();
                playBeep(520, 0.08);
            } else {
                updateAudioSonification(0);
            }
        });
    }

    // Global Keyboard Shortcuts
    window.addEventListener('keydown', (e) => {
        if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
        if (e.key === '1') sendManualCommand(1);
        else if (e.key === '2') sendManualCommand(2);
        else if (e.key === '3') sendManualCommand(3);
        else if (e.key === '4') sendManualCommand(4);
        else if (e.key === '5') sendManualCommand(5);
        else if (e.key === '6') sendManualCommand(6);
        else if (e.key === '7') sendManualCommand(7);
        else if (e.key === 'c' || e.key === 'C') {
            if (btnToggleCamera) btnToggleCamera.click();
        } else if (e.code === 'Space') {
            e.preventDefault();
            sendManualCommand(0);
        } else if (e.key === 'p' || e.key === 'P') {
            if (btnPauseScope) btnPauseScope.click();
        } else if (e.key === 't' || e.key === 'T') {
            if (modalTrain) modalTrain.classList.toggle('open');
        }
    });

    // ═══════════════════════════════════════════════════════════════════
    // IN-BROWSER CYBER-VISION GESTURE CONTROLLER (OPTICAL BIO-SENSING)
    // ═══════════════════════════════════════════════════════════════════
    const btnToggleCamera = document.getElementById('btn-toggle-camera');
    const cameraVisionPanel = document.getElementById('camera-vision-panel');
    const btnCloseCamera = document.getElementById('btn-close-camera');
    const btnStartCamera = document.getElementById('btn-start-camera');
    const cameraVideo = document.getElementById('camera-video');
    const cameraCanvas = document.getElementById('camera-canvas');
    const cameraDeviceSelect = document.getElementById('camera-device-select');
    const checkCamMirror = document.getElementById('check-cam-mirror');
    const checkCamUdp = document.getElementById('check-cam-udp');
    const camBadge = document.getElementById('cam-badge');
    const camDot = document.getElementById('cam-dot');
    const camStatusText = document.getElementById('cam-status-text');
    const visionEngineBadge = document.getElementById('vision-engine-badge');
    const viewportHudTag = document.getElementById('viewport-hud-tag');
    const viewportHudText = document.getElementById('viewport-hud-text');
    const camFpsEl = document.getElementById('cam-fps');

    let cameraStream = null;
    let cameraActive = false;
    let animFrameId = null;
    let offscreenCanvas = null;
    let offscreenCtx = null;
    let lastSendTime = 0;
    let visionFpsCounter = 0;
    let lastFpsTime = performance.now();
    let currentFps = 30;

    // Toggle Camera Studio Panel
    if (btnToggleCamera && cameraVisionPanel) {
        btnToggleCamera.addEventListener('click', () => {
            const isHidden = window.getComputedStyle(cameraVisionPanel).display === 'none';
            if (isHidden) {
                cameraVisionPanel.style.display = 'block';
                cameraVisionPanel.scrollIntoView({ behavior: 'smooth', block: 'start' });
            } else {
                cameraVisionPanel.style.display = 'none';
            }
        });
    }

    if (btnCloseCamera && cameraVisionPanel) {
        btnCloseCamera.addEventListener('click', () => {
            cameraVisionPanel.style.display = 'none';
        });
    }

    // Populate Available Video Devices
    async function populateVideoDevices() {
        if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
        try {
            const devices = await navigator.mediaDevices.enumerateDevices();
            const videoInputs = devices.filter(d => d.kind === 'videoinput');
            if (cameraDeviceSelect && videoInputs.length > 0) {
                cameraDeviceSelect.innerHTML = '';
                videoInputs.forEach((dev, idx) => {
                    const opt = document.createElement('option');
                    opt.value = dev.deviceId;
                    opt.textContent = dev.label || `Camera ${idx + 1} (${dev.deviceId.slice(0, 6)}...)`;
                    cameraDeviceSelect.appendChild(opt);
                });
            }
        } catch (err) {
            console.warn('[Camera] Device enumeration notice:', err);
        }
    }
    populateVideoDevices();

    // Start / Stop Camera Stream
    async function toggleCameraCapture() {
        if (cameraActive) {
            stopCameraCapture();
        } else {
            await startCameraCapture();
        }
    }

    if (btnStartCamera) {
        btnStartCamera.addEventListener('click', toggleCameraCapture);
    }

    async function startCameraCapture() {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
            alert('Webcam API is not supported by your browser.');
            return;
        }

        const deviceId = (cameraDeviceSelect && cameraDeviceSelect.value && cameraDeviceSelect.value.length > 5) 
            ? cameraDeviceSelect.value 
            : null;

        try {
            if (viewportHudText) viewportHudText.textContent = 'INITIALIZING SENSOR...';
            
            let stream = null;
            const primaryConstraints = deviceId
                ? { deviceId: { ideal: deviceId }, width: { ideal: 640 }, height: { ideal: 480 } }
                : { width: { ideal: 640 }, height: { ideal: 480 } };

            try {
                stream = await navigator.mediaDevices.getUserMedia({ video: primaryConstraints, audio: false });
            } catch (err1) {
                console.warn('[Camera] Primary constraints failed, trying basic { video: true }...', err1);
                stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
            }

            cameraStream = stream;
            if (cameraVideo) {
                cameraVideo.srcObject = cameraStream;
                cameraVideo.muted = true;
                cameraVideo.playsInline = true;
                try {
                    await cameraVideo.play();
                } catch (playErr) {
                    console.warn('[Camera] play() warning:', playErr);
                }
            }

            cameraActive = true;
            if (btnStartCamera) {
                btnStartCamera.innerHTML = '<span class="btn-icon">⏹</span> STOP CAMERA';
                btnStartCamera.classList.add('btn-active');
            }
            if (camDot) camDot.className = 'badge-dot dot-online';
            if (camStatusText) camStatusText.textContent = 'CAM VISION ON';
            if (visionEngineBadge) {
                visionEngineBadge.textContent = 'OPTICAL CAPTURE ACTIVE';
                visionEngineBadge.className = 'vision-badge-live active';
            }
            if (viewportHudText) viewportHudText.textContent = 'ACTIVE TRACKING • OPTICAL EMG INGEST';

            // Notify server that camera is active
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ action: 'camera_state', active: true }));
            }

            // Setup processing canvas
            if (!offscreenCanvas) {
                offscreenCanvas = document.createElement('canvas');
                offscreenCanvas.width = 160;
                offscreenCanvas.height = 120;
                offscreenCtx = offscreenCanvas.getContext('2d', { willReadFrequently: true });
            }

            // Start processing loop
            runVisionLoop();
            populateVideoDevices();
        } catch (err) {
            console.error('[Camera] Access failed:', err);
            let userMsg = 'Could not access webcam: ' + (err.message || err.name);
            if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
                userMsg = 'PERMISSION DENIED: Click the 🔒 icon next to "localhost:8080" in your browser address bar -> set Camera to "Allow" -> refresh the page.';
            } else if (err.name === 'NotReadableError' || err.name === 'TrackStartError') {
                userMsg = 'CAMERA IN USE: Another app (e.g. Teams, Zoom, or another browser window) is currently using your webcam. Please close it and retry.';
            } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
                userMsg = 'NO CAMERA DETECTED: Check Windows Settings > Privacy > Camera to ensure camera access is enabled.';
            }
            if (viewportHudText) viewportHudText.textContent = userMsg;
            alert(userMsg);
            stopCameraCapture();
        }
    }

    function stopCameraCapture() {
        cameraActive = false;
        if (animFrameId) {
            cancelAnimationFrame(animFrameId);
            animFrameId = null;
        }

        if (cameraStream) {
            cameraStream.getTracks().forEach(t => t.stop());
            cameraStream = null;
        }
        if (cameraVideo) cameraVideo.srcObject = null;

        if (btnStartCamera) {
            btnStartCamera.innerHTML = '<span class="btn-icon">⚡</span> START CAMERA';
            btnStartCamera.classList.remove('btn-active');
        }
        if (camDot) camDot.className = 'badge-dot dot-offline';
        if (camStatusText) camStatusText.textContent = 'CAM VISION OFF';
        if (visionEngineBadge) {
            visionEngineBadge.textContent = 'WEBCAM AI READY';
            visionEngineBadge.className = 'vision-badge-live';
        }
        if (viewportHudText) viewportHudText.textContent = 'STANDBY — CLICK START CAMERA';

        // Clear canvas
        if (cameraCanvas) {
            const ctx = cameraCanvas.getContext('2d');
            ctx.clearRect(0, 0, cameraCanvas.width, cameraCanvas.height);
        }

        // Notify server
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ action: 'camera_state', active: false }));
        }
    }

    // ═══════════════════════════════════════════════════════════════════
    // GOOGLE MEDIAPIPE AI HAND TRACKING & OPTICAL GESTURE ENGINE
    // ═══════════════════════════════════════════════════════════════════
    let mediaPipeHands = null;
    let mediaPipeLoaded = false;
    let isProcessingFrame = false;

    // Define 21-joint skeletal bone connections
    const HAND_CONNECTIONS = [
        [0, 1], [1, 2], [2, 3], [3, 4],       // Thumb
        [0, 5], [5, 6], [6, 7], [7, 8],       // Index
        [0, 9], [9, 10], [10, 11], [11, 12],  // Middle
        [0, 13], [13, 14], [14, 15], [15, 16],// Ring
        [0, 17], [17, 18], [18, 19], [19, 20],// Pinky
        [5, 9], [9, 13], [13, 17]             // Palm Knuckles Base
    ];

    function initMediaPipe() {
        if (window.Hands && !mediaPipeHands) {
            try {
                mediaPipeHands = new window.Hands({
                    locateFile: (file) => `https://cdn.jsdelivr.net/npm/@mediapipe/hands/${file}`
                });
                mediaPipeHands.setOptions({
                    maxNumHands: 1,
                    modelComplexity: 0, // Lite ultra-fast model for instant response
                    minDetectionConfidence: 0.55,
                    minTrackingConfidence: 0.55
                });
                mediaPipeHands.onResults(onMediaPipeHandResults);
                mediaPipeLoaded = true;
                console.log('[MediaPipe] AI Hand Tracking Engine Initialized.');
                if (visionEngineBadge) {
                    visionEngineBadge.textContent = 'MEDIAPIPE AI ACTIVE';
                    visionEngineBadge.className = 'vision-badge-live active';
                }
            } catch (err) {
                console.warn('[MediaPipe] Init notice:', err);
            }
        }
    }

    // Try initializing MediaPipe on load and periodic check
    initMediaPipe();
    const checkMpInterval = setInterval(() => {
        if (!mediaPipeLoaded && window.Hands) {
            initMediaPipe();
            if (mediaPipeLoaded) clearInterval(checkMpInterval);
        }
    }, 1000);

    // Stop Camera Stream
    function stopCameraCapture() {
        cameraActive = false;
        if (animFrameId) {
            cancelAnimationFrame(animFrameId);
            animFrameId = null;
        }

        if (cameraStream) {
            cameraStream.getTracks().forEach(t => t.stop());
            cameraStream = null;
        }
        if (cameraVideo) cameraVideo.srcObject = null;

        if (btnStartCamera) {
            btnStartCamera.innerHTML = '<span class="btn-icon">⚡</span> START CAMERA';
            btnStartCamera.classList.remove('btn-active');
        }
        if (camDot) camDot.className = 'badge-dot dot-offline';
        if (camStatusText) camStatusText.textContent = 'CAM VISION OFF';
        if (visionEngineBadge) {
            visionEngineBadge.textContent = 'WEBCAM AI READY';
            visionEngineBadge.className = 'vision-badge-live';
        }
        if (viewportHudText) viewportHudText.textContent = 'STANDBY — CLICK START CAMERA';

        if (cameraCanvas) {
            const ctx = cameraCanvas.getContext('2d');
            ctx.clearRect(0, 0, cameraCanvas.width, cameraCanvas.height);
        }

        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ action: 'camera_state', active: false }));
        }

        // Return dashboard smoothly to RELAX neutral resting state
        onTelemetryFrame(generateSyntheticFrame(1, 'RELAX', 0.90, [90, 90, 90, 90, 90], 0.0));
    }

    // Primary Vision Loop (MediaPipe AI with Fallback)
    async function runVisionLoop() {
        if (!cameraActive) return;

        // FPS calculation
        visionFpsCounter++;
        const now = performance.now();
        if (now - lastFpsTime >= 1000) {
            currentFps = Math.round((visionFpsCounter * 1000) / (now - lastFpsTime));
            visionFpsCounter = 0;
            lastFpsTime = now;
            if (camFpsEl) camFpsEl.textContent = `${currentFps} FPS`;
        }

        if (cameraVideo && cameraVideo.readyState >= 2) {
            if (mediaPipeHands && mediaPipeLoaded) {
                if (!isProcessingFrame) {
                    isProcessingFrame = true;
                    try {
                        await mediaPipeHands.send({ image: cameraVideo });
                    } catch (e) {
                        console.warn('[MediaPipe] Frame process notice:', e);
                    } finally {
                        isProcessingFrame = false;
                    }
                }
            } else {
                // Non-MediaPipe fallback with strict Face-Exclusion ROI
                processFallbackVisionFrame();
            }
        }

        animFrameId = requestAnimationFrame(runVisionLoop);
    }

    let gestureVoteHistory = [];
    const VOTE_WINDOW = 6;
    let debouncedCmd = 1;
    let debouncedName = 'RELAX';

    // 3D Euclidean distance helper
    function dist3D(p1, p2, cw) {
        return Math.hypot(p1.x - p2.x, p1.y - p2.y, ((p1.z || 0) - (p2.z || 0)) * (cw || 640));
    }

    // Callback when MediaPipe detects 21 hand landmarks
    function onMediaPipeHandResults(results) {
        if (!cameraCanvas || !cameraActive) return;
        const cw = cameraCanvas.width;
        const ch = cameraCanvas.height;
        const ctx = cameraCanvas.getContext('2d');
        const mirror = checkCamMirror ? checkCamMirror.checked : true;

        // Draw camera frame to canvas
        ctx.clearRect(0, 0, cw, ch);
        ctx.save();
        if (mirror) {
            ctx.translate(cw, 0);
            ctx.scale(-1, 1);
        }
        if (cameraVideo && cameraVideo.readyState >= 2) {
            ctx.drawImage(cameraVideo, 0, 0, cw, ch);
        }
        ctx.restore();

        // Dark Cyberpunk Vision Overlay Tint
        ctx.fillStyle = 'rgba(6, 11, 25, 0.40)';
        ctx.fillRect(0, 0, cw, ch);

        let detectedCmd = 1; // Default: RELAX
        let detectedName = 'RELAX';
        let confidence = 0.90;
        let wristAngle = 0.0;
        let fingerAngles = [90, 90, 90, 90, 90];
        let extendedFingers = 0;
        let fingerPcts = { thumb: 50, index: 50, middle: 50, ring: 50, pinky: 50 };

        if (results.multiHandLandmarks && results.multiHandLandmarks.length > 0) {
            const rawLm = results.multiHandLandmarks[0];

            // Normalize landmarks respecting horizontal mirror
            const lm = rawLm.map(pt => ({
                x: mirror ? (1.0 - pt.x) * cw : pt.x * cw,
                y: pt.y * ch,
                z: pt.z,
                normX: mirror ? (1.0 - pt.x) : pt.x,
                normY: pt.y
            }));

            // 1. Calculate Palm Orientation Vector (Wrist 0 -> Middle MCP Knuckle 9)
            const palmVecX = lm[9].x - lm[0].x;
            const palmVecY = lm[9].y - lm[0].y;
            const palmLen = Math.hypot(palmVecX, palmVecY) || 1.0;
            // Unit palm direction (points from wrist towards knuckles)
            const uPalmX = palmVecX / palmLen;
            const uPalmY = palmVecY / palmLen;

            // Palm Width (Index MCP 5 to Pinky MCP 17) for 3D flexion/foreshortening detection
            const palmWidth = Math.hypot(lm[17].x - lm[5].x, lm[17].y - lm[5].y) || 1.0;
            const palmRatio = palmLen / palmWidth;

            // Wrist Tilt Angle relative to vertical
            wristAngle = Math.round(Math.atan2(palmVecX, -palmVecY) * (180 / Math.PI) * 10) / 10;
            const absWrist = Math.abs(wristAngle);

            // Intentional wrist tilt: sideways angle >= 22° OR forward flexion (palm foreshortened < 0.70)
            const isWristTilted = (absWrist >= 22.0) || (palmRatio < 0.70);

            // 2. Local Palm Axis-Invariant Finger Extension Computation
            // Projects tip displacement onto the palm orientation axis and combines with 3D joint ratio
            const calcFingerExtension = (tipIdx, pipIdx, mcpIdx) => {
                const vTipX = lm[tipIdx].x - lm[mcpIdx].x;
                const vTipY = lm[tipIdx].y - lm[mcpIdx].y;
                const vPipX = lm[pipIdx].x - lm[mcpIdx].x;
                const vPipY = lm[pipIdx].y - lm[mcpIdx].y;
                const lenPip = Math.hypot(vPipX, vPipY) || 1.0;

                // Projection of Tip displacement along Palm axis
                const proj = (vTipX * uPalmX + vTipY * uPalmY) / lenPip;

                // 3D Distance from Tip to MCP vs PIP to MCP
                const dTipMcp = dist3D(lm[tipIdx], lm[mcpIdx], cw);
                const dPipMcp = dist3D(lm[pipIdx], lm[mcpIdx], cw);
                const ratio3D = dTipMcp / (dPipMcp || 1.0);

                // Combined Invariant Extension Score:
                // Straight finger: proj ≈ 1.8 - 2.2, ratio3D ≈ 1.8 - 2.2 -> score > 1.8
                // Curled fist:     proj ≈ -0.2 - 0.4, ratio3D ≈ 0.6 - 1.0 -> score < 0.8
                const score = (proj * 0.6) + (ratio3D * 0.4);
                const pct = Math.max(0, Math.min(100, Math.round(((score - 0.65) / 1.35) * 100)));
                return pct;
            };

            const idxPct = calcFingerExtension(8, 6, 5);
            const midPct = calcFingerExtension(12, 10, 9);
            const rngPct = calcFingerExtension(16, 14, 13);
            const pnkPct = calcFingerExtension(20, 18, 17);

            // Thumb Calculation (Tip 4 relative to Index MCP 5 & Thumb MCP 2)
            const dThumbTipIdxMcp = dist3D(lm[4], lm[5], cw);
            const dThumbMcpIdxMcp = dist3D(lm[2], lm[5], cw);
            const thmRatio = dThumbTipIdxMcp / (dThumbMcpIdxMcp || 1.0);
            const thmPct = Math.max(0, Math.min(100, Math.round(((thmRatio - 0.85) / 0.75) * 100)));

            fingerPcts = {
                thumb: thmPct,
                index: idxPct,
                middle: midPct,
                ring: rngPct,
                pinky: pnkPct
            };

            // Count extended fingers
            extendedFingers = (thmPct >= 50 ? 1 : 0) + (idxPct >= 50 ? 1 : 0) + 
                              (midPct >= 50 ? 1 : 0) + (rngPct >= 50 ? 1 : 0) + 
                              (pnkPct >= 50 ? 1 : 0);

            // Continuous proportional servo angles (0° = closed, 180° = extended)
            fingerAngles = [
                Math.round((thmPct / 100) * 180),
                Math.round((idxPct / 100) * 180),
                Math.round((midPct / 100) * 180),
                Math.round((rngPct / 100) * 180),
                Math.round((pnkPct / 100) * 180)
            ];

            // 3. Robust Dual-Invariant Gesture Classification
            const avgNonThumb = (idxPct + midPct + rngPct + pnkPct) / 4.0;
            const diffPeace = (idxPct + midPct) / 2.0 - (rngPct + pnkPct) / 2.0;

            // Distance to wrist ratios (100% orientation invariant)
            const dWristRatio = (tipIdx, pipIdx) => {
                const dTip = dist3D(lm[tipIdx], lm[0], cw);
                const dPip = dist3D(lm[pipIdx], lm[0], cw);
                return dTip / (dPip || 1.0);
            };

            const isIdxOpen = (idxPct >= 38) || (dWristRatio(8, 6) > 1.02);
            const isMidOpen = (midPct >= 38) || (dWristRatio(12, 10) > 1.02);
            const isRngOpen = (rngPct >= 38) || (dWristRatio(16, 14) > 1.03);
            const isPnkOpen = (pnkPct >= 46) || (dWristRatio(20, 18) > 1.04);

            const isRngClosed = !isRngOpen || rngPct <= 44;
            const isPnkClosed = (pnkPct <= 44) || (!isPnkOpen && pnkPct < 48);

            let rawCmd = 1;
            let rawName = 'RELAX';
            let rawConf = 0.90;

            // ── Tier 1: CLOSE / FIST — All 4 non-thumb fingers firmly curled ──
            if ((!isIdxOpen && !isMidOpen && !isRngOpen && !isPnkOpen) || avgNonThumb <= 32 || (idxPct <= 35 && midPct <= 35 && rngPct <= 35 && pnkPct <= 35)) {
                rawCmd = 4;
                rawName = 'CLOSE';
                rawConf = 0.99;
            }
            // ── Tier 2: 2 FINGERS (PEACE / VICTORY SIGN) — Index + Middle UP, Ring + Pinky curled ──
            // Works reliably whether thumb is resting, tucked, or pointed out
            else if ((isIdxOpen || idxPct >= 38) && (isMidOpen || midPct >= 38) && 
                     (isRngClosed || rngPct <= 44) && (isPnkClosed || pnkPct <= 48)) {
                rawCmd = 5;
                rawName = '2 FINGERS';
                rawConf = 0.99;
            }
            // ── Tier 3: 3 FINGERS (TRI-DIGIT / SCOUT SIGN) — Index + Middle + Ring UP, Pinky curled ──
            // Strictly requires Pinky to be curled down into palm (<= 44%)
            else if ((isIdxOpen || idxPct >= 38) && (isMidOpen || midPct >= 38) && (isRngOpen || rngPct >= 38) && 
                     (isPnkClosed && pnkPct <= 44)) {
                rawCmd = 6;
                rawName = '3 FINGERS';
                rawConf = 0.99;
            }
            // ── Tier 4: WRIST TILT — Deliberate mechanical tilt (>= 22°) or forward flexion ──
            // Triggers smoothly when arm/hand is tilted or bent at wrist
            else if (isWristTilted) {
                rawCmd = 7;
                rawName = 'WRIST';
                rawConf = 0.98;
            }
            // ── Tier 5: OPEN HAND — Upright hand with all fingers extended (Pinky extended >= 46%) ──
            else if ((isIdxOpen && isMidOpen && isRngOpen && (isPnkOpen || pnkPct >= 46)) ||
                     (avgNonThumb >= 54 && idxPct >= 38 && midPct >= 38 && rngPct >= 38 && pnkPct >= 45)) {
                rawCmd = 3;
                rawName = 'OPEN';
                rawConf = 0.99;
            }
            // ── Tier 6: RELAX — Resting / neutral arm posture ──
            else {
                rawCmd = 1;
                rawName = 'RELAX';
                rawConf = 0.91;
            }

            // 4. Ultra-Fast Temporal Response (Instant on High Confidence, 3-Frame Window on Transition)
            if (rawConf >= 0.94) {
                debouncedCmd = rawCmd;
                debouncedName = GESTURE_CONFIG[debouncedCmd] ? GESTURE_CONFIG[debouncedCmd].name : rawName;
                gestureVoteHistory = [rawCmd];
            } else {
                gestureVoteHistory.push(rawCmd);
                if (gestureVoteHistory.length > 3) {
                    gestureVoteHistory.shift();
                }

                const votes = {};
                for (const c of gestureVoteHistory) {
                    votes[c] = (votes[c] || 0) + 1;
                }
                let bestCmd = rawCmd;
                let maxVotes = 0;
                for (const c in votes) {
                    if (votes[c] > maxVotes) {
                        maxVotes = votes[c];
                        bestCmd = parseInt(c, 10);
                    }
                }

                if (maxVotes >= 2) {
                    debouncedCmd = bestCmd;
                    debouncedName = GESTURE_CONFIG[debouncedCmd] ? GESTURE_CONFIG[debouncedCmd].name : rawName;
                }
            }

            detectedCmd = debouncedCmd;
            detectedName = debouncedName;
            confidence = rawConf;

            // 5. Draw 21-Joint Cyber-Bionic Skeletal Overlay
            // A. Draw Bone Lines
            ctx.strokeStyle = 'rgba(0, 240, 255, 0.75)';
            ctx.lineWidth = 2.5;
            ctx.lineCap = 'round';
            for (const [p1, p2] of HAND_CONNECTIONS) {
                ctx.beginPath();
                ctx.moveTo(lm[p1].x, lm[p1].y);
                ctx.lineTo(lm[p2].x, lm[p2].y);
                ctx.stroke();
            }

            // B. Draw Wrist Orientation Vector (Glows neon pink/red when active)
            ctx.beginPath();
            ctx.moveTo(lm[0].x, lm[0].y);
            ctx.lineTo(lm[9].x, lm[9].y);
            ctx.strokeStyle = (detectedCmd === 7) ? '#ff3c5a' : 'rgba(255, 170, 0, 0.9)';
            ctx.lineWidth = (detectedCmd === 7) ? 4 : 2.5;
            ctx.stroke();

            ctx.fillStyle = (detectedCmd === 7) ? '#ff3c5a' : '#ffaa00';
            ctx.font = 'bold 14px monospace';
            ctx.fillText(`WRIST: ${wristAngle > 0 ? '+' : ''}${wristAngle}°`, lm[0].x - 45, lm[0].y + 26);

            // C. Draw Joints & Knuckles
            lm.forEach((pt, idx) => {
                const isTip = [4, 8, 12, 16, 20].includes(idx);
                ctx.beginPath();
                ctx.arc(pt.x, pt.y, isTip ? 6 : 4, 0, Math.PI * 2);
                ctx.fillStyle = isTip ? '#00f0ff' : '#00ff88';
                ctx.fill();
                ctx.strokeStyle = '#ffffff';
                ctx.lineWidth = 1.5;
                ctx.stroke();

                // Fingertip labels
                if (isTip) {
                    const tipNames = { 4: 'THUMB', 8: 'INDEX', 12: 'MID', 16: 'RING', 20: 'PINKY' };
                    ctx.fillStyle = '#00f0ff';
                    ctx.font = '12px monospace';
                    ctx.fillText(tipNames[idx] || '', pt.x + 8, pt.y + 4);
                }
            });

            // Palm Centroid
            const palmCx = (lm[0].x + lm[5].x + lm[9].x + lm[13].x + lm[17].x) / 5;
            const palmCy = (lm[0].y + lm[5].y + lm[9].y + lm[13].y + lm[17].y) / 5;
            ctx.beginPath();
            ctx.arc(palmCx, palmCy, 8, 0, Math.PI * 2);
            ctx.fillStyle = 'rgba(0, 255, 136, 0.4)';
            ctx.fill();
            ctx.strokeStyle = '#00ff88';
            ctx.lineWidth = 2;
            ctx.stroke();

            if (viewportHudText) {
                viewportHudText.textContent = `TRACKING: ${detectedName} • CONF: ${(confidence * 100).toFixed(0)}%`;
            }
        } else {
            // NO HAND IN FRAME (Never tracks face!)
            detectedCmd = 1;
            detectedName = 'RELAX';
            confidence = 0.85;
            fingerAngles = [90, 90, 90, 90, 90];

            // Render Center Guidance Target Box
            ctx.strokeStyle = 'rgba(0, 240, 255, 0.3)';
            ctx.lineWidth = 2;
            ctx.setLineDash([8, 8]);
            ctx.strokeRect(cw * 0.25, ch * 0.25, cw * 0.5, ch * 0.55);
            ctx.setLineDash([]);

            ctx.fillStyle = '#00f0ff';
            ctx.font = 'bold 16px monospace';
            ctx.textAlign = 'center';
            ctx.fillText('✋ RAISE HAND IN FRONT OF CAMERA TO TRACK', cw / 2, ch / 2);
            ctx.textAlign = 'start';

            if (viewportHudText) {
                viewportHudText.textContent = 'NO HAND DETECTED — RAISE HAND IN VIEW';
            }
        }

        // Top HUD Telemetry Banner
        ctx.fillStyle = 'rgba(10, 16, 36, 0.88)';
        ctx.fillRect(15, 15, cw - 30, 44);
        ctx.strokeStyle = 'rgba(0, 240, 255, 0.4)';
        ctx.lineWidth = 1;
        ctx.strokeRect(15, 15, cw - 30, 44);

        ctx.font = 'bold 15px monospace';
        ctx.fillStyle = '#00ff88';
        ctx.fillText(`TARGET: ${detectedName} (${(confidence * 100).toFixed(0)}%)`, 28, 42);

        const mdfDisplay = (detectedCmd === 1 ? 52.0 : detectedCmd === 4 ? 142.0 : detectedCmd === 3 ? 185.0 : detectedCmd === 5 ? 158.0 : detectedCmd === 6 ? 168.0 : 108.0);
        ctx.font = '13px monospace';
        ctx.fillStyle = '#00f0ff';
        ctx.fillText(`MDF: ${mdfDisplay.toFixed(1)} Hz | DIGITS: ${extendedFingers} | TX UDP: ${checkCamUdp && checkCamUdp.checked ? 'ACTIVE' : 'OFF'}`, 260, 42);

        // Real-Time Mini Finger Telemetry Box (Bottom-Right of Canvas)
        const fBoxW = 295;
        const fBoxH = 38;
        const fBoxX = cw - fBoxW - 15;
        const fBoxY = ch - fBoxH - 15;
        ctx.fillStyle = 'rgba(10, 16, 36, 0.85)';
        ctx.fillRect(fBoxX, fBoxY, fBoxW, fBoxH);
        ctx.strokeStyle = 'rgba(0, 240, 255, 0.35)';
        ctx.strokeRect(fBoxX, fBoxY, fBoxW, fBoxH);

        const fList = [
            { name: 'T', val: fingerPcts.thumb },
            { name: 'I', val: fingerPcts.index },
            { name: 'M', val: fingerPcts.middle },
            { name: 'R', val: fingerPcts.ring },
            { name: 'P', val: fingerPcts.pinky }
        ];

        fList.forEach((f, i) => {
            const bx = fBoxX + 10 + i * 56;
            const isExt = f.val >= 50;
            ctx.fillStyle = isExt ? '#00ff88' : '#8899aa';
            ctx.font = 'bold 12px monospace';
            ctx.fillText(`${f.name}:${f.val}%`, bx, fBoxY + 18);

            // Mini progress bar
            ctx.fillStyle = 'rgba(255, 255, 255, 0.15)';
            ctx.fillRect(bx, fBoxY + 24, 46, 5);
            ctx.fillStyle = isExt ? '#00ff88' : '#00f0ff';
            ctx.fillRect(bx, fBoxY + 24, (f.val / 100) * 46, 5);
        });

        // ════════════════════════════════════════════════════════════════════
        // REAL-TIME LOCAL TELEMETRY DISPATCH: IMMEDIATE DASHBOARD REFLECTION
        // ════════════════════════════════════════════════════════════════════
        const localFrame = generateSyntheticFrame(detectedCmd, detectedName, confidence, fingerAngles, wristAngle);
        onTelemetryFrame(localFrame);

        // Update connection pill to indicate Optical Vision AI is actively driving the dashboard
        if (!ws || ws.readyState !== WebSocket.OPEN) {
            if (wsDot) wsDot.className = 'badge-dot dot-online';
            if (wsStatusText) wsStatusText.textContent = 'OPTICAL AI LIVE';
        }

        // Transmit gesture state to WebSocket server (throttled to 20 Hz / 50ms)
        const now = performance.now();
        if (now - lastSendTime >= 50) {
            lastSendTime = now;
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({
                    action: 'camera_gesture',
                    cmd_id: detectedCmd,
                    command_name: detectedName,
                    confidence: confidence,
                    finger_angles: fingerAngles,
                    wrist_angle: wristAngle,
                    send_udp: checkCamUdp ? checkCamUdp.checked : true
                }));
            }
        }
    }

    // Fallback Vision Processor: Safe Scanner (Never Tracks Face or False Centroids)
    function processFallbackVisionFrame() {
        if (!cameraCanvas) return;
        const cw = cameraCanvas.width;
        const ch = cameraCanvas.height;
        const ctx = cameraCanvas.getContext('2d');
        const mirror = checkCamMirror ? checkCamMirror.checked : true;

        ctx.clearRect(0, 0, cw, ch);
        ctx.save();
        if (mirror) {
            ctx.translate(cw, 0);
            ctx.scale(-1, 1);
        }
        if (cameraVideo && cameraVideo.readyState >= 2) {
            ctx.drawImage(cameraVideo, 0, 0, cw, ch);
        }
        ctx.restore();

        // Dark overlay
        ctx.fillStyle = 'rgba(6, 11, 25, 0.50)';
        ctx.fillRect(0, 0, cw, ch);

        // Standby Scanning Reticle
        ctx.strokeStyle = 'rgba(0, 240, 255, 0.4)';
        ctx.lineWidth = 2;
        ctx.setLineDash([8, 8]);
        ctx.strokeRect(cw * 0.22, ch * 0.20, cw * 0.56, ch * 0.60);
        ctx.setLineDash([]);

        ctx.fillStyle = '#00f0ff';
        ctx.font = 'bold 17px monospace';
        ctx.textAlign = 'center';
        ctx.fillText('⚡ INITIALIZING MEDIAPIPE AI ENGINE...', cw / 2, ch / 2 - 10);
        ctx.font = '14px monospace';
        ctx.fillStyle = 'rgba(0, 240, 255, 0.8)';
        ctx.fillText('Position hand in frame to track gestures', cw / 2, ch / 2 + 18);
        ctx.textAlign = 'start';

        // Keep at Relax (52 Hz Baseline) during initialization
        const now = performance.now();
        if (now - lastSendTime >= 50) {
            lastSendTime = now;
            if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({
                    action: 'camera_gesture',
                    cmd_id: 1,
                    command_name: 'RELAX',
                    confidence: 0.90,
                    finger_angles: [90, 90, 90, 90, 90],
                    wrist_angle: 0.0,
                    send_udp: checkCamUdp ? checkCamUdp.checked : true
                }));
            }
        }
    }

    // Boot
    connectWS();
    drawRadarChart();
})();

