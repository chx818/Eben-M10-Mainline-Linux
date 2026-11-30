#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Connect to the M10 through USB RNDIS, falling back to M10_HOST on the LAN."""
from __future__ import annotations

import os
import socket
import sys

import paramiko

from m10_common import device_credentials, device_host
from usb_ssh import USBSSH


def connect(attempts: int = 2) -> USBSSH:
    candidates = ["172.16.42.1"]
    host = device_host()
    if host not in candidates:
        candidates.append(host)
    errors = []
    for candidate in candidates:
        source = ("172.16.42.2", 0) if candidate.startswith("172.16.42.") else None
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        sock = None
        try:
            sock = socket.create_connection((candidate, 22), timeout=4, source_address=source)
            user, password = device_credentials()
            client.connect(candidate, username=user, password=password, sock=sock,
                           allow_agent=False, look_for_keys=False, timeout=5,
                           banner_timeout=5, auth_timeout=5)
            connection = USBSSH()
            connection.host = candidate
            connection.client = client
            return connection
        except (OSError, paramiko.SSHException, RuntimeError) as error:
            errors.append(f"{candidate}:{type(error).__name__}")
            if sock:
                sock.close()
            client.close()
    raise RuntimeError("no authorized M10 SSH transport: " + ", ".join(errors))


if __name__ == "__main__":
    print("connected:", connect().host)
