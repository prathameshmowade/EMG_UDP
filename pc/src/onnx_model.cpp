#include "onnx_model.h"
#include "logger.h"
#include <fstream>
#include <sstream>
#include <cmath>
#include <algorithm>
#include <numeric>

namespace emg {

OnnxModel::OnnxModel(int sequence_length)
    : sequence_length_(sequence_length)
#ifdef ENABLE_ONNX
    , env_(ORT_LOGGING_LEVEL_WARNING, "EMG_ONNX")
#endif
{
    feature_mean_ = {0.20, 0.16, 0.05, 30.0, 50.0, 80.0};
    feature_std_  = {0.10, 0.08, 0.04, 15.0, 12.0, 25.0};
}

OnnxModel::~OnnxModel() = default;

bool OnnxModel::loadModel(const std::string& model_path) {
    if (model_path.empty()) {
        LOG_WARN("OnnxModel", "No model path specified");
        return false;
    }

#ifdef ENABLE_ONNX
    try {
        // Configure session options
        session_options_.SetIntraOpNumThreads(1);
        session_options_.SetGraphOptimizationLevel(GraphOptimizationLevel::ORT_ENABLE_EXTENDED);

        // Load the model
        #ifdef _WIN32
        std::wstring wpath(model_path.begin(), model_path.end());
        session_ = std::make_unique<Ort::Session>(env_, wpath.c_str(), session_options_);
        #else
        session_ = std::make_unique<Ort::Session>(env_, model_path.c_str(), session_options_);
        #endif

        // Get input/output info
        Ort::AllocatorWithDefaultOptions allocator;

        auto input_count = session_->GetInputCount();
        for (size_t i = 0; i < input_count; ++i) {
            auto name = session_->GetInputNameAllocated(i, allocator);
            input_names_.push_back(strdup(name.get()));

            auto type_info = session_->GetInputTypeInfo(i);
            auto tensor_info = type_info.GetTensorTypeAndShapeInfo();
            input_shape_ = tensor_info.GetShape();
        }

        auto output_count = session_->GetOutputCount();
        for (size_t i = 0; i < output_count; ++i) {
            auto name = session_->GetOutputNameAllocated(i, allocator);
            output_names_.push_back(strdup(name.get()));
        }

        // Detect model type from shape
        detectModelType(model_path);

        // Load normalization parameters
        loadNormalization(model_path);

        ready_ = true;
        model_name_ = "OnnxModel (" + model_type_ + " [" + model_path + "])";
        LOG_INFO("OnnxModel", "Loaded ONNX model: " + model_path +
                              " type=" + model_type_ +
                              " inputs=" + std::to_string(input_count));
        return true;

    } catch (const Ort::Exception& e) {
        LOG_ERROR("OnnxModel", "ONNX Runtime error: " + std::string(e.what()));
        return false;
    }
#else
    LOG_WARN("OnnxModel", "ONNX Runtime not available (compiled without ENABLE_ONNX). "
                          "Use NeuralNetModel instead.");
    model_name_ = "OnnxModel (ONNX Runtime not available — use NeuralNetModel)";
    return false;
#endif
}

bool OnnxModel::detectModelType(const std::string& model_path) {
    // Detect from filename convention
    if (model_path.find("lstm") != std::string::npos) {
        model_type_ = "lstm";
    } else if (model_path.find("cnn") != std::string::npos) {
        model_type_ = "cnn";
    } else {
        model_type_ = "mlp";
    }

#ifdef ENABLE_ONNX
    // Also detect from input shape
    if (!input_shape_.empty()) {
        if (input_shape_.size() == 3) {
            // [batch, seq_len, features] → LSTM
            model_type_ = "lstm";
            if (input_shape_[1] > 0) {
                sequence_length_ = static_cast<int>(input_shape_[1]);
            }
        } else if (input_shape_.size() == 2) {
            // [batch, features] → MLP
            model_type_ = "mlp";
        }
    }
#endif

    return true;
}

void OnnxModel::loadNormalization(const std::string& model_path) {
    // Try to load normalization from companion JSON file
    std::string json_path = model_path;
    size_t dot_pos = json_path.rfind('.');
    if (dot_pos != std::string::npos) {
        json_path = json_path.substr(0, dot_pos) + "_weights.json";
    }

    std::ifstream file(json_path);
    if (!file.is_open()) {
        // Try alternative paths
        json_path = "models/emg_mlp_weights.json";
        file.open(json_path);
    }
    if (!file.is_open()) return;

    std::string content((std::istreambuf_iterator<char>(file)),
                         std::istreambuf_iterator<char>());
    file.close();

    // Simple parsing for feature_mean and feature_std
    auto parseArray = [&](const std::string& key) -> std::vector<double> {
        std::vector<double> result;
        size_t pos = content.find("\"" + key + "\"");
        if (pos == std::string::npos) return result;

        pos = content.find('[', pos);
        if (pos == std::string::npos) return result;
        pos++;

        while (pos < content.size() && content[pos] != ']') {
            while (pos < content.size() && (content[pos] == ' ' || content[pos] == '\n' ||
                   content[pos] == '\r' || content[pos] == '\t' || content[pos] == ',')) pos++;
            if (content[pos] == ']') break;

            char* end = nullptr;
            double val = std::strtod(&content[pos], &end);
            if (end != &content[pos]) {
                result.push_back(val);
                pos += (end - &content[pos]);
            } else {
                pos++;
            }
        }
        return result;
    };

    auto mean = parseArray("feature_mean");
    if (mean.size() == 6) feature_mean_ = mean;

    auto std_dev = parseArray("feature_std");
    if (std_dev.size() == 6) feature_std_ = std_dev;
}

Prediction OnnxModel::predict(const std::vector<double>& features) {
    if (!ready_ || features.empty()) {
        last_prediction_ = {0, 0.0};
        last_probabilities_ = {0.25, 0.25, 0.25, 0.25};
        return last_prediction_;
    }

    if (model_type_ == "lstm") {
        return runLSTMInference(features);
    } else if (model_type_ == "cnn") {
        return runCNNInference(features);
    } else {
        return runMLPInference(features);
    }
}

Prediction OnnxModel::runMLPInference(const std::vector<double>& features) {
#ifdef ENABLE_ONNX
    try {
        // Normalize features
        std::vector<float> input(6);
        for (int i = 0; i < 6; ++i) {
            double raw = (i < static_cast<int>(features.size())) ? features[i] : 0.0;
            double std_dev = (feature_std_[i] > 1e-6) ? feature_std_[i] : 1.0;
            input[i] = static_cast<float>((raw - feature_mean_[i]) / std_dev);
        }

        // Create input tensor
        std::vector<int64_t> input_shape = {1, 6};
        auto memory_info = Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault);
        auto input_tensor = Ort::Value::CreateTensor<float>(
            memory_info, input.data(), input.size(),
            input_shape.data(), input_shape.size());

        // Run inference
        auto output_tensors = session_->Run(
            Ort::RunOptions{nullptr},
            input_names_.data(), &input_tensor, 1,
            output_names_.data(), output_names_.size());

        // Extract output
        float* output_data = output_tensors[0].GetTensorMutableData<float>();
        auto output_shape = output_tensors[0].GetTensorTypeAndShapeInfo().GetShape();
        int n_classes = static_cast<int>(output_shape.back());

        std::vector<float> logits(output_data, output_data + n_classes);
        auto probs = softmax(logits);

        last_probabilities_ = probs;
        int best = 0;
        for (int i = 1; i < static_cast<int>(probs.size()); ++i) {
            if (probs[i] > probs[best]) best = i;
        }
        last_prediction_ = {best + 1, probs[best]};
        return last_prediction_;

    } catch (const Ort::Exception& e) {
        LOG_ERROR("OnnxModel", "MLP inference error: " + std::string(e.what()));
    }
#endif

