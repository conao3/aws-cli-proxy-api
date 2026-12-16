#!/usr/bin/env python3
import sys

from secret_input import InputError, read_secret, string_value


def render_users(payload):
    users = string_value(payload, "cli-proxy-api-basic-auth-users", required=True)
    users = users.replace("\r\n", "\n").strip()
    seen = set()
    for line_number, line in enumerate(users.split("\n"), 1):
        if not line.strip() or line.startswith("#"):
            continue
        fields = line.split(":", 2)
        if len(fields) < 2 or not fields[0].strip() or not fields[1].strip():
            raise InputError(f"basic-auth line {line_number} must contain a username and password hash")
        if fields[0] in seen:
            raise InputError(f"basic-auth line {line_number} has a duplicate username")
        seen.add(fields[0])
    if not seen:
        raise InputError("cli-proxy-api-basic-auth-users must contain at least one user")
    return users


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: render_basic_auth.py SECRET_JSON")
    try:
        print(render_users(read_secret(sys.argv[1])))
    except InputError as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
