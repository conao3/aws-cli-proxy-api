import json
import os
from pathlib import Path
import shlex
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "k8s" / "cli-proxy-api"
DEPLOYMENT = BASE / "deployment.yaml"
HOST = "proxy.test.example.invalid"
IMAGE = "registry.example.invalid/test/cli-proxy-api:test"
USER_KEY = "cli-proxy-api-key"
MGMT_KEY = "cli-proxy-api-management-key"
BASIC_KEY = "cli-proxy-api-basic-auth-users"


class OfflineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.env = {
            key: value for key, value in os.environ.items()
            if not key.startswith(("AWS_", "CLI_PROXY_", "KUBECONFIG"))
        }
        self.env["KUBECONFIG"] = os.devnull

    def run_local(self, *argv, stdin=None):
        return subprocess.run(
            argv, cwd=ROOT, env=self.env, input=stdin,
            text=True, capture_output=True, timeout=15, check=False,
        )

    def success(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def secret(self, value):
        path = self.temp / "fixture.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def render(self, script, *args):
        return self.run_local(sys.executable, ROOT / "scripts" / script, *args)

    def test_config_preserves_quoted_and_unicode_values(self):
        api_key = 'example:"quoted" # should stay text \U0001f680'
        management = "example\\backslash\u0085sep\u2028end"
        fixture = self.secret({USER_KEY: api_key, MGMT_KEY: management})
        output = self.success(self.render("render_config.py", fixture))
        self.assertEqual(json.loads(output.split("api-keys:\n  - ", 1)[1].split("\n")[0]), api_key)
        self.assertEqual(json.loads(output.split("secret-key: ", 1)[1].split("\n")[0]), management)
        self.assertIn("  allow-remote: false", output)

    def test_config_environment_and_optional_management_key(self):
        self.env["CLI_PROXY_API_KEY"] = "fake-key"
        output = self.success(self.render("render_config.py"))
        self.assertIn('  - "fake-key"', output)
        self.assertIn('  secret-key: ""', output)

    def test_config_invalid_secret_shapes_do_not_print_values(self):
        for payload, error in [
            ([], "must contain a JSON object"),
            ({USER_KEY: "   "}, f"{USER_KEY} must not be empty"),
            ({USER_KEY: ["synthetic-canary"]}, f"{USER_KEY} must be a string"),
            ({USER_KEY: "fake", MGMT_KEY: None}, f"{MGMT_KEY} must be a string"),
            ({USER_KEY: "\ud800"}, f"{USER_KEY} must contain valid Unicode"),
        ]:
            with self.subTest(error=error):
                result = self.render("render_config.py", self.secret(payload))
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertIn(error, result.stderr)
                self.assertNotIn("synthetic-canary", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_malformed_json_and_extra_arguments_fail_cleanly(self):
        malformed = self.temp / "invalid.json"
        malformed.write_text('{"synthetic-canary"', encoding="utf-8")
        for script in ("render_config.py", "render_basic_auth.py"):
            result = self.render(script, malformed)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertEqual(result.stderr.strip(), "could not read SECRET_JSON as UTF-8 JSON")
        result = self.render("render_config.py", malformed, "extra")
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(result.stderr.startswith("usage:"))

    def test_basic_auth_preserves_comments_and_normalizes_line_endings(self):
        fixture = self.secret({BASIC_KEY: "# fixture\r\nsample:$format$fake:label\r\n\r\nother:{FORMAT}fake\r\n"})
        output = self.success(self.render("render_basic_auth.py", fixture))
        self.assertEqual(output, "# fixture\nsample:$format$fake:label\n\nother:{FORMAT}fake\n")

    def test_basic_auth_rejects_empty_malformed_and_duplicate_entries(self):
        for users in ("", "# comment only", "synthetic-canary", "user:", "user:one\nuser:two", []):
            with self.subTest(users=users):
                result = self.render("render_basic_auth.py", self.secret({BASIC_KEY: users}))
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("synthetic-canary", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_base_and_prepared_manifests_build_without_cluster(self):
        direct = self.success(self.run_local("kubectl", "kustomize", BASE))
        output_dir = self.temp / "manifests"
        self.success(self.run_local(ROOT / "scripts" / "prepare_manifests.sh", output_dir, HOST, IMAGE))
        rendered = self.success(self.run_local("kubectl", "kustomize", output_dir))
        self.assertIn("host: cli-proxy-api.example.invalid", direct)
        self.assertIn(f"host: {HOST}", rendered)
        self.assertIn(f"image: {IMAGE}", rendered)
        self.assertNotIn("cli-proxy-api:placeholder", rendered)
        self.assertIn("automountServiceAccountToken: false", rendered)
        self.assertIn("type: RuntimeDefault", rendered)

    def test_invalid_manifest_parameters_do_not_create_a_directory(self):
        output_dir = self.temp / "manifests"
        for host, image in [("not-a-host", IMAGE), (HOST, "image with spaces")]:
            result = self.run_local(ROOT / "scripts" / "prepare_manifests.sh", output_dir, host, image)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output_dir.exists())

    def test_init_publishes_nonempty_config_only_and_leaves_existing_file(self):
        yaml = DEPLOYMENT.read_text(encoding="utf-8")
        block = yaml.split("      - name: init-config\n", 1)[1].split("        - |\n", 1)[1]
        script = textwrap.dedent(block.split("        volumeMounts:", 1)[0])
        config_dir = self.temp / "config"
        template_dir = self.temp / "template"
        config_dir.mkdir()
        template_dir.mkdir()
        script = script.replace("/config/", shlex.quote(str(config_dir)) + "/")
        script = script.replace("/config-template/", shlex.quote(str(template_dir)) + "/")
        # Production ownership stays unchanged; the fixture needs no root or EFS.
        script = "chown() { :; }\n" + script
        template = template_dir / "config.yaml"
        config = config_dir / "config.yaml"
        template.write_text("", encoding="utf-8")
        result = self.run_local("sh", "-s", stdin=script)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(list(config_dir.iterdir()), [])
        template.write_text("setting: first\n", encoding="utf-8")
        self.success(self.run_local("sh", "-s", stdin=script))
        self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o600)
        template.write_text("setting: second\n", encoding="utf-8")
        self.success(self.run_local("sh", "-s", stdin=script))
        self.assertEqual(config.read_text(encoding="utf-8"), "setting: first\n")
        self.assertEqual(list(config_dir.iterdir()), [config])
