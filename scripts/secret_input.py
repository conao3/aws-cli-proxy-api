"""Read renderer inputs without putting secret values in diagnostics."""

import json


class InputError(ValueError):
    """An invalid renderer input safe to report to the operator."""


def read_secret(filename):
    try:
        with open(filename, encoding="utf-8") as source:
            payload = json.load(source)
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise InputError("could not read SECRET_JSON as UTF-8 JSON") from None

    if not isinstance(payload, dict):
        raise InputError("SECRET_JSON must contain a JSON object")
    return payload


def string_value(payload, name, *, required=False):
    value = payload.get(name, "")
    if not isinstance(value, str):
        raise InputError(f"{name} must be a string")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise InputError(f"{name} must contain valid Unicode") from None
    if required and not value.strip():
        raise InputError(f"{name} must not be empty")
    return value
