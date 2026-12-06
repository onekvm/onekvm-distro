/* glibc-only symbols referenced by rusty_v8's riscv64 gnu prebuilt.
 * musl is already 64-bit off_t; the *64 names are header macros, not
 * linker symbols. _GNU_SOURCE is required for pthread_getattr_np.
 */
#ifndef _GNU_SOURCE
#define _GNU_SOURCE
#endif
#include <dirent.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <unistd.h>
#include <wchar.h>

#undef fopen64
#undef open64
#undef fseeko64
#undef ftello64
#undef mmap64
#undef fstat64
#undef stat64
#undef tmpfile64
#undef ftruncate64
#undef readdir64

FILE *fopen64(const char *path, const char *mode)
{
	return fopen(path, mode);
}

int open64(const char *path, int flags, ...)
{
	mode_t mode = 0;

	if (flags & O_CREAT) {
		va_list ap;

		va_start(ap, flags);
		mode = (mode_t)va_arg(ap, int);
		va_end(ap);
	}
	return open(path, flags, mode);
}

int fseeko64(FILE *stream, off_t offset, int whence)
{
	return fseeko(stream, offset, whence);
}

off_t ftello64(FILE *stream)
{
	return ftello(stream);
}

void *mmap64(void *addr, size_t length, int prot, int flags, int fd, off_t offset)
{
	return mmap(addr, length, prot, flags, fd, offset);
}

int fstat64(int fd, struct stat *st)
{
	return fstat(fd, st);
}

int stat64(const char *path, struct stat *st)
{
	return stat(path, st);
}

FILE *tmpfile64(void)
{
	return tmpfile();
}

int ftruncate64(int fd, off_t length)
{
	return ftruncate(fd, length);
}

struct dirent *readdir64(DIR *dirp)
{
	return readdir(dirp);
}

long __sysconf(int name)
{
	return sysconf(name);
}

size_t __mbrlen(const char *s, size_t n, mbstate_t *ps)
{
	return mbrlen(s, n, ps);
}

/* glibc data symbol: main thread stack high address. */
void *__libc_stack_end;

static void init_libc_stack_end(void) __attribute__((constructor));
static void init_libc_stack_end(void)
{
	pthread_attr_t attr;
	void *addr;
	size_t size;

	if (pthread_getattr_np(pthread_self(), &attr) != 0)
		return;
	if (pthread_attr_getstack(&attr, &addr, &size) == 0)
		__libc_stack_end = (char *)addr + size;
	pthread_attr_destroy(&attr);
}

int backtrace(void **buffer, int size)
{
	(void)buffer;
	(void)size;
	return 0;
}

char **backtrace_symbols(void *const *buffer, int size)
{
	(void)buffer;
	(void)size;
	return 0;
}

void backtrace_symbols_fd(void *const *buffer, int size, int fd)
{
	(void)buffer;
	(void)size;
	(void)fd;
}
