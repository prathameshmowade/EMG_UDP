#include "signal_processor.h"
#include <cmath>
#include <algorithm>
#include <numeric>

namespace emg {

static constexpr double PI = 3.14159265358979323846;

SignalProcessor::SignalProcessor(const ProcessingConfig& config)
    : config_(config) {
    computeFilterCoefficients();
    computeNotchCoefficients();
    computeHarmonicCombCoefficients();
}

void SignalProcessor::computeFilterCoefficients() {
    const double fs = config_.sample_rate_hz;
    const double fl = config_.filter_low_hz;
    const double fh = config_.filter_high_hz;

    if (fs <= 0.0 || fl <= 0.0 || fh <= 0.0 || fl >= fh || fh >= fs / 2.0) {
        filter_valid_ = false;
        return;
    }

    // Pre-warp frequencies
    const double wl = std::tan(PI * fl / fs);
    const double wh = std::tan(PI * fh / fs);
    const double bw = wh - wl;
    const double w0 = wl * wh;  // center frequency squared
    const double Q = std::sqrt(w0) / bw;
    const double w0_sqrt = std::sqrt(w0);

    // Digital center frequency
    const double w_center = 2.0 * std::atan(w0_sqrt);
    const double cos_w = std::cos(w_center);
    const double sin_w = std::sin(w_center);
    const double alpha2 = sin_w / (2.0 * Q);

    // Numerator & Denominator
    const double b0 = alpha2;
    const double b1 = 0.0;
    const double b2 = -alpha2;
    const double a0 = 1.0 + alpha2;
    const double a1 = -2.0 * cos_w;
    const double a2 = 1.0 - alpha2;

    // Normalized coefficients
    nb0_ = b0 / a0;
    nb1_ = b1 / a0;
    nb2_ = b2 / a0;
    na1_ = a1 / a0;
    na2_ = a2 / a0;
    filter_valid_ = true;
}

void SignalProcessor::computeNotchCoefficients() {
    const double fs = config_.sample_rate_hz;
    const double fn = config_.notch_hz;
    const double Q  = (config_.notch_q > 0.1) ? config_.notch_q : 30.0;

    if (!config_.enable_notch || fs <= 0.0 || fn <= 0.0 || fn >= fs / 2.0) {
        notch_valid_ = false;
        return;
    }

    // Standard Biquad Notch Filter:
    // w0 = 2 * PI * fn / fs
    // alpha = sin(w0) / (2 * Q)
    const double w0 = 2.0 * PI * fn / fs;
    const double cos_w0 = std::cos(w0);
    const double sin_w0 = std::sin(w0);
    const double alpha  = sin_w0 / (2.0 * Q);

    const double b0 = 1.0;
    const double b1 = -2.0 * cos_w0;
    const double b2 = 1.0;
    const double a0 = 1.0 + alpha;
    const double a1 = -2.0 * cos_w0;
    const double a2 = 1.0 - alpha;

    notch_b0_ = b0 / a0;
    notch_b1_ = b1 / a0;
    notch_b2_ = b2 / a0;
    notch_a1_ = a1 / a0;
    notch_a2_ = a2 / a0;
    notch_valid_ = true;
}

void SignalProcessor::computeHarmonicCombCoefficients() {
    harmonic_sections_.clear();
    if (!config_.enable_harmonic_comb) return;

    const double fs = config_.sample_rate_hz;
    const double base_fn = config_.notch_hz;
    const double Q = (config_.notch_q > 0.1) ? config_.notch_q : 30.0;
    const int count = (config_.harmonic_count > 0) ? config_.harmonic_count : 4;

    if (fs <= 0.0 || base_fn <= 0.0) return;

    const double nyquist = fs * 0.5;
    for (int h = 1; h <= count; ++h) {
        const double fn = base_fn * h;
        if (fn >= nyquist - 5.0) break; // stay within Nyquist boundary

        const double w0 = 2.0 * PI * fn / fs;
        const double cos_w0 = std::cos(w0);
        const double sin_w0 = std::sin(w0);
        const double alpha  = sin_w0 / (2.0 * Q);

        const double b0 = 1.0;
        const double b1 = -2.0 * cos_w0;
        const double b2 = 1.0;
        const double a0 = 1.0 + alpha;
        const double a1 = -2.0 * cos_w0;
        const double a2 = 1.0 - alpha;

        BiquadCoeffs section;
        section.b0 = b0 / a0;
        section.b1 = b1 / a0;
        section.b2 = b2 / a0;
        section.a1 = a1 / a0;
        section.a2 = a2 / a0;
        harmonic_sections_.push_back(section);
    }
}

std::vector<double> SignalProcessor::process(const std::vector<double>& raw_samples) const {
    const size_t n = raw_samples.size();
    if (n == 0) return {};

    // Single-allocation fast pipeline:
    // Pass 1: Compute mean
    double sum = 0.0;
    for (size_t i = 0; i < n; ++i) {
        sum += raw_samples[i];
    }
    const double mean = sum / static_cast<double>(n);

    std::vector<double> output(n);

    if (filter_valid_) {
        // Pass 2: Direct Form II Transposed IIR bandpass filter with inline DC subtraction
        double z1 = 0.0, z2 = 0.0;
        for (size_t i = 0; i < n; ++i) {
            const double x = raw_samples[i] - mean;
            const double y = nb0_ * x + z1;
            z1 = nb1_ * x - na1_ * y + z2;
            z2 = nb2_ * x - na2_ * y;
            output[i] = y;
        }
    } else {
        // Filter bypass
        for (size_t i = 0; i < n; ++i) {
            output[i] = raw_samples[i] - mean;
        }
    }

    // Pass 3: Notch Filtering (Harmonic Comb or Single Notch)
    if (config_.enable_harmonic_comb && !harmonic_sections_.empty()) {
        output = harmonicCombFilter(output);
    } else if (notch_valid_) {
        output = notchFilter(output);
    }

    // Pass 4 (optional): Adaptive Noise Floor Deadzone Auto-Zeroing
    if (config_.enable_deadzone) {
        const double noise_floor = estimateNoiseFloor(output);
        const double threshold = config_.deadzone_factor * noise_floor;
        output = applyAdaptiveDeadzone(output, threshold);
    }

    // Pass 5 (optional): In-place peak normalization
    if (config_.normalize) {
        double max_abs = 0.0;
        for (size_t i = 0; i < n; ++i) {
            const double abs_y = std::abs(output[i]);
            if (abs_y > max_abs) max_abs = abs_y;
        }

        if (max_abs < 1e-10) {
            std::fill(output.begin(), output.end(), 0.0);
        } else {
            const double inv_max = 1.0 / max_abs;
            for (size_t i = 0; i < n; ++i) {
                output[i] *= inv_max;
            }
        }
    }

    return output;
}

std::vector<double> SignalProcessor::notchFilter(const std::vector<double>& samples) const {
    const size_t n = samples.size();
    if (n == 0 || !notch_valid_) return samples;

    std::vector<double> output(n);
    double nz1 = 0.0, nz2 = 0.0;

    for (size_t i = 0; i < n; ++i) {
        const double x = samples[i];
        const double y = notch_b0_ * x + nz1;
        nz1 = notch_b1_ * x - notch_a1_ * y + nz2;
        nz2 = notch_b2_ * x - notch_a2_ * y;
        output[i] = y;
    }
    return output;
}

std::vector<double> SignalProcessor::harmonicCombFilter(const std::vector<double>& samples) const {
    const size_t n = samples.size();
    if (n == 0 || harmonic_sections_.empty()) return samples;

    std::vector<double> current = samples;
    std::vector<double> next(n);

    for (const auto& sec : harmonic_sections_) {
        double z1 = 0.0, z2 = 0.0;
        for (size_t i = 0; i < n; ++i) {
            const double x = current[i];
            const double y = sec.b0 * x + z1;
            z1 = sec.b1 * x - sec.a1 * y + z2;
            z2 = sec.b2 * x - sec.a2 * y;
            next[i] = y;
        }
        current = next;
    }
    return current;
}

std::vector<double> SignalProcessor::applyTKEO(const std::vector<double>& samples) {
    const size_t n = samples.size();
    if (n < 3) return samples;

    std::vector<double> tkeo(n, 0.0);
    for (size_t i = 1; i < n - 1; ++i) {
        // Discrete Teager-Kaiser Energy: psi(x[n]) = x[n]^2 - x[n-1]*x[n+1]
        const double val = (samples[i] * samples[i]) - (samples[i - 1] * samples[i + 1]);
        tkeo[i] = (val > 0.0) ? val : 0.0;
    }
    // Boundary replicates
    tkeo[0] = tkeo[1];
    tkeo[n - 1] = tkeo[n - 2];
    return tkeo;
}

double SignalProcessor::computeTKEOEnergy(const std::vector<double>& samples) {
    const auto tkeo = applyTKEO(samples);
    if (tkeo.empty()) return 0.0;
    double sum = 0.0;
    for (double v : tkeo) sum += v;
    return sum / static_cast<double>(tkeo.size());
}

double SignalProcessor::estimateNoiseFloor(const std::vector<double>& samples) {
    const size_t n = samples.size();
    if (n == 0) return 0.0;

    std::vector<double> sorted = samples;
    std::sort(sorted.begin(), sorted.end());
    const double median = (n % 2 == 0) ? (sorted[n / 2 - 1] + sorted[n / 2]) * 0.5 : sorted[n / 2];

    std::vector<double> abs_diffs(n);
    for (size_t i = 0; i < n; ++i) {
        abs_diffs[i] = std::abs(samples[i] - median);
    }
    std::sort(abs_diffs.begin(), abs_diffs.end());
    const double mad = (n % 2 == 0) ? (abs_diffs[n / 2 - 1] + abs_diffs[n / 2]) * 0.5 : abs_diffs[n / 2];

    // 1.4826 is normal distribution consistency scaling for MAD
    return 1.4826 * mad;
}

std::vector<double> SignalProcessor::applyAdaptiveDeadzone(const std::vector<double>& samples, double threshold) {
    const size_t n = samples.size();
    if (n == 0) return {};
    if (threshold <= 0.0) return samples;

    std::vector<double> result(n);
    for (size_t i = 0; i < n; ++i) {
        const double x = samples[i];
        const double abs_x = std::abs(x);
        if (abs_x <= threshold) {
            result[i] = 0.0; // Auto-zero resting noise floor
        } else {
            // Soft-thresholding: preserve signal continuity above threshold
            result[i] = (x > 0.0) ? (x - threshold) : (x + threshold);
        }
    }
    return result;
}

SpectralFatigue SignalProcessor::computeSpectralFatigue(const std::vector<double>& samples) const {
    SpectralFatigue fatigue;
    const size_t n = samples.size();
    if (n < 8) return fatigue;

    const double fs = config_.sample_rate_hz;
    const size_t half_n = n / 2;
    std::vector<double> power(half_n, 0.0);
    double total_power = 0.0;
    double weighted_freq_sum = 0.0;

    // Periodogram / DFT power calculation
    for (size_t k = 1; k < half_n; ++k) {
        double real = 0.0;
        double imag = 0.0;
        const double omega = 2.0 * PI * static_cast<double>(k) / static_cast<double>(n);

        for (size_t t = 0; t < n; ++t) {
            const double angle = omega * static_cast<double>(t);
            real += samples[t] * std::cos(angle);
            imag -= samples[t] * std::sin(angle);
        }

        const double p = (real * real + imag * imag) / static_cast<double>(n);
        power[k] = p;
        total_power += p;

        const double freq = static_cast<double>(k) * fs / static_cast<double>(n);
        weighted_freq_sum += freq * p;
    }

    fatigue.total_power = total_power;

    if (total_power > 1e-12) {
        fatigue.mean_frequency_hz = weighted_freq_sum / total_power;

        // Find median frequency (cumulative power reaches 50%)
        const double half_power = total_power * 0.5;
        double cumulative = 0.0;
        fatigue.median_frequency_hz = static_cast<double>(half_n) * fs / static_cast<double>(n);

        for (size_t k = 1; k < half_n; ++k) {
            cumulative += power[k];
            if (cumulative >= half_power) {
                fatigue.median_frequency_hz = static_cast<double>(k) * fs / static_cast<double>(n);
                break;
            }
        }

        // Physiological threshold: sustained contractions with MDF < 65 Hz indicate fatigue
        fatigue.fatigue_detected = (fatigue.median_frequency_hz < 65.0 && total_power > 0.05);
    }

    return fatigue;
}

std::vector<std::vector<double>> SignalProcessor::processMultiChannel(
    const std::vector<std::vector<double>>& multi_channel_samples) const {
    std::vector<std::vector<double>> processed;
    processed.reserve(multi_channel_samples.size());
    for (const auto& channel : multi_channel_samples) {
        processed.push_back(process(channel));
    }
    return processed;
}

std::vector<double> SignalProcessor::removeDC(const std::vector<double>& samples) {
    const size_t n = samples.size();
    if (n == 0) return {};

    double sum = 0.0;
    for (size_t i = 0; i < n; ++i) {
        sum += samples[i];
    }
    const double mean = sum / static_cast<double>(n);

    std::vector<double> result(n);
    for (size_t i = 0; i < n; ++i) {
        result[i] = samples[i] - mean;
    }
    return result;
}

std::vector<double> SignalProcessor::bandpassFilter(const std::vector<double>& samples) const {
    const size_t n = samples.size();
    if (n == 0 || !filter_valid_) return samples;

    std::vector<double> output(n);
    double z1 = 0.0, z2 = 0.0;

    for (size_t i = 0; i < n; ++i) {
        const double x = samples[i];
        const double y = nb0_ * x + z1;
        z1 = nb1_ * x - na1_ * y + z2;
        z2 = nb2_ * x - na2_ * y;
        output[i] = y;
    }

    return output;
}

std::vector<double> SignalProcessor::normalize(const std::vector<double>& samples) {
    const size_t n = samples.size();
    if (n == 0) return {};

    double max_abs = 0.0;
    for (size_t i = 0; i < n; ++i) {
        const double abs_s = std::abs(samples[i]);
        if (abs_s > max_abs) max_abs = abs_s;
    }

    if (max_abs < 1e-10) {
        return std::vector<double>(n, 0.0);
    }

    const double inv_max = 1.0 / max_abs;
    std::vector<double> result(n);
    for (size_t i = 0; i < n; ++i) {
        result[i] = samples[i] * inv_max;
    }
    return result;
}

} // namespace emg
