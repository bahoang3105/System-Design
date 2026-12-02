from django.http import HttpRequest, Http404, HttpResponseRedirect
from django.utils import timezone
from django.views.decorators.http import require_safe

from .models import Url


@require_safe
def resolve_url(request: HttpRequest, short_code: str) -> HttpResponseRedirect:
    if len(short_code) > 8:
        raise Http404("Link not found")

    try:
        url = Url.objects.get(short_code=short_code)
    except Url.DoesNotExist:
        raise Http404("Link not found") from None

    if url.expired_at is not None and url.expired_at <= timezone.now():
        raise Http404("Link Not found")

    response = HttpResponseRedirect(url.original_url)
    response["Cache-Control"] = "no-store"
    return response
