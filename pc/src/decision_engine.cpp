#include "decision_engine.h"

namespace emg {

DecisionEngine::DecisionEngine(double confidence_threshold)
    : confidence_threshold_(confidence_threshold) {
    // Default mapping from whiteboard: 1=RELAX, 2=GRASP, 3=OPEN, 4=CLOSE
    class_to_command_ = {
        {1, Command::RELAX},
        {2, Command::GRASP},
        {3, Command::OPEN},
        {4, Command::CLOSE}
    };
}

void DecisionEngine::setMapping(const std::map<int, Command>& mapping) {
    class_to_command_ = mapping;
}

void DecisionEngine::setConfidenceThreshold(double threshold) {
    confidence_threshold_ = threshold;
}

void DecisionEngine::setDebounce(size_t window_size, size_t min_votes) {
    debounce_window_size_ = window_size;
    debounce_min_votes_   = (min_votes > 0) ? min_votes : 1;
    resetHistory();
}

void DecisionEngine::resetHistory() const {
    command_history_.clear();
    last_stable_command_ = Command::NONE;
}

Decision DecisionEngine::decide(const Prediction& prediction) const {
    Decision decision;
    decision.class_id    = prediction.class_id;
    decision.confidence  = prediction.confidence;
    decision.timestamp_ms = currentTimestampMs();

    // Map candidate command based on confidence gating
    Command raw_command = Command::NONE;
    if (prediction.confidence >= confidence_threshold_) {
        auto it = class_to_command_.find(prediction.class_id);
        if (it != class_to_command_.end()) {
            raw_command = it->second;
        }
    }

    // Sliding-window majority voting debouncing
    if (debounce_window_size_ > 1) {
        command_history_.push_back(raw_command);
        while (command_history_.size() > debounce_window_size_) {
            command_history_.pop_front();
        }

        size_t votes = 0;
        for (Command c : command_history_) {
            if (c == raw_command) votes++;
        }

        if (votes >= debounce_min_votes_ ||
            (command_history_.size() < debounce_min_votes_ && votes == command_history_.size())) {
            last_stable_command_ = raw_command;
        }
        decision.command = last_stable_command_;
    } else {
        decision.command = raw_command;
    }

    // Set proportional intensity based on confidence (0-100%)
    double scaled = prediction.confidence * 100.0;
    if (scaled < 0.0) scaled = 0.0;
    if (scaled > 100.0) scaled = 100.0;
    decision.intensity = static_cast<uint8_t>(scaled);

    // Set 5-finger articulation angles based on command posture
    switch (decision.command) {
        case Command::GRASP:
            decision.finger_angles = {0, 0, 0, 0, 0};           // Full power fist
            break;
        case Command::OPEN:
            decision.finger_angles = {180, 180, 180, 180, 180}; // Full hand open
            break;
        case Command::CLOSE:
            decision.finger_angles = {0, 0, 90, 90, 90};         // Precision pinch (Thumb + Index)
            break;
        case Command::RELAX:
        case Command::NONE:
        default:
            decision.finger_angles = {90, 90, 90, 90, 90};      // Neutral rest
            break;
    }

    return decision;
}

double DecisionEngine::confidenceThreshold() const {
    return confidence_threshold_;
}

const std::map<int, Command>& DecisionEngine::mapping() const {
    return class_to_command_;
}

uint32_t DecisionEngine::currentTimestampMs() {
    auto now = std::chrono::steady_clock::now();
    auto ms = std::chrono::duration_cast<std::chrono::milliseconds>(
        now.time_since_epoch()).count();
    return static_cast<uint32_t>(ms & 0xFFFFFFFF);
}

} // namespace emg
