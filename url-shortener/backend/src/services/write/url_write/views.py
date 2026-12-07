from django.http import JsonResponse, HttpRequest
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.csrf import ensure_csrf_cookie
import json
import hashlib
import logging
import secrets
from .models import URL
from datetime import timedelta
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.db import IntegrityError
from django.db.models import Value
from django.db.models.functions import Greatest


ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
MAX_SHORT_CODE_ATTEMPTS = 5
logger = logging.getLogger(__name__)

@require_GET
@ensure_csrf_cookie
def health(request):
    return JsonResponse({"status": "ok"})

@require_POST
def create(request: HttpRequest) -> JsonResponse:
    if request.content_type != "application/json":
        return JsonResponse({"error": "Invalid content type"}, status = 415)

    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    
    if not isinstance(data, dict) or not isinstance(data.get("original_url"), str):
        return JsonResponse({"error": "Invalid body"}, status = 400)

    original_url = data["original_url"].strip()
    try:
        URLValidator(schemes=["http", "https"])(original_url)
    except ValidationError:
        return JsonResponse({"error": "Enter a valid HTTP or HTTPS URL"}, status=400)

    now = timezone.now()
    expired_at = now + timedelta(minutes=5)
    for attempt in range(MAX_SHORT_CODE_ATTEMPTS):
        hash_input = original_url
        if attempt > 0:
            hash_input = f"{original_url}\0{secrets.token_hex(16)}"
        hash_bytes = hashlib.sha256(hash_input.encode("utf-8")).digest()
        short_code = base62_encode(hash_bytes)[:8].rjust(8, "0")

        try:
            shortened_url, _ = URL.objects.update_or_create(
                original_url=original_url,
                defaults={
                    "expired_at": Greatest("expired_at", Value(expired_at)),
                },
                create_defaults={
                    "short_code": short_code,
                    "created_at": now,
                    "expired_at": expired_at,
                },
            )
        except IntegrityError:
            logger.warning(
                "URL write failed on attempt %s", attempt + 1, exc_info=True
            )
            continue
        else:
            break
    else:
        logger.error(
            "URL creation failed after %s attempts",
            MAX_SHORT_CODE_ATTEMPTS,
        )
        return JsonResponse(
            {"error": "Unable to save the URL. Please retry."},
            status=503,
        )

    return JsonResponse({"short_code": shortened_url.short_code}, status = 200)

def base62_encode(data: bytes) -> str:
    number = int.from_bytes(data, byteorder="big")
    characters = []
    while (number):
        remainder = number % 62
        number = number // 62
        characters.append(ALPHABET[remainder])

    return "".join(reversed(characters)) or "0"