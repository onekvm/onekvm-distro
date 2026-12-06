#define _GNU_SOURCE
#include "../files/discovery-schedule.h"
#include <assert.h>
#include <stdlib.h>

static void schedule(const char *path, unsigned long long due, const char *boot) {
    FILE *file = fopen(path, "w");
    assert(file);
    fprintf(file, "2 %s %064d %llu 30 1\n", boot, 0, due);
    fclose(file);
}

int main(void) {
    char path[] = "/tmp/onekvm-discovery-schedule-XXXXXX";
    int fd = mkstemp(path);
    assert(fd >= 0);
    close(fd);
    schedule(path, 600, "boot");
    assert(next_check(path, "boot", 100) == 600);
    assert(next_check(path, "other-boot", 100) == 130);
    schedule(path, 900, "boot");
    assert(next_check(path, "boot", 100) == 130);
    schedule(path, 10, "boot");
    assert(next_check(path, "boot", 100) == 130);
    FILE *file = fopen(path, "w");
    fputs("invalid schedule", file); fclose(file);
    assert(next_check(path, "boot", 100) == 130);
    unlink(path);
    assert(next_check(path, "boot", 100) == 130);
    assert(symlink("/etc/passwd", path) == 0);
    assert(next_check(path, "boot", 100) == 130);
    unlink(path);
}
