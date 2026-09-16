#include "udp_emg_reader.h"
#include "logger.h"
#include <iostream>
#include <cstring>

namespace emg {

UDPEMGReader::UDPEMGReader(uint16_t port, double sample_rate_hz)
    : port_(port)
    , sample_rate_hz_(sample_rate_hz) {
    last_packet_time_ = std::chrono::steady_clock::now();
}

UDPEMGReader::~UDPEMGReader() {
    shutdown();
}

bool UDPEMGReader::initialize() {
    shutdown();

#ifdef _WIN32
    WSADATA wsa;
    if (WSAStartup(MAKEWORD(2, 2), &wsa) != 0) {
        LOG_ERROR("UDPEMGReader", "WSAStartup failed");
        return false;
    }
#endif

    socket_ = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
#ifdef _WIN32
    if (socket_ == INVALID_SOCKET) {
        LOG_ERROR("UDPEMGReader", "Failed to create UDP socket");
        return false;
    }
#else
    if (socket_ < 0) {
        LOG_ERROR("UDPEMGReader", "Failed to create UDP socket");
        return false;
    }
#endif

    // Allow address reuse
    int opt = 1;
    setsockopt(socket_, SOL_SOCKET, SO_REUSEADDR, reinterpret_cast<const char*>(&opt), sizeof(opt));

    // Non-blocking / short receive timeout (10ms)
#ifdef _WIN32
    DWORD timeout_ms = 10;
    setsockopt(socket_, SOL_SOCKET, SO_RCVTIMEO, reinterpret_cast<const char*>(&timeout_ms), sizeof(timeout_ms));
#else
    struct timeval tv;
    tv.tv_sec = 0;
    tv.tv_usec = 10000;
    setsockopt(socket_, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
#endif

    sockaddr_in server_addr{};
    server_addr.sin_family = AF_INET;
    server_addr.sin_addr.s_addr = INADDR_ANY;
    server_addr.sin_port = htons(port_);

    if (bind(socket_, reinterpret_cast<sockaddr*>(&server_addr), sizeof(server_addr)) < 0) {
        LOG_ERROR("UDPEMGReader", "Failed to bind UDP port " + std::to_string(port_));
        shutdown();
        return false;
    }

    connected_ = true;
    LOG_INFO("UDPEMGReader", "Listening for wireless EMG UDP stream on 0.0.0.0:" + std::to_string(port_));
    return true;
}

std::vector<double> UDPEMGReader::readSamples() {
    std::vector<double> samples;
    if (!connected_) return samples;

    uint8_t buffer[512];
    sockaddr_in client_addr{};
#ifdef _WIN32
    int client_len = sizeof(client_addr);
#else
    socklen_t client_len = sizeof(client_addr);
#endif

    int bytes_received = recvfrom(socket_,
                                  reinterpret_cast<char*>(buffer),
                                  sizeof(buffer),
                                  0,
                                  reinterpret_cast<sockaddr*>(&client_addr),
                                  &client_len);

    if (bytes_received > 0) {
        last_packet_time_ = std::chrono::steady_clock::now();

        // Check if binary uint16 format (e.g. from wifi_udp_transmitter.py)
        if (bytes_received % 2 == 0) {
            size_t num_samples = bytes_received / 2;
            samples.reserve(num_samples);
            for (size_t i = 0; i < num_samples; ++i) {
                uint16_t raw_u16 = static_cast<uint16_t>(buffer[i * 2]) |
                                  (static_cast<uint16_t>(buffer[i * 2 + 1]) << 8);
                // Normalize 16-bit ADC (0..65535) centered to [-1.0, 1.0]
                double norm = (static_cast<double>(raw_u16) - 32768.0) / 32768.0;
                samples.push_back(norm);
            }
        }
    }

    return samples;
}

bool UDPEMGReader::isConnected() const {
    if (!connected_) return false;
    auto elapsed = std::chrono::duration_cast<std::chrono::seconds>(
        std::chrono::steady_clock::now() - last_packet_time_).count();
    return (elapsed < 3); // Active if packet received in last 3 seconds
}

std::string UDPEMGReader::name() const {
    return "UDPEMGReader (Port " + std::to_string(port_) + ")";
}

double UDPEMGReader::sampleRateHz() const {
    return sample_rate_hz_;
}

void UDPEMGReader::shutdown() {
    connected_ = false;
#ifdef _WIN32
    if (socket_ != INVALID_SOCKET) {
        closesocket(socket_);
        socket_ = INVALID_SOCKET;
    }
#else
    if (socket_ >= 0) {
        close(socket_);
        socket_ = -1;
    }
#endif
}

} // namespace emg
