#pragma once
/// @file command_packet.h (ESP32 version)
/// @brief UDP command packet — shared protocol with PC-side.

#include "command.h"
#include <cstdint>
#include <cstring>

static constexpr uint8_t PROTOCOL_VERSION = 1;
static constexpr uint8_t PROTOCOL_VERSION_V2 = 2;
static constexpr size_t  PACKET_SIZE = 16;
static constexpr size_t  PACKET_SIZE_V2 = 24;
static constexpr size_t  COMMAND_PACKET_SIZE = 16;
static constexpr size_t  COMMAND_PACKET_SIZE_V2 = 24;

struct CommandPacket {
    uint8_t  version         = PROTOCOL_VERSION;
    Command  command         = Command::NONE;
    uint32_t sequence_number = 0;
    uint32_t timestamp_ms    = 0;
    float    confidence      = 0.0f;
    uint16_t checksum        = 0;

    /// Deserialize from a buffer and validate CRC.
    bool deserialize(const uint8_t* buffer, size_t len) {
        if (len != PACKET_SIZE) return false;

        // Validate CRC first
        uint16_t received_crc;
        memcpy(&received_crc, &buffer[14], sizeof(received_crc));

        uint16_t computed_crc = crc16(buffer, 14);
        if (computed_crc != received_crc) return false;

        // Parse fields
        version = buffer[0];
        command = static_cast<Command>(buffer[1]);
        memcpy(&sequence_number, &buffer[2],  sizeof(sequence_number));
        memcpy(&timestamp_ms,    &buffer[6],  sizeof(timestamp_ms));
        memcpy(&confidence,      &buffer[10], sizeof(confidence));
        checksum = received_crc;

        return true;
    }

    /// CRC-16/CCITT-FALSE (must match PC-side implementation)
    static uint16_t crc16(const uint8_t* data, size_t len) {
        uint16_t crc = 0xFFFF;
        for (size_t i = 0; i < len; ++i) {
            crc ^= static_cast<uint16_t>(data[i]) << 8;
            for (int j = 0; j < 8; ++j) {
                if (crc & 0x8000) {
                    crc = (crc << 1) ^ 0x1021;
                } else {
                    crc <<= 1;
                }
            }
        }
        return crc;
    }
};

struct CommandPacketV2 {
    uint8_t  version         = PROTOCOL_VERSION_V2;
    Command  command         = Command::NONE;
    uint32_t sequence_number = 0;
    uint32_t timestamp_ms    = 0;
    float    confidence      = 0.0f;
    uint8_t  intensity       = 0;
    uint8_t  finger_mask     = 0x1F;
    uint8_t  finger_angles[5]{90, 90, 90, 90, 90};
    uint8_t  reserved        = 0;
    uint16_t checksum        = 0;

    bool deserialize(const uint8_t* buffer, size_t len) {
        if (len != PACKET_SIZE_V2) return false;

        uint16_t received_crc;
        memcpy(&received_crc, &buffer[22], sizeof(received_crc));

        uint16_t computed_crc = CommandPacket::crc16(buffer, 22);
        if (computed_crc != received_crc) return false;

        version = buffer[0];
        command = static_cast<Command>(buffer[1]);
        memcpy(&sequence_number, &buffer[2],  sizeof(sequence_number));
        memcpy(&timestamp_ms,    &buffer[6],  sizeof(timestamp_ms));
        memcpy(&confidence,      &buffer[10], sizeof(confidence));

        intensity   = buffer[14];
        finger_mask = buffer[15];
        memcpy(finger_angles, &buffer[16], 5);
        reserved    = buffer[21];
        checksum    = received_crc;

        return true;
    }
};

inline bool deserializeCommandPacket(const uint8_t* buffer, CommandPacket& packet) {
    return packet.deserialize(buffer, PACKET_SIZE);
}

inline bool deserializeCommandPacketV2(const uint8_t* buffer, CommandPacketV2& packet) {
    return packet.deserialize(buffer, PACKET_SIZE_V2);
}
