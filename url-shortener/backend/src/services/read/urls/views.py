import logging

from django.core.cache import cache
from django.http import HttpRequest, Http404, HttpResponseRedirect
from django.utils import timezone
from django.views.decorators.http import require_safe
from redis.exceptions import RedisError

from .models import Url, SHORT_CODE_MAX_LENGTH

logger = logging.getLogger(__name__)
URL_CACHE_TTL_SECONDS = 5 * 60


@require_safe
def resolve_url(_: HttpRequest, short_code: str) -> HttpResponseRedirect:
    if len(short_code) > SHORT_CODE_MAX_LENGTH:
        raise Http404("Link not found")

    key = f"url:{short_code}"

    try:
        data = cache.get(key)
    except RedisError:
        logger.warning("Redis lookup failed", exc_info=True)
        data = None

    cache_miss = data is None
    if cache_miss:
        try:
            url = Url.objects.get(short_code=short_code)
        except Url.DoesNotExist:
            raise Http404("Link not found") from None

        data = {
            "original_url": url.original_url,
            "expired_at": url.expired_at,
        }

    now = timezone.now()
    expired_at = data["expired_at"]

    if expired_at is not None and expired_at <= now:
        raise Http404("Link Not found")

    if cache_miss:
        ttl = URL_CACHE_TTL_SECONDS
        if expired_at is not None:
            ttl = min(ttl, int((expired_at - now).total_seconds()))

        if ttl > 0:
            try:
                cache.set(key, data, timeout=ttl)
            except RedisError:
                logger.warning("Redis write failed", exc_info=True)

    response = HttpResponseRedirect(data["original_url"])
    response["Cache-Control"] = "no-store"
    return response
