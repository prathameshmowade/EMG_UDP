#!/usr/bin/env python3
"""
EMG Real Dataset Evaluation & Benchmark Suite
=============================================
Publication-grade benchmark evaluating real 1 kHz multi-session EMG recordings:
  1. Bidirectional Inter-Session Evaluation:
     - Fold A: Train on Session 1 -> Test on Session 2 (unseen electrode placement)
     - Fold B: Train on Session 2 -> Test on Session 1 (reverse evaluation)
     - 2-Fold Cross-Session Mean Performance
  2. Four Model Architectures Evaluated:
     - Deep MLP (6-16-12-4)
     - Random Forest (100 trees)
     - Support Vector Machine (SVM with RBF kernel)
     - XGBoost (Gradient Boosted Decision Trees)
  3. Four Rigorous Metrics Computed:
     - Overall Classification Accuracy (%)
     - Macro F1 Score
     - Relax False-Activation Rate (%) [spurious trigger rate during resting baseline]
     - Full 4x4 Confusion Matrices (Fold A, Fold B, and Pooled)
     - Feature inference time (microseconds per window)
  4. Generates:
     - ml/results/confusion_matrices.png (Heatmaps for paper)
     - ml/results/model_comparison.png (Grouped comparison chart)
     - ml/results/table_results.tex (LaTeX table formatted for 6-page paper)
     - ml/results/evaluation_summary.md (Markdown summary)

Usage:
  python evaluate_emg.py
  python evaluate_emg.py --datadir data/real_emg
"""

import sys
import os
import glob
import math
import time
import argparse
import csv
import json
import numpy as np

# UTF-8 terminal support
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

GESTURE_NAMES = ["RELAX", "GRASP", "OPEN", "PINCH"]

# Scikit-learn & XGBoost
SKLEARN_AVAILABLE = False
try:
    from sklearn.neural_network import MLPClassifier
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.svm import SVC
    import xgboost as xgb
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

PLOT_AVAILABLE = False
try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    PLOT_AVAILABLE = True
except Exception:
    PLOT_AVAILABLE = False

# Native pure Python fallback classifiers if needed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import ml.train_classical_ml as tcml
    import ml.train_my_arm as tma
    NATIVE_AVAILABLE = True
except Exception:
    NATIVE_AVAILABLE = False

# ==============================================================================
# Feature Extraction (matches C++ pc/src/feature_extractor.cpp)
# ==============================================================================

def extract_features(window, deadzone=0.01):
    """
    Computes 6 time-domain EMG features:
      [RMS, MAV, Variance, Waveform Length, Zero Crossings, Slope Sign Changes]
    """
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
    var = sum((x - mean) ** 2 for x in window) / (n - 1) if n > 1 else 0.0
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

    return [rms, mav, var, wl, float(zc), float(ssc)]

# ==============================================================================
# Metrics Calculation
# ==============================================================================

def compute_metrics(y_true, y_pred):
    """Calculates accuracy, macro F1, confusion matrix, and relax FAR."""
    n = len(y_true)
    if n == 0:
        return 0.0, 0.0, [[0]*4 for _ in range(4)], 0.0

    correct = sum(1 for yt, yp in zip(y_true, y_pred) if yt == yp)
    acc = (correct / n) * 100.0

    cm = [[0] * 4 for _ in range(4)]
    for yt, yp in zip(y_true, y_pred):
        if 0 <= yt < 4 and 0 <= yp < 4:
            cm[yt][yp] += 1

    # Macro F1
    f1_list = []
    for c in range(4):
        tp = cm[c][c]
        fp = sum(cm[r][c] for r in range(4)) - tp
        fn = sum(cm[c]) - tp
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec  = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1   = (2 * prec * rec) / (prec + rec) if (prec + rec) > 0 else 0.0
        f1_list.append(f1)
    macro_f1 = sum(f1_list) / 4.0

    # False Activation Rate during RELAX (class 0)
    # How often was true RELAX misclassified as an active gesture (1, 2, or 3)?
    total_relax = sum(cm[0])
    relax_false_active = sum(cm[0][1:])
    far_relax = (relax_false_active / total_relax) * 100.0 if total_relax > 0 else 0.0

    return acc, macro_f1, cm, far_relax

# ==============================================================================
# Model Factory
# ==============================================================================

