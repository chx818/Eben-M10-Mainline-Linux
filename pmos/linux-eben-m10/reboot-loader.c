// SPDX-License-Identifier: MIT
/* Compile only. Run as root on the tablet to request the firmware loader. */
#define _GNU_SOURCE
#include <errno.h>
#include <linux/reboot.h>
#include <stdio.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

int main(int argc, char **argv)
{
	if (argc != 1) {
		fprintf(stderr, "Usage: %s\nRequest Rockchip download mode. No partitions are written.\n",
			argv[0]);
		return argc == 2 && (!strcmp(argv[1], "--help") ||
				    !strcmp(argv[1], "-h")) ? 0 : 2;
	}
	if (geteuid()) {
		fprintf(stderr, "Run as root on the M10.\n");
		return 1;
	}
	sync();
	if (syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
		    LINUX_REBOOT_CMD_RESTART2, "loader") < 0) {
		perror("reboot loader");
		return 1;
	}
	return 0;
}
