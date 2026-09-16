#pragma once
/// @file signal_processor.h
/// @brief EMG signal preprocessing: filtering, DC removal, normalization.

#include <vector>

namespace emg {

/// Spectral muscle fatigue metrics.
struct SpectralFatigue {
    double median_frequency_hz = 0.0;  ///< Frequency dividing power spectrum in half
    double mean_frequency_hz   = 0.0;  ///< Spectral centroid
    double total_power         = 0.0;  ///< Total spectral energy
    bool   fatigue_detected    = false;///< True if median frequency indicates fatigue
};

/// Configuration for signal processing.
struct ProcessingConfig {
    double filter_low_hz  = 20.0;    ///< Bandpass low cutoff (Hz)
    double filter_high_hz = 450.0;   ///< Bandpass high cutoff (Hz)
    double sample_rate_hz = 1000.0;  ///< Sample rate (Hz)
    bool   normalize      = true;    ///< Normalize output to [-1, 1]
    bool   enable_notch   = true;    ///< 50Hz/60Hz mains notch filter
    double notch_hz       = 50.0;    ///< Notch center frequency (50.0 Hz or 60.0 Hz)
    double notch_q        = 30.0;    ///< Notch Q-factor (bandwidth = notch_hz / Q)
};

class SignalProcessor {
public:
    explicit SignalProcessor(const ProcessingConfig& config = {});

    /// Process a window of raw EMG samples.
    /// Applies: DC removal → bandpass filter → notch filter (optional) → normalization (optional).
    /// @param raw_samples Input raw samples.
    /// @return Processed samples.
    std::vector<double> process(const std::vector<double>& raw_samples) const;

    /// Process multi-channel EMG sample windows simultaneously.
    /// @param multi_channel_samples Vector of channels (each channel is a sample vector).
    /// @return Vector of processed channels.
    std::vector<std::vector<double>> processMultiChannel(
        const std::vector<std::vector<double>>& multi_channel_samples) const;

    /// Remove DC offset (subtract mean).
    static std::vector<double> removeDC(const std::vector<double>& samples);

    /// Apply a simple IIR bandpass filter (Butterworth approximation).
    std::vector<double> bandpassFilter(const std::vector<double>& samples) const;

    /// Apply digital notch filter to eliminate 50Hz/60Hz mains hum.
    std::vector<double> notchFilter(const std::vector<double>& samples) const;

    /// Calculate spectral muscle fatigue metrics (MDF, MPF, power).
    SpectralFatigue computeSpectralFatigue(const std::vector<double>& samples) const;

    /// Normalize samples to [-1, 1] range.
    static std::vector<double> normalize(const std::vector<double>& samples);

    /// Check if notch filter is configured and valid.
    bool isNotchValid() const { return notch_valid_; }

private:
    void computeFilterCoefficients();
    void computeNotchCoefficients();

    ProcessingConfig config_;
    bool   filter_valid_ = false;
    double nb0_ = 0.0;
    double nb1_ = 0.0;
    double nb2_ = 0.0;
    double na1_ = 0.0;
    double na2_ = 0.0;

    bool   notch_valid_ = false;
    double notch_b0_ = 1.0;
    double notch_b1_ = 0.0;
    double notch_b2_ = 1.0;
    double notch_a1_ = 0.0;
    double notch_a2_ = 0.0;
};

} // namespace emg
