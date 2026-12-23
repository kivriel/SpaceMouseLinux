/**
 * @file skrivebord/monitor.cpp
 * @brief Expose the C++ driver through a C interface used by the Python
 * monitor and Onshape bridge to load settings and sample the mouse.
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
#include <cstdio>
#include <fstream>
#include <optional>
#include <sstream>

// One GTK window reads one device on the main thread.
namespace {
std::optional<sm::Device> device;
sm::State raw;
std::uint32_t presses = 0;
sm::Profile profile;
}

extern "C" {
bool connect_mouse(char* message, size_t length) noexcept {
    try {
        device.emplace();
        raw = {};
        std::snprintf(message, length, "%s", device->description().c_str());
        return true;
    } catch (const std::exception& e) {
        std::snprintf(message, length, "%s", e.what());
        return false;
    }
}

bool load_profile(const char* path, char* message, size_t length) noexcept {
    try {
        std::ifstream file(path);
        if (!file) throw std::runtime_error("Cannot open standard.conf");
        profile = sm::Profile::parse(file);
        return true;
    } catch (const std::exception& e) {
        std::snprintf(message, length, "%s", e.what());
        return false;
    }
}

bool load_settings(const char* text, char* message, size_t length) noexcept {
    try {
        std::istringstream input(text);
        profile = sm::Profile::parse(input);
        return true;
    } catch (const std::exception& e) {
        std::snprintf(message, length, "%s", e.what());
        return false;
    }
}

int sample_mouse(bool adjusted, int* axes, std::uint32_t* buttons,
                 int* received, char* message, size_t length) noexcept {
    if (!device) return -1;
    try {
        presses = 0;
        int valid = 0;
        *received = 0;
        // Limit work per frame to keep the window responsive.
        for (int i = 0; i < 128; ++i) {
            auto previous = raw.buttons;
            auto result = device->receive(raw, 0);
            if (result == sm::Result::timeout) break;
            presses |= raw.buttons & ~previous;
            ++*received;
            if (result == sm::Result::valid) ++valid;
        }
        auto state = adjusted ? profile.apply(raw) : raw;
        std::copy(state.axes.begin(), state.axes.end(), axes);
        *buttons = state.buttons;
        return valid;
    } catch (const std::exception& e) {
        device.reset();
        std::snprintf(message, length, "%s", e.what());
        return -1;
    }
}

// Include brief presses even when the release is in the same poll.
std::uint32_t pressed_buttons() noexcept { return presses; }

const char* button_action(unsigned id) noexcept {
    return profile.action(id).data();
}
}
