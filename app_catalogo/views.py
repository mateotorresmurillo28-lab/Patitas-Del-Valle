from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from app_usuarios.permisos import crear_roles, solo_administradores
from .models import Categoria, Producto, Servicio


def lista_productos(request):
    productos = Producto.objects.filter(disponible=True).select_related("categoria")
    categorias = Categoria.objects.all()
    categoria_id = request.GET.get("categoria", "")
    busqueda = request.GET.get("q", "").strip()
    if categoria_id.isdigit():
        productos = productos.filter(categoria_id=int(categoria_id))
    if busqueda:
        productos = productos.filter(nombre__icontains=busqueda)
    return render(request, "app_catalogo/productos.html", {
        "productos": productos, "categorias": categorias,
        "categoria_id": categoria_id, "busqueda": busqueda,
    })


def detalle_producto(request, id):
    producto = get_object_or_404(Producto, id=id, disponible=True)
    return render(request, "app_catalogo/producto_detalle.html", {"producto": producto})


def lista_servicios(request):
    return render(request, "app_catalogo/servicios.html", {"servicios": Servicio.objects.filter(activo=True)})


@login_required
@solo_administradores
def inicializar(request):
    crear_roles()
    messages.success(request, "El catálogo de muestra ya está cargado. Puedes editarlo o agregar más elementos desde el administrador.")
    return redirect("lista_productos")
