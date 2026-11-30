#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Connect to the M10 over the LAN (M10_HOST) instead of USB RNDIS."""
from __future__ import annotations

import paramiko

from m10_common import device_credentials, device_host
from usb_ssh import USBSSH


def connect(host: str | None = None) -> USBSSH:
    connection = USBSSH()
    connection.host = host or device_host()
    user, password = device_credentials()
    connection.client = paramiko.SSHClient()
    connection.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    connection.client.connect(connection.host, username=user, password=password,
                              allow_agent=False, look_for_keys=False, timeout=8,
                              banner_timeout=8, auth_timeout=8)
    return connection
