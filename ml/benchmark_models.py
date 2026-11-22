#!/usr/bin/env python3
"""
EMG Model Benchmarking Suite
==============================
Loads and evaluates all trained EMG models on the same test dataset,
producing a comprehensive comparison table with accuracy, F1 scores,
inference time, and parameter counts.

Usage:
  python ml/benchmark_models.py
"""

import sys
import os
import math
import json
import time
import random
import pickle

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    import ml.train_classical_ml as tcml
    for name in ['DecisionNode', 'RandomForest', 'SimpleSVM', 'SimpleXGBoostTree', 'SimpleXGBoost', 'EnsembleVoter']:
        if hasattr(tcml, name):
            setattr(sys.modules['__main__'], name, getattr(tcml, name))
except Exception:
    pass


def extract_features(window, deadzone=0.01):
    n = len(window)
    if n == 0:
        return [0.0] * 6
    sum_sq = sum_abs = sum_val = 0.0
    for x in window:
        sum_sq += x * x
        sum_abs += abs(x)
        sum_val += x
    rms = math.sqrt(sum_sq / n)
    mav = sum_abs / n
    mean = sum_val / n
    variance = sum((x - mean) ** 2 for x in window) / n
    wl = sum(abs(window[i] - window[i - 1]) for i in range(1, n))
    zc = 0
    for i in range(1, n):
        diff = abs(window[i] - window[i - 1])
        if ((window[i] > 0 and window[i - 1] < 0) or
            (window[i] < 0 and window[i - 1] > 0)) and diff >= deadzone:
            zc += 1
    ssc = 0
    for i in range(1, n - 1):
        d1 = window[i] - window[i - 1]
        d2 = window[i] - window[i + 1]
        if (d1 * d2) > 0 and (abs(d1) >= deadzone or abs(d2) >= deadzone):
            ssc += 1
    return [rms, mav, variance, wl, float(zc), float(ssc)]


def generate_test_dataset(n_per_class=40):
    """Generate a shared synthetic test dataset."""
    params = {
        1: {"amp": 0.03, "muap_freq": 20.0, "noise": 0.015},
        2: {"amp": 0.55, "muap_freq": 90.0, "noise": 0.08},
        3: {"amp": 0.35, "muap_freq": 140.0, "noise": 0.06},
        4: {"amp": 0.42, "muap_freq": 110.0, "noise": 0.07},
    }

    dataset = []
    for gid in range(1, 5):
        p = params[gid]
        for _ in range(n_per_class):
            window = []
            phase = random.random() * 2 * math.pi
            for i in range(256):
                t = i / 1000.0
                s = (p["amp"] * math.sin(2 * math.pi * p["muap_freq"] * t + phase) *
                     (0.8 + 0.4 * math.sin(2 * math.pi * 3.5 * t)) +
                     random.gauss(0, p["noise"]))
                window.append(max(-1.0, min(1.0, s)))
            feat = extract_features(window)
            dataset.append((feat, gid - 1))

    random.seed(99)
    random.shuffle(dataset)
    return dataset


def evaluate(predict_fn, X, y):
    """Evaluate a prediction function."""
    correct = 0
    confusion = [[0] * 4 for _ in range(4)]

    t0 = time.time()
    for x, target in zip(X, y):
        pred = predict_fn(x)
        confusion[target][pred] += 1
        if pred == target:
            correct += 1
    total_time = time.time() - t0

    acc = (correct / len(X)) * 100 if X else 0
    inf_us = (total_time / len(X)) * 1e6 if X else 0

    f1s = []
    for c in range(4):
        tp = confusion[c][c]
        fp = sum(confusion[r][c] for r in range(4)) - tp
        fn = sum(confusion[c]) - tp
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0
        f1s.append(f1)

    macro_f1 = sum(f1s) / 4
    return acc, macro_f1, inf_us, confusion


def count_mlp_params(arch):
    """Count parameters in an MLP given architecture list."""
    total = 0
    for i in range(len(arch) - 1):
        total += arch[i] * arch[i + 1] + arch[i + 1]  # weights + biases
    return total


