/**
 * @file driver/include/profile.hpp
 * @brief Declare the movement profile that maps buttons to actions and
 * adjusts each axis for sensitivity, dead zone and direction.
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
#include "spacemouse.hpp"
#include <istream>
#include <string_view>

namespace sm {
class Profile {
public:
    static Profile parse(std::istream& input);
    State apply(const State& raw) const;
    std::string_view action(unsigned button) const;
private:
    struct Axis {
        double gain = 1;
        int deadzone = 0;
    };
    std::array<Axis, 6> axes{};
    std::array<std::string, 32> actions{};
};
}
