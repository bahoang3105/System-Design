from django.urls import path

from urls.views import resolve_url

urlpatterns = [
    path("<str:short_code>", resolve_url, name="resolve-url"),
]