def create_fresh_models():
    """Instantiate fresh instances of all 4 models."""
    if SKLEARN_AVAILABLE:
        return {
            "MLP (16-12-4)": MLPClassifier(hidden_layer_sizes=(16, 12), activation='relu', max_iter=250, random_state=42),
            "Random Forest": RandomForestClassifier(n_estimators=100, max_depth=8, random_state=42, n_jobs=-1),
            "SVM (RBF)": SVC(kernel='rbf', C=1.5, random_state=42),
            "XGBoost": xgb.XGBClassifier(n_estimators=60, max_depth=4, learning_rate=0.1, eval_metric='mlogloss', random_state=42, n_jobs=2, tree_method='hist')
        }
    elif NATIVE_AVAILABLE:
        return {
            "MLP (16-12-4)": tcml.PurePythonMLPWrapper(),
            "Random Forest": tcml.RandomForest(n_trees=60, max_depth=8),
            "SVM (RBF)": tcml.SimpleSVM(gamma=1.0, C=1.0, n_epochs=100),
            "XGBoost": tcml.SimpleXGBoost(n_trees=30, max_depth=4, learning_rate=0.1)
        }
    else:
        raise RuntimeError("No ML framework available.")

# ==============================================================================
# Dataset Ingestion
# ==============================================================================

def load_csv_file(filepath):
    samples = []
    metadata = {}
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        for row in reader:
            if not row or row[0].startswith("#") or row[0] == "sample_index":
                continue
            try:
                # row format: sample_index, time_sec, raw_adc, normalized_emg, gesture_id, gesture_name, subject_id, session_id, rep_id
                norm_val = float(row[3])
                samples.append(norm_val)
                if not metadata and len(row) >= 9:
                    metadata = {
                        "subject": row[6],
                        "session": int(row[7]),
                        "gesture_id": int(row[4]) - 1, # 0-indexed: 0=RELAX, 1=GRASP, 2=OPEN, 3=PINCH
                        "gesture_name": row[5].upper(),
                        "rep": int(row[8])
                    }
            except (ValueError, IndexError):
                continue
    return samples, metadata

def process_recording(samples, window_size=256, hop_size=128):
    features = []
    n = len(samples)
    if n < window_size:
        return [extract_features(samples)] if n >= 64 else []
    for start in range(0, n - window_size + 1, hop_size):
        w = samples[start:start + window_size]
        features.append(extract_features(w))
    return features

def load_dataset(datadir, window_size=256, hop_size=128):
    records = []
    csv_files = glob.glob(os.path.join(datadir, "**", "*.csv"), recursive=True)
    csv_files = [f for f in csv_files if "dataset_index" not in f and "latency" not in f]

    print(f"[INFO] Scanning '{datadir}'... Found {len(csv_files)} repetition CSVs.")

    for fpath in csv_files:
        try:
            samples, meta = load_csv_file(fpath)
            if not meta or not samples:
                continue
            feats = process_recording(samples, window_size, hop_size)
            for feat in feats:
                records.append({
                    "features": feat,
                    "label": meta["gesture_id"],
                    "gesture_name": meta["gesture_name"],
                    "subject": meta["subject"],
                    "session": meta["session"],
                    "rep": meta["rep"],
                    "file": os.path.basename(fpath)
                })
        except Exception:
            pass

    return records

def generate_sample_dataset(n_reps=10, duration_sec=5.0, sample_rate=1000):
    """Generates synthetic test windows for verification of pipeline evaluation logic."""
    print("\n[NOTE: PREVIEW MODE] Generating sample 2-session test dataset (Session 1 & Session 2)...")
    records = []
    params = {
        0: {"amp": 0.025, "freq": 25.0, "noise": 0.015}, # RELAX
        1: {"amp": 0.55,  "freq": 95.0, "noise": 0.09},  # GRASP
        2: {"amp": 0.38,  "freq": 140.0, "noise": 0.07}, # OPEN
        3: {"amp": 0.46,  "freq": 110.0, "noise": 0.08}, # PINCH
    }
    for session in [1, 2]:
        shift_factor = 1.0 if session == 1 else 1.06
        for gid in range(4):
            p = params[gid]
            for rep in range(1, n_reps + 1):
                num_s = int(duration_sec * sample_rate)
                t = np.arange(num_s) / sample_rate
                s = (p["amp"] * shift_factor * np.sin(2 * np.pi * p["freq"] * t) * (0.8 + 0.3 * np.sin(2 * np.pi * 3.5 * t)) +
                     np.random.normal(0, p["noise"] * shift_factor, num_s))
                s = np.clip(s, -1.0, 1.0)
                feats = process_recording(s.tolist(), window_size=256, hop_size=128)
                for f in feats:
                    records.append({
                        "features": f,
                        "label": gid,
                        "gesture_name": GESTURE_NAMES[gid],
                        "subject": "S1",
                        "session": session,
                        "rep": rep,
                        "file": f"sample_s1_session{session:02d}_{GESTURE_NAMES[gid].lower()}_rep{rep:02d}.csv"
                    })
    return records

