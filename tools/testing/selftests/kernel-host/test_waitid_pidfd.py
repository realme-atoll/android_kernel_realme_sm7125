#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Exercise waitid dispatch, nonblocking semantics and pid reference ownership."""
from test_helpers import ROOT, function_body, run_c

run_c((ROOT / 'include/uapi/linux/wait.h').read_text() + r'''
#include <assert.h>
#include <stdint.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#define IS_ERR(p) ((uintptr_t)(p) >= (uintptr_t)-4095)
#define PTR_ERR(p) ((intptr_t)(p))
#define O_NONBLOCK 04000
enum pid_type { PIDTYPE_PID, PIDTYPE_PGID, PIDTYPE_MAX };
struct pid { int refs; } child, numeric;
struct wait_opts {
    enum pid_type wo_type;
    struct pid *wo_pid;
    int wo_flags;
    void *wo_info, *wo_rusage;
};
static struct pid *pidfd_get_pid(unsigned int fd, unsigned int *flags) {
    if (fd > 1) return (struct pid *)(intptr_t)-EBADF;
    *flags = fd == 1 ? O_NONBLOCK : 0;
    child.refs++;
    return &child;
}
static struct pid *find_get_pid(int nr) {
    assert(nr == 7);
    numeric.refs++;
    return &numeric;
}
static void put_pid(struct pid *p) {
    if (p) assert(--p->refs == 0);
}
static struct wait_opts last;
static int result;
static long do_wait(struct wait_opts *wo) {
    last = *wo;
    return result;
}
static long kernel_waitid(int which, int upid, void *infop, int options, void *ru)
''' + function_body('kernel/exit.c', 'kernel_waitid') + r'''
#define check(type, id, flags) kernel_waitid(type, id, NULL, flags, NULL)
int main(void) {
    assert(P_PIDFD == 3);
    assert(check(P_PIDFD, INT_MAX, WEXITED | WNOHANG) == -EBADF);
    assert(check(P_PIDFD, -1, WEXITED) == -EINVAL);
    assert(check(P_PIDFD, 0, WNOHANG) == -EINVAL);
    assert(check(P_PIDFD, 1, WEXITED) == -EAGAIN);
    assert(last.wo_flags == (WEXITED | WNOHANG));
    assert(check(P_PIDFD, 1, WEXITED | WNOHANG) == 0);
    result = -ECHILD;
    assert(check(P_PIDFD, 1, WEXITED) == -ECHILD);
    result = 42;
    assert(check(P_PIDFD, 0, WEXITED | WNOWAIT) == 42);
    assert(last.wo_pid == &child && last.wo_type == PIDTYPE_PID);
    assert(last.wo_flags == (WEXITED | WNOWAIT));
    assert(check(P_PID, 7, WEXITED) == 42);
    assert(last.wo_pid == &numeric && last.wo_type == PIDTYPE_PID);
    assert(check(P_PGID, 7, WSTOPPED) == 42);
    assert(last.wo_pid == &numeric && last.wo_type == PIDTYPE_PGID);
    assert(check(P_ALL, 0, WEXITED) == 42);
    assert(!last.wo_pid && last.wo_type == PIDTYPE_MAX);
    assert(!numeric.refs && !child.refs);
    puts("waitid pidfd tests passed");
}
''')
