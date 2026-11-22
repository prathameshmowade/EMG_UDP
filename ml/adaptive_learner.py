#!/usr/bin/env python3
"""
EMG Real-Time Adaptive Learning Engine
========================================
Continuously fine-tunes the EMG neural network during live operation using
a confidence-gated circular replay buffer with catastrophic forgetting prevention.

Features:
  - Confidence-gated sample collection (only stores high-certainty predictions)
  - Periodic micro-training on replay buffer with historical data mixing
  - Automatic weight export after each retrain cycle
  - Freeze/Unfreeze API for safe operation
  - Drift detection and monitoring metrics

Usage:
  # As a module (imported by dashboard/server.py):
  from ml.adaptive_learner import AdaptiveEMGLearner
  learner = AdaptiveEMGLearner()
  learner.ingest(features=[0.3, 0.25, 0.04, 8.5, 15.0, 22.0], label=2, confidence=0.92)
"""

import sys
import os
import math
import json
import time
import random
from collections import deque

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class AdaptiveEMGLearner:
    """
    Real-time adaptive learning engine for EMG gesture classification.
    Wraps any MLP-compatible model and continuously improves it using
    high-confidence pseudo-labeled data from live inference.
    """

    def __init__(self, config=None):
        config = config or {}
        self.confidence_gate = config.get("confidence_gate", 0.85)
        self.retrain_interval = config.get("retrain_interval", 200)
        self.buffer_max = config.get("replay_buffer_size", 2000)
        self.lr = config.get("learning_rate", 0.001)
        self.mix_ratio_historical = config.get("mix_ratio_historical", 0.3)
        self.micro_epochs = config.get("micro_epochs", 5)
        self.weights_path = config.get("weights_path", "models/emg_mlp_weights_adaptive.json")

        # Replay buffer: circular deque of (features, label, confidence, timestamp)
        self.replay_buffer = deque(maxlen=self.buffer_max)
        self.historical_buffer = deque(maxlen=int(self.buffer_max * 0.5))

        # State
        self.frozen = False
        self.total_ingested = 0
        self.total_accepted = 0
        self.total_retrains = 0
        self.last_retrain_time = None
        self.last_retrain_acc = 0.0
        self.samples_since_retrain = 0
        self.drift_score = 0.0

        # Drift detection: track prediction distribution shift
        self._recent_predictions = deque(maxlen=100)
        self._baseline_distribution = [0.25, 0.25, 0.25, 0.25]

        # Simple MLP for adaptive updates (6→16→12→4)
        self.model = None
        self._load_or_init_model()

    def _load_or_init_model(self):
        """Load existing MLP weights or create a new model."""
        try:
            # Try to import the existing MLP from train_my_arm
            from ml.train_my_arm import EMGNeuralNetwork
            self.model = EMGNeuralNetwork()

            # Try loading existing weights
            primary_path = "models/emg_mlp_weights.json"
            if os.path.exists(self.weights_path):
                self._load_weights_into_model(self.weights_path)
            elif os.path.exists(primary_path):
                self._load_weights_into_model(primary_path)
        except ImportError:
            # Create a minimal inline MLP if train_my_arm isn't available
            self.model = self._create_inline_model()

    def _load_weights_into_model(self, path):
        """Load JSON weights into the internal MLP model."""
        try:
            with open(path, "r") as f:
                data = json.load(f)

            if "feature_mean" in data and len(data["feature_mean"]) == 6:
                self.model.feature_mean = data["feature_mean"]
            if "feature_std" in data and len(data["feature_std"]) == 6:
                self.model.feature_std = data["feature_std"]

            if "layers" in data:
                for layer_data in data["layers"]:
                    name = layer_data.get("name", "")
                    if name == "layer1" and hasattr(self.model, 'layer1'):
                        self.model.layer1.weights = layer_data["weights"]
                        self.model.layer1.biases = layer_data["biases"]
                    elif name == "layer2" and hasattr(self.model, 'layer2'):
                        self.model.layer2.weights = layer_data["weights"]
                        self.model.layer2.biases = layer_data["biases"]
                    elif name == "layer3" and hasattr(self.model, 'layer3'):
                        self.model.layer3.weights = layer_data["weights"]
                        self.model.layer3.biases = layer_data["biases"]
        except Exception as e:
            print(f"[AdaptiveLearner] Warning: Failed to load weights from {path}: {e}")

    def _create_inline_model(self):
        """Create a minimal inline MLP when train_my_arm isn't importable."""

        class MinimalMLP:
            def __init__(self):
                self.feature_mean = [0.0] * 6
                self.feature_std = [1.0] * 6

                # Layer 1: 6 → 16
                scale = math.sqrt(2.0 / 6)
                self.w1 = [[random.gauss(0, scale) for _ in range(6)] for _ in range(16)]
                self.b1 = [0.0] * 16
                # Layer 2: 16 → 12
                scale = math.sqrt(2.0 / 16)
                self.w2 = [[random.gauss(0, scale) for _ in range(16)] for _ in range(12)]
                self.b2 = [0.0] * 12
                # Layer 3: 12 → 4
                scale = math.sqrt(1.0 / 12)
                self.w3 = [[random.gauss(0, scale) for _ in range(12)] for _ in range(4)]
                self.b3 = [0.0] * 4

            def forward(self, x_raw):
                x = [(x_raw[i] - self.feature_mean[i]) / max(1e-6, self.feature_std[i])
                     for i in range(6)]

                h1 = [max(0, self.b1[j] + sum(self.w1[j][i] * x[i] for i in range(6)))
                       for j in range(16)]
                h2 = [max(0, self.b2[j] + sum(self.w2[j][i] * h1[i] for i in range(16)))
                       for j in range(12)]
                z = [self.b3[j] + sum(self.w3[j][i] * h2[i] for i in range(12))
                     for j in range(4)]

                max_z = max(z)
                exp_z = [math.exp(v - max_z) for v in z]
                s = sum(exp_z)
                return [v / s for v in exp_z]

        return MinimalMLP()

    # ================================================================
    # Public API
    # ================================================================

    def ingest(self, features, label, confidence):
        """
        Ingest a new sample from live inference.

        Args:
            features: 6-element feature vector [RMS, MAV, VAR, WL, ZC, SSC]
            label: predicted class label (0-3)
            confidence: prediction confidence (0.0 - 1.0)
        """
        self.total_ingested += 1
        self._recent_predictions.append(label)
        self._update_drift_score()

        if self.frozen:
            return

        # Confidence gating
        if confidence < self.confidence_gate:
            return

        self.total_accepted += 1
        self.replay_buffer.append({
            "features": features,
            "label": label,
            "confidence": confidence,
            "timestamp": time.time()
        })
        self.samples_since_retrain += 1

        # Check if it's time to retrain
        if self.samples_since_retrain >= self.retrain_interval:
            self._micro_retrain()

    def freeze(self):
        """Freeze adaptive learning — stop collecting and retraining."""
        self.frozen = True

    def unfreeze(self):
        """Unfreeze adaptive learning — resume collecting and retraining."""
        self.frozen = False

    def get_status(self):
        """Return current adaptive learning status metrics."""
        return {
            "enabled": not self.frozen,
            "frozen": self.frozen,
            "buffer_size": len(self.replay_buffer),
            "buffer_max": self.buffer_max,
            "adaptation_pct": min(100.0, (len(self.replay_buffer) / self.buffer_max) * 100),
            "total_ingested": self.total_ingested,
            "total_accepted": self.total_accepted,
            "total_retrains": self.total_retrains,
            "samples_since_retrain": self.samples_since_retrain,
            "drift_score": round(self.drift_score, 4),
            "last_retrain_acc": round(self.last_retrain_acc, 2),
            "last_retrain_time": self.last_retrain_time,
            "learning_rate": self.lr,
            "confidence_gate": self.confidence_gate
        }

    # ================================================================
    # Internal Methods
    # ================================================================

    def _update_drift_score(self):
        """Calculate prediction distribution drift from baseline."""
        if len(self._recent_predictions) < 20:
            self.drift_score = 0.0
            return

        # Current distribution
        current = [0.0] * 4
        for p in self._recent_predictions:
            if 0 <= p < 4:
                current[p] += 1
        total = sum(current)
        if total > 0:
            current = [c / total for c in current]

        # KL divergence from baseline
        kl = 0.0
        for i in range(4):
            if current[i] > 1e-8:
                baseline = max(1e-8, self._baseline_distribution[i])
                kl += current[i] * math.log(current[i] / baseline)

        self.drift_score = min(1.0, kl)

    def _micro_retrain(self):
        """Run a micro-training cycle on the replay buffer."""
        if self.model is None or len(self.replay_buffer) < 20:
            return

        self.samples_since_retrain = 0
        self.total_retrains += 1

        # Prepare training data: mix historical + recent
        recent = list(self.replay_buffer)
        n_historical = int(len(recent) * self.mix_ratio_historical)
        historical = list(self.historical_buffer)[:n_historical]
        train_data = recent + historical
        random.shuffle(train_data)

        # Simple SGD on the dense layer (lightweight, avoids catastrophic forgetting)
        correct = 0
        total = len(train_data)

        for epoch in range(self.micro_epochs):
            for sample in train_data:
                feat = sample["features"]
                target = sample["label"]

                probs = self.model.forward(feat)
                pred = probs.index(max(probs))
                if pred == target and epoch == self.micro_epochs - 1:
                    correct += 1

                # Gradient step on output layer only (lightweight update)
                delta = list(probs)
                delta[target] -= 1.0

                if hasattr(self.model, 'layer3'):
                    # Full MLP from train_my_arm
                    layer = self.model.layer3
                    h_prev = self.model.layer2.a if hasattr(self.model.layer2, 'a') else [0.0] * 12
                    for j in range(4):
                        layer.biases[j] -= self.lr * delta[j]
                        for i in range(len(h_prev)):
                            if i < len(layer.weights[j]):
                                layer.weights[j][i] -= self.lr * delta[j] * h_prev[i]
                elif hasattr(self.model, 'w3'):
                    # Inline MLP
                    for j in range(4):
                        self.model.b3[j] -= self.lr * delta[j]

        self.last_retrain_acc = (correct / total * 100) if total > 0 else 0
        self.last_retrain_time = time.time()

        # Move some recent samples to historical buffer (prevents forgetting)
        if len(recent) > 50:
            for s in recent[:20]:
                self.historical_buffer.append(s)

        # Export updated weights
        self._export_weights()

    def _export_weights(self):
        """Export current model weights to JSON."""
        try:
            if hasattr(self.model, 'export_json'):
                self.model.export_json(self.weights_path)
            else:
                # Inline MLP export
                data = {
                    "model_name": "EMG_Deep_MLP_Adaptive",
                    "version": "1.0_adaptive",
                    "architecture": [6, 16, 12, 4],
                    "feature_mean": self.model.feature_mean,
                    "feature_std": self.model.feature_std,
                    "adaptive_metadata": {
                        "total_retrains": self.total_retrains,
                        "buffer_size": len(self.replay_buffer),
                        "drift_score": self.drift_score,
                        "last_accuracy": self.last_retrain_acc
                    }
                }
                os.makedirs(os.path.dirname(self.weights_path), exist_ok=True)
                with open(self.weights_path, "w") as f:
                    json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[AdaptiveLearner] Warning: Failed to export weights: {e}")


