/**
 * @file testprogram/src/main.cpp
 * @brief Display axes, buttons and report rates in the terminal using
 * raw input or an optional movement profile.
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
#include <fstream>
#include <optional>
#include <chrono>
#include <csignal>
#include <iostream>

using namespace std::chrono_literals;
using Clock = std::chrono::steady_clock;
volatile std::sig_atomic_t stop = 0;

void display(const sm::State& state, std::uint64_t count, long rate,
             const std::optional<sm::Profile>& profile) {
    const auto& a = state.axes;
    std::cout << "\r\033[KX " << a[0] << "  Y " << a[1] << "  Z " << a[2]
              << "  Rx " << a[3] << "  Ry " << a[4] << "  Rz " << a[5]
              << "\n\r\033[KButtons";
    if (!state.buttons) std::cout << " none";
    for (int i = 0; i < 32; ++i)
        if (state.buttons & (1u << i)) {
            std::cout << ' ' << i + 1;
            if (profile && !profile->action(i + 1).empty())
                std::cout << '(' << profile->action(i + 1) << ')';
        }
    std::cout << "\n\r\033[KValid reports " << count << "  HID/s " << rate << std::flush;
}

int main(int argc, char** argv) try {
    std::cout << "3D Space Mouse Driver\nDeveloped by Hans Leirvik with assistance from ChatGPT.\n";
    std::optional<sm::Profile> profile;
    if (argc == 3 && (std::string_view(argv[1]) == "--profile" || std::string_view(argv[1]) == "--profil")) {
        std::ifstream file(argv[2]);
        if (!file) throw std::runtime_error(std::string("Cannot open profile ") + argv[2]);
        profile = sm::Profile::parse(file);
        std::cout << "Adjusted values using profile " << argv[2] << '\n';
    } else if (argc != 1) {
        std::cout << "Usage: spacemouse-test [--profile FILE]\nRaw values are shown by default.\n";
        return argc == 2 && std::string_view(argv[1]) == "--help" ? 0 : 1;
    }
    std::signal(SIGINT, [](int) { stop = 1; });
    sm::Device device;
    std::cout << "Device found  " << device.description()
              << "\nWaiting for data – move the cap (Ctrl+C to exit)\n" << std::flush;
    sm::State state;
    std::uint64_t valid = 0, received = 0;
    auto start = Clock::now(), next = start;
    long rate = 0;
    bool shown = false, dirty = false;
    while (!stop) {
        const auto result = device.receive(state, 20);
        if (result != sm::Result::timeout) ++received;
        if (result == sm::Result::valid) {
            ++valid;
            dirty = true;
        }
        const auto now = Clock::now();
        if (now - start >= 1s) {
            rate = static_cast<long>(received / std::chrono::duration<double>(now-start).count() + 0.5);
            received = 0;
            start = now;
            dirty = true;
        }
        if (valid && dirty && now >= next) {
            if (shown) std::cout << "\033[2A";
            else std::cout << "Receiving data\n";
            display(profile ? profile->apply(state) : state, valid, rate, profile);
            shown = true;
            dirty = false;
            next = now + 33334us;
        }
    }
    std::cout << "\nStopped.\n";
} catch (const std::exception& e) {
    std::cerr << '\n' << e.what() << '\n';
    return 1;
}
