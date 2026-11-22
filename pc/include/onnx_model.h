#pragma once
/// @file onnx_model.h
/// @brief ONNX Runtime-based inference backend for EMG gesture classification.
///
/// Provides production-grade DNN inference using ONNX Runtime, supporting
/// MLP, LSTM, CNN, and classical ML models exported to .onnx format.
///
/// Requires ONNX Runtime C++ API (optional build dependency via ENABLE_ONNX).
/// Falls back gracefully to NeuralNetModel if ONNX Runtime is unavailable.

#include "ml_model.h"
#include <vector>
#include <string>
#include <memory>
#include <deque>

#ifdef ENABLE_ONNX
#include <onnxruntime_cxx_api.h>
#endif

namespace emg {

/// ONNX Runtime model implementing emg::MLModel interface.
class OnnxModel : public MLModel {
public:
    /// @param sequence_length For LSTM models: number of timesteps in input sequence.
    explicit OnnxModel(int sequence_length = 10);
    ~OnnxModel() override;

    /// Load an ONNX model from file.
    /// @param model_path Path to .onnx model file.
    /// @return true if loaded successfully.
    bool loadModel(const std::string& model_path = "") override;

    /// Run inference on a 6-element feature vector.
    /// For LSTM models, maintains internal sliding buffer of past features.
    /// @param features Feature vector [RMS, MAV, VAR, WL, ZC, SSC].
    /// @return Prediction with class_id (1-4) and confidence [0.0, 1.0].
    Prediction predict(const std::vector<double>& features) override;

    /// Get confidence score of the last prediction.
    double getConfidence() const override;

    /// Model name descriptor.
    std::string name() const override;

    /// Returns true if the ONNX session is loaded and ready.
    bool isReady() const override;

    /// Get normalized class probabilities from the last inference pass.
    const std::vector<double>& getProbabilities() const;

private:
    bool ready_ = false;
    int sequence_length_ = 10;
    std::string model_name_ = "OnnxModel (not loaded)";
    std::string model_type_ = "unknown";  // "mlp", "lstm", "cnn"

    Prediction last_prediction_{0, 0.0};
    std::vector<double> last_probabilities_;

    // Sliding feature buffer for LSTM sequence input
    std::deque<std::vector<double>> feature_history_;

    // Feature normalization
    std::vector<double> feature_mean_;
    std::vector<double> feature_std_;

#ifdef ENABLE_ONNX
    Ort::Env env_;
    std::unique_ptr<Ort::Session> session_;
    Ort::SessionOptions session_options_;
    std::vector<const char*> input_names_;
    std::vector<const char*> output_names_;
    std::vector<int64_t> input_shape_;
#endif

    bool detectModelType(const std::string& model_path);
    Prediction runMLPInference(const std::vector<double>& features);
    Prediction runLSTMInference(const std::vector<double>& features);
    Prediction runCNNInference(const std::vector<double>& features);
    std::vector<double> softmax(const std::vector<float>& logits);
    void loadNormalization(const std::string& model_path);
};

} // namespace emg
