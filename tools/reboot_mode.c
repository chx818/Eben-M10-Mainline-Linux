// SPDX-License-Identifier: MIT
#define _GNU_SOURCE
#include <linux/reboot.h>
#include <stdio.h>
#include <string.h>
#include <sys/syscall.h>
#include <unistd.h>

int main(int argc, char **argv)
{
	if (argc != 2 || (strcmp(argv[1], "normal") &&
			 strcmp(argv[1], "recovery") && strcmp(argv[1], "loader"))) {
		fprintf(stderr, "Usage: %s normal|recovery|loader\n", argv[0]);
		return 2;
	}
	if (geteuid())
		return 1;
	sync();
	if (syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
		    LINUX_REBOOT_CMD_RESTART2, argv[1]) < 0) {
		perror("reboot mode");
		return 1;
	}
	return 0;
}
