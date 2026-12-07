from datetime import datetime, timedelta, timezone
import hashlib
import json
from unittest.mock import patch

from django.db import IntegrityError, OperationalError, connection
from django.test import Client, SimpleTestCase, TransactionTestCase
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
        create_record.assert_called_once()
        self.assertEqual(
            create_record.call_args.kwargs["original_url"], "https://example.com"
        )
        self.assertEqual(
            create_record.call_args.kwargs["create_defaults"],
            {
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

    def test_create_retries_short_code_collisions_with_fresh_nonces(self):
        original_url = "https://example.com"
        created = URL(short_code="newcode1", original_url=original_url)
        with (
            patch(
                "url_write.views.secrets.token_hex",
                side_effect=["nonce-one", "nonce-two"],
            ) as nonce,
            patch(
                "url_write.views.base62_encode",
                side_effect=["taken001", "taken002", "newcode1"],
            ) as encode,
            patch(
                "url_write.views.URL.objects.update_or_create",
                side_effect=[
                    IntegrityError("Duplicate short code"),
                    IntegrityError("Duplicate short code"),
                    (created, True),
                ],
            ) as create_record,
            self.assertLogs("url_write.views", level="WARNING"),
        ):
            response = self.client.post(
                reverse("create"),
                data={"original_url": original_url},
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"short_code": "newcode1"})
        self.assertEqual(nonce.call_count, 2)
        hash_inputs = [
            original_url,
            f"{original_url}\0nonce-one",
            f"{original_url}\0nonce-two",
        ]
        self.assertEqual(
            [call.args[0] for call in encode.call_args_list],
            [hashlib.sha256(value.encode("utf-8")).digest() for value in hash_inputs],
        )
        self.assertEqual(
            [
                call.kwargs["create_defaults"]["short_code"]
                for call in create_record.call_args_list
            ],
            ["taken001", "taken002", "newcode1"],
        )
        for call in create_record.call_args_list:
            self.assertEqual(call.kwargs["original_url"], original_url)
            self.assertEqual(set(call.kwargs["defaults"]), {"expired_at"})

    def test_create_logs_and_returns_503_when_collisions_exhaust_retries(self):
        with (
            patch(
                "url_write.views.URL.objects.update_or_create",
                side_effect=IntegrityError("Duplicate short code"),
            ) as create_record,
            self.assertLogs("url_write.views", level="ERROR") as logs,
        ):
            response = self.client.post(
                reverse("create"),
                data={"original_url": "https://example.com"},
                content_type="application/json",
            )

        self.assertEqual(create_record.call_count, 5)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json(),
            {"error": "Unable to save the URL. Please retry."},
        )
        self.assertIn("URL creation failed after 5 attempts", logs.output[0])

    def test_create_retries_other_integrity_errors_and_logs_failures(self):
        with (
            patch(
                "url_write.views.URL.objects.update_or_create",
                side_effect=IntegrityError("Other integrity failure"),
            ) as create_record,
            self.assertLogs("url_write.views", level="WARNING") as logs,
        ):
            response = self.client.post(
                reverse("create"),
                data={"original_url": "https://example.com"},
                content_type="application/json",
            )

        self.assertEqual(create_record.call_count, 5)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            sum(record.levelname == "WARNING" for record in logs.records), 5
        )
        self.assertIn("Other integrity failure", logs.output[0])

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


class ExpirationTests(TransactionTestCase):
    def setUp(self):
        with connection.schema_editor() as editor:
            editor.create_model(URL)
        self.addCleanup(self.drop_url_table)

    def drop_url_table(self):
        with connection.schema_editor() as editor:
            editor.delete_model(URL)

    def test_out_of_order_requests_do_not_shorten_expiration(self):
        original_url = "https://example.com"
        earlier = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
        later = earlier + timedelta(seconds=30)

        for request_time in (later, earlier):
            with patch("url_write.views.timezone.now", return_value=request_time):
                response = self.client.post(
                    reverse("create"),
                    data={"original_url": original_url},
                    content_type="application/json",
                )
            self.assertEqual(response.status_code, 200)

        url = URL.objects.get(original_url=original_url)
        self.assertEqual(url.expired_at, later + timedelta(minutes=5))
        self.assertEqual(url.short_code, response.json()["short_code"])
        self.assertEqual(URL.objects.count(), 1)

    def test_renewal_extends_expiration_and_handles_null(self):
        now = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
        for index, expiration in enumerate((now - timedelta(minutes=1), None)):
            with self.subTest(expiration=expiration):
                original_url = f"https://example.com/{index}"
                url = URL.objects.create(
                    short_code=f"code{index}",
                    original_url=original_url,
                    created_at=now - timedelta(minutes=10),
                    expired_at=expiration,
                )
                with patch("url_write.views.timezone.now", return_value=now):
                    response = self.client.post(
                        reverse("create"),
                        data={"original_url": original_url},
                        content_type="application/json",
                    )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"short_code": url.short_code})
                url.refresh_from_db()
                self.assertEqual(url.expired_at, now + timedelta(minutes=5))

