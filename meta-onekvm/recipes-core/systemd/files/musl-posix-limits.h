#ifndef ONEKVM_MUSL_POSIX_LIMITS_H
#define ONEKVM_MUSL_POSIX_LIMITS_H

/*
 * Forced onto every systemd translation unit on musl. glibc exposes these
 * via stdio.h/limits.h; musl keeps them behind feature-test macros, and
 * several systemd headers use them without including limits.h.
 * Values match musl 1.2.6.
 */
#ifndef HOST_NAME_MAX
#define HOST_NAME_MAX 255
#endif
#ifndef LINE_MAX
#define LINE_MAX 4096
#endif
#ifndef LOGIN_NAME_MAX
#define LOGIN_NAME_MAX 256
#endif
#ifndef TTY_NAME_MAX
#define TTY_NAME_MAX 32
#endif
#ifndef NAME_MAX
#define NAME_MAX 255
#endif
#ifndef PATH_MAX
#define PATH_MAX 4096
#endif
#ifndef IOV_MAX
#define IOV_MAX 1024
#endif
#ifndef PIPE_BUF
#define PIPE_BUF 4096
#endif
#ifndef ARG_MAX
#define ARG_MAX 131072
#endif
#ifndef NGROUPS_MAX
#define NGROUPS_MAX 32
#endif
#ifndef SYMLOOP_MAX
#define SYMLOOP_MAX 40
#endif
#ifndef PTHREAD_STACK_MIN
#define PTHREAD_STACK_MIN 2048
#endif
#ifndef PTHREAD_KEYS_MAX
#define PTHREAD_KEYS_MAX 128
#endif
#ifndef PTHREAD_DESTRUCTOR_ITERATIONS
#define PTHREAD_DESTRUCTOR_ITERATIONS 4
#endif
#ifndef TZNAME_MAX
#define TZNAME_MAX 6
#endif
#ifndef _POSIX_TZNAME_MAX
#define _POSIX_TZNAME_MAX 6
#endif
#ifndef _POSIX_PATH_MAX
#define _POSIX_PATH_MAX 256
#endif
#ifndef _POSIX_HOST_NAME_MAX
#define _POSIX_HOST_NAME_MAX 255
#endif
#ifndef _POSIX_LOGIN_NAME_MAX
#define _POSIX_LOGIN_NAME_MAX 9
#endif
#ifndef _POSIX_TTY_NAME_MAX
#define _POSIX_TTY_NAME_MAX 9
#endif
#ifndef _POSIX_ARG_MAX
#define _POSIX_ARG_MAX 4096
#endif
#ifndef _POSIX_PIPE_BUF
#define _POSIX_PIPE_BUF 512
#endif

#endif
