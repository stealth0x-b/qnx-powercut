/* odometer_bad.c - the WRONG way: rewrite the live file in place, never fsync.
 *   odometer_bad DATA_DIR LOG_FILE
 * A power cut between truncate and write, or before the cache flushes, loses the reading.
 */
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include "pc_io.h"

static void save(const char *dir, int km) {
    char path[512], line[32];
    snprintf(path, sizeof path, "%s/odometer.csv", dir);
    int fd = pc_open(path, O_WRONLY | O_CREAT | O_TRUNC, 0644);   /* truncates the live file */
    if (fd < 0) return;
    int n = snprintf(line, sizeof line, "%d\n", km);
    pc_write(fd, path, line, (size_t)n);                         /* no fsync: cache only */
    pc_close(fd, path);
}

int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "usage: odometer_bad DATA_DIR LOG_FILE\n"); return 2; }
    pc_io_begin(argv[2], argv[1]);
    int totals[] = {1000, 1500, 2000};
    char buf[512] = "";
    for (int i = 0; i < 3; i++) {
        /* bad app keeps the whole history in the file but rewrites it wholesale */
        char line[32]; snprintf(line, sizeof line, "%d\n", totals[i]); strcat(buf, line);
        char path[512]; snprintf(path, sizeof path, "%s/odometer.csv", argv[1]);
        int fd = pc_open(path, O_WRONLY | O_CREAT | O_TRUNC, 0644);
        if (fd >= 0) { pc_write(fd, path, buf, strlen(buf)); pc_close(fd, path); }
    }
    (void)save;
    pc_io_end();
    return 0;
}