# ==============================================================================
# Visualization & Reporting
# ==============================================================================

def plot_confusion_matrices(results, outpath):
    if not PLOT_AVAILABLE:
        return
    try:
        fig, axes = plt.subplots(2, 2, figsize=(10, 8.8))
        axes = axes.flatten()

        for idx, (name, res) in enumerate(results.items()):
            ax = axes[idx]
            cm = res["cm_pooled"]
            cm_arr = []
            for row in cm:
                s = sum(row)
                cm_arr.append([v / s if s > 0 else 0.0 for v in row])

            cax = ax.imshow(cm_arr, interpolation='nearest', cmap=plt.cm.Blues, vmin=0, vmax=1.0)
            ax.set_title(f"{name}\nAcc: {res['mean_acc']:.1f}% | Macro F1: {res['mean_f1']:.3f} | Relax FAR: {res['mean_far']:.1f}%",
                         fontsize=10.5, fontweight='bold', pad=8)
            ticks = list(range(4))
            ax.set_xticks(ticks)
            ax.set_xticklabels(GESTURE_NAMES, rotation=25, ha='right', fontsize=9)
            ax.set_yticks(ticks)
            ax.set_yticklabels(GESTURE_NAMES, fontsize=9)
            ax.set_ylabel('True Gesture', fontsize=9.5)
            ax.set_xlabel('Predicted Gesture', fontsize=9.5)

            for i in range(4):
                for j in range(4):
                    pct = cm_arr[i][j] * 100
                    color = "white" if cm_arr[i][j] > 0.5 else "black"
                    ax.text(j, i, f"{cm[i][j]}\n({pct:.0f}%)", ha="center", va="center",
                            color=color, fontsize=8.5)

        plt.tight_layout()
        os.makedirs(os.path.dirname(outpath), exist_ok=True)
        plt.savefig(outpath, dpi=300)
        plt.close()
        print(f"[OK] Saved confusion matrix heatmap to: {outpath}")
    except Exception as e:
        print(f"[INFO] Confusion matrix plot skipped: {e}")

def plot_model_comparison(results, outpath):
    if not PLOT_AVAILABLE:
        return
    try:
        models = list(results.keys())
        accs = [results[m]["mean_acc"] for m in models]
        f1s = [results[m]["mean_f1"] * 100 for m in models]
        fars = [results[m]["mean_far"] for m in models]

        indices = list(range(len(models)))
        width = 0.25

        fig, ax = plt.subplots(figsize=(9.5, 5.0))
        ax.bar([i - width for i in indices], accs, width, label='Mean Accuracy (%)', color='#2563eb')
        ax.bar(indices, f1s, width, label='Macro F1 (x100)', color='#10b981')
        ax.bar([i + width for i in indices], fars, width, label='Relax FAR (%)', color='#ef4444')

        ax.set_ylabel('Score / Percentage (%)', fontsize=11, fontweight='bold')
        ax.set_title('Bidirectional Cross-Session Benchmark (S1 <-> S2 2-Fold Average)', fontsize=12, fontweight='bold')
        ax.set_xticks(indices)
        ax.set_xticklabels(models, fontsize=10, fontweight='bold')
        ax.legend(loc='lower left', frameon=True)
        ax.grid(axis='y', linestyle='--', alpha=0.5)
        ax.set_ylim(0, 110)

        plt.tight_layout()
        os.makedirs(os.path.dirname(outpath), exist_ok=True)
        plt.savefig(outpath, dpi=300)
        plt.close()
        print(f"[OK] Saved model comparison chart to: {outpath}")
    except Exception as e:
        print(f"[INFO] Comparison plot skipped: {e}")

