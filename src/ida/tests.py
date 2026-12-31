"""Tests of the project's own views and settings."""

import tempfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import DatabaseError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from envyronment import MissingEnvironmentVariableError

from ida import deployment_secrets
from ida.urls import urlpatterns


class MediaTestCase(TestCase):
    """Invoices are only for users who may see them."""

    def setUp(self):
        """Serve a temporary folder with one invoice."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        Path(folder.name, "invoices").mkdir()
        Path(folder.name, "invoices", "a.pdf").write_bytes(b"%PDF-secret")
        self.url = "/media/invoices/a.pdf"
        # The URL pattern holds the folder since the start of the process.
        pattern = next(pattern for pattern in urlpatterns if getattr(pattern, "name", None) == "media")
        self.enterContext(patch.dict(pattern.default_args, {"document_root": folder.name}))
        self.user = get_user_model().objects.create_user(username="user", password="x")

    def test_anonymous_visitors_must_log_in(self):
        """Neither the file nor whether it exists is shown."""
        for url in (self.url, "/media/invoices/missing.pdf"):
            self.assertRedirects(
                self.client.get(url), f"{reverse('admin:login')}?next={url}", fetch_redirect_response=False
            )

    def test_the_permission_is_required(self):
        """A login alone is not enough."""
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.user.user_permissions.add(Permission.objects.get(codename="view_invoice"))
        response = self.client.get(self.url)
        self.assertEqual(b"".join(response.streaming_content), b"%PDF-secret")  # type: ignore[reportAttributeAccessIssue]
        self.assertEqual(self.client.get("/media/../db.sqlite3").status_code, 400)


class HealthTestCase(TestCase):
    """The health check needs no login."""

    def test_reports_whether_the_database_answers(self):
        """200, or 503 without details."""
        self.assertEqual(self.client.get("/healthz").status_code, 200)
        with patch("ida.views.get_user_model") as model:
            model.return_value.objects.exists.side_effect = DatabaseError("secret detail")
            response = self.client.get("/healthz")
        self.assertEqual((response.status_code, response.content), (503, b"unavailable\n"))


class SecretsTestCase(SimpleTestCase):
    """Secrets come from files first."""

    def test_order(self):
        """File, environment, default."""
        with tempfile.TemporaryDirectory() as folder, patch.object(deployment_secrets, "SECRETS_DIR", Path(folder)):
            with patch.dict("os.environ", {"A_SECRET": "environment"}):
                self.assertEqual(deployment_secrets.read_secret("A_SECRET"), "environment")
                Path(folder, "A_SECRET").write_text("file\n", encoding="utf-8")
                self.assertEqual(deployment_secrets.read_secret("A_SECRET"), "file")
            self.assertEqual(deployment_secrets.read_secret("OTHER_SECRET", ""), "")
            with self.assertRaises(MissingEnvironmentVariableError):
                deployment_secrets.read_secret("OTHER_SECRET")
