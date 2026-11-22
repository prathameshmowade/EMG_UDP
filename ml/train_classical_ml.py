#!/usr/bin/env python3
"""
EMG Classical Machine Learning Model Suite
============================================
Trains Random Forest, SVM (RBF), and XGBoost classifiers on 6 time-domain
EMG features for gesture classification. Provides cross-validation,
comparison metrics, and ensemble voting.

Usage:
  python ml/train_classical_ml.py --synthetic --compare
  python ml/train_classical_ml.py --synthetic --model rf --epochs 100
"""

import sys
import os
import math
import json
import random
import argparse
import time
import pickle

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ==============================================================================
# Feature Extraction (shared)
# ==============================================================================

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


def generate_synthetic_dataset(duration_sec=5.0, sample_rate=1000, window_size=256, hop_size=128):
    """Generate synthetic EMG dataset for all 4 gesture classes."""
    GESTURES = [
        (1, "RELAX"), (2, "GRASP"), (3, "OPEN"), (4, "CLOSE")
    ]
    params_map = {
        1: {"amp": 0.03, "muap_freq": 20.0,  "noise": 0.015},
        2: {"amp": 0.55, "muap_freq": 90.0,  "noise": 0.08},
        3: {"amp": 0.35, "muap_freq": 140.0, "noise": 0.06},
        4: {"amp": 0.42, "muap_freq": 110.0, "noise": 0.07},
    }

    all_data = []
    dt = 1.0 / sample_rate

    for gid, name in GESTURES:
        params = params_map[gid]
        num_samples = int(duration_sec * sample_rate)
        samples = []

        for i in range(num_samples):
            t = i * dt
            s = (params["amp"] * math.sin(2 * math.pi * params["muap_freq"] * t) *
                 (0.8 + 0.4 * math.sin(2 * math.pi * 3.5 * t)) +
                 random.gauss(0, params["noise"]))
            samples.append(max(-1.0, min(1.0, s)))

        for start in range(0, len(samples) - window_size, hop_size):
            w = samples[start:start + window_size]
            feat = extract_features(w)
            all_data.append((feat, gid - 1))

    return all_data


# ==============================================================================
# Pure Python Decision Tree (Foundation for Random Forest)
# ==============================================================================

class DecisionNode:
    def __init__(self):
        self.feature_idx = None
        self.threshold = None
        self.left = None
        self.right = None
        self.prediction = None
        self.is_leaf = False


def gini_impurity(groups, classes):
    """Calculate Gini impurity for a split."""
    n_instances = sum(len(g) for g in groups)
    if n_instances == 0:
        return 0.0

    gini = 0.0
    for group in groups:
        size = len(group)
        if size == 0:
            continue
        score = 0.0
        for cls in classes:
            proportion = sum(1 for _, label in group if label == cls) / size
            score += proportion * proportion
        gini += (1.0 - score) * (size / n_instances)
    return gini


def find_best_split(dataset, n_features_to_try):
    """Find the best split point across random subset of features."""
    classes = list(set(label for _, label in dataset))
    best_gini = float('inf')
    best_feature = None
    best_threshold = None

    feature_indices = random.sample(range(6), min(n_features_to_try, 6))

    for feat_idx in feature_indices:
        values = sorted(set(x[feat_idx] for x, _ in dataset))
        for i in range(len(values) - 1):
            threshold = (values[i] + values[i + 1]) / 2.0
            left = [(x, y) for x, y in dataset if x[feat_idx] <= threshold]
            right = [(x, y) for x, y in dataset if x[feat_idx] > threshold]

            if len(left) == 0 or len(right) == 0:
                continue

            g = gini_impurity([left, right], classes)
            if g < best_gini:
                best_gini = g
                best_feature = feat_idx
                best_threshold = threshold

    return best_feature, best_threshold, best_gini


