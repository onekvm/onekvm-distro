/* SPDX-License-Identifier: MIT */
#define _GNU_SOURCE
#include "discovery-schedule.h"
#include <systemd/sd-bus.h>
#include <errno.h>
#include <limits.h>
#include <linux/netlink.h>
#include <linux/rtnetlink.h>
#include <poll.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>

#ifndef DISCOVERY_REPORTER
#define DISCOVERY_REPORTER "/usr/bin/onekvm-discovery"
#endif
static volatile sig_atomic_t stopping, child;

static uint64_t seconds_now(void) {
    struct timespec time;
    clock_gettime(CLOCK_BOOTTIME, &time);
    return (uint64_t)time.tv_sec;
}

static void stop(int signal_number) {
    (void)signal_number;
    stopping = 1;
    if (child > 0) kill(child, SIGTERM);
}

static int changed(sd_bus_message *message, void *userdata, sd_bus_error *error) {
    (void)message; (void)error;
    *(int *)userdata = 1;
    return 0;
}

static sd_bus *connect_bus(int *dirty) {
    sd_bus *bus = NULL;
    if (sd_bus_open_system(&bus) < 0) return NULL;
    int result = sd_bus_add_match(bus, NULL,
        "type='signal',sender='org.onekvm.Core1',path='/org/onekvm/Core1/Status',"
        "interface='org.onekvm.Core1.Status',member='ConfigChanged'", changed, dirty);
    if (result >= 0) result = sd_bus_add_match(bus, NULL,
        "type='signal',sender='org.freedesktop.DBus',interface='org.freedesktop.DBus',"
        "member='NameOwnerChanged',arg0='org.onekvm.Core1'", changed, dirty);
    if (result < 0) { sd_bus_unref(bus); return NULL; }
    return bus;
}

static int network_socket(void) {
    int fd = socket(AF_NETLINK, SOCK_RAW | SOCK_CLOEXEC | SOCK_NONBLOCK, NETLINK_ROUTE);
    if (fd < 0) return -1;
    struct sockaddr_nl address = {.nl_family = AF_NETLINK,
        .nl_groups = RTMGRP_LINK | RTMGRP_IPV4_IFADDR};
    if (bind(fd, (struct sockaddr *)&address, sizeof(address)) < 0) { close(fd); return -1; }
    return fd;
}

static void report(const char *path) {
    pid_t pid = fork();
    if (pid < 0) return;
    if (!pid) {
        execl(DISCOVERY_REPORTER, "onekvm-discovery", "--state", path, (char *)NULL);
        _exit(127);
    }
    child = pid;
    if (stopping) kill(pid, SIGTERM);
    while (waitpid(pid, NULL, 0) < 0 && errno == EINTR) {}
    child = 0;
}

int main(int argc, char **argv) {
    if (argc != 3 || strcmp(argv[1], "--state")) return 2;
    FILE *file = fopen("/proc/sys/kernel/random/boot_id", "r");
    char boot[64];
    if (!file) return 1;
    int valid = fscanf(file, "%63s", boot);
    fclose(file);
    if (valid != 1) return 1;
    struct sigaction action = {.sa_handler = stop};
    sigemptyset(&action.sa_mask);
    sigaction(SIGTERM, &action, NULL);
    sigaction(SIGINT, &action, NULL);
    int dirty = 1;
    int network = network_socket();
    sd_bus *bus = connect_bus(&dirty);
    uint64_t due = seconds_now(), bus_retry = seconds_now() + 30, network_retry = seconds_now() + 30;
    while (!stopping) {
        uint64_t now = seconds_now();
        if (!bus && now >= bus_retry) {
            bus = connect_bus(&dirty);
            bus_retry = now + 30;
            if (bus) dirty = 1;
        }
        if (network < 0 && now >= network_retry) {
            network = network_socket();
            network_retry = now + 30;
        }
        if (bus) {
            int result;
            while ((result = sd_bus_process(bus, NULL)) > 0) {}
            if (result < 0) { bus = sd_bus_unref(bus); bus_retry = now + 30; }
        }
        if (dirty || now >= due) {
            dirty = 0;
            report(argv[2]);
            now = seconds_now();
            due = next_check(argv[2], boot, now);
        }
        if (stopping) break;
        uint64_t wake = due;
        if (!bus && bus_retry < wake) wake = bus_retry;
        if (network < 0 && network_retry < wake) wake = network_retry;
        int timeout = wake > now ? (int)((wake - now) * 1000) : 0;
        if (timeout > 600000) timeout = 600000;
        if (bus) {
            uint64_t bus_due;
            struct timespec time;
            clock_gettime(CLOCK_MONOTONIC, &time);
            uint64_t monotonic = (uint64_t)time.tv_sec * 1000000 + time.tv_nsec / 1000;
            if (sd_bus_get_timeout(bus, &bus_due) >= 0 && bus_due != UINT64_MAX) {
                uint64_t remaining = bus_due > monotonic ? (bus_due - monotonic + 999) / 1000 : 0;
                if (remaining < (uint64_t)timeout) timeout = (int)remaining;
            }
        }
        struct pollfd fds[] = {{network, POLLIN, 0},
            {bus ? sd_bus_get_fd(bus) : -1, bus ? sd_bus_get_events(bus) : 0, 0}};
        int result = poll(fds, 2, timeout);
        if (result < 0 && errno != EINTR) break;
        if (fds[0].revents & POLLIN) {
            char data[8192];
            while (recv(network, data, sizeof(data), 0) >= 0) {}
            dirty = 1;
        }
        if (fds[0].revents & (POLLERR | POLLHUP | POLLNVAL)) {
            close(network); network = -1; network_retry = seconds_now() + 30;
            dirty = 1;
        }
    }
    if (network >= 0) close(network);
    sd_bus_unref(bus);
    return stopping ? 0 : 1;
}
