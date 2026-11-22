/// @file test_signal_processor.cpp
/// @brief Unit tests for SignalProcessor.

#include "signal_processor.h"
#include <iostream>
#include <vector>
#include <cmath>
#include <cassert>

#include "test_framework.h"

using namespace emg;

TEST(signal_processor_remove_dc) {
    std::vector<double> input = {10.0, 12.0, 14.0, 16.0, 18.0}; // mean = 14.0
    auto out = SignalProcessor::removeDC(input);

    ASSERT_EQ(out.size(), input.size());
    ASSERT_NEAR(out[0], -4.0, 1e-6);
    ASSERT_NEAR(out[1], -2.0, 1e-6);
    ASSERT_NEAR(out[2], 0.0, 1e-6);
    ASSERT_NEAR(out[3], 2.0, 1e-6);
    ASSERT_NEAR(out[4], 4.0, 1e-6);

    double sum = 0.0;
    for (double v : out) sum += v;
    ASSERT_NEAR(sum, 0.0, 1e-6);
}

TEST(signal_processor_normalize) {
    std::vector<double> input = {-10.0, -5.0, 0.0, 5.0, 10.0};
    auto out = SignalProcessor::normalize(input);

    ASSERT_EQ(out.size(), input.size());
    ASSERT_NEAR(out[0], -1.0, 1e-6);
    ASSERT_NEAR(out[4], 1.0, 1e-6);
    ASSERT_NEAR(out[2], 0.0, 1e-6);

    // All zero case should not divide by zero
    std::vector<double> all_zero = {0.0, 0.0, 0.0};
    auto zero_out = SignalProcessor::normalize(all_zero);
    ASSERT_EQ(zero_out.size(), 3u);
    ASSERT_NEAR(zero_out[0], 0.0, 1e-6);
}

TEST(signal_processor_bandpass) {
    ProcessingConfig config;
    config.sample_rate_hz = 1000.0;
    config.filter_low_hz = 20.0;
    config.filter_high_hz = 450.0;
    config.normalize = false;

    SignalProcessor proc(config);

    // Passband sine wave at 100 Hz (sample rate 1000 Hz => 10 samples per cycle)
    std::vector<double> signal(100);
    for (size_t i = 0; i < signal.size(); ++i) {
        signal[i] = std::sin(2.0 * 3.1415926535 * 100.0 * i / 1000.0);
    }

    auto out = proc.process(signal);
    ASSERT_EQ(out.size(), signal.size());

    // Filter output should have reasonable amplitude
    double max_val = 0.0;
    for (size_t i = 20; i < out.size(); ++i) { // skip filter transient
        max_val = std::max(max_val, std::abs(out[i]));
    }
    ASSERT_TRUE(max_val > 0.1);
}

TEST(signal_processor_multichannel) {
    ProcessingConfig config;
    config.sample_rate_hz = 1000.0;
    config.normalize = true;

    SignalProcessor proc(config);

    // 4 distinct EMG electrode channels
    std::vector<std::vector<double>> multi(4);
    for (size_t ch = 0; ch < 4; ++ch) {
        multi[ch].resize(128);
        for (size_t i = 0; i < 128; ++i) {
            multi[ch][i] = std::sin(2.0 * 3.1415926535 * (50.0 + ch * 25.0) * i / 1000.0) + (ch * 2.0);
        }
    }

    auto out_multi = proc.processMultiChannel(multi);
    ASSERT_EQ(out_multi.size(), 4u);
    for (size_t ch = 0; ch < 4; ++ch) {
        ASSERT_EQ(out_multi[ch].size(), 128u);
        // Each channel should be normalized within [-1, 1]
        for (double v : out_multi[ch]) {
            ASSERT_TRUE(v >= -1.0 - 1e-5 && v <= 1.0 + 1e-5);
        }
    }
}