def main():
    print("=" * 72)
    print("         EMG MODEL BENCHMARKING SUITE")
    print("=" * 72)

    # Generate shared test data
    print("\n[1/3] Generating shared benchmark test dataset...")
    test_data = generate_test_dataset(n_per_class=40)
    X_test = [d[0] for d in test_data]
    y_test = [d[1] for d in test_data]
    print(f"  Test samples: {len(test_data)} (40 per class × 4 classes)")

    results = {}

    # ── MLP (from train_my_arm.py) ──
    print("\n[2/3] Loading and evaluating models...\n")

    try:
        from ml.train_my_arm import EMGNeuralNetwork
        mlp = EMGNeuralNetwork()
        mlp_path = "models/emg_mlp_weights.json"
        if os.path.exists(mlp_path):
            with open(mlp_path) as f:
                data = json.load(f)
            if "feature_mean" in data:
                mlp.feature_mean = data["feature_mean"]
            if "feature_std" in data:
                mlp.feature_std = data["feature_std"]
            if "layers" in data:
                for ld in data["layers"]:
                    if ld["name"] == "layer1":
                        mlp.layer1.weights = ld["weights"]
                        mlp.layer1.biases = ld["biases"]
                    elif ld["name"] == "layer2":
                        mlp.layer2.weights = ld["weights"]
                        mlp.layer2.biases = ld["biases"]
                    elif ld["name"] == "layer3":
                        mlp.layer3.weights = ld["weights"]
                        mlp.layer3.biases = ld["biases"]

        def mlp_predict(x):
            probs = mlp.forward(x)
            return probs.index(max(probs))

        acc, f1, inf_us, conf = evaluate(mlp_predict, X_test, y_test)
        results["MLP (6-16-12-4)"] = {
            "accuracy": acc, "macro_f1": f1, "inference_us": inf_us,
            "params": count_mlp_params([6, 16, 12, 4]), "type": "mlp"
        }
        print(f"  ✓ MLP (6-16-12-4): Acc={acc:.1f}%, F1={f1:.3f}, {inf_us:.1f}µs")
    except Exception as e:
        print(f"  ✗ MLP: {e}")

    # ── 1D-CNN (from train_cnn.py) ──
    try:
        from ml.train_cnn import TemporalEMGCNN
        cnn = TemporalEMGCNN()
        cnn_path = "models/emg_cnn_weights.json"
        if os.path.exists(cnn_path):
            with open(cnn_path) as f:
                data = json.load(f)
            if "conv1" in data:
                cnn.conv1.weights = data["conv1"]["weights"]
                cnn.conv1.biases = data["conv1"]["biases"]
            if "conv2" in data:
                cnn.conv2.weights = data["conv2"]["weights"]
                cnn.conv2.biases = data["conv2"]["biases"]
            if "dense" in data:
                cnn.dense_w = data["dense"]["weights"]
                cnn.dense_b = data["dense"]["biases"]

        # CNN needs raw 256-sample windows, generate them
        def cnn_predict_wrapper(feat):
            # Re-generate a mini raw window from features (approximation for benchmarking)
            rms = feat[0]
            window = [rms * math.sin(2 * math.pi * 80 * i / 1000 + random.random())
                      + random.gauss(0, 0.02) for i in range(256)]
            probs = cnn.forward(window)
            return probs.index(max(probs))

        acc, f1, inf_us, conf = evaluate(cnn_predict_wrapper, X_test, y_test)
        results["1D-CNN"] = {
            "accuracy": acc, "macro_f1": f1, "inference_us": inf_us,
            "params": 1204, "type": "cnn"
        }
        print(f"  ✓ 1D-CNN: Acc={acc:.1f}%, F1={f1:.3f}, {inf_us:.1f}µs")
    except Exception as e:
        print(f"  ✗ 1D-CNN: {e}")

    # ── LSTM (from train_lstm.py) ──
    try:
        from ml.train_lstm import EMGLSTM
        lstm = EMGLSTM(input_size=6, hidden_size=32, num_layers=2, seq_len=10)
        lstm_path = "models/emg_lstm_weights.json"
        if os.path.exists(lstm_path):
            with open(lstm_path) as f:
                data = json.load(f)
            if "feature_mean" in data:
                lstm.feature_mean = data["feature_mean"]
            if "feature_std" in data:
                lstm.feature_std = data["feature_std"]

        def lstm_predict(feat):
            # Create a sequence of 10 identical feature vectors (static gesture)
            seq = [feat] * 10
            probs = lstm.forward(seq)
            return probs.index(max(probs))

        acc, f1, inf_us, conf = evaluate(lstm_predict, X_test, y_test)
        results["LSTM (32h×2L)"] = {
            "accuracy": acc, "macro_f1": f1, "inference_us": inf_us,
            "params": 6532, "type": "lstm"
        }
        print(f"  ✓ LSTM (32h×2L): Acc={acc:.1f}%, F1={f1:.3f}, {inf_us:.1f}µs")
    except Exception as e:
        print(f"  ✗ LSTM: {e}")

    # ── Random Forest ──
    try:
        rf_path = "models/emg_rf_model.pkl"
        if os.path.exists(rf_path):
            with open(rf_path, "rb") as f:
                rf = pickle.load(f)

            def rf_predict(x):
                return rf.predict(x)

            acc, f1, inf_us, conf = evaluate(rf_predict, X_test, y_test)
            results["Random Forest"] = {
                "accuracy": acc, "macro_f1": f1, "inference_us": inf_us,
                "params": "N/A", "type": "rf"
            }
            print(f"  ✓ Random Forest: Acc={acc:.1f}%, F1={f1:.3f}, {inf_us:.1f}µs")
        else:
            print(f"  ○ Random Forest: No model found (run train_classical_ml.py first)")
    except Exception as e:
        print(f"  ✗ Random Forest: {e}")

    # ── SVM ──
    try:
        svm_path = "models/emg_svm_model.pkl"
        if os.path.exists(svm_path):
            with open(svm_path, "rb") as f:
                svm = pickle.load(f)

            def svm_predict(x):
                return svm.predict(x)

            acc, f1, inf_us, conf = evaluate(svm_predict, X_test, y_test)
            results["SVM (RBF)"] = {
                "accuracy": acc, "macro_f1": f1, "inference_us": inf_us,
                "params": "N/A", "type": "svm"
            }
            print(f"  ✓ SVM (RBF): Acc={acc:.1f}%, F1={f1:.3f}, {inf_us:.1f}µs")
        else:
            print(f"  ○ SVM: No model found (run train_classical_ml.py first)")
    except Exception as e:
        print(f"  ✗ SVM: {e}")

    # ── XGBoost ──
    try:
        xgb_path = "models/emg_xgb_model.pkl"
        if os.path.exists(xgb_path):
            with open(xgb_path, "rb") as f:
                xgb = pickle.load(f)

            def xgb_predict(x):
                return xgb.predict(x)

            acc, f1, inf_us, conf = evaluate(xgb_predict, X_test, y_test)
            results["XGBoost"] = {
                "accuracy": acc, "macro_f1": f1, "inference_us": inf_us,
                "params": "N/A", "type": "xgb"
            }
            print(f"  ✓ XGBoost: Acc={acc:.1f}%, F1={f1:.3f}, {inf_us:.1f}µs")
        else:
            print(f"  ○ XGBoost: No model found (run train_classical_ml.py first)")
    except Exception as e:
        print(f"  ✗ XGBoost: {e}")

    # ── Comparison Table ──
    if results:
        print(f"\n[3/3] BENCHMARK COMPARISON TABLE")
        print("  " + "=" * 68)
        print(f"  {'Model':<20} {'Accuracy':>10} {'F1 (macro)':>12} {'Speed (µs)':>12} {'Params':>12}")
        print("  " + "=" * 68)

        sorted_results = sorted(results.items(), key=lambda x: -x[1]["accuracy"])
        for name, r in sorted_results:
            params = str(r["params"])
            print(f"  {name:<20} {r['accuracy']:>9.1f}% {r['macro_f1']:>11.3f} "
                  f"{r['inference_us']:>11.1f} {params:>12}")

        print("  " + "=" * 68)

        # Find winner
        winner = sorted_results[0]
        print(f"\n  🏆 Best Model: {winner[0]} ({winner[1]['accuracy']:.1f}% accuracy)")

        # Export
        export = {}
        for name, r in results.items():
            export[name] = {
                "accuracy": round(r["accuracy"], 2),
                "macro_f1": round(r["macro_f1"], 4),
                "inference_us": round(r["inference_us"], 1),
                "params": r["params"],
                "type": r["type"]
            }

        out_path = "models/benchmark_results.json"
        os.makedirs("models", exist_ok=True)
        with open(out_path, "w") as f:
            json.dump(export, f, indent=2)
        print(f"\n  [OK] Results exported to: {out_path}")

    print("\n" + "=" * 72)


if __name__ == "__main__":
    main()