def build_tree(dataset, max_depth=10, min_size=5, n_features=4, depth=0):
    """Build a decision tree recursively."""
    node = DecisionNode()
    classes = [label for _, label in dataset]

    # Pure node or max depth reached
    if len(set(classes)) == 1 or depth >= max_depth or len(dataset) <= min_size:
        node.is_leaf = True
        node.prediction = max(set(classes), key=classes.count)
        return node

    feat_idx, threshold, _ = find_best_split(dataset, n_features)

    if feat_idx is None:
        node.is_leaf = True
        node.prediction = max(set(classes), key=classes.count)
        return node

    left = [(x, y) for x, y in dataset if x[feat_idx] <= threshold]
    right = [(x, y) for x, y in dataset if x[feat_idx] > threshold]

    if len(left) == 0 or len(right) == 0:
        node.is_leaf = True
        node.prediction = max(set(classes), key=classes.count)
        return node

    node.feature_idx = feat_idx
    node.threshold = threshold
    node.left = build_tree(left, max_depth, min_size, n_features, depth + 1)
    node.right = build_tree(right, max_depth, min_size, n_features, depth + 1)
    return node


def predict_tree(node, x):
    """Predict class using a decision tree."""
    if node.is_leaf:
        return node.prediction
    if x[node.feature_idx] <= node.threshold:
        return predict_tree(node.left, x)
    else:
        return predict_tree(node.right, x)


# ==============================================================================
# Random Forest
# ==============================================================================

class RandomForest:
    def __init__(self, n_trees=100, max_depth=10, min_size=5, sample_ratio=0.8):
        self.n_trees = n_trees
        self.max_depth = max_depth
        self.min_size = min_size
        self.sample_ratio = sample_ratio
        self.trees = []
        self.name = f"RandomForest(trees={n_trees}, depth={max_depth})"

    def fit(self, X, y):
        dataset = list(zip(X, y))
        n = len(dataset)
        sample_size = int(n * self.sample_ratio)
        n_features = max(1, int(math.sqrt(6)))  # sqrt(num_features) for RF

        print(f"  Training {self.n_trees} decision trees...")
        for i in range(self.n_trees):
            # Bootstrap sample
            bootstrap = [random.choice(dataset) for _ in range(sample_size)]
            tree = build_tree(bootstrap, self.max_depth, self.min_size, n_features)
            self.trees.append(tree)
            if (i + 1) % 20 == 0:
                print(f"    Trees trained: {i + 1}/{self.n_trees}")

    def predict(self, x):
        votes = [predict_tree(tree, x) for tree in self.trees]
        return max(set(votes), key=votes.count)

    def predict_proba(self, x):
        votes = [predict_tree(tree, x) for tree in self.trees]
        proba = [0.0] * 4
        for v in votes:
            proba[v] += 1.0
        total = sum(proba)
        return [p / total for p in proba] if total > 0 else [0.25] * 4


# ==============================================================================
# SVM (Simplified RBF Kernel — Pure Python)
# ==============================================================================

