from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from app_catalogo.models import Producto
from app_usuarios.models import Perfil
from app_usuarios.permisos import es_administrador
from . import carrito
from .models import DetallePedido, Pedido


def ver_carrito(request):
    items, total = carrito.detallar(request)
    return render(request, "app_pedidos/carrito.html", {"items": items, "total": total})


@require_POST
def agregar_al_carrito(request, id):
    producto = get_object_or_404(Producto, id=id, disponible=True)
    cantidad = max(1, carrito.entero(request.POST.get("cantidad"), 1))
    previa = carrito.cantidad_de(request, producto.id)
    if producto.stock < 1 or previa + cantidad > producto.stock:
        disponibles = max(0, producto.stock - previa)
        messages.error(request, f"No hay suficiente inventario de «{producto.nombre}». Puede agregar hasta {disponibles} unidad(es) más.")
        return redirect("detalle_producto", id=producto.id)
    carrito.agregar(request, producto.id, cantidad)
    messages.success(request, f"«{producto.nombre}» se agregó al carrito.")
    return redirect("ver_carrito")


@require_POST
def actualizar_carrito(request, id):
    producto = get_object_or_404(Producto, id=id)
    cantidad = carrito.entero(request.POST.get("cantidad"), 1)
    if cantidad > producto.stock:
        messages.error(request, f"Solo hay {producto.stock} unidad(es) de «{producto.nombre}».")
    else:
        carrito.fijar(request, producto.id, cantidad)
        messages.info(request, "Carrito actualizado.")
    return redirect("ver_carrito")


@require_POST
def quitar_del_carrito(request, id):
    carrito.quitar(request, id)
    messages.info(request, "Producto retirado del carrito.")
    return redirect("ver_carrito")


@require_POST
def vaciar_carrito(request):
    carrito.vaciar(request)
    messages.info(request, "Su carrito quedó vacío.")
    return redirect("ver_carrito")


@login_required
def confirmar_pedido(request):
    items, total = carrito.detallar(request)
    if not items:
        messages.warning(request, "Su carrito está vacío. Agregue productos antes de confirmar.")
        return redirect("lista_productos")
    perfil = Perfil.objects.filter(usuario=request.user).first()
    datos = {"direccion_entrega": perfil.direccion if perfil else "", "metodo_pago": "CONTRAENTREGA", "notas": ""}
    errores = []
    if request.method == "POST":
        datos = {
            "direccion_entrega": request.POST.get("direccion_entrega", "").strip(),
            "metodo_pago": request.POST.get("metodo_pago", ""),
            "notas": request.POST.get("notas", "").strip(),
        }
        metodos_validos = [codigo for codigo, _ in Pedido.METODOS_PAGO]
        if not datos["direccion_entrega"]:
            errores.append("La dirección de entrega es obligatoria.")
        if datos["metodo_pago"] not in metodos_validos:
            errores.append("Seleccione un método de pago válido.")
        for item in items:
            producto = item["producto"]
            if not producto.disponible:
                errores.append(f"«{producto.nombre}» ya no está disponible.")
            elif item["cantidad"] > producto.stock:
                errores.append(f"Solo quedan {producto.stock} unidad(es) de «{producto.nombre}».")
        if total < Decimal("20000"):
            errores.append("El valor mínimo de compra es $20.000.")
        if not errores:
            with transaction.atomic():
                # Volvemos a consultar los productos dentro de la transacción antes de descontar.
                lineas = []
                for item in items:
                    producto = Producto.objects.select_for_update().get(pk=item["producto"].pk)
                    cantidad = item["cantidad"]
                    if not producto.disponible or cantidad > producto.stock:
                        errores.append(f"Solo quedan {producto.stock} unidad(es) de «{producto.nombre}».")
                        break
                    lineas.append((producto, cantidad))
                if not errores:
                    pedido = Pedido.objects.create(
                        cliente=request.user, direccion_entrega=datos["direccion_entrega"],
                        metodo_pago=datos["metodo_pago"], notas=datos["notas"], total=total,
                    )
                    for producto, cantidad in lineas:
                        DetallePedido.objects.create(
                            pedido=pedido, producto=producto, nombre_producto=producto.nombre,
                            precio_unitario=producto.precio, cantidad=cantidad,
                        )
                        producto.stock -= cantidad
                        producto.save(update_fields=["stock"])
            if not errores:
                carrito.vaciar(request)
                messages.success(request, f"¡Gracias por su compra! Su pedido #{pedido.id} fue registrado.")
                return redirect("detalle_pedido", id=pedido.id)
    return render(request, "app_pedidos/confirmar.html", {
        "items": items, "total": total, "datos": datos, "errores": errores,
        "metodos_pago": Pedido.METODOS_PAGO,
    })


@login_required
def mis_pedidos(request):
    return render(request, "app_pedidos/mis_pedidos.html", {"pedidos": Pedido.objects.filter(cliente=request.user)})


@login_required
def detalle_pedido(request, id):
    query = Pedido.objects.all() if es_administrador(request.user) else Pedido.objects.filter(cliente=request.user)
    pedido = get_object_or_404(query.prefetch_related("detalles"), id=id)
    return render(request, "app_pedidos/pedido_detalle.html", {"pedido": pedido})
