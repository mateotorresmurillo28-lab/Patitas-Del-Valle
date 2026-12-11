from django.shortcuts import render


def inicio(request):
    from app_catalogo.models import Categoria, Producto, Servicio
    return render(request, "inicio.html", {
        "categorias": Categoria.objects.all(),
        "productos": Producto.objects.filter(disponible=True, stock__gt=0).select_related("categoria")[:4],
        "servicios": Servicio.objects.filter(activo=True)[:3],
    })


def error_403(request, exception=None):
    return render(request, "403.html", status=403)


def error_404(request, exception=None):
    return render(request, "404.html", status=404)


def error_500(request):
    return render(request, "500.html", status=500)
