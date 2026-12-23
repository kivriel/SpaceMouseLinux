/**
 * @file driver/tests/decode.cpp
 * @brief Test the HID decoder with synthetic motion and button reports,
 * including incomplete and invalid input.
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
#include <iostream>
#include <initializer_list>

int main() {
    sm::State s;
    auto send = [&](std::initializer_list<std::uint8_t> r) {
        return sm::decode({r.begin(), r.size()}, s);
    };
    using Axes = std::array<int, 6>;
    if (!send({1,1,0,255,255,0,128}) || s.axes != Axes{1,-1,-32768,0,0,0}) return 1;
    if (!send({2,255,127,2,0,254,255}) || s.axes != Axes{1,-1,-32768,32767,2,-2}) return 2;
    if (!send({1,0,0,0,0,0,0}) || s.axes != Axes{0,0,0,32767,2,-2}) return 3;
    if (!send({3,5,1,0,128}) || s.buttons != 0x80000105u) return 4;
    if (!send({1,1,0,2,0,3,0,4,0,5,0,6,0}) || s.axes != Axes{1,2,3,4,5,6}) return 5;
    if (send({}) || send({1,2,3}) || send({2,1,2,3,4,5}) || send({3}) ||
        send({1,0,0,0,0,0,0,0}) || send({99})) return 6;
    if (s.axes != Axes{1,2,3,4,5,6} || s.buttons != 0x80000105u) return 7;
    if (!send({3,0,0,0,0}) || s.buttons || s.axes[5] != 6) return 8;
    if (!send({1,0,0,0,0,0,0,0,0,0,0,0,0}) || s.axes != Axes{}) return 9;
    if (!send({3,0})) return 10;
    if (!send({3,1,16,64,252,255,255}) || s.buttons != 0x04401001u) return 11;
    if (send({3,0,0,0,0,0}) || s.buttons != 0x04401001u) return 12;
    if (!send({3,0,0,0,0,0,0}) || s.buttons) return 13;
    std::cout << "Synthetic report tests passed.\n";
}
