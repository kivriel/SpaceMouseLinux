/**
 * @file driver/tests/profile.cpp
 * @brief Test profile parsing, axis limits, button actions and rejection
 * of invalid settings without connecting a physical device.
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
#include <sstream>
#include <stdexcept>

int main() {
    std::istringstream config(
        "X 2 10 invert # test\nY 0.5 0 normal\nRz 1 5 invert\n"
        "button 1 precision\nbutton 24 translate\nbutton 26 rotate\nbutton 32 pause\n");
    auto p = sm::Profile::parse(config);
    std::istringstream fit("button 2 fit");
    if (sm::Profile::parse(fit).action(2) != "fit") return 11;
    using Axes = std::array<int, 6>;
    sm::State raw{{-110,80,-40,20,-16,25},0};
    const Axes expected{200,40,-40,20,-16,-20};
    if (p.apply(raw).axes != expected || raw.axes[0] != -110) return 1;
    raw.buttons = 1;
    if (p.apply(raw).axes != Axes{50,10,-10,5,-4,-5}) return 2;
    raw.buttons = 1u << 23;
    if (p.apply(raw).axes != Axes{200,40,-40,0,0,0}) return 3;
    raw.buttons = 1u << 25;
    if (p.apply(raw).axes != Axes{0,0,0,20,-16,-20}) return 4;
    raw.buttons |= 1u << 23;
    if (p.apply(raw).axes != Axes{}) return 5;
    raw.buttons = 1u << 31;
    if (p.apply(raw).axes != Axes{} || p.apply(raw).buttons != raw.buttons) return 6;
    raw.buttons = 0;
    if (p.apply(raw).axes != expected) return 7;
    for (int x : {-10,0,9,10,11,350,-350}) {
        raw.axes[0] = x;
        int target = x == 350 ? -350 : x == -350 ? 350 : x == 11 ? -2 : 0;
        if (p.apply(raw).axes[0] != target) return 8;
    }
    std::istringstream filters("button 1 pan\nbutton 2 zoom\nbutton 3 lock_x\n"
                               "button 5 lock_y\nbutton 6 lock_z\n");
    auto modes = sm::Profile::parse(filters);
    sm::State test{{1,2,3,4,5,6}, 1};
    if (modes.apply(test).axes != Axes{1,0,3,0,0,0}) return 12;
    test.buttons = 2;
    if (modes.apply(test).axes != Axes{0,2,0,0,0,0}) return 13;
    test.buttons = 4 | 16 | 32;
    if (modes.apply(test).axes != Axes{0,0,0,4,5,6}) return 14;
    for (auto bad : {"X 1 -1 normal", "X 1 350 normal", "X 11 0 normal",
                     "button 33 pause", "button 0 translate", "button 2 invalid",
                     "Y 1 0 normal\nY 2 0 normal", "button 1 pause\nbutton 1 translate",
                     "Rx 1 1 normal invalid", "Y nan 0 normal", "unknown"}) {
        std::istringstream input(bad);
        try { sm::Profile::parse(input); return 9; }
        catch (const std::runtime_error&) {}
    }
}
