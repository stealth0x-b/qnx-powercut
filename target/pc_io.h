/* pc_io.h - record durability-relevant file operations for qnx-powercut.
 *
 * Include this header and use pc_* in place of open/write/pwrite/fsync/fdatasync/
 * rename/unlink/close. Every call is appended to a JSON-lines log (one object per line):
 *   {"op":"write","path":"odometer.csv","offset":0,"length":5,"data":"31303030..."}
 * Paths are logged RELATIVE to a data root you set with pc_io_begin(); nothing absolute
 * leaves the log. Payload bytes are captured up to PC_MAX_PAYLOAD so the host can replay
 * exactly what the medium would hold. No network, no threads: it only wraps libc calls.
 *
 * Build: plain C11, works on QNX 8.0 and on a host for testing.
 */
#ifndef PC_IO_H
#define PC_IO_H
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

#ifndef PC_MAX_PAYLOAD
#define PC_MAX_PAYLOAD 4096
#endif

static FILE *pc_log_fp = NULL;
static const char *pc_root = "";

static inline void pc_io_begin(const char *log_path, const char *data_root) {
    pc_log_fp = fopen(log_path, "we");
    pc_root = data_root ? data_root : "";
}
static inline void pc_io_end(void) {
    if (pc_log_fp) { fflush(pc_log_fp); fclose(pc_log_fp); pc_log_fp = NULL; }
}

static inline const char *pc_rel(const char *path) {
    size_t n = strlen(pc_root);
    if (n && strncmp(path, pc_root, n) == 0) {
        path += n;
        while (*path == '/') path++;
    }
    return path;
}

static inline void pc_emit(const char *op, const char *path, long off,
                           const void *data, size_t len) {
    if (!pc_log_fp) return;
    fprintf(pc_log_fp, "{\"op\":\"%s\",\"path\":\"%s\",\"offset\":%ld,\"length\":%zu",
            op, pc_rel(path), off, len);
    if (data && len) {
        size_t cap = len < (size_t)PC_MAX_PAYLOAD ? len : (size_t)PC_MAX_PAYLOAD;
        fprintf(pc_log_fp, ",\"data\":\"");
        const unsigned char *b = (const unsigned char *)data;
        for (size_t i = 0; i < cap; i++) fprintf(pc_log_fp, "%02x", b[i]);
        fprintf(pc_log_fp, "\"");
    }
    fprintf(pc_log_fp, "}\n");
    fflush(pc_log_fp);
}

static inline int pc_open(const char *path, int flags, int mode) {
    int fd = open(path, flags, mode);
    pc_emit("open", path, 0, NULL, 0);
    if (flags & O_TRUNC) pc_emit("truncate", path, 0, NULL, 0);
    return fd;
}
static inline ssize_t pc_write(int fd, const char *path, const void *buf, size_t n) {
    ssize_t r = write(fd, buf, n);
    pc_emit("write", path, 0, buf, n);
    return r;
}
static inline ssize_t pc_pwrite(int fd, const char *path, const void *buf, size_t n, long off) {
    ssize_t r = pwrite(fd, buf, n, off);
    pc_emit("pwrite", path, off, buf, n);
    return r;
}
static inline int pc_fsync(int fd, const char *path) {
    int r = fsync(fd);
    pc_emit("fsync", path, 0, NULL, 0);
    return r;
}
static inline int pc_fdatasync(int fd, const char *path) {
    int r = fdatasync(fd);
    pc_emit("fdatasync", path, 0, NULL, 0);
    return r;
}
static inline int pc_rename(const char *from, const char *to) {
    int r = rename(from, to);
    const char *rto = pc_rel(to);
    pc_emit("rename", from, 0, rto, strlen(rto));
    return r;
}
static inline int pc_unlink(const char *path) {
    int r = unlink(path);
    pc_emit("unlink", path, 0, NULL, 0);
    return r;
}
static inline int pc_close(int fd, const char *path) {
    int r = close(fd);
    pc_emit("close", path, 0, NULL, 0);
    return r;
}
#endif
