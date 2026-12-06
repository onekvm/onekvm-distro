/* SPDX-License-Identifier: MIT */
#pragma once
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

/* A malformed, stale or foreign schedule gets a bounded retry, never a spin. */
static uint64_t next_check(const char *path, const char *boot, uint64_t now) {
    int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return now + 30;
    struct stat info;
    if (fstat(fd, &info) || !S_ISREG(info.st_mode) || info.st_uid != getuid() || info.st_size > 255) {
        close(fd); return now + 30;
    }
    FILE *file = fdopen(fd, "r");
    if (!file) { close(fd); return now + 30; }
    unsigned version = 0, flags = 0;
    char saved_boot[64], fingerprint[65], extra;
    unsigned long long due = 0, retry = 0;
    int fields = fscanf(file, "%u %63s %64s %llu %llu %u %c", &version, saved_boot, fingerprint, &due, &retry, &flags, &extra);
    fclose(file);
    if (fields != 6 || version != 2 || strcmp(saved_boot, boot) || strlen(fingerprint) != 64 ||
        strspn(fingerprint, "0123456789abcdef") != 64 || flags > 3 ||
        !(retry == 30 || retry == 60 || retry == 120 || retry == 240 || retry == 480 || retry == 600) ||
        due <= now || due > now + 600) return now + 30;
    return due;
}