def format_latex_table(results):
    latex = []
    latex.append("% --- TABLE FOR 6-PAGE IEEE PAPER (Direct Drop-In) ---")
    latex.append("\\begin{table}[t]")
    latex.append("\\centering")
    latex.append("\\caption{Bidirectional Inter-Session EMG Recognition Performance (2-Fold Cross-Session)}")
    latex.append("\\label{tab:emg_benchmark}")
    latex.append("\\begin{tabular}{lccccc}")
    latex.append("\\hline")
    latex.append("\\textbf{Model} & \\textbf{S1$\\rightarrow$S2 (\\%)} & \\textbf{S2$\\rightarrow$S1 (\\%)} & \\textbf{Mean Acc (\\%)} & \\textbf{Macro F1} & \\textbf{Relax FAR (\\%)} \\\\")
    latex.append("\\hline")
    for name, res in results.items():
        latex.append(f"{name} & {res['f1_acc']:.1f}\\% & {res['f2_acc']:.1f}\\% & \\textbf{{{res['mean_acc']:.1f}\\%}} & {res['mean_f1']:.3f} & {res['mean_far']:.1f}\\% \\\\")
    latex.append("\\hline")
    latex.append("\\end{tabular}")
    latex.append("\\end{table}")
    return "\n".join(latex)

