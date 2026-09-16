#pragma once
/// @file udp_emg_reader.h
/// @brief Wireless Wi-Fi UDP reader for EMG sensor data streamed from Pico W.

#include "emg_reader.h"
#include <string>
#include <vector>
#include <chrono>

#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#else
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#endif

namespace emg {

class UDPEMGReader : public EMGReader {
public:
    explicit UDPEMGReader(uint16_t port = 9999, double sample_rate_hz = 1000.0);
    ~UDPEMGReader() override;

    bool initialize() override;
    std::vector<double> readSamples() override;
    bool isConnected() const override;
    std::string name() const override;
    double sampleRateHz() const override;
    void shutdown() override;

private:
    uint16_t port_;
    double sample_rate_hz_;
    bool connected_ = false;

#ifdef _WIN32
    SOCKET socket_ = INVALID_SOCKET;
#else
    int socket_ = -1;
#endif

    mutable std::chrono::steady_clock::time_point last_packet_time_;
};

} // namespace emg