TEST(signal_processor_notch_filter) {
    ProcessingConfig config;
    config.sample_rate_hz = 1000.0;
    config.filter_low_hz = 10.0;
    config.filter_high_hz = 450.0;
    config.enable_notch = true;
    config.notch_hz = 50.0;
    config.notch_q = 30.0;
    config.normalize = false;

    SignalProcessor proc(config);

    // 50 Hz pure sine wave (mains hum)
    std::vector<double> signal_50hz(1000);
    for (size_t i = 0; i < signal_50hz.size(); ++i) {
        signal_50hz[i] = std::sin(2.0 * 3.1415926535 * 50.0 * i / 1000.0);
    }

    auto out_50hz = proc.process(signal_50hz);
    ASSERT_EQ(out_50hz.size(), signal_50hz.size());

    // Steady-state amplitude at 50 Hz should be strongly attenuated (< 0.10, > 20 dB attenuation)
    double max_notch_val = 0.0;
    for (size_t i = 500; i < out_50hz.size(); ++i) {
        max_notch_val = std::max(max_notch_val, std::abs(out_50hz[i]));
    }
    ASSERT_TRUE(max_notch_val < 0.15); // > 16 dB attenuation

    // Passband sine wave at 150 Hz should pass through cleanly
    std::vector<double> signal_150hz(1000);
    for (size_t i = 0; i < signal_150hz.size(); ++i) {
        signal_150hz[i] = std::sin(2.0 * 3.1415926535 * 150.0 * i / 1000.0);
    }
    auto out_150hz = proc.process(signal_150hz);
    double max_pass_val = 0.0;
    for (size_t i = 500; i < out_150hz.size(); ++i) {
        max_pass_val = std::max(max_pass_val, std::abs(out_150hz[i]));
    }
    ASSERT_TRUE(max_pass_val > 0.8);
}

TEST(signal_processor_spectral_fatigue) {
    ProcessingConfig config;
    config.sample_rate_hz = 1000.0;
    SignalProcessor proc(config);

    // Test Mean Power Frequency (MPF) and Median Frequency (MDF)
    // Low frequency test signal (50 Hz dominant)
    std::vector<double> low_freq(256);
    for (size_t i = 0; i < low_freq.size(); ++i) {
        low_freq[i] = std::sin(2.0 * 3.1415926535 * 50.0 * i / 1000.0);
    }

    // High frequency test signal (200 Hz dominant)
    std::vector<double> high_freq(256);
    for (size_t i = 0; i < high_freq.size(); ++i) {
        high_freq[i] = std::sin(2.0 * 3.1415926535 * 200.0 * i / 1000.0);
    }

    auto fatigue_low = proc.computeSpectralFatigue(low_freq);
    auto fatigue_high = proc.computeSpectralFatigue(high_freq);

    ASSERT_TRUE(fatigue_low.mean_frequency_hz > 0.0);
    ASSERT_TRUE(fatigue_low.median_frequency_hz > 0.0);
    ASSERT_TRUE(fatigue_high.mean_frequency_hz > 0.0);
    ASSERT_TRUE(fatigue_high.median_frequency_hz > 0.0);

    // As muscle fatigues, MPF and MDF shift downward to lower frequencies:
    ASSERT_TRUE(fatigue_low.mean_frequency_hz < fatigue_high.mean_frequency_hz);
    ASSERT_TRUE(fatigue_low.median_frequency_hz < fatigue_high.median_frequency_hz);
}

TEST(signal_processor_harmonic_comb_filter) {
    ProcessingConfig config;
    config.sample_rate_hz       = 1000.0;
    config.filter_low_hz        = 10.0;
    config.filter_high_hz       = 450.0;
    config.enable_notch         = true;
    config.enable_harmonic_comb = true;
    config.harmonic_count       = 4; // Notches 50 Hz, 100 Hz, 150 Hz, 200 Hz
    config.notch_hz             = 50.0;
    config.notch_q              = 25.0;
    config.normalize            = false;

    SignalProcessor proc(config);
    ASSERT_TRUE(proc.isHarmonicCombValid());
    ASSERT_EQ(proc.activeHarmonicCount(), 4u);

    // Test harmonic frequencies: 50 Hz, 100 Hz, 150 Hz, 200 Hz
    const std::vector<double> test_harmonics = {50.0, 100.0, 150.0, 200.0};
    for (double f : test_harmonics) {
        std::vector<double> hum(1000);
        for (size_t i = 0; i < hum.size(); ++i) {
            hum[i] = std::sin(2.0 * 3.1415926535 * f * i / 1000.0);
        }
        auto filtered = proc.process(hum);
        double max_amp = 0.0;
        for (size_t i = 500; i < filtered.size(); ++i) { // evaluate steady state
            max_amp = std::max(max_amp, std::abs(filtered[i]));
        }
        // Each harmonic should be attenuated strongly (< 0.20, > 14 dB attenuation)
        ASSERT_TRUE(max_amp < 0.20);
    }

    // Verify non-harmonic signal (e.g. 75 Hz clean EMG passband) passes through without significant attenuation
    std::vector<double> passband(1000);
    for (size_t i = 0; i < passband.size(); ++i) {
        passband[i] = std::sin(2.0 * 3.1415926535 * 75.0 * i / 1000.0);
    }
    auto pass_filtered = proc.process(passband);
    double pass_amp = 0.0;
    for (size_t i = 500; i < pass_filtered.size(); ++i) {
        pass_amp = std::max(pass_amp, std::abs(pass_filtered[i]));
    }
    ASSERT_TRUE(pass_amp > 0.85); // Preserved
}