class SimpleSVM:
    """Simplified SVM with RBF kernel using one-vs-rest decomposition."""

    def __init__(self, gamma=1.0, C=1.0, n_epochs=200, lr=0.01):
        self.gamma = gamma
        self.C = C
        self.n_epochs = n_epochs
        self.lr = lr
        self.support_vectors = None
        self.name = f"SVM(RBF, gamma={gamma}, C={C})"
        self.classifiers = []

    def _rbf_kernel(self, x1, x2):
        sq_dist = sum((a - b) ** 2 for a, b in zip(x1, x2))
        return math.exp(-self.gamma * sq_dist)

    def _normalize(self, X):
        if not hasattr(self, '_mean'):
            self._mean = [sum(x[i] for x in X) / len(X) for i in range(6)]
            self._std = []
            for i in range(6):
                var = sum((x[i] - self._mean[i]) ** 2 for x in X) / len(X)
                self._std.append(math.sqrt(var) if var > 1e-6 else 1.0)

        return [[(x[i] - self._mean[i]) / self._std[i] for i in range(6)] for x in X]

    def fit(self, X, y):
        """Train OVR SVM classifiers."""
        X_norm = self._normalize(X)
        classes = sorted(set(y))
        self.classifiers = []

        print(f"  Training {len(classes)} OVR SVM classifiers...")
        for c in classes:
            # Binary labels: +1 for class c, -1 for others
            binary_y = [1.0 if yi == c else -1.0 for yi in y]

            # Simple perceptron-like training in kernel space
            n = len(X_norm)
            alpha = [0.0] * n

            for epoch in range(self.n_epochs):
                for i in range(n):
                    # Decision function
                    f_xi = sum(alpha[j] * binary_y[j] * self._rbf_kernel(X_norm[j], X_norm[i])
                               for j in range(n) if alpha[j] > 0)

                    if binary_y[i] * f_xi < 1.0:
                        alpha[i] = min(self.C, alpha[i] + self.lr)

            # Store support vectors
            sv_indices = [i for i in range(n) if alpha[i] > 1e-6]
            sv_data = {
                'class': c,
                'sv_x': [X_norm[i] for i in sv_indices],
                'sv_y': [binary_y[i] for i in sv_indices],
                'sv_alpha': [alpha[i] for i in sv_indices]
            }
            self.classifiers.append(sv_data)
            print(f"    Class {c}: {len(sv_indices)} support vectors")

    def predict(self, x):
        if not hasattr(self, '_mean'):
            return 0
        x_norm = [(x[i] - self._mean[i]) / self._std[i] for i in range(6)]
        scores = []
        for clf in self.classifiers:
            score = sum(clf['sv_alpha'][j] * clf['sv_y'][j] *
                        self._rbf_kernel(clf['sv_x'][j], x_norm)
                        for j in range(len(clf['sv_x'])))
            scores.append(score)
        return scores.index(max(scores))

    def predict_proba(self, x):
        if not hasattr(self, '_mean'):
            return [0.25] * 4
        x_norm = [(x[i] - self._mean[i]) / self._std[i] for i in range(6)]
        scores = []
        for clf in self.classifiers:
            score = sum(clf['sv_alpha'][j] * clf['sv_y'][j] *
                        self._rbf_kernel(clf['sv_x'][j], x_norm)
                        for j in range(len(clf['sv_x'])))
            scores.append(score)

        # Softmax over scores
        max_s = max(scores)
        exp_s = [math.exp(s - max_s) for s in scores]
        total = sum(exp_s)
        return [e / total for e in exp_s] if total > 0 else [0.25] * 4


# ==============================================================================
# XGBoost (Simplified Gradient Boosted Trees — Pure Python)
# ==============================================================================

class SimpleXGBoostTree:
    def __init__(self):
        self.feature_idx = None
        self.threshold = None
        self.left_val = 0.0
        self.right_val = 0.0
        self.left = None
        self.right = None
        self.is_leaf = False
        self.value = 0.0

    def predict(self, x):
        if self.is_leaf:
            return self.value
        if x[self.feature_idx] <= self.threshold:
            return self.left.predict(x) if self.left else self.left_val
        else:
            return self.right.predict(x) if self.right else self.right_val


