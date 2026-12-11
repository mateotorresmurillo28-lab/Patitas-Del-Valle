from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

from . import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.inicio, name="inicio"),
    path("usuarios/", include("app_usuarios.urls")),
    path("catalogo/", include("app_catalogo.urls")),
    path("tienda/", include("app_pedidos.urls")),
    path("agenda/", include("app_agenda.urls")),
]

handler403 = "pr_patitas.views.error_403"
handler404 = "pr_patitas.views.error_404"
handler500 = "pr_patitas.views.error_500"

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
