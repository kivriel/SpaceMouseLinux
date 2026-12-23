/**
 * @file driver/src/decode.cpp
 * @brief Decode translation, rotation and button reports into a shared
 * device state, preserving values absent from the current report.
 *
 * 3D SpaceMouse Linux, original release 1.0
 * Original developer: Hans Leirvik, Norway
 * Developed with assistance from ChatGPT.
 * Release date: 23 December 2026
 *
 * Copyright (c) 2026 Hans Leirvik
 * SPDX-License-Identifier: Zlib
 */

#include "spacemouse.hpp"

bool sm::decode(std::span<const std::uint8_t> r, State& state) {
    if (r.empty()) return false;
    if (r[0] == 3) {
        // SpaceMouse Pro sends 27 button bits and 21 padding bits.
        if (r.size() == 7) {
            state.buttons = r[1] | (r[2] << 8) | (r[3] << 16) | ((r[4] & 7u) << 24);
            return true;
        }
        if (r.size() < 2 || r.size() > 5) return false;
        std::uint32_t mask = 0;
        for (size_t i = 1; i < r.size(); ++i)
            mask |= std::uint32_t(r[i]) << (8 * (i - 1));
        state.buttons = mask;
        return true;
    }

    // Validate the entire report before updating any axis.
    if (r[0] == 1) {
        if (r.size() != 7 && r.size() != 13) return false;
    } else if (r[0] != 2 || r.size() != 7) {
        return false;
    }
    size_t axis = r[0] == 2 ? 3 : 0;
    for (size_t i = 1; i < r.size(); i += 2) {
        const int raw = r[i] | (r[i + 1] << 8);
        state.axes[axis++] = static_cast<std::int16_t>(raw);
    }
    return true;
}
