"""Shared input rules for optional user feedback."""

import re


def valid_email(value):
    if len(value) > 254 or value.count("@") != 1:
        return False
    local, domain = value.split("@")
    if not (0 < len(local) <= 64 and re.fullmatch(r"[A-Za-z0-9_+%.-]+", local)):
        return False
    parts = domain.split(".")
    return (
        not local.startswith(".")
        and not local.endswith(".")
        and ".." not in local
        and len(parts) >= 2
        and all(
            re.fullmatch(r"[A-Za-z0-9](?:[-A-Za-z0-9]{0,61}[A-Za-z0-9])?", part)
            for part in parts
        )
    )


def valid_message(msg):
    return (
        isinstance(msg, str)
        and bool(msg.strip())
        and len(msg) <= 500
        and all(c in "\n\r\t\u3000\u200d" or c.isprintable() for c in msg)
    )
