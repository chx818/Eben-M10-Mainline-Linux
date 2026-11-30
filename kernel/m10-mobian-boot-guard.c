// SPDX-License-Identifier: MIT
/* M10 first-boot guard. A successful boot must be explicitly confirmed as root. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/magic.h>
#include <linux/reboot.h>
#include <linux/watchdog.h>
#include <poll.h>
#include <signal.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/statfs.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define SOCKET_PATH "/run/m10-boot-guard.sock"
#define MODE_PATH "/sys/bus/platform/devices/m10-boot-fallback/mode"
#define NORMAL "0x5242c300"
#define RECOVERY "0x5242c303"

static volatile sig_atomic_t interrupted;
static void stop(int sig) { (void)sig; interrupted = 1; }
static double monotime(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return ts.tv_sec + ts.tv_nsec / 1e9;
}
static int read_text(int fd, char *text, size_t capacity)
{
	if (lseek(fd, 0, SEEK_SET) < 0)
		return -1;
	ssize_t length = read(fd, text, capacity - 1);
	if (length < 0)
		return -1;
	text[length] = 0;
	while (length && (text[length - 1] == '\n' || text[length - 1] == '\r'))
		text[--length] = 0;
	return 0;
}
static int read_at(int dir, const char *path, char *text, size_t capacity)
{
	int fd = openat(dir, path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
	if (fd < 0)
		return -1;
	int result = read_text(fd, text, capacity);
	close(fd);
	return result;
}
static int set_mode(int fd, const char *mode)
{
	char actual[48];
	size_t length = strlen(mode);
	if (lseek(fd, 0, SEEK_SET) < 0 || write(fd, mode, length) != (ssize_t)length ||
	    read_text(fd, actual, sizeof(actual)))
		return -1;
	return strcmp(actual, !strcmp(mode, "recovery") ? RECOVERY : NORMAL) ? -1 : 0;
}
static bool valid_id(const char *id)
{
	if (strlen(id) != 64)
		return false;
	for (size_t i = 0; i < 64; ++i)
		if (!((id[i] >= '0' && id[i] <= '9') || (id[i] >= 'a' && id[i] <= 'f')))
			return false;
	return true;
}
/* Open PID 1's current root through a proc directory fd retained across switch_root. */
static int verified_root(int proc, int sys, const char *id, bool ram)
{
	int root = openat(proc, "1/root", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
	struct stat state;
	struct statfs filesystem;
	char actual[160], device[48];
	if (root < 0)
		return -1;
	if (ram) { close(root); return -1; }
	if (fstat(root, &state) || fstatfs(root, &filesystem) ||
	    filesystem.f_type != EXT4_SUPER_MAGIC ||
	    read_at(root, "etc/eben-m10-rootfs", actual, sizeof(actual)) ||
	    strcmp(actual, "eben-m10") ||
	    read_at(root, "etc/eben-m10-build-id", actual, sizeof(actual)) ||
	    strcmp(actual, id))
		goto invalid;
	const char *block = ram ? "class/block/loop0/dev" : "class/block/mmcblk0p15/dev";
	if (read_at(sys, block, device, sizeof(device)))
		goto invalid;
	unsigned int dev_major, dev_minor;
	if (sscanf(device, "%u:%u", &dev_major, &dev_minor) != 2 ||
	    major(state.st_dev) != dev_major || minor(state.st_dev) != dev_minor)
		goto invalid;
	if (ram) {
		if (read_at(sys, "class/block/loop0/loop/backing_file", actual, sizeof(actual)) ||
		    strcmp(actual, "/run/ext4-root.img"))
			goto invalid;
	} else {
		if (read_at(sys, "class/block/mmcblk0p15/start", actual, sizeof(actual)) ||
		    strcmp(actual, "7144512") ||
		    read_at(sys, "class/block/mmcblk0p15/size", actual, sizeof(actual)) ||
		    strcmp(actual, "114998208"))
			goto invalid;
	}
	return root;
invalid:
	close(root);
	errno = EINVAL;
	return -1;
}
static int command_client(const char *command)
{
	int fd = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
	struct sockaddr_un address = { .sun_family = AF_UNIX };
	strcpy(address.sun_path, SOCKET_PATH);
	if (fd < 0 || connect(fd, (struct sockaddr *)&address, sizeof(address))) {
		perror("boot guard connection");
		if (fd >= 0) close(fd);
		return 1;
	}
	if (send(fd, command, strlen(command), MSG_NOSIGNAL) < 0) {
		close(fd);
		return 1;
	}
	struct pollfd pollfd = { .fd = fd, .events = POLLIN };
	char response[256];
	int result = 1;
	if (poll(&pollfd, 1, 12000) > 0) {
		ssize_t size = recv(fd, response, sizeof(response) - 1, 0);
		if (size > 0) {
			response[size] = 0;
			puts(response);
			result = strncmp(response, "OK ", 3) ? 1 : 0;
		}
	}
	close(fd);
	return result;
}
static void reply(int fd, const char *message)
{
	(void)send(fd, message, strlen(message), MSG_NOSIGNAL);
}
/* syncfs/remount can block in a broken driver: keep them in a bounded child. */
static int write_confirmation(int root, const char *id)
{
	int directory = openat(root, "etc", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
	if (directory < 0)
		return -1;
	char temporary[96];
	snprintf(temporary, sizeof(temporary), ".eben-m10-boot-confirmed.%ld.tmp", (long)getpid());
	int fd = openat(directory, temporary,
			O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW, 0600);
	int result = -1;
	if (fd >= 0) {
		bool written = dprintf(fd, "%s\n", id) == 65 && !fsync(fd);
		close(fd);
		if (written && !renameat(directory, temporary, directory,
					"eben-m10-boot-confirmed") && !fsync(directory))
			result = 0;
	}
	unlinkat(directory, temporary, 0);
	close(directory);
	return result;
}
static int flush_root(int root, int watchdog, double deadline, bool readonly,
		      const char *confirmation)
{
	pid_t child = fork();
	if (child < 0)
		return -1;
	if (!child) {
		close(watchdog);
		if (confirmation && write_confirmation(root, confirmation))
			_exit(1);
		int target = root;
		struct statfs filesystem;
		/* A failed handover may have mounted ext4 at /sysroot while PID 1
		 * still lives in initramfs. Flush that mount too before reboot. */
		if (readonly && !fstatfs(root, &filesystem) &&
		    filesystem.f_type != EXT4_SUPER_MAGIC) {
			int pending = openat(root, "sysroot",
					     O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
			if (pending >= 0 && !fstatfs(pending, &filesystem) &&
			    filesystem.f_type == EXT4_SUPER_MAGIC)
				target = pending;
			else if (pending >= 0)
				close(pending);
		}
		if (readonly)
			sync(); /* This child is bounded; never block the watchdog loop. */
		int failed = syncfs(target);
		if (readonly && !fstatfs(target, &filesystem) &&
		    filesystem.f_type == EXT4_SUPER_MAGIC &&
		    (fchdir(target) || mount(NULL, ".", NULL,
					   MS_REMOUNT | MS_RDONLY, NULL)))
			failed = 1;
		_exit(failed ? 1 : 0);
	}
	int status;
	while (monotime() < deadline && !interrupted) {
		pid_t result = waitpid(child, &status, WNOHANG);
		if (result == child)
			return WIFEXITED(status) && WEXITSTATUS(status) == 0 ? 0 : -1;
		if (result < 0)
			return -1;
		if (ioctl(watchdog, WDIOC_KEEPALIVE, 0))
			break;
		usleep(100000);
	}
	kill(child, SIGKILL);
	return -1;
}
static void recover(int proc, int watchdog)
{
	interrupted = 0;
	signal(SIGTERM, SIG_IGN);
	signal(SIGINT, SIG_IGN);
	printf("M10 boot guard: recovery requested; bounded filesystem shutdown\n");
	fflush(stdout);
	if (watchdog < 0) {
		watchdog = openat(proc, "1/root/dev/watchdog0", O_WRONLY | O_CLOEXEC);
		if (watchdog >= 0) {
			int timeout = 16;
			(void)ioctl(watchdog, WDIOC_SETTIMEOUT, &timeout);
		}
	}
	int root = openat(proc, "1/root", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
	if (root >= 0) {
		int result = flush_root(root, watchdog, monotime() + 6, true, NULL);
		printf("M10 boot guard: filesystem shutdown result=%d\n", result);
		fflush(stdout);
		int kernel_log = openat(proc, "1/root/dev/kmsg", O_WRONLY | O_CLOEXEC);
		if (kernel_log >= 0) {
			dprintf(kernel_log, "<5>M10 boot guard: bounded filesystem shutdown result=%d\n",
				result);
			close(kernel_log);
		}
		close(root);
	}
	/* The recovery marker remains set. Never keep pinging during a stuck reboot. */
	syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
		LINUX_REBOOT_CMD_RESTART2, "recovery");
	for (;;) pause();
}
static int serve(int socketfd, int watchdog, int mode, int proc, int sys,
		 const char *id, bool ram, double deadline)
{
	struct pollfd pollfd = { .fd = socketfd, .events = POLLIN };
	char message[192], response[256];
	while (!interrupted && monotime() < deadline) {
		if (ioctl(watchdog, WDIOC_KEEPALIVE, 0))
			break;
		int ready = poll(&pollfd, 1, 500);
		if (ready < 0 && errno == EINTR)
			continue;
		if (ready <= 0)
			continue;
		int client = accept4(socketfd, NULL, NULL, SOCK_CLOEXEC | SOCK_NONBLOCK);
		if (client < 0)
			continue;
		struct ucred peer;
		socklen_t size = sizeof(peer);
		if (getsockopt(client, SOL_SOCKET, SO_PEERCRED, &peer, &size) || peer.uid) {
			reply(client, "ERR root required");
			close(client);
			continue;
		}
		struct pollfd request = { .fd = client, .events = POLLIN };
		ssize_t length = poll(&request, 1, 1000) > 0 ?
			recv(client, message, sizeof(message) - 1, MSG_DONTWAIT) : -1;
		if (length <= 0) {
			close(client);
			continue;
		}
		message[length] = 0;
		if (!strcmp(message, "status")) {
			char actual[48] = "unreadable";
			read_text(mode, actual, sizeof(actual));
			snprintf(response, sizeof(response),
				 "OK active id=%s remaining=%.1f mode=%s ram=%d",
				 id, deadline - monotime(), actual, ram);
			reply(client, response);
		} else if (!strcmp(message, "recover")) {
			reply(client, "OK recovery requested");
			close(client);
			recover(proc, watchdog);
		} else if (!strcmp(message, "expire") && ram) {
			reply(client, "OK RAM-only hardware expiry requested");
			close(client);
			puts("M10 boot guard: hardware expiry, no further keepalive");
			fflush(stdout);
			for (;;) pause();
		} else if ((!strncmp(message, "confirm ", 8) && !strcmp(message + 8, id)) ||
			   (!strncmp(message, "confirm-existing ", 17) &&
			    !strcmp(message + 17, id))) {
			bool existing = message[7] == '-';
			int root = verified_root(proc, sys, id, ram);
			char confirmed[96];
			if (root < 0) {
				reply(client, "ERR PID1 root/device/build identity mismatch");
			} else if (existing &&
				   (read_at(root, "etc/eben-m10-boot-confirmed",
					    confirmed, sizeof(confirmed)) || strcmp(confirmed, id))) {
				reply(client, "ERR no matching durable confirmation");
				close(root);
			} else if (flush_root(root, watchdog,
					    monotime() + 6 < deadline ?
					    monotime() + 6 : deadline, false,
					    existing ? NULL : id)) {
				reply(client, "ERR root filesystem sync did not complete");
				close(root);
			} else {
				close(root);
				if (write(watchdog, "V", 1) != 1) {
					reply(client, "ERR watchdog magic close failed");
					close(client);
					break;
				}
				close(watchdog);
				watchdog = -1;
				char state[48];
				if (read_at(sys, "class/watchdog/watchdog0/state",
					    state, sizeof(state)) || strcmp(state, "inactive") ||
				    set_mode(mode, "normal")) {
					reply(client, "ERR watchdog stop/mode clear unverified; recovering");
					close(client);
					set_mode(mode, "recovery");
					recover(proc, -1);
				}
				reply(client, "OK confirmed; watchdog inactive; normal fallback");
				close(client);
				close(socketfd);
				/* Keep initial /run reachable even after mounts move. */
				int run = openat(proc, "1/root/run", O_RDONLY | O_DIRECTORY);
				if (run >= 0) {
					unlinkat(run, "m10-boot-guard.sock", 0);
					int file = openat(run, "m10-boot-confirmed",
							  O_WRONLY | O_CREAT | O_EXCL, 0600);
					if (file >= 0) { dprintf(file, "%s\n", id); close(file); }
					close(run);
				}
				return 0;
			}
		} else {
			reply(client, "ERR unsupported command or build identity");
		}
		close(client);
	}
	recover(proc, watchdog);
	return 1;
}
int main(int argc, char **argv)
{
	if (geteuid()) {
		fprintf(stderr, "Root required\n");
		return 1;
	}
	if (argc == 2 && (!strcmp(argv[1], "status") || !strcmp(argv[1], "recover") ||
			  !strcmp(argv[1], "expire")))
		return command_client(argv[1]);
	if (argc == 3 && (!strcmp(argv[1], "confirm") ||
			  !strcmp(argv[1], "confirm-existing")) && valid_id(argv[2])) {
		char command[96];
		snprintf(command, sizeof(command), "%s %s", argv[1], argv[2]);
		return command_client(command);
	}
	if ((argc != 4 && argc != 5) || strcmp(argv[1], "start") || !valid_id(argv[3])) {
		fprintf(stderr, "Usage: %s start <30..3600 seconds> <64hex build-id> [--ram-test]\n"
			"       %s status|recover|expire|confirm|confirm-existing <build-id>\n",
			argv[0], argv[0]);
		return 2;
	}
	char *end;
	long seconds = strtol(argv[2], &end, 10);
	bool ram = argc == 5 && !strcmp(argv[4], "--ram-test");
	if (*end || seconds < 30 || seconds > 3600 || (argc == 5 && !ram) ||
	    (ram && access("/run/m10-firstboot-ram-test", R_OK)))
		return 2;
	umask(0077);
	int mode = open(MODE_PATH, O_RDWR | O_CLOEXEC);
	int proc = open("/proc", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
	int sys = open("/sys", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
	char previous[48];
	if (mode < 0 || proc < 0 || sys < 0 || read_text(mode, previous, sizeof(previous)) ||
	    (strcmp(previous, NORMAL) && strcmp(previous, RECOVERY))) {
		fprintf(stderr, "M10 boot-mode interface unavailable or unexpected mode\n");
		return 1;
	}
	int socketfd = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
	struct sockaddr_un address = { .sun_family = AF_UNIX };
	strcpy(address.sun_path, SOCKET_PATH);
	if (socketfd < 0 || bind(socketfd, (struct sockaddr *)&address, sizeof(address)) ||
	    listen(socketfd, 4)) {
		perror("guard socket");
		return 1;
	}
	int watchdog = open("/dev/watchdog0", O_WRONLY | O_CLOEXEC);
	struct watchdog_info info;
	int timeout = 16;
	if (watchdog < 0 || ioctl(watchdog, WDIOC_GETSUPPORT, &info) ||
	    !strstr((char *)info.identity, "DesignWare") ||
	    ioctl(watchdog, WDIOC_SETTIMEOUT, &timeout) || set_mode(mode, "recovery")) {
		perror("M10 watchdog/fallback setup");
		if (watchdog >= 0) { write(watchdog, "V", 1); close(watchdog); }
		set_mode(mode, !strcmp(previous, NORMAL) ? "normal" : "recovery");
		unlink(SOCKET_PATH);
		return 1;
	}
	int log = open("/run/m10-boot-guard.log", O_WRONLY | O_CREAT | O_APPEND, 0600);
	if (log < 0) {
		write(watchdog, "V", 1); close(watchdog);
		set_mode(mode, !strcmp(previous, NORMAL) ? "normal" : "recovery");
		unlink(SOCKET_PATH);
		return 1;
	}
	pid_t child = fork();
	if (child < 0) {
		write(watchdog, "V", 1); close(watchdog);
		set_mode(mode, !strcmp(previous, NORMAL) ? "normal" : "recovery");
		unlink(SOCKET_PATH);
		return 1;
	}
	if (child) {
		close(watchdog);
		printf("M10_BOOT_GUARD_PID=%ld timeout=%d deadline=%ld mode=recovery\n",
		       (long)child, timeout, seconds);
		return 0;
	}
	setsid();
	dup2(log, STDOUT_FILENO);
	dup2(log, STDERR_FILENO);
	close(log);
	int input = open("/dev/null", O_RDONLY);
	if (input >= 0) { dup2(input, STDIN_FILENO); close(input); }
	signal(SIGTERM, stop);
	signal(SIGINT, stop);
	signal(SIGHUP, SIG_IGN);
	printf("M10 boot guard started: id=%s ram=%d timeout=%d deadline=%ld\n",
	       argv[3], ram, timeout, seconds);
	fflush(stdout);
	return serve(socketfd, watchdog, mode, proc, sys, argv[3], ram, monotime() + seconds);
}
