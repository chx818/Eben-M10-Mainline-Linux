// SPDX-License-Identifier: MIT
/* Hold the verified M10 GPS enable line while gpsd is running. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/gpio.h>
#include <signal.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t stopping;
static void stop_handler(int signal_number) { (void)signal_number; stopping = 1; }

static int m10_board(void)
{
    char compatible[256];
    int file = open("/sys/firmware/devicetree/base/compatible", O_RDONLY | O_CLOEXEC);
    if (file < 0) return 0;
    ssize_t size = read(file, compatible, sizeof(compatible));
    close(file);
    const char expected[] = "rockchip,rk3399-m10";
    return size >= (ssize_t)sizeof(expected) &&
           memmem(compatible, (size_t)size, expected, sizeof(expected)) != NULL;
}

static int notify_ready(void)
{
    const char *path = getenv("NOTIFY_SOCKET");
    if (!path) return 0;
    struct sockaddr_un address = { .sun_family = AF_UNIX };
    size_t length = strlen(path);
    if (!length || length >= sizeof(address.sun_path)) { errno = EINVAL; return -1; }
    memcpy(address.sun_path, path, length + 1);
    if (path[0] == '@') address.sun_path[0] = 0;
    int socket_fd = socket(AF_UNIX, SOCK_DGRAM | SOCK_CLOEXEC, 0);
    if (socket_fd < 0) return -1;
    const char message[] = "READY=1\nSTATUS=M10 GPS powered on (GPIO4_D5)";
    ssize_t result = sendto(socket_fd, message, sizeof(message) - 1, MSG_NOSIGNAL,
        (struct sockaddr *)&address, offsetof(struct sockaddr_un, sun_path) + length + 1);
    close(socket_fd);
    return result == sizeof(message) - 1 ? 0 : -1;
}

int main(void)
{
    if (!m10_board()) { fputs("Refusing GPS GPIO on another board\n", stderr); return 1; }
    struct sigaction action = { .sa_handler = stop_handler };
    sigemptyset(&action.sa_mask);
    sigaction(SIGTERM, &action, NULL);
    sigaction(SIGINT, &action, NULL);
    sigaction(SIGHUP, &action, NULL);

    int chip = -1;
    for (unsigned int number = 0; number < 32; ++number) {
        char path[64];
        snprintf(path, sizeof(path), "/dev/gpiochip%u", number);
        int candidate = open(path, O_RDONLY | O_CLOEXEC);
        if (candidate < 0) continue;
        struct gpiochip_info info = {};
        if (!ioctl(candidate, GPIO_GET_CHIPINFO_IOCTL, &info) &&
            !strcmp(info.label, "gpio4") && info.lines == 32) {
            chip = candidate;
            break;
        }
        close(candidate);
    }
    if (chip < 0) { fputs("M10 gpio4 controller unavailable\n", stderr); return 1; }
    struct gpio_v2_line_request request = {};
    request.offsets[0] = 29; /* GPIO4_D5: 3*8 + 5. */
    request.num_lines = 1;
    strcpy(request.consumer, "m10-gps-power");
    request.config.flags = GPIO_V2_LINE_FLAG_OUTPUT;
    request.config.num_attrs = 1;
    request.config.attrs[0].attr.id = GPIO_V2_LINE_ATTR_ID_OUTPUT_VALUES;
    request.config.attrs[0].attr.values = 1;
    request.config.attrs[0].mask = 1;
    if (ioctl(chip, GPIO_V2_GET_LINE_IOCTL, &request)) {
        perror("request GPS enable GPIO"); close(chip); return 1;
    }
    close(chip);
    /* Allow the GNSS supply and UART to settle before gpsd opens the port. */
    struct timespec remaining = { .tv_sec = 1 };
    while (nanosleep(&remaining, &remaining) && errno == EINTR && !stopping) { }
    int result = 0;
    if (!stopping && notify_ready()) { perror("systemd readiness notification"); result = 1; }
    while (!stopping && !result) {
        struct timespec interval = { .tv_sec = 1 };
        nanosleep(&interval, NULL);
    }
    struct gpio_v2_line_values values = { .bits = 0, .mask = 1 };
    if (ioctl(request.fd, GPIO_V2_LINE_SET_VALUES_IOCTL, &values)) {
        perror("disable GPS GPIO"); result = 1;
    }
    close(request.fd);
    return result;
}
