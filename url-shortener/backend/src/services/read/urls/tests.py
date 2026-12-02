from datetime import timedelta
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone

from .models import Url


@patch("urls.views.Url.objects.get")
class ResolveUrlTests(SimpleTestCase):
    def setUp(self):
        self.path = reverse("resolve-url", kwargs={"short_code": "demo"})
        self.destination = "https://example.com/page?source=demo"

    def test_non_expiring_link_redirects_without_caching(self, lookup):
        lookup.return_value = Url(
            short_code="demo",
            original_url=self.destination,
            expired_at=None,
        )

        response = self.client.get(self.path)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], self.destination)
        self.assertEqual(response["Cache-Control"], "no-store")
        lookup.assert_called_once_with(short_code="demo")

    def test_expiration_boundary(self, lookup):
        now = timezone.now()
        cases = [
            ("future", timedelta(seconds=1), 302),
            ("past", timedelta(seconds=-1), 404),
            ("exactly_now", timedelta(0), 404),
        ]

        with patch("urls.views.timezone.now", return_value=now):
            for name, offset, expected_status in cases:
                with self.subTest(expiration=name):
                    lookup.return_value = Url(
                        short_code="demo",
                        original_url=self.destination,
                        expired_at=now + offset,
                    )

                    response = self.client.get(self.path)

                    self.assertEqual(response.status_code, expected_status)
                    if expected_status == 302:
                        self.assertEqual(response["Location"], self.destination)
                    else:
                        self.assertNotIn("Location", response)

    def test_unknown_code_returns_not_found(self, lookup):
        lookup.side_effect = Url.DoesNotExist

        response = self.client.get(self.path)

        self.assertEqual(response.status_code, 404)
        self.assertNotIn("Location", response)

    def test_overlong_code_is_rejected_without_lookup(self, lookup):
        path = reverse("resolve-url", kwargs={"short_code": "123456789"})

        response = self.client.get(path)

        self.assertEqual(response.status_code, 404)
        lookup.assert_not_called()

    def test_head_redirects_without_response_body(self, lookup):
        lookup.return_value = Url(
            short_code="demo",
            original_url=self.destination,
            expired_at=None,
        )

        response = self.client.head(self.path)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], self.destination)
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(response.content, b"")

    def test_unsupported_methods_are_rejected_without_lookup(self, lookup):
        for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            with self.subTest(method=method):
                response = self.client.generic(method, self.path)

                self.assertEqual(response.status_code, 405)

        lookup.assert_not_called()
