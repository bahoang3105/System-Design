from django.urls import include, path


urlpatterns = [
    path("", include("url_write.routes")),
]