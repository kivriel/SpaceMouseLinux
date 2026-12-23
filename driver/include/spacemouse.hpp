/**
 * @file driver/include/spacemouse.hpp
 * @brief Define the six-axis state and button mask. Declare the Linux device
 * interface and the decoder for raw HID reports.
 *
 * 3D SpaceMouse Linux, original release 1.0
 * Original developer: Hans Leirvik, Norway
 * Developed with assistance from ChatGPT.
 * Release date: 23 December 2026
 *
 * Copyright (c) 2026 Hans Leirvik
 * SPDX-License-Identifier: Zlib
 */

#pragma once
#include <array>
#include <cstdint>
#include <span>
#include <string>

namespace sm {
struct State {
    std::array<int, 6> axes{};
    std::uint32_t buttons{};
};

bool decode(std::span<const std::uint8_t> report, State& state);

enum class Result { timeout, unknown, valid };

class Device {
public:
    Device();
    ~Device();
    Device(const Device&) = delete;
    Device& operator=(const Device&) = delete;
    const std::string& description() const { return info; }
    Result receive(State& state, int timeout_ms);
private:
    std::string info;
    int fd = -1;
};
}
