"""Checks the files in deploy/. They are only text, so a typo would otherwise show up on the server."""

import os
import re
import secrets
import subprocess
from pathlib import Path

from django.conf import settings
from django.core.management import get_commands
from django.test import SimpleTestCase

DEPLOY = Path(settings.BASE_DIR) / "deploy"
# The only warnings that stay on purpose with production settings (see docs/PRODUCTION.md, Keamanan).
EXPECTED_WARNINGS = {"security.W005", "security.W021"}


def management_commands_used(text):
    return set(re.findall(r"manage\.py\s+([a-z_]+)", text))


class DeployFilesTests(SimpleTestCase):
    def test_every_systemd_unit_runs_an_existing_command(self):
        commands = set(get_commands())
        units = sorted((DEPLOY / "systemd").glob("*.service"))
        self.assertEqual(len(units), 3)
        for unit in units:
            text = unit.read_text(encoding="utf-8")
            with self.subTest(unit=unit.name):
                self.assertIn("User=smec", text)
                self.assertIn("EnvironmentFile=/srv/smec/.env", text)
                self.assertIn("Restart=always", text)
                used = management_commands_used(text)
                self.assertTrue(used <= commands or not used, used - commands)

    def test_every_scheduled_job_runs_an_existing_command(self):
        commands = set(get_commands())
        text = (DEPLOY / "cron" / "smec.crontab").read_text(encoding="utf-8")
        jobs = [line for line in text.splitlines() if line and not line.startswith(("#", "SHELL", "PATH"))]
        self.assertGreaterEqual(len(jobs), 7)
        for line in jobs:
            with self.subTest(line=line[:60]):
                used = management_commands_used(line)
                self.assertTrue(used, "no manage.py command in this line")
                self.assertTrue(used <= commands, used - commands)
                self.assertIn("/var/log/smec/", line)  # logs stay where the install script creates them

    def test_nginx_site_forwards_websocket_and_keeps_reports_private(self):
        text = (DEPLOY / "nginx" / "smec.conf").read_text(encoding="utf-8")
        self.assertIn("location /ws/", text)
        self.assertIn('proxy_set_header Upgrade $http_upgrade;', text)
        self.assertIn("proxy_pass http://127.0.0.1:8000;", text)
        self.assertNotIn("alias /srv/smec/private_reports", text)  # reports must never be served as files
        self.assertIn("limit_req_zone", text)

    def test_shell_scripts_have_valid_syntax(self):
        for script in ["install.sh", "update.sh"]:
            with self.subTest(script=script):
                result = subprocess.run(["bash", "-n", str(DEPLOY / "scripts" / script)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)


class ProductionSettingsTests(SimpleTestCase):
    def test_check_deploy_leaves_only_the_known_warnings(self):
        env = {
            **os.environ,
            "DJANGO_DEBUG": "False",
            "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),  # random per run; the real key comes from .env
            "DJANGO_ALLOWED_HOSTS": "smec.example.org",
            "DJANGO_CSRF_TRUSTED_ORIGINS": "https://smec.example.org",
            "DJANGO_SECURE_SSL_REDIRECT": "True",
            "DJANGO_SECURE_COOKIES": "True",
            "DJANGO_HSTS_SECONDS": "3600",
        }
        result = subprocess.run(
            ["python3", "manage.py", "check", "--deploy"],
            cwd=settings.BASE_DIR, env=env, capture_output=True, text=True, timeout=300,
        )
        output = result.stdout + result.stderr
        found = set(re.findall(r"\((security\.W\d+)\)", output))
        self.assertEqual(found, EXPECTED_WARNINGS, output)
        self.assertEqual(result.returncode, 0, output)