    last_prediction_ = {1, 0.25};
    last_probabilities_ = {0.25, 0.25, 0.25, 0.25};
    return last_prediction_;
}

Prediction OnnxModel::runLSTMInference(const std::vector<double>& features) {
    // Maintain sliding window of features
    feature_history_.push_back(features);
    while (static_cast<int>(feature_history_.size()) > sequence_length_) {
        feature_history_.pop_front();
    }

    // Need full sequence before running
    if (static_cast<int>(feature_history_.size()) < sequence_length_) {
        last_prediction_ = {1, 0.5};
        last_probabilities_ = {0.5, 0.17, 0.17, 0.16};
        return last_prediction_;
    }

#ifdef ENABLE_ONNX
    try {
        // Build input tensor: [1, seq_len, 6]
        std::vector<float> input(sequence_length_ * 6);
        for (int t = 0; t < sequence_length_; ++t) {
            const auto& feat = feature_history_[t];
            for (int i = 0; i < 6; ++i) {
                double raw = (i < static_cast<int>(feat.size())) ? feat[i] : 0.0;
                double std_dev = (feature_std_[i] > 1e-6) ? feature_std_[i] : 1.0;
                input[t * 6 + i] = static_cast<float>((raw - feature_mean_[i]) / std_dev);
            }
        }

        std::vector<int64_t> input_shape = {1, sequence_length_, 6};
        auto memory_info = Ort::MemoryInfo::CreateCpu(OrtArenaAllocator, OrtMemTypeDefault);
        auto input_tensor = Ort::Value::CreateTensor<float>(
            memory_info, input.data(), input.size(),
            input_shape.data(), input_shape.size());

        auto output_tensors = session_->Run(
            Ort::RunOptions{nullptr},
            input_names_.data(), &input_tensor, 1,
            output_names_.data(), output_names_.size());

        float* output_data = output_tensors[0].GetTensorMutableData<float>();
        auto output_shape = output_tensors[0].GetTensorTypeAndShapeInfo().GetShape();
        int n_classes = static_cast<int>(output_shape.back());

        std::vector<float> logits(output_data, output_data + n_classes);
        auto probs = softmax(logits);

        last_probabilities_ = probs;
        int best = 0;
        for (int i = 1; i < static_cast<int>(probs.size()); ++i) {
            if (probs[i] > probs[best]) best = i;
        }
        last_prediction_ = {best + 1, probs[best]};
        return last_prediction_;

    } catch (const Ort::Exception& e) {
        LOG_ERROR("OnnxModel", "LSTM inference error: " + std::string(e.what()));
    }
#endif

    last_prediction_ = {1, 0.25};
    last_probabilities_ = {0.25, 0.25, 0.25, 0.25};
    return last_prediction_;
}

Prediction OnnxModel::runCNNInference(const std::vector<double>& features) {
    // CNN expects raw waveform input, not feature vector
    // This is a pass-through — CNN inference requires raw samples
    // For now, fall back to a basic prediction
    last_prediction_ = {1, 0.25};
    last_probabilities_ = {0.25, 0.25, 0.25, 0.25};
    return last_prediction_;
}

std::vector<double> OnnxModel::softmax(const std::vector<float>& logits) {
    std::vector<double> probs(logits.size());
    float max_val = *std::max_element(logits.begin(), logits.end());
    double sum_exp = 0.0;
    for (size_t i = 0; i < logits.size(); ++i) {
        probs[i] = std::exp(static_cast<double>(logits[i] - max_val));
        sum_exp += probs[i];
    }
    if (sum_exp > 1e-12) {
        for (auto& p : probs) p /= sum_exp;
    }
    return probs;
}

double OnnxModel::getConfidence() const {
    return last_prediction_.confidence;
}

std::string OnnxModel::name() const {
    return model_name_;
}

bool OnnxModel::isReady() const {
    return ready_;
}

const std::vector<double>& OnnxModel::getProbabilities() const {
    return last_probabilities_;
}

} // namespace emg
