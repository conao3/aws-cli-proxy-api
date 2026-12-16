#!/usr/bin/env python3
import json
import os
import sys

from secret_input import InputError, read_secret, string_value


def load_config(args, environ):
    if len(args) == 1:
        payload = read_secret(args[0])
        return (
            string_value(payload, "cli-proxy-api-key", required=True),
            string_value(payload, "cli-proxy-api-management-key"),
        )
    if args:
        raise InputError("usage: render_config.py [SECRET_JSON]")
    return (
        string_value(environ, "CLI_PROXY_API_KEY", required=True),
        string_value(environ, "CLI_PROXY_MANAGEMENT_KEY"),
    )


# JSON double-quoted strings are also YAML scalars, but YAML treats these
# otherwise valid JSON characters as controls or line breaks.
YAML_ESCAPES = {point: fr"\u{point:04x}" for point in (*range(0x7F, 0xA0), 0x2028, 0x2029)}


def yaml_string(value):
    return json.dumps(value, ensure_ascii=False).translate(YAML_ESCAPES)


def render_config(api_key, management_key):
    return f'''host: ""
port: 8317

tls:
  enable: false
  cert: ""
  key: ""

remote-management:
  allow-remote: false
  secret-key: {yaml_string(management_key)}
  disable-control-panel: false
  disable-auto-update-panel: true

auth-dir: "/root/.cli-proxy-api"

api-keys:
  - {yaml_string(api_key)}

debug: false
logging-to-file: true
logs-max-total-size-mb: 512
error-logs-max-files: 20
usage-statistics-enabled: false

proxy-url: ""
request-retry: 3
max-retry-interval: 30
ws-auth: true

routing:
  strategy: "round-robin"
  session-affinity: true
  session-affinity-ttl: "1h"
'''


def main():
    try:
        values = load_config(sys.argv[1:], os.environ)
        print(render_config(*values), end="")
    except InputError as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
