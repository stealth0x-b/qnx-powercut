/* odometer_good.c - the RIGHT way: temp file + fsync + atomic rename + directory fsync.
 *   odometer_good DATA_DIR LOG_FILE
 * After each update the live file always holds a complete, flushed value.
 */
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include "pc_io.h"

int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "usage: odometer_good DATA_DIR LOG_FILE\n"); return 2; }
    pc_io_begin(argv[2], argv[1]);
    int totals[] = {1000, 1500, 2000};
    char buf[512] = "";
    for (int i = 0; i < 3; i++) {
        char line[32]; snprintf(line, sizeof line, "%d\n", totals[i]); strcat(buf, line);
        char tmp[512], dst[512];
        snprintf(tmp, sizeof tmp, "%s/odometer.csv.tmp", argv[1]);
        snprintf(dst, sizeof dst, "%s/odometer.csv", argv[1]);
        int fd = pc_open(tmp, O_WRONLY | O_CREAT | O_TRUNC, 0644);
        if (fd < 0) continue;
        pc_write(fd, tmp, buf, strlen(buf));
        pc_fsync(fd, tmp);                 /* data on the medium before rename */
        pc_close(fd, tmp);
        pc_rename(tmp, dst);               /* atomic swap */
        int dfd = open(argv[1], O_RDONLY);
        if (dfd >= 0) { pc_fsync(dfd, "."); close(dfd); }  /* make the rename durable */
    }
    pc_io_end();
    return 0;
}