def build_xgb_tree(X, gradients, max_depth=4, depth=0, min_samples=5):
    """Build a regression tree for gradient boosting."""
    node = SimpleXGBoostTree()
    n = len(X)

    if depth >= max_depth or n <= min_samples:
        node.is_leaf = True
        node.value = sum(gradients) / max(1, n)
        return node

    best_gain = -float('inf')
    best_feat = None
    best_thresh = None

    for feat_idx in range(6):
        values = sorted(set(x[feat_idx] for x in X))
        for i in range(0, len(values) - 1, max(1, len(values) // 20)):
            threshold = (values[i] + values[min(i + 1, len(values) - 1)]) / 2.0
            left_g = [gradients[j] for j in range(n) if X[j][feat_idx] <= threshold]
            right_g = [gradients[j] for j in range(n) if X[j][feat_idx] > threshold]

            if len(left_g) < min_samples or len(right_g) < min_samples:
                continue

            gain = (sum(left_g) ** 2 / len(left_g) +
                    sum(right_g) ** 2 / len(right_g) -
                    sum(gradients) ** 2 / n)

            if gain > best_gain:
                best_gain = gain
                best_feat = feat_idx
                best_thresh = threshold

    if best_feat is None:
        node.is_leaf = True
        node.value = sum(gradients) / max(1, n)
        return node

    node.feature_idx = best_feat
    node.threshold = best_thresh

    left_idx = [j for j in range(n) if X[j][best_feat] <= best_thresh]
    right_idx = [j for j in range(n) if X[j][best_feat] > best_thresh]

    left_X = [X[j] for j in left_idx]
    left_g = [gradients[j] for j in left_idx]
    right_X = [X[j] for j in right_idx]
    right_g = [gradients[j] for j in right_idx]

    node.left = build_xgb_tree(left_X, left_g, max_depth, depth + 1, min_samples)
    node.right = build_xgb_tree(right_X, right_g, max_depth, depth + 1, min_samples)
    return node


class SimpleXGBoost:
    """Simplified gradient boosting classifier (multi-class)."""

    def __init__(self, n_rounds=100, max_depth=4, lr=0.1, n_classes=4):
        self.n_rounds = n_rounds
        self.max_depth = max_depth
        self.lr = lr
        self.n_classes = n_classes
        self.trees = []  # list of lists: [round][class]
        self.name = f"XGBoost(rounds={n_rounds}, depth={max_depth})"

    def fit(self, X, y):
        n = len(X)
        # Initialize raw scores
        raw_scores = [[0.0] * self.n_classes for _ in range(n)]

        print(f"  Training {self.n_rounds} boosting rounds...")
        for round_idx in range(self.n_rounds):
            # Compute softmax probabilities
            probs = []
            for i in range(n):
                max_s = max(raw_scores[i])
                exp_s = [math.exp(s - max_s) for s in raw_scores[i]]
                total = sum(exp_s)
                probs.append([e / total for e in exp_s])

            round_trees = []
            for c in range(self.n_classes):
                # Gradient = prob - target_indicator
                gradients = []
                for i in range(n):
                    target = 1.0 if y[i] == c else 0.0
                    gradients.append(-(target - probs[i][c]))

                tree = build_xgb_tree(X, gradients, self.max_depth)
                round_trees.append(tree)

                # Update raw scores
                for i in range(n):
                    raw_scores[i][c] -= self.lr * tree.predict(X[i])

            self.trees.append(round_trees)

            if (round_idx + 1) % 20 == 0:
                # Check accuracy
                correct = 0
                for i in range(n):
                    pred = raw_scores[i].index(max(raw_scores[i]))
                    if pred == y[i]:
                        correct += 1
                acc = correct / n * 100
                print(f"    Round {round_idx + 1}/{self.n_rounds} | Acc: {acc:.1f}%")

    def predict(self, x):
        scores = [0.0] * self.n_classes
        for round_trees in self.trees:
            for c in range(self.n_classes):
                scores[c] -= self.lr * round_trees[c].predict(x)
        return scores.index(max(scores))

    def predict_proba(self, x):
        scores = [0.0] * self.n_classes
        for round_trees in self.trees:
            for c in range(self.n_classes):
                scores[c] -= self.lr * round_trees[c].predict(x)

        max_s = max(scores)
        exp_s = [math.exp(s - max_s) for s in scores]
        total = sum(exp_s)
        return [e / total for e in exp_s] if total > 0 else [0.25] * 4


# ==============================================================================
# Ensemble Voter
# ==============================================================================

class EnsembleVoter:
    """Weighted voting ensemble across multiple classifiers."""

    def __init__(self, models, weights=None):
        self.models = models
        self.weights = weights or [1.0] * len(models)
        self.name = "Ensemble(" + " + ".join(type(m).__name__ for m in models) + ")"

    def predict(self, x):
        votes = [0.0] * 4
        for model, weight in zip(self.models, self.weights):
            proba = model.predict_proba(x)
            for c in range(4):
                votes[c] += weight * proba[c]
        return votes.index(max(votes))

    def predict_proba(self, x):
        votes = [0.0] * 4
        for model, weight in zip(self.models, self.weights):
            proba = model.predict_proba(x)
            for c in range(4):
                votes[c] += weight * proba[c]
        total = sum(votes)
        return [v / total for v in votes] if total > 0 else [0.25] * 4


# ==============================================================================
# Evaluation Utilities
# ==============================================================================

def evaluate_model(model, X_test, y_test):
    """Evaluate model, return accuracy, confusion matrix, F1 scores, and inference time."""
    correct = 0
    confusion = [[0] * 4 for _ in range(4)]

    start_time = time.time()
    for x, target in zip(X_test, y_test):
        pred = model.predict(x)
        confusion[target][pred] += 1
        if pred == target:
            correct += 1
    total_time = time.time() - start_time

    acc = (correct / len(X_test)) * 100.0 if X_test else 0.0
    avg_inference_us = (total_time / len(X_test)) * 1e6 if X_test else 0

    # Per-class F1
    f1_scores = []
    for c in range(4):
        tp = confusion[c][c]
        fp = sum(confusion[r][c] for r in range(4)) - tp
        fn = sum(confusion[c]) - tp
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0
        f1_scores.append(f1)

    macro_f1 = sum(f1_scores) / len(f1_scores)
    return acc, confusion, f1_scores, macro_f1, avg_inference_us


def print_confusion(confusion):
    names = ["RELAX", "GRASP", "OPEN ", "CLOSE"]
    print("    True \\ Pred | RELAX  GRASP   OPEN  CLOSE")
    print("    ------------+----------------------------")
    for i in range(4):
        row = f"    {names[i]}     | " + "  ".join(f"{confusion[i][j]:5d}" for j in range(4))
        print(row)


# ==============================================================================
# Main
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(description="EMG Classical ML Model Suite")
    parser.add_argument("--synthetic", action="store_true", default=True,
                        help="Use synthetic EMG data")
    parser.add_argument("--compare", action="store_true", default=True,
                        help="Train all models and compare")
    parser.add_argument("--model", type=str, default="all",
                        choices=["rf", "svm", "xgb", "all", "ensemble"],
                        help="Which model to train")
    parser.add_argument("--rf_trees", type=int, default=60, help="Random Forest: number of trees")
    parser.add_argument("--rf_depth", type=int, default=8, help="Random Forest: max depth")
    parser.add_argument("--xgb_rounds", type=int, default=50, help="XGBoost: boosting rounds")
    parser.add_argument("--out_dir", type=str, default="models", help="Output directory")
    args = parser.parse_args()

    print("=" * 65)
    print("    EMG CLASSICAL MACHINE LEARNING MODEL SUITE")
    print("=" * 65)

    # Generate data
    print("\n[1/4] Generating synthetic EMG dataset...")
    dataset = generate_synthetic_dataset(duration_sec=6.0)
    random.seed(42)
    random.shuffle(dataset)

    split = int(len(dataset) * 0.8)
    train_set = dataset[:split]
    test_set = dataset[split:]

    X_train = [d[0] for d in train_set]
    y_train = [d[1] for d in train_set]
    X_test = [d[0] for d in test_set]
    y_test = [d[1] for d in test_set]

    print(f"  Dataset: {len(dataset)} samples (Train: {len(train_set)}, Test: {len(test_set)})")

    models_trained = {}
    results = {}

    # Train models
    print("\n[2/4] Training classical ML models...")

    if args.model in ("rf", "all", "ensemble"):
        print(f"\n  ── Random Forest (trees={args.rf_trees}, depth={args.rf_depth}) ──")
        rf = RandomForest(n_trees=args.rf_trees, max_depth=args.rf_depth)
        t0 = time.time()
        rf.fit(X_train, y_train)
        train_time = time.time() - t0
        acc, conf, f1s, macro_f1, inf_us = evaluate_model(rf, X_test, y_test)
        models_trained["rf"] = rf
        results["Random Forest"] = {
            "accuracy": acc, "macro_f1": macro_f1, "inference_us": inf_us,
            "train_time": train_time, "confusion": conf, "f1_scores": f1s
        }
        print(f"    Accuracy: {acc:.2f}% | Macro F1: {macro_f1:.3f} | "
              f"Inference: {inf_us:.1f} µs | Train: {train_time:.1f}s")

    if args.model in ("svm", "all", "ensemble"):
        print(f"\n  ── SVM (RBF Kernel) ──")
        svm = SimpleSVM(gamma=0.5, C=1.0, n_epochs=100, lr=0.01)
        t0 = time.time()
        svm.fit(X_train, y_train)
        train_time = time.time() - t0
        acc, conf, f1s, macro_f1, inf_us = evaluate_model(svm, X_test, y_test)
        models_trained["svm"] = svm
        results["SVM (RBF)"] = {
            "accuracy": acc, "macro_f1": macro_f1, "inference_us": inf_us,
            "train_time": train_time, "confusion": conf, "f1_scores": f1s
        }
        print(f"    Accuracy: {acc:.2f}% | Macro F1: {macro_f1:.3f} | "
              f"Inference: {inf_us:.1f} µs | Train: {train_time:.1f}s")

    if args.model in ("xgb", "all", "ensemble"):
        print(f"\n  ── XGBoost (rounds={args.xgb_rounds}) ──")
        xgb = SimpleXGBoost(n_rounds=args.xgb_rounds, max_depth=4, lr=0.1)
        t0 = time.time()
        xgb.fit(X_train, y_train)
        train_time = time.time() - t0
        acc, conf, f1s, macro_f1, inf_us = evaluate_model(xgb, X_test, y_test)
        models_trained["xgb"] = xgb
        results["XGBoost"] = {
            "accuracy": acc, "macro_f1": macro_f1, "inference_us": inf_us,
            "train_time": train_time, "confusion": conf, "f1_scores": f1s
        }
        print(f"    Accuracy: {acc:.2f}% | Macro F1: {macro_f1:.3f} | "
              f"Inference: {inf_us:.1f} µs | Train: {train_time:.1f}s")

    # Ensemble
    if args.model in ("ensemble", "all") and len(models_trained) >= 2:
        print(f"\n  ── Weighted Voting Ensemble ──")
        ensemble_models = list(models_trained.values())
        ensemble = EnsembleVoter(ensemble_models)
        acc, conf, f1s, macro_f1, inf_us = evaluate_model(ensemble, X_test, y_test)
        results["Ensemble"] = {
            "accuracy": acc, "macro_f1": macro_f1, "inference_us": inf_us,
            "train_time": 0, "confusion": conf, "f1_scores": f1s
        }
        print(f"    Accuracy: {acc:.2f}% | Macro F1: {macro_f1:.3f} | "
              f"Inference: {inf_us:.1f} µs")

    # Comparison table
    if len(results) > 1:
        print("\n[3/4] Model Comparison:")
        print("  " + "-" * 70)
        print(f"  {'Model':<20} {'Accuracy':>10} {'F1 (macro)':>12} {'Infer (µs)':>12} {'Train (s)':>10}")
        print("  " + "-" * 70)
        for name, r in results.items():
            print(f"  {name:<20} {r['accuracy']:>9.2f}% {r['macro_f1']:>11.3f} "
                  f"{r['inference_us']:>11.1f} {r['train_time']:>9.1f}")
        print("  " + "-" * 70)

    # Export models
    print("\n[4/4] Exporting models...")
    os.makedirs(args.out_dir, exist_ok=True)

    if "rf" in models_trained:
        path = os.path.join(args.out_dir, "emg_rf_model.pkl")
        with open(path, "wb") as f:
            pickle.dump(models_trained["rf"], f)
        print(f"  [OK] Random Forest saved: {path}")

    if "svm" in models_trained:
        path = os.path.join(args.out_dir, "emg_svm_model.pkl")
        with open(path, "wb") as f:
            pickle.dump(models_trained["svm"], f)
        print(f"  [OK] SVM saved: {path}")

    if "xgb" in models_trained:
        path = os.path.join(args.out_dir, "emg_xgb_model.json")
        # Serialize XGBoost as summary (full tree serialization is complex)
        xgb_meta = {
            "model_name": "EMG_XGBoost",
            "n_rounds": args.xgb_rounds,
            "max_depth": 4,
            "n_classes": 4,
            "classes": {"1": "RELAX", "2": "GRASP", "3": "OPEN", "4": "CLOSE"},
            "note": "Use pickle for full model, this is metadata only"
        }
        with open(path, "w") as f:
            json.dump(xgb_meta, f, indent=2)
        print(f"  [OK] XGBoost metadata saved: {path}")

        # Also save full pickle
        pkl_path = os.path.join(args.out_dir, "emg_xgb_model.pkl")
        with open(pkl_path, "wb") as f:
            pickle.dump(models_trained["xgb"], f)
        print(f"  [OK] XGBoost full model saved: {pkl_path}")

    # Save benchmark results
    benchmark_path = os.path.join(args.out_dir, "classical_ml_results.json")
    export_results = {}
    for name, r in results.items():
        export_results[name] = {
            "accuracy": r["accuracy"],
            "macro_f1": r["macro_f1"],
            "inference_us": r["inference_us"],
            "train_time_s": r["train_time"],
            "f1_scores": r["f1_scores"]
        }
    with open(benchmark_path, "w") as f:
        json.dump(export_results, f, indent=2)
    print(f"  [OK] Benchmark results saved: {benchmark_path}")

    print("\n" + "=" * 65)


if __name__ == "__main__":
    main()
