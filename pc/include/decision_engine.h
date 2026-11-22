#pragma once
/// @file decision_engine.h
/// @brief Maps ML predictions to actuator commands with confidence gating.
///
/// Decision logic:
///   1. If ML confidence < threshold → Command::NONE (safe, no action)
///   2. Look up class_id in configurable mapping → Command
///   3. If class_id is not in mapping → Command::NONE
///
/// The mapping from the whiteboard:
///   1 = RELAX, 2 = GRASP, 3 = OPEN, 4 = CLOSE

#include "command.h"
#include "ml_model.h"
#include <map>
#include <chrono>
#include <array>
#include <cstdint>
#include <deque>

namespace emg {

/// A decision produced by the engine — includes the command and metadata.
struct Decision {
    Command command        = Command::NONE;
    int     class_id       = 0;
    double  confidence     = 0.0;
    uint32_t timestamp_ms  = 0;   ///< Milliseconds since epoch (truncated to 32 bits)
    uint8_t  intensity     = 0;   ///< 0-100% proportional contraction force
    std::array<uint8_t, 5> finger_angles = {90, 90, 90, 90, 90}; ///< Individual finger articulation angles
};

class DecisionEngine {
public:
    /// @param confidence_threshold Minimum confidence to act (default 0.6)
    explicit DecisionEngine(double confidence_threshold = 0.6);

    /// Set the class-to-command mapping.
    void setMapping(const std::map<int, Command>& mapping);

    /// Set the confidence threshold.
    void setConfidenceThreshold(double threshold);

    /// Configure dual-threshold Schmitt trigger hysteresis to eliminate edge chatter.
    /// @param upper_threshold Confidence required to transition from RELAX/NONE to an active gesture (e.g. 0.70)
    /// @param lower_threshold Confidence required to remain in an active gesture before dropping to RELAX (e.g. 0.50)
    void setHysteresis(double upper_threshold, double lower_threshold);

    /// Enable or disable adaptive noise floor gating.
    /// Suppresses any gesture actuation if live SNR (dB) is below min_snr_db.
    void setNoiseFloorGating(bool enabled, double min_snr_db = 3.0);

    /// Update real-time signal and noise levels for SNR gating.
    void updateSignalMetrics(double signal_rms, double noise_floor);

    /// Configure sliding-window majority voting debouncer.
    /// @param window_size Number of recent frames to track (e.g. 5)
    /// @param min_votes Minimum matching votes required to switch command (e.g. 3)
    void setDebounce(size_t window_size, size_t min_votes);

    /// Reset temporal history.
    void resetHistory() const;

    /// Produce a decision from an ML prediction.
    /// @param prediction ML output (class_id + confidence).
    /// @return Decision with command, class_id, confidence, and timestamp.
    Decision decide(const Prediction& prediction) const;

    /// Get the current confidence threshold.
    double confidenceThreshold() const;

    /// Get the current mapping.
    const std::map<int, Command>& mapping() const;

    /// Check if hysteresis is active.
    bool isHysteresisEnabled() const { return hysteresis_enabled_; }

    /// Check if noise gating is active.
    bool isNoiseGatingEnabled() const { return noise_gating_enabled_; }

private:
    double                 confidence_threshold_;
    std::map<int, Command> class_to_command_;

    bool   hysteresis_enabled_ = false;
    double hysteresis_upper_   = 0.70;
    double hysteresis_lower_   = 0.50;

    bool   noise_gating_enabled_ = false;
    double min_snr_db_           = 3.0;
    mutable double current_snr_db_ = 20.0;

    size_t debounce_window_size_ = 1;
    size_t debounce_min_votes_   = 1;
    mutable std::deque<Command> command_history_;
    mutable Command last_stable_command_ = Command::NONE;

    /// Get current time in milliseconds.
    static uint32_t currentTimestampMs();
};

} // namespace emg
