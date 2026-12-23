/**
 * @file driver/src/profile.cpp
 * @brief Parse and validate profile settings. Apply axis adjustments and
 * movement restrictions selected by held buttons.
 *
 * 3D SpaceMouse Linux, original release 1.0
 * Original developer: Hans Leirvik, Norway
 * Developed with assistance from ChatGPT.
 * Release date: 23 December 2026
 *
 * Copyright (c) 2026 Hans Leirvik
 * SPDX-License-Identifier: Zlib
 */

#include "profile.hpp"
#include <algorithm>
#include <cmath>
#include <sstream>
#include <stdexcept>

namespace sm {
Profile Profile::parse(std::istream& input) {
    constexpr std::array names{"X", "Y", "Z", "Rx", "Ry", "Rz"};
    Profile profile;
    std::array<bool, 6> seen{};
    std::string line;
    int number = 0;
    auto error = [&](const char* reason) {
        return std::runtime_error("Profile line " + std::to_string(number) + " – " + reason);
    };
    while (std::getline(input, line)) {
        ++number;
        std::istringstream row(line.substr(0, line.find('#')));
        std::string key, value;
        if (!(row >> key)) continue;
        if (key == "button" || key == "knapp") {
            int id;
            if (!(row >> id >> value) || id < 1 || id > 32)
                throw error("expected a button number from 1 to 32 and an action");
            // Accept profiles from the original Norwegian interface.
            if (value == "presisjon") value = "precision";
            if (value == "flytt") value = "translate";
            if (value == "roter") value = "rotate";
            if (value != "precision" && value != "translate" && value != "rotate" && value != "pause" &&
                value != "fit" && value != "zoom_in" && value != "zoom_out" &&
                value != "left90" && value != "right90" &&
                value != "pan" && value != "zoom" && value != "lock_x" &&
                value != "lock_y" && value != "lock_z")
                throw error("unknown button action");
            if (!profile.actions[id-1].empty()) throw error("duplicate button assignment");
            profile.actions[id-1] = value;
        } else {
            const auto it = std::find(names.begin(), names.end(), key);
            if (it == names.end()) throw error("unknown axis or setting");
            const auto i = it - names.begin();
            if (seen[i]) throw error("duplicate axis");
            seen[i] = true;
            auto& a = profile.axes[i];
            if (!(row >> a.gain >> a.deadzone >> value) ||
                !std::isfinite(a.gain) || a.gain < 0 || a.gain > 10 ||
                a.deadzone < 0 || a.deadzone > 349 ||
                (value != "normal" && value != "invert" && value != "inverter"))
                throw error("expected sensitivity 0–10, dead zone 0–349 and normal or invert");
            if (value == "invert" || value == "inverter") a.gain = -a.gain;
        }
        if (row >> value) throw error("too many fields");
    }
    if (input.bad() || !input.eof()) throw std::runtime_error("Could not read profile");
    return profile;
}

std::string_view Profile::action(unsigned button) const {
    if (button < 1 || button > actions.size()) return {};
    return actions[button-1];
}

State Profile::apply(const State& raw) const {
    State result = raw;
    double factor = 1;
    std::array<bool, 6> enabled{true,true,true,true,true,true};
    for (unsigned i = 0; i < actions.size(); ++i) {
        if (!(raw.buttons & (1u << i))) continue;
        if (actions[i] == "precision") factor = 0.25;
        const auto& mode = actions[i];
        if (mode == "pause") enabled.fill(false);
        if (mode == "translate" || mode == "pan" || mode == "zoom")
            enabled[3] = enabled[4] = enabled[5] = false;
        if (mode == "rotate" || mode == "zoom" || mode == "lock_x") enabled[0] = false;
        if (mode == "rotate" || mode == "pan" || mode == "lock_y") enabled[1] = false;
        if (mode == "rotate" || mode == "zoom" || mode == "lock_z") enabled[2] = false;
    }
    for (size_t i = 0; i < axes.size(); ++i) {
        const double x = raw.axes[i];
        const auto& a = axes[i];
        // Subtract the dead zone to avoid a jump at the threshold.
        const double delta = std::max(0.0, std::abs(x) - a.deadzone);
        const double scaled = std::copysign(delta, x) * a.gain * factor;
        result.axes[i] = enabled[i]
            ? static_cast<int>(std::round(std::clamp(scaled, -350.0, 350.0))) : 0;
    }
    return result;
}
}
