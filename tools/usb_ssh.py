#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Authenticated SSH transport for the M10 (USB RNDIS or LAN).

Credentials come only from the environment:
    M10_HOST (default 172.16.42.1)
    M10_USER (default m10)
    M10_PASSWORD (required)
    M10_SOURCE_IP (default 172.16.42.2 when connecting over USB)

Nothing is read from repository files and credentials are never printed.
"""
from __future__ import annotations

import os
import socket
import time

import paramiko

from m10_common import device_credentials, device_host


class USBSSH:
    def __init__(self, repo=None):
        self.user, self.password = device_credentials()
        self.host = device_host()
        self.client = None

    def _source(self):
        if not self.host.startswith("172.16.42."):
            return None
        return (os.environ.get("M10_SOURCE_IP", "172.16.42.2"), 0)

    def connect(self, attempts: int = 30):
        last = None
        for attempt in range(attempts):
            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            sock = None
            try:
                sock = socket.create_connection((self.host, 22), timeout=5,
                                                source_address=self._source())
                client.connect(self.host, username=self.user, password=self.password,
                               allow_agent=False, look_for_keys=False, timeout=5,
                               banner_timeout=5, auth_timeout=5, sock=sock)
                self.client = client
                return
            except (OSError, paramiko.SSHException) as error:
                last = error
                if sock is not None:
                    try:
                        sock.close()
                    except OSError:
                        pass
                client.close()
                if attempt + 1 == attempts:
                    break
                time.sleep(2)
        raise RuntimeError(f"SSH connection to {self.host} failed: {last}")

    def root(self, script: str, timeout: int = 40) -> str:
        if self.client is None:
            raise RuntimeError("connect() first")
        channel = self.client.get_transport().open_session()
        channel.exec_command(
            "sudo -S -k -p M10_SUDO_AUTH: /bin/sh -c "
            "'printf \"M10_ROOT_READY\\n\"; exec /bin/sh -s'")
        output, error = b"", b""
        deadline = time.monotonic() + timeout
        sent = False
        try:
            while b"M10_ROOT_READY\n" not in output:
                if time.monotonic() > deadline or channel.exit_status_ready():
                    raise RuntimeError("USB root authentication did not complete")
                if channel.recv_ready():
                    output += channel.recv(65536)
                if channel.recv_stderr_ready():
                    error += channel.recv_stderr(65536)
                if b"M10_SUDO_AUTH:" in error and not sent:
                    channel.sendall((self.password + "\n").encode())
                    sent = True
                time.sleep(0.03)
            channel.sendall(("set -eu\n" + script + "\n").encode())
            channel.shutdown_write()
            while (not channel.exit_status_ready() or channel.recv_ready() or
                   channel.recv_stderr_ready()):
                if time.monotonic() > deadline:
                    raise RuntimeError("USB root command exceeded its timeout")
                if channel.recv_ready():
                    output += channel.recv(65536)
                if channel.recv_stderr_ready():
                    error += channel.recv_stderr(65536)
                time.sleep(0.03)
            text = output.decode(errors="replace")
            if channel.recv_exit_status():
                raise RuntimeError("USB root command failed: " + text +
                                   error.decode(errors="replace").replace("M10_SUDO_AUTH:", ""))
            return text
        finally:
            channel.close()

    def close(self) -> None:
        if self.client:
            self.client.close()
            self.client = None
