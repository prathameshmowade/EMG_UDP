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
    bool   enable_notch         = true;    ///< 50Hz/60Hz mains notch filter
    double notch_hz             = 50.0;    ///< Notch center frequency (50.0 Hz or 60.0 Hz)
    double notch_q              = 30.0;    ///< Notch Q-factor (bandwidth = notch_hz / Q)
    bool   enable_harmonic_comb = false;   ///< Multi-harmonic comb filter for power supplies (50, 100, 150, 200 Hz)
    int    harmonic_count       = 4;       ///< Number of harmonics to filter (1x to 4x mains frequency)
    bool   enable_deadzone      = false;   ///< Adaptive noise floor deadzone auto-zeroing
    double deadzone_factor      = 1.5;     ///< Multiplier on noise floor (threshold = factor * noise_floor)
};

/// Biquad IIR filter section coefficients (Direct Form II Transposed).
struct BiquadCoeffs {
    double b0 = 1.0;
    double b1 = 0.0;
    double b2 = 0.0;
    double a1 = 0.0;
    double a2 = 0.0;
};

class SignalProcessor {
public:
    explicit SignalProcessor(const ProcessingConfig& config = {});

    /// Process a window of raw EMG samples.
    /// Applies: DC removal → bandpass filter → harmonic comb/notch filter → deadzone (optional) → normalization (optional).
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

    /// Apply multi-harmonic comb notch filter (f0, 2f0, 3f0, 4f0 ...).
    /// Eliminates fundamental powerline hum and switching power supply harmonics.
    std::vector<double> harmonicCombFilter(const std::vector<double>& samples) const;

    /// Apply Teager-Kaiser Energy Operator (TKEO):
    /// psi(x[n]) = x[n]^2 - x[n-1] * x[n+1]
    /// Amplifies voluntary muscle burst SNR and eliminates low-frequency motion artifacts.
    static std::vector<double> applyTKEO(const std::vector<double>& samples);

    /// Compute mean Teager-Kaiser Energy across a sample window.
    static double computeTKEOEnergy(const std::vector<double>& samples);

    /// Robustly estimate the baseline noise floor using Median Absolute Deviation (MAD).
    /// sigma_noise = 1.4826 * median(|x_i - median(x)|)
    static double estimateNoiseFloor(const std::vector<double>& samples);

    /// Apply adaptive deadzone soft-thresholding to auto-zero baseline resting noise.
    /// Clamps samples with |x| < threshold to 0, and shrinks samples above threshold.
    static std::vector<double> applyAdaptiveDeadzone(const std::vector<double>& samples, double threshold);

    /// Calculate spectral muscle fatigue metrics (MDF, MPF, power).
    SpectralFatigue computeSpectralFatigue(const std::vector<double>& samples) const;

    /// Normalize samples to [-1, 1] range.
    static std::vector<double> normalize(const std::vector<double>& samples);

    /// Check if notch filter is configured and valid.
    bool isNotchValid() const { return notch_valid_; }

    /// Check if harmonic comb filter is configured and valid.
    bool isHarmonicCombValid() const { return !harmonic_sections_.empty(); }

    /// Get number of active harmonic notch sections.
    size_t activeHarmonicCount() const { return harmonic_sections_.size(); }

private:
    void computeFilterCoefficients();
    void computeNotchCoefficients();
    void computeHarmonicCombCoefficients();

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

    std::vector<BiquadCoeffs> harmonic_sections_;
};

} // namespace emg