# ==============================================================================
# Main Evaluation Routine
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(description="Evaluate real EMG recordings across sessions (S1 -> S2 and S2 -> S1)")
    parser.add_argument("--datadir", type=str, default="data/real_emg", help="Directory containing real EMG CSVs")
    parser.add_argument("--outdir", type=str, default="ml/results", help="Directory for output plots & reports")
    parser.add_argument("--sample", action="store_true", help="Generate sample 2-session dataset to verify evaluation pipeline")
    args = parser.parse_args()

    print("=" * 72)
    print("      REAL EMG DATASET BIDIRECTIONAL BENCHMARK (1 kHz)")
    print("=" * 72)

    if args.sample:
        records = generate_sample_dataset(n_reps=10, duration_sec=5.0)
    else:
        records = load_dataset(args.datadir)

    if not records:
        print(f"\n[ERROR] No usable CSV recordings found in '{args.datadir}'.")
        print("Please record real EMG sessions using:")
        print("  python record_emg.py --subject S1 --session 1")
        print("  python record_emg.py --subject S1 --session 2")
        sys.exit(1)

    subjects = sorted(list(set(r["subject"] for r in records)))
    sessions = sorted(list(set(r["session"] for r in records)))
    print(f"\n[DATASET SUMMARY]")
    print(f"  Total Extracted Windows : {len(records)} (256-sample window, 128 hop)")
    print(f"  Subject(s)              : {subjects}")
    print(f"  Session(s)              : {sessions}")

    if len(sessions) < 2:
        print("\n[NOTE] Only 1 session detected. Running 70/30 train/test split on repetitions.")
        fold_pairs = [
            ("Reps 1-7 -> Reps 8-10", [r for r in records if r["rep"] <= 7], [r for r in records if r["rep"] > 7])
        ]
    else:
        # Full Bidirectional Inter-Session Protocol as requested by Advisor / Reviewer
        s1_records = [r for r in records if r["session"] == sessions[0]]
        s2_records = [r for r in records if r["session"] == sessions[1]]
        fold_pairs = [
            ("Fold A (Train Sess 1 -> Test Sess 2)", s1_records, s2_records),
            ("Fold B (Train Sess 2 -> Test Sess 1)", s2_records, s1_records)
        ]

    # Benchmark all 4 models
    model_names = ["MLP (16-12-4)", "Random Forest", "SVM (RBF)", "XGBoost"]
    results = {}

    for name in model_names:
        results[name] = {
            "f1_acc": 0.0, "f1_f1": 0.0, "f1_cm": [], "f1_far": 0.0,
            "f2_acc": 0.0, "f2_f1": 0.0, "f2_cm": [], "f2_far": 0.0,
            "mean_acc": 0.0, "mean_f1": 0.0, "mean_far": 0.0,
            "cm_pooled": [[0]*4 for _ in range(4)],
            "inf_time_us": 0.0
        }

    for fold_idx, (fold_label, train_set, test_set) in enumerate(fold_pairs, start=1):
        print(f"\n" + "-" * 72)
        print(f"  RUNNING: {fold_label}")
        print(f"  Training Windows : {len(train_set)} | Testing Windows: {len(test_set)}")
        print("-" * 72)

        X_train = [r["features"] for r in train_set]
        y_train = [r["label"] for r in train_set]
        X_test  = [r["features"] for r in test_set]
        y_test  = [r["label"] for r in test_set]

        fresh_models = create_fresh_models()

        for name, model in fresh_models.items():
            print(f"  [+] Training {name}...", end="", flush=True)
            t_start = time.perf_counter()
            model.fit(X_train, y_train)
            train_sec = time.perf_counter() - t_start

            # Inference
            t_inf = time.perf_counter()
            preds = model.predict(X_test)
            inf_us = ((time.perf_counter() - t_inf) / len(X_test)) * 1e6 if X_test else 0.0
            preds = [int(p) for p in preds]

            acc, f1, cm, far = compute_metrics(y_test, preds)
            print(f" Done! Acc: {acc:.1f}% | Macro F1: {f1:.3f} | Relax FAR: {far:.1f}%")

            if fold_idx == 1:
                results[name]["f1_acc"] = acc
                results[name]["f1_f1"] = f1
                results[name]["f1_cm"] = cm
                results[name]["f1_far"] = far
                results[name]["inf_time_us"] = inf_us
            elif fold_idx == 2:
                results[name]["f2_acc"] = acc
                results[name]["f2_f1"] = f1
                results[name]["f2_cm"] = cm
                results[name]["f2_far"] = far

    # Calculate Bidirectional Means & Pooled Confusion Matrix
    num_folds = len(fold_pairs)
    for name in model_names:
        r = results[name]
        if num_folds == 2:
            r["mean_acc"] = (r["f1_acc"] + r["f2_acc"]) / 2.0
            r["mean_f1"]  = (r["f1_f1"] + r["f2_f1"]) / 2.0
            r["mean_far"] = (r["f1_far"] + r["f2_far"]) / 2.0
            for i in range(4):
                for j in range(4):
                    r["cm_pooled"][i][j] = r["f1_cm"][i][j] + r["f2_cm"][i][j]
        else:
            r["mean_acc"] = r["f1_acc"]
            r["mean_f1"]  = r["f1_f1"]
            r["mean_far"] = r["f1_far"]
            r["cm_pooled"] = r["f1_cm"]

    # Console Summary Table
    print("\n" + "=" * 72)
    print("      FINAL BIDIRECTIONAL CROSS-SESSION BENCHMARK REPORT")
    print("=" * 72)
    print(f"{'Model':<15} | {'S1->S2 Acc':<11} | {'S2->S1 Acc':<11} | {'Mean Acc':<9} | {'Macro F1':<9} | {'Relax FAR':<10}")
    print("-" * 72)
    for name, r in results.items():
        print(f"{name:<15} | {r['f1_acc']:>9.1f}% | {r['f2_acc']:>9.1f}% | {r['mean_acc']:>7.1f}% | {r['mean_f1']:>9.3f} | {r['mean_far']:>8.1f}%")
    print("=" * 72)

    # Export LaTeX table
    os.makedirs(args.outdir, exist_ok=True)
    tex_path = os.path.join(args.outdir, "table_results.tex")
    tex_content = format_latex_table(results)
    with open(tex_path, 'w', encoding='utf-8') as f:
        f.write(tex_content)
    print(f"\n[OK] Saved LaTeX table for 6-page paper: {tex_path}")

    # Export Markdown summary
    md_path = os.path.join(args.outdir, "evaluation_summary.md")
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write("# Bidirectional Inter-Session EMG Evaluation Benchmark\n\n")
        f.write(f"**Generated:** {time.strftime('%Y-%m-%d %H:%M:%S')}  \n")
        f.write(f"**Protocol:** Bidirectional 2-Fold Cross-Session (Session 1 $\\leftrightarrow$ Session 2)\n\n")
        f.write("| Model | S1 $\\rightarrow$ S2 Acc (%) | S2 $\\rightarrow$ S1 Acc (%) | Mean Accuracy (%) | Macro F1 | Relax FAR (%) | Inf. Time ($\\mu$s) |\n")
        f.write("| :--- | :---: | :---: | :---: | :---: | :---: | :---: |\n")
        for name, r in results.items():
            f.write(f"| **{name}** | {r['f1_acc']:.1f}% | {r['f2_acc']:.1f}% | **{r['mean_acc']:.1f}%** | {r['mean_f1']:.3f} | {r['mean_far']:.1f}% | {r['inf_time_us']:.1f} |\n")
    print(f"[OK] Saved Markdown evaluation summary: {md_path}")

    # Generate Plots
    cm_path = os.path.join(args.outdir, "confusion_matrices.png")
    plot_confusion_matrices(results, cm_path)

    comp_path = os.path.join(args.outdir, "model_comparison.png")
    plot_model_comparison(results, comp_path)

    print("\n[COMPLETE] Benchmark evaluation finished successfully.")

if __name__ == "__main__":
    main()
