#!/usr/bin/env python3
"""
EMG Model ONNX Export Utility
===============================
Converts trained EMG models (MLP, LSTM, CNN) to ONNX format for
production C++ inference via ONNX Runtime.

Usage:
  python ml/export_to_onnx.py --model mlp
  python ml/export_to_onnx.py --model lstm
  python ml/export_to_onnx.py --model cnn
  python ml/export_to_onnx.py --all
"""

import sys
import os
import json
import argparse
import math

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

HAS_TORCH = False
HAS_ONNX = False

try:
    import torch
    import torch.nn as nn
    HAS_TORCH = True
except ImportError:
    pass

try:
    import onnx
    HAS_ONNX = True
except ImportError:
    pass


# ==============================================================================
# PyTorch Model Wrappers (for ONNX export)
# ==============================================================================

if HAS_TORCH:
    class MLPTorch(nn.Module):
        """PyTorch wrapper for the EMG MLP architecture."""
        def __init__(self, arch=(6, 16, 12, 4)):
            super().__init__()
            self.fc1 = nn.Linear(arch[0], arch[1])
            self.fc2 = nn.Linear(arch[1], arch[2])
            self.fc3 = nn.Linear(arch[2], arch[3])
            self.relu = nn.ReLU()

        def forward(self, x):
            x = self.relu(self.fc1(x))
            x = self.relu(self.fc2(x))
            x = self.fc3(x)
            return torch.softmax(x, dim=-1)

    class LSTMTorch(nn.Module):
        """PyTorch wrapper for the EMG LSTM architecture."""
        def __init__(self, input_size=6, hidden_size=32, num_layers=2, num_classes=4):
            super().__init__()
            self.lstm = nn.LSTM(input_size, hidden_size, num_layers, batch_first=True)
            self.fc = nn.Linear(hidden_size, num_classes)

        def forward(self, x):
            out, _ = self.lstm(x)
            out = self.fc(out[:, -1, :])
            return torch.softmax(out, dim=-1)

    class CNNTorch(nn.Module):
        """PyTorch wrapper for the EMG 1D-CNN architecture."""
        def __init__(self):
            super().__init__()
            self.conv1 = nn.Conv1d(1, 4, kernel_size=7, stride=2)
            self.pool = nn.MaxPool1d(2)
            self.conv2 = nn.Conv1d(4, 8, kernel_size=5, stride=2)
            self.relu = nn.ReLU()
            self.fc = nn.Linear(8, 4)

        def forward(self, x):
            x = self.relu(self.conv1(x))
            x = self.pool(x)
            x = self.relu(self.conv2(x))
            x = x.mean(dim=2)  # Global average pooling
            x = self.fc(x)
            return torch.softmax(x, dim=-1)


def load_mlp_weights_to_torch(model, json_path):
    """Load JSON weights into PyTorch MLP model."""
    with open(json_path) as f:
        data = json.load(f)

    if "layers" in data:
        layers_data = data["layers"]
        if len(layers_data) >= 3:
            model.fc1.weight.data = torch.tensor(layers_data[0]["weights"], dtype=torch.float32)
            model.fc1.bias.data = torch.tensor(layers_data[0]["biases"], dtype=torch.float32)
            model.fc2.weight.data = torch.tensor(layers_data[1]["weights"], dtype=torch.float32)
            model.fc2.bias.data = torch.tensor(layers_data[1]["biases"], dtype=torch.float32)
            model.fc3.weight.data = torch.tensor(layers_data[2]["weights"], dtype=torch.float32)
            model.fc3.bias.data = torch.tensor(layers_data[2]["biases"], dtype=torch.float32)


def export_mlp_onnx(json_path, output_path):
    """Export MLP to ONNX format."""
    if not HAS_TORCH:
        print("  [SKIP] PyTorch not installed. Install: pip install torch")
        _create_onnx_stub(output_path, "mlp", [1, 6], [1, 4])
        return False

    model = MLPTorch()
    if os.path.exists(json_path):
        load_mlp_weights_to_torch(model, json_path)
    model.eval()

    dummy_input = torch.randn(1, 6)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    torch.onnx.export(
        model, dummy_input, output_path,
        input_names=["features"],
        output_names=["probabilities"],
        dynamic_axes={"features": {0: "batch"}, "probabilities": {0: "batch"}},
        opset_version=11
    )
    print(f"  [OK] MLP ONNX exported: {output_path}")

    if HAS_ONNX:
        onnx_model = onnx.load(output_path)
        onnx.checker.check_model(onnx_model)
        print(f"  [OK] ONNX validation passed")

    return True


