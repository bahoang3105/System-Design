from datetime import timedelta
from unittest.mock import patch

from django.test import SimpleTestCase
from django.urls import reverse
from django.utils import timezone
from redis.exceptions import ConnectionError as RedisConnectionError
from redis.exceptions import TimeoutError as RedisTimeoutError

from .models import Url


@patch("urls.views.Url.objects.get")
class ResolveUrlTests(SimpleTestCase):
    def setUp(self):
        self.path = reverse("resolve-url", kwargs={"short_code": "demo"})
        self.destination = "https://example.com/page?source=demo"
        self.cache = self.enterContext(patch("urls.views.cache"))
        self.cache.get.return_value = None

    def test_cache_miss_populates_cache_and_redirects(self, lookup):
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
        self.cache.get.assert_called_once_with("url:demo")
        self.cache.set.assert_called_once_with(
            "url:demo",
            {"original_url": self.destination, "expired_at": None},
            timeout=5 * 60,
        )

    def test_expiration_boundary(self, lookup):
        now = timezone.now()
        cases = [
            ("future", timedelta(seconds=10), 302, 10),
            ("long_lived", timedelta(minutes=10), 302, 5 * 60),
            ("almost_expired", timedelta(milliseconds=500), 302, None),
            ("past", timedelta(seconds=-1), 404, None),
            ("exactly_now", timedelta(0), 404, None),
        ]

        with patch("urls.views.timezone.now", return_value=now):
            for name, offset, expected_status, expected_ttl in cases:
                with self.subTest(expiration=name):
                    self.cache.reset_mock()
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

                    if expected_ttl is None:
                        self.cache.set.assert_not_called()
                    else:
                        self.cache.set.assert_called_once_with(
                            "url:demo",
                            {
                                "original_url": self.destination,
                                "expired_at": now + offset,
                            },
                            timeout=expected_ttl,
                        )

    def test_cache_hit_skips_database(self, lookup):
        self.cache.get.return_value = {
            "original_url": self.destination,
            "expired_at": None,
        }

        response = self.client.get(self.path)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], self.destination)
        self.assertEqual(response["Cache-Control"], "no-store")
        lookup.assert_not_called()
        self.cache.set.assert_not_called()

    def test_cached_expiration_boundary(self, lookup):
        now = timezone.now()
        cases = [
            ("future", timedelta(seconds=10), 302),
            ("past", timedelta(seconds=-1), 404),
            ("exactly_now", timedelta(0), 404),
        ]

        with patch("urls.views.timezone.now", return_value=now):
            for name, offset, expected_status in cases:
                with self.subTest(expiration=name):
                    self.cache.reset_mock()
                    self.cache.get.return_value = {
                        "original_url": self.destination,
                        "expired_at": now + offset,
                    }

                    response = self.client.get(self.path)

                    self.assertEqual(response.status_code, expected_status)
                    if expected_status == 302:
                        self.assertEqual(response["Location"], self.destination)
                    else:
                        self.assertNotIn("Location", response)

                    lookup.assert_not_called()
                    self.cache.set.assert_not_called()

    def test_cache_read_failure_falls_back_to_database(self, lookup):
        self.cache.get.side_effect = RedisConnectionError("Redis unavailable")
        lookup.return_value = Url(
            short_code="demo",
            original_url=self.destination,
            expired_at=None,
        )

        with self.assertLogs("urls.views", level="WARNING"):
            response = self.client.get(self.path)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], self.destination)
        lookup.assert_called_once_with(short_code="demo")
        self.cache.set.assert_called_once()

    def test_cache_write_failure_still_redirects(self, lookup):
        self.cache.set.side_effect = RedisTimeoutError("Redis write timed out")
        lookup.return_value = Url(
            short_code="demo",
            original_url=self.destination,
            expired_at=None,
        )

        with self.assertLogs("urls.views", level="WARNING"):
            response = self.client.get(self.path)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], self.destination)
        self.assertEqual(response["Cache-Control"], "no-store")

    def test_unknown_code_returns_not_found(self, lookup):
        lookup.side_effect = Url.DoesNotExist

        response = self.client.get(self.path)

        self.assertEqual(response.status_code, 404)
        self.assertNotIn("Location", response)
        self.cache.set.assert_not_called()

    def test_overlong_code_is_rejected_without_lookup(self, lookup):
        path = reverse("resolve-url", kwargs={"short_code": "123456789"})

        response = self.client.get(path)

        self.assertEqual(response.status_code, 404)
        lookup.assert_not_called()
        self.cache.get.assert_not_called()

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
        self.cache.get.assert_not_called()
