from datetime import datetime, timedelta, timezone
import json
from unittest.mock import patch

from django.db import OperationalError
from django.test import Client, SimpleTestCase
from django.urls import reverse

from .models import URL


class HealthTests(SimpleTestCase):
    def test_health_returns_ok_without_database_access(self):
        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_health_rejects_post(self):
        response = self.client.post(reverse("health"))

        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.headers["Allow"], "GET")


class CreateURLTests(SimpleTestCase):
    def test_create_saves_url_with_five_minute_expiration_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.get(reverse("health"))
        token = client.cookies["csrftoken"].value

        now = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
        with (
            patch("url_write.views.timezone.now", return_value=now),
            patch(
                "url_write.views.URL.objects.update_or_create",
                side_effect=lambda original_url, defaults, create_defaults: (
                    URL(original_url=original_url, **create_defaults), True
                ),
            ) as create_record,
        ):
            response = client.post(
                reverse("create"),
                data={"original_url": "https://example.com"},
                content_type="application/json",
                HTTP_X_CSRFTOKEN=token,
            )

        self.assertEqual(response.status_code, 200)
        create_record.assert_called_once_with(
            original_url="https://example.com",
            defaults={"expired_at": now + timedelta(minutes=5)},
            create_defaults={
                "short_code": response.json()["short_code"],
                "created_at": now,
                "expired_at": now + timedelta(minutes=5),
            },
        )

    def test_create_rejects_non_json_content(self):
        response = self.client.post(
            reverse("create"),
            data={"original_url": "https://example.com"},
        )

        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json(), {"error": "Invalid content type"})

    def test_create_rejects_malformed_json_and_invalid_encoding(self):
        for body in (b'{"original_url":', b"\xff"):
            with self.subTest(body=body):
                response = self.client.post(
                    reverse("create"),
                    data=body,
                    content_type="application/json",
                )

                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json(), {"error": "Invalid JSON"})

    def test_create_requires_original_url(self):
        response = self.client.post(
            reverse("create"),
            data={},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"error": "Invalid body"})

    def test_create_rejects_get(self):
        response = self.client.get(reverse("create"))

        self.assertEqual(response.status_code, 405)
        self.assertEqual(response.headers["Allow"], "POST")

    def test_create_rejects_invalid_bodies_and_urls(self):
        for body in (None, [], "url", 1, {"original_url": None},
                     {"original_url": 123}, {"original_url": ""},
                     {"original_url": "not-a-url"},
                     {"original_url": "javascript:alert(1)"}):
            with self.subTest(body=body):
                response = self.client.post(
                    reverse("create"),
                    data=json.dumps(body),
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 400)

    def test_create_renews_existing_url_and_returns_its_code(self):
        existing = URL(short_code="existing", original_url="https://example.com")
        with patch(
            "url_write.views.URL.objects.update_or_create",
            return_value=(existing, False),
        ) as update_record:
            response = self.client.post(
                reverse("create"),
                data={"original_url": " https://example.com "},
                content_type="application/json",
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"short_code": "existing"})
        self.assertEqual(update_record.call_args.kwargs["original_url"], existing.original_url)
        self.assertEqual(
            set(update_record.call_args.kwargs["defaults"]), {"expired_at"}
        )

    def test_create_requires_csrf_credentials(self):
        client = Client(enforce_csrf_checks=True)
        response = client.post(
            reverse("create"),
            data={"original_url": "https://example.com"},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)

    def test_database_errors_are_not_reported_as_invalid_json(self):
        with patch(
            "url_write.views.URL.objects.update_or_create",
            side_effect=OperationalError("Database unavailable"),
        ):
            with self.assertRaises(OperationalError):
                self.client.post(
                    reverse("create"),
                    data={"original_url": "https://example.com"},
                    content_type="application/json",
                )

