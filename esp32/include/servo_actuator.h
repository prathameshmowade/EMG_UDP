#pragma once
/// @file servo_actuator.h
/// @brief Servo-based actuator implementation.
///
/// Uses ESP32Servo library to control a PWM servo.
/// Maps commands to servo angles:
///   NONE  → 90° (neutral)
///   RELAX → 90° (neutral)
///   GRASP → 0°  (closed grip)
///   OPEN  → 180° (open)
///   CLOSE → 0°  (closed)
///
/// Angles are configurable.

#include "actuator_controller.h"

#ifdef ARDUINO
#include <ESP32Servo.h>
#endif

/// Smart Relay Control Operating Modes
enum class RelayMode {
    MOMENTARY,          ///< Relay is energized only while holding gesture
    TOGGLE_ON_PULSE,    ///< Each gesture pulse toggles relay state (latching, eliminates fatigue)
    DOUBLE_CLENCH       ///< Two rapid clenches within 800ms toggles relay
};

class ServoActuator : public ActuatorController {
public:
    /// @param pin         GPIO pin for servo signal (default GPIO 18)
    /// @param neutral     Neutral angle (safe state)
    /// @param grasp       Angle for GRASP command
    /// @param open_angle  Angle for OPEN command
    /// @param close_angle Angle for CLOSE command
    /// @param relay_pin   GPIO pin for Light/LED relay (default GPIO 19, -1 to disable)
    /// @param relay_mode  Relay operation mode (default TOGGLE_ON_PULSE)
    ServoActuator(int pin = 18,
                  int neutral = 90,
                  int grasp = 0,
                  int open_angle = 180,
                  int close_angle = 0,
                  int relay_pin = 19,
                  RelayMode relay_mode = RelayMode::TOGGLE_ON_PULSE)
        : pin_(pin)
        , neutral_angle_(neutral)
        , grasp_angle_(grasp)
        , open_angle_(open_angle)
        , close_angle_(close_angle)
        , current_angle_(neutral)
        , relay_pin_(relay_pin)
        , relay_mode_(relay_mode)
        , relay_state_(false)
        , last_cmd_(Command::NONE)
        , last_clench_ms_(0)
        , grip_start_ms_(0) {}

    void initialize() override {
#ifdef ARDUINO
        servo_.attach(pin_);
        servo_.write(neutral_angle_);
        if (relay_pin_ >= 0) {
            pinMode(relay_pin_, OUTPUT);
            digitalWrite(relay_pin_, LOW); // Safe / OFF state
        }
#endif
        current_angle_ = neutral_angle_;
        relay_state_ = false;
        last_cmd_ = Command::NONE;
    }

    void execute(Command cmd) override {
        int target = neutral_angle_;
        bool cmd_active = (cmd == Command::GRASP || cmd == Command::OPEN || cmd == Command::CLOSE);
        bool prev_active = (last_cmd_ == Command::GRASP || last_cmd_ == Command::OPEN || last_cmd_ == Command::CLOSE);

        switch (cmd) {
            case Command::NONE:
            case Command::RELAX:
                target = neutral_angle_;
                break;
            case Command::GRASP:
                target = grasp_angle_;
                break;
            case Command::OPEN:
                target = open_angle_;
                break;
            case Command::CLOSE:
                target = close_angle_;
                break;
        }

        // Smart Relay Mode Logic
        if (relay_pin_ >= 0) {
            if (relay_mode_ == RelayMode::TOGGLE_ON_PULSE) {
                // Rising edge transition into active gesture toggles relay
                if (cmd_active && !prev_active) {
                    relay_state_ = !relay_state_;
#ifdef ARDUINO
                    digitalWrite(relay_pin_, relay_state_ ? HIGH : LOW);
#endif
                }
            } else if (relay_mode_ == RelayMode::MOMENTARY) {
                relay_state_ = cmd_active;
#ifdef ARDUINO
                digitalWrite(relay_pin_, relay_state_ ? HIGH : LOW);
#endif
            }
        }

        last_cmd_ = cmd;

        if (target != current_angle_) {
#ifdef ARDUINO
            servo_.write(target);
#endif
            current_angle_ = target;
        }
    }

    void safeState() override {
        current_angle_ = neutral_angle_;
        relay_state_ = false;
        last_cmd_ = Command::NONE;
#ifdef ARDUINO
        servo_.write(neutral_angle_);
        if (relay_pin_ >= 0) {
            digitalWrite(relay_pin_, LOW);
        }
#endif
    }

    void setRelayMode(RelayMode mode) {
        relay_mode_ = mode;
    }

    bool isRelayOn() const {
        return relay_state_;
    }

    const char* name() const override {
        return "ServoActuator (Servo GPIO 18 + Smart Relay GPIO 19)";
    }

private:
#ifdef ARDUINO
    Servo servo_;
#endif
    int pin_;
    int neutral_angle_;
    int grasp_angle_;
    int open_angle_;
    int close_angle_;
    int current_angle_;
    int relay_pin_;
    RelayMode relay_mode_;
    bool relay_state_;
    Command last_cmd_;
    uint32_t last_clench_ms_;
    uint32_t grip_start_ms_;
};
