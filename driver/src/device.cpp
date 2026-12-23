/**
 * @file driver/src/device.cpp
 * @brief Find the SpaceMouse Pro on Linux, verify its USB identity and
 * read HID reports with a caller-supplied timeout.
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
#include <cerrno>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <unistd.h>

namespace fs = std::filesystem;

sm::Device::Device() {
    const fs::path root("/sys/class/hidraw");
    if (!fs::is_directory(root))
        throw std::runtime_error("No hidraw entries in sysfs. Check Linux hidraw support.");
    for (const auto& entry : fs::directory_iterator(root)) {
        std::ifstream properties(entry.path() / "device/uevent");
        std::string line, name;
        bool match = false;
        while (std::getline(properties, line)) {
            if (line == "HID_ID=0003:0000046D:0000C62B") match = true;
            if (line.starts_with("HID_NAME=")) name = line.substr(9);
        }
        if (!match) continue;
        const auto path = "/dev/" + entry.path().filename().string();
        info = name + "  USB 046d:c62b  " + path;
        fd = open(path.c_str(), O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
        if (fd < 0) {
            if (errno == EACCES || errno == EPERM)
                throw std::runtime_error("Read access denied for " + info);
            throw std::runtime_error("Could not open " + info + ". Check the connection.");
        }
        // The device number may have been reused since the sysfs lookup.
        hidraw_devinfo id{};
        if (ioctl(fd, HIDIOCGRAWINFO, &id) == 0 && id.bustype == BUS_USB &&
            id.vendor == 0x046d && static_cast<std::uint16_t>(id.product) == 0xc62b)
            return;
        close(fd);
        fd = -1;
        throw std::runtime_error("Could not verify the USB ID of " + path);
    }
    throw std::runtime_error("No wired SpaceMouse Pro (046d:c62b) found. Check the USB cable.");
}

sm::Device::~Device() { close(fd); }

sm::Result sm::Device::receive(State& state, int timeout_ms) {
    pollfd p{fd, POLLIN, 0};
    const int ready = poll(&p, 1, timeout_ms);
    if (ready == 0 || (ready < 0 && errno == EINTR)) return Result::timeout;
    if (ready < 0 || (p.revents & (POLLERR | POLLHUP | POLLNVAL)))
        throw std::runtime_error("Lost connection to SpaceMouse Pro.");
    std::uint8_t bytes[256];
    const auto n = read(fd, bytes, sizeof bytes);
    if (n < 0 && (errno == EINTR || errno == EAGAIN)) return Result::timeout;
    if (n <= 0) throw std::runtime_error("Read failed. Is the device disconnected?");
    return decode({bytes, static_cast<size_t>(n)}, state) ? Result::valid : Result::unknown;
}
