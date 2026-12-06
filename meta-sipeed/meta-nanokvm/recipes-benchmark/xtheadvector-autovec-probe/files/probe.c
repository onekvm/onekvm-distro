#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#ifndef N
#define N 256
#endif

__attribute__((noinline)) void
add_i32(int *restrict a, const int *restrict b, const int *restrict c, int n)
{
	for (int i = 0; i < n; i++)
		a[i] = b[i] + c[i];
}

__attribute__((noinline)) void
add_f32(float *restrict a, const float *restrict b, const float *restrict c,
	int n)
{
	for (int i = 0; i < n; i++)
		a[i] = b[i] + c[i];
}

static int
check_i32(void)
{
	int a[N], b[N], c[N];

	for (int i = 0; i < N; i++) {
		b[i] = i * 3 - 40;
		c[i] = 1000 - i;
	}
	add_i32(a, b, c, N);
	for (int i = 0; i < N; i++) {
		if (a[i] != b[i] + c[i]) {
			fprintf(stderr, "i32 mismatch at %d: %d\n", i, a[i]);
			return 1;
		}
	}
	return 0;
}

static int
check_f32(void)
{
	float a[N], b[N], c[N];

	for (int i = 0; i < N; i++) {
		b[i] = (float)i * 0.5f;
		c[i] = 3.0f - (float)i;
	}
	add_f32(a, b, c, N);
	for (int i = 0; i < N; i++) {
		if (a[i] != b[i] + c[i]) {
			fprintf(stderr, "f32 mismatch at %d: %f\n", i, a[i]);
			return 1;
		}
	}
	return 0;
}

int
main(void)
{
	if (check_i32() || check_f32())
		return 1;
	puts("PASS");
	return 0;
}