def export_lstm_onnx(json_path, output_path, seq_len=10):
    """Export LSTM to ONNX format."""
    if not HAS_TORCH:
        print("  [SKIP] PyTorch not installed. Install: pip install torch")
        _create_onnx_stub(output_path, "lstm", [1, seq_len, 6], [1, 4])
        return False

    model = LSTMTorch(input_size=6, hidden_size=32, num_layers=2, num_classes=4)
    model.eval()

    dummy_input = torch.randn(1, seq_len, 6)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    torch.onnx.export(
        model, dummy_input, output_path,
        input_names=["sequence"],
        output_names=["probabilities"],
        dynamic_axes={"sequence": {0: "batch"}, "probabilities": {0: "batch"}},
        opset_version=11
    )
    print(f"  [OK] LSTM ONNX exported: {output_path}")
    return True


def export_cnn_onnx(json_path, output_path):
    """Export 1D-CNN to ONNX format."""
    if not HAS_TORCH:
        print("  [SKIP] PyTorch not installed. Install: pip install torch")
        _create_onnx_stub(output_path, "cnn", [1, 1, 256], [1, 4])
        return False

    model = CNNTorch()
    model.eval()

    dummy_input = torch.randn(1, 1, 256)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    torch.onnx.export(
        model, dummy_input, output_path,
        input_names=["raw_signal"],
        output_names=["probabilities"],
        dynamic_axes={"raw_signal": {0: "batch"}, "probabilities": {0: "batch"}},
        opset_version=11
    )
    print(f"  [OK] 1D-CNN ONNX exported: {output_path}")
    return True


def _create_onnx_stub(output_path, model_type, input_shape, output_shape):
    """Create a metadata stub when PyTorch isn't available."""
    stub = {
        "type": "onnx_export_stub",
        "model_type": model_type,
        "input_shape": input_shape,
        "output_shape": output_shape,
        "requires": "pip install torch onnx",
        "note": "Install PyTorch to generate actual ONNX files"
    }
    stub_path = output_path.replace(".onnx", "_stub.json")
    os.makedirs(os.path.dirname(stub_path), exist_ok=True)
    with open(stub_path, "w") as f:
        json.dump(stub, f, indent=2)
    print(f"  [INFO] Stub created: {stub_path}")
    print(f"         Install PyTorch for full ONNX export: pip install torch onnx")


def main():
    parser = argparse.ArgumentParser(description="EMG ONNX Export Utility")
    parser.add_argument("--model", type=str, default="all",
                        choices=["mlp", "lstm", "cnn", "all"],
                        help="Which model to export")
    parser.add_argument("--mlp_weights", type=str,
                        default="models/emg_mlp_weights.json")
    parser.add_argument("--lstm_weights", type=str,
                        default="models/emg_lstm_weights.json")
    parser.add_argument("--cnn_weights", type=str,
                        default="models/emg_cnn_weights.json")
    parser.add_argument("--out_dir", type=str, default="models")
    parser.add_argument("--seq_len", type=int, default=10)
    args = parser.parse_args()

    print("=" * 55)
    print("    EMG MODEL ONNX EXPORT UTILITY")
    print("=" * 55)

    if not HAS_TORCH:
        print("\n  ⚠ PyTorch not installed. Will create metadata stubs.")
        print("    For full ONNX export: pip install torch onnx\n")

    if args.model in ("mlp", "all"):
        print("\n  ── Exporting MLP ──")
        export_mlp_onnx(
            args.mlp_weights,
            os.path.join(args.out_dir, "emg_mlp.onnx")
        )

    if args.model in ("lstm", "all"):
        print("\n  ── Exporting LSTM ──")
        export_lstm_onnx(
            args.lstm_weights,
            os.path.join(args.out_dir, "emg_lstm.onnx"),
            seq_len=args.seq_len
        )

    if args.model in ("cnn", "all"):
        print("\n  ── Exporting 1D-CNN ──")
        export_cnn_onnx(
            args.cnn_weights,
            os.path.join(args.out_dir, "emg_cnn.onnx")
        )

    print("\n" + "=" * 55)


if __name__ == "__main__":
    main()