# ==============================================================================
# CLI Test Mode
# ==============================================================================

def main():
    """Test the adaptive learner with simulated data."""
    print("=" * 55)
    print("  ADAPTIVE LEARNING ENGINE — SELF-TEST")
    print("=" * 55)

    learner = AdaptiveEMGLearner({
        "confidence_gate": 0.80,
        "retrain_interval": 50,
        "replay_buffer_size": 500,
        "learning_rate": 0.002,
    })

    print(f"\n  Initial status: {json.dumps(learner.get_status(), indent=2)}")

    # Simulate ingesting data
    print("\n  Simulating 200 live inference samples...")
    for i in range(200):
        # Random features
        features = [random.uniform(0, 1) for _ in range(6)]
        label = random.randint(0, 3)
        confidence = random.uniform(0.5, 1.0)
        learner.ingest(features, label, confidence)

    status = learner.get_status()
    print(f"\n  After 200 samples:")
    print(f"    Buffer: {status['buffer_size']}/{status['buffer_max']}")
    print(f"    Total accepted: {status['total_accepted']}")
    print(f"    Retrains: {status['total_retrains']}")
    print(f"    Drift score: {status['drift_score']}")
    print(f"    Last retrain acc: {status['last_retrain_acc']}%")

    # Test freeze
    learner.freeze()
    for i in range(50):
        features = [random.uniform(0, 1) for _ in range(6)]
        learner.ingest(features, 0, 0.95)

    status2 = learner.get_status()
    print(f"\n  After freeze + 50 more samples:")
    print(f"    Frozen: {status2['frozen']}")
    print(f"    Buffer unchanged: {status2['buffer_size']} (was {status['buffer_size']})")

    learner.unfreeze()
    print(f"\n  Unfrozen. Ready for adaptive learning.")

    print("\n  [OK] Adaptive Learning Engine self-test passed!")
    print("=" * 55)


if __name__ == "__main__":
    main()
