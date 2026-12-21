// SPDX-License-Identifier: GPL-3.0-only
// Small initramfs mapper. Trust the slot's boot artifact, never a filesystem
// superblock or an offset supplied by the data device.
#define _FILE_OFFSET_BITS 64
#include <errno.h>
#include <fcntl.h>
#include <linux/dm-ioctl.h>
#include <linux/fs.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>

#define BLOCK 4096U
#define MAX_BLOCKS (1024U * 1024U * 1024U / BLOCK)
#define NAME "onekvm-root"

struct layout {
    unsigned data, protected, total;
    char digest[65];
};

static int read_layout(struct layout *layout)
{
    char line[100];
    int used = 0;
    FILE *file = fopen("/etc/onekvm-root-verity", "r");
    if (!file && errno == ENOENT)
        file = fopen("/proc/device-tree/onekvm,root-verity", "r");
    if (!file)
        return -1;
    size_t len = fread(line, 1, sizeof(line), file);
    int failed = ferror(file);
    fclose(file);
    if (failed || !len || len == sizeof(line))
        return -1;
    // DT strings end in NUL. The initramfs file ends in a newline.
    if (line[len-1] != '\0' && line[len-1] != '\n')
        return -1;
    line[len-1] = '\0';
    if (sscanf(line, "v1 %6u %64[0123456789abcdef]%n",
               &layout->data, layout->digest, &used) != 2 ||
        (size_t)used != len-1 || strlen(layout->digest) != 64 ||
        layout->data < 2 || layout->data > MAX_BLOCKS)
        return -1;

    // verity v1, SHA-256, 128 digests/block. RS(255,253) covers the
    // filesystem and every level of the tree, including the root block.
    layout->protected = layout->data;
    for (unsigned n = layout->data; n > 1; ) {
        n = (n + 127) / 128;
        layout->protected += n;
    }
    layout->total = layout->protected + 2 * ((layout->protected + 252) / 253);
    return layout->total <= MAX_BLOCKS ? 0 : -1;
}

struct request {
    struct dm_ioctl dm;
    struct dm_target_spec target;
    char params[512];
};

static void init_request(struct request *req)
{
    memset(req, 0, sizeof(*req));
    req->dm.version[0] = DM_VERSION_MAJOR;
    req->dm.data_size = sizeof(*req);
    req->dm.data_start = sizeof(req->dm);
    strcpy(req->dm.name, NAME);
}

static int map_slot(int control, const char *slot, const struct layout *layout)
{
    struct stat st;
    uint64_t bytes;
    int fd = open(slot, O_RDONLY | O_CLOEXEC);
    if (fd < 0)
        return -1;
    if (fstat(fd, &st) || !S_ISBLK(st.st_mode) ||
        ioctl(fd, BLKGETSIZE64, &bytes) || bytes < layout->total * BLOCK) {
        close(fd);
        errno = EINVAL;
        return -1;
    }
    close(fd);
    char device[32];
    snprintf(device, sizeof(device), "%u:%u", major(st.st_rdev), minor(st.st_rdev));
    struct request req;
    init_request(&req);
    if (ioctl(control, DM_DEV_CREATE, &req))
        return -1;
    unsigned index = minor(req.dm.dev);
    init_request(&req);
    req.dm.flags = DM_READONLY_FLAG;
    req.dm.target_count = 1;
    req.target.length = (uint64_t)layout->data * (BLOCK / 512);
    strcpy(req.target.target_type, "verity");
    int len = snprintf(req.params, sizeof(req.params),
        "1 %s %s 4096 4096 %u %u sha256 %s - 8 use_fec_from_device %s "
        "fec_blocks %u fec_start %u fec_roots 2",
        device, device, layout->data, layout->data, layout->digest,
        device, layout->protected, layout->protected);
    if (len < 0 || (size_t)len >= sizeof(req.params)) {
        errno = EOVERFLOW;
        goto fail;
    }
    req.target.next = (sizeof(req.target) + len + 1 + 7) & ~7U;
    if (ioctl(control, DM_TABLE_LOAD, &req))
        goto fail;
    init_request(&req);
    if (ioctl(control, DM_DEV_SUSPEND, &req))
        goto fail;
    // devtmpfs provides dm-N before udev is running.
    printf("/dev/dm-%u\n", index);
    return 0;

fail: {
    int saved = errno;
    init_request(&req);
    ioctl(control, DM_DEV_REMOVE, &req);
    errno = saved;
    return -1;
}
}

int main(int argc, char **argv)
{
    struct layout layout;
    if (read_layout(&layout)) {
        fprintf(stderr, "Missing or invalid OneKVM root verity metadata\n");
        return 1;
    }
    if (argc == 2 && !strcmp(argv[1], "size")) {
        printf("%u\n", layout.total * BLOCK);
        return 0;
    }
    int control = open("/dev/mapper/control", O_RDWR | O_CLOEXEC);
    if (control < 0) {
        perror("device-mapper control");
        return 1;
    }
    int rc;
    if (argc == 3 && !strcmp(argv[1], "open")) {
        rc = map_slot(control, argv[2], &layout);
    } else if (argc == 2 && !strcmp(argv[1], "close")) {
        struct request req;
        init_request(&req);
        rc = ioctl(control, DM_DEV_REMOVE, &req);
    } else {
        fprintf(stderr, "usage: onekvm-root-verity size | open DEVICE | close\n");
        return 2;
    }
    if (rc)
        perror("OneKVM root verity mapping");
    close(control);
    return rc != 0;
}
