#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

/* 1080p NV12 payload, typical KVM frame-copy size. */
#define SZ_NV12 (1920u * 1080u * 3u / 2u)

static const size_t k_sizes[] = {
	64,
	4096,
	65536,
	1024u * 1024u,
	SZ_NV12,
};

static uint64_t
ns_now(void)
{
	struct timespec ts;

	clock_gettime(CLOCK_MONOTONIC, &ts);
	return (uint64_t)ts.tv_sec * 1000000000ull + (uint64_t)ts.tv_nsec;
}

static void *
xalign(size_t n)
{
	void *p = NULL;
	int err = posix_memalign(&p, 64, n ? n : 64);

	if (err || !p) {
		fprintf(stderr, "posix_memalign %zu: %s\n", n,
		    strerror(err ? err : ENOMEM));
		exit(1);
	}
	return p;
}

static void
fill(uint8_t *p, size_t n, uint8_t seed)
{
	for (size_t i = 0; i < n; i++)
		p[i] = (uint8_t)(seed + i * 131u);
}

static int
check_memcpy(uint8_t *dst, uint8_t *src, size_t n)
{
	fill(src, n, 0x5a);
	memset(dst, 0x11, n);
	memcpy(dst, src, n);
	if (memcmp(dst, src, n) != 0) {
		fprintf(stderr, "memcpy mismatch n=%zu\n", n);
		return 1;
	}
	return 0;
}

static int
check_memset(uint8_t *dst, size_t n)
{
	memset(dst, 0xa5, n);
	for (size_t i = 0; i < n; i++) {
		if (dst[i] != 0xa5) {
			fprintf(stderr, "memset mismatch n=%zu i=%zu\n", n, i);
			return 1;
		}
	}
	return 0;
}

static int
check_memmove(uint8_t *buf, size_t n)
{
	if (n < 64)
		return 0;
	fill(buf, n, 0x3c);
	/* Overlap: slide up by 16. */
	memmove(buf + 16, buf, n - 16);
	for (size_t i = 16; i < n; i++) {
		uint8_t expect = (uint8_t)(0x3c + (i - 16) * 131u);

		if (buf[i] != expect) {
			fprintf(stderr, "memmove mismatch n=%zu i=%zu\n", n, i);
			return 1;
		}
	}
	return 0;
}

static double
bench_memcpy(uint8_t *dst, uint8_t *src, size_t n, unsigned rounds)
{
	fill(src, n, 0x7e);
	memcpy(dst, src, n);
	uint64_t t0 = ns_now();
	for (unsigned i = 0; i < rounds; i++)
		memcpy(dst, src, n);
	uint64_t t1 = ns_now();
	/* Keep dst live. */
	if (dst[n / 2] == 0x00 && dst[0] == 0xff)
		abort();
	double sec = (double)(t1 - t0) / 1e9;
	return ((double)n * (double)rounds) / (sec * 1024.0 * 1024.0);
}

static double
bench_memset(uint8_t *dst, size_t n, unsigned rounds)
{
	memset(dst, 0x5c, n);
	uint64_t t0 = ns_now();
	for (unsigned i = 0; i < rounds; i++)
		memset(dst, (int)(i & 0xff), n);
	uint64_t t1 = ns_now();
	if (dst[n / 2] == 0 && n > 2 && dst[1] == 0xff)
		abort();
	double sec = (double)(t1 - t0) / 1e9;
	return ((double)n * (double)rounds) / (sec * 1024.0 * 1024.0);
}

static unsigned
rounds_for(size_t n)
{
	/* Aim for ~0.4s at ~2 GiB/s. */
	double r = (0.4 * 2e9) / (double)n;
	if (r < 8)
		return 8;
	if (r > 200000)
		return 200000;
	return (unsigned)r;
}

int
main(void)
{
	int rc = 0;

	printf("xtheadvector-memcpy-probe libc memcpy/memset @ runtime\n");
	for (size_t i = 0; i < sizeof(k_sizes) / sizeof(k_sizes[0]); i++) {
		size_t n = k_sizes[i];
		/* Extra slack for memmove overlap. */
		uint8_t *src = xalign(n + 64);
		uint8_t *dst = xalign(n + 64);

		rc |= check_memcpy(dst, src, n);
		rc |= check_memset(dst, n);
		rc |= check_memmove(dst, n);
		if (rc) {
			free(src);
			free(dst);
			return 1;
		}

		unsigned rounds = rounds_for(n);
		double cpy = bench_memcpy(dst, src, n, rounds);
		double set = bench_memset(dst, n, rounds);
		printf("n=%zu rounds=%u memcpy=%.1f MiB/s memset=%.1f MiB/s\n",
		    n, rounds, cpy, set);
		free(src);
		free(dst);
	}
	puts("PASS");
	return 0;
}