TEST(signal_processor_tkeo_burst_amplification) {
    // 1. Baseline resting noise: small amplitude (0.05), low frequency (15 Hz drift)
    std::vector<double> baseline(200);
    for (size_t i = 0; i < baseline.size(); ++i) {
        baseline[i] = 0.05 * std::sin(2.0 * 3.1415926535 * 15.0 * i / 1000.0);
    }

    // 2. Active muscle contraction burst: high amplitude (0.8), high frequency (120 Hz)
    std::vector<double> burst(200);
    for (size_t i = 0; i < burst.size(); ++i) {
        burst[i] = 0.80 * std::sin(2.0 * 3.1415926535 * 120.0 * i / 1000.0);
    }

    auto tkeo_base = SignalProcessor::applyTKEO(baseline);
    auto tkeo_burst = SignalProcessor::applyTKEO(burst);

    ASSERT_EQ(tkeo_base.size(), baseline.size());
    ASSERT_EQ(tkeo_burst.size(), burst.size());

    double energy_base = SignalProcessor::computeTKEOEnergy(baseline);
    double energy_burst = SignalProcessor::computeTKEOEnergy(burst);

    // Resting baseline TKEO energy is almost zero
    ASSERT_TRUE(energy_base < 0.001);

    // Burst energy is orders of magnitude greater (> 100x gain in energy contrast)
    ASSERT_TRUE(energy_burst > 0.05);
    ASSERT_TRUE(energy_burst / std::max(1e-9, energy_base) > 100.0);
}

TEST(signal_processor_robust_noise_floor_mad) {
    // Signal with small noise fluctuations around zero
    std::vector<double> noise(500);
    for (size_t i = 0; i < noise.size(); ++i) {
        noise[i] = (static_cast<double>(i % 21) - 10.0) * 0.005; // noise in [-0.05, 0.05]
    }

    double noise_floor = SignalProcessor::estimateNoiseFloor(noise);
    ASSERT_TRUE(noise_floor > 0.01);
    ASSERT_TRUE(noise_floor < 0.08);
}

TEST(signal_processor_adaptive_deadzone) {
    // Signal with small resting noise (< 0.05) and sharp active spikes (0.50)
    std::vector<double> signal = {0.02, -0.03, 0.04, -0.01, 0.50, 0.60, -0.02, 0.01};
    const double threshold = 0.05;

    auto cleaned = SignalProcessor::applyAdaptiveDeadzone(signal, threshold);
    ASSERT_EQ(cleaned.size(), signal.size());

    // Noise samples within [-0.05, 0.05] should be clamped to exact 0.0
    ASSERT_NEAR(cleaned[0], 0.0, 1e-9);
    ASSERT_NEAR(cleaned[1], 0.0, 1e-9);
    ASSERT_NEAR(cleaned[2], 0.0, 1e-9);
    ASSERT_NEAR(cleaned[3], 0.0, 1e-9);
    ASSERT_NEAR(cleaned[6], 0.0, 1e-9);
    ASSERT_NEAR(cleaned[7], 0.0, 1e-9);

    // Strong active peaks should be preserved (soft thresholding 0.50 - 0.05 = 0.45)
    ASSERT_NEAR(cleaned[4], 0.45, 1e-6);
    ASSERT_NEAR(cleaned[5], 0.55, 1e-6);
}



