from datetime import timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from app_catalogo.models import Producto, Servicio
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
    cantidad = carrito.entero(request.POST.get("cantidad"), 0)
    if not carrito.validar_cantidad(cantidad):
        messages.error(request, "Indique una cantidad entera mayor que cero.")
        return redirect("detalle_producto", id=producto.id)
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
    cantidad = carrito.entero(request.POST.get("cantidad"), -1)
    if cantidad < 0:
        messages.error(request, "Indique una cantidad entera igual o mayor que cero.")
    elif cantidad > 0 and (not producto.disponible or cantidad > producto.stock):
        messages.error(request, f"Solo hay {producto.stock} unidad(es) de «{producto.nombre}».")
    else:
        carrito.fijar(request, producto.id, cantidad)
        messages.info(request, "Producto retirado del carrito." if cantidad == 0 else "Carrito actualizado.")
    return redirect("ver_carrito")


@require_POST
def quitar_del_carrito(request, id):
    carrito.quitar(request, id)
    messages.info(request, "Producto retirado del carrito.")
    return redirect("ver_carrito")


@require_POST
def quitar_servicio_del_carrito(request, clave):
    carrito.quitar_servicio(request, clave)
    messages.info(request, "Servicio retirado de la bolsa.")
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
        messages.warning(request, "Su carrito esta vacio. Agregue productos antes de confirmar.")
        return redirect("lista_productos")
    perfil = Perfil.objects.filter(usuario=request.user).first()
    clave_sesion = request.session.get("clave_compra")
    if not clave_sesion:
        clave_sesion = str(uuid4())
        request.session["clave_compra"] = clave_sesion
    datos = {"direccion_entrega": perfil.direccion if perfil else "", "metodo_pago": "CONTRAENTREGA", "notas": ""}
    errores = []
    if request.method == "POST":
        try:
            clave_formulario = str(UUID(request.POST.get("clave_compra", "")))
        except (TypeError, ValueError, AttributeError):
            clave_formulario = ""
        pedido_existente = Pedido.objects.filter(clave_idempotencia=clave_formulario, cliente=request.user).first() if clave_formulario else None
        if pedido_existente:
            return redirect("detalle_pedido", id=pedido_existente.id)
        if clave_formulario != clave_sesion:
            errores.append("El formulario venció. Recargue la página para confirmar su pedido.")
        datos = {
            "direccion_entrega": request.POST.get("direccion_entrega", "").strip(),
            "metodo_pago": request.POST.get("metodo_pago", "").strip(),
            "notas": request.POST.get("notas", "").strip(),
        }
        metodos_validos = {codigo for codigo, _ in Pedido.METODOS_PAGO}
        if not datos["direccion_entrega"] or len(datos["direccion_entrega"]) > 200:
            errores.append("Ingrese una direccion de entrega de hasta 200 caracteres.")
        if datos["metodo_pago"] not in metodos_validos:
            errores.append("Seleccione un metodo de pago valido.")
        if len(datos["notas"]) > 200:
            errores.append("Las notas no pueden superar los 200 caracteres.")
        if not errores:
            with transaction.atomic():
                productos_en_carrito = [item for item in items if item["tipo"] == "producto"]
                servicios_en_carrito = [item for item in items if item["tipo"] == "servicio"]
                ids = sorted(item["producto"].pk for item in productos_en_carrito)
                productos = Producto.objects.select_for_update().filter(pk__in=ids).order_by("pk")
                por_id = {producto.pk: producto for producto in productos}
                lineas = []
                for item in productos_en_carrito:
                    producto = por_id.get(item["producto"].pk)
                    cantidad = item["cantidad"]
                    if producto is None or not producto.disponible or producto.stock <= 0:
                        errores.append(f"El producto {item['producto'].nombre} ya no esta disponible.")
                    elif not carrito.validar_cantidad(cantidad) or cantidad > producto.stock:
                        errores.append(f"Solo hay {producto.stock} unidad(es) de {producto.nombre}.")
                    else:
                        lineas.append(("producto", producto, cantidad))

                from app_agenda.models import Cita
                from app_agenda.views import validar_cita
                from app_usuarios.models import Mascota

                servicio_ids = sorted({item["servicio"].pk for item in servicios_en_carrito})
                servicios = {
                    servicio.pk: servicio
                    for servicio in Servicio.objects.select_for_update().filter(
                        pk__in=servicio_ids, activo=True
                    ).order_by("pk")
                }
                mascota_ids = {item["mascota"].pk for item in servicios_en_carrito}
                mascotas = {
                    mascota.pk: mascota for mascota in Mascota.objects.filter(
                        pk__in=mascota_ids, propietario=request.user
                    )
                }
                horarios_pedido = {}
                for item in servicios_en_carrito:
                    datos_cita = item["cita_datos"]
                    servicio = servicios.get(item["servicio"].pk)
                    mascota = mascotas.get(item["mascota"].pk)
                    if servicio is None:
                        errores.append(f"El servicio {item['nombre']} ya no está disponible.")
                        continue
                    if mascota is None:
                        errores.append("Una mascota de la bolsa ya no pertenece a su cuenta.")
                        continue
                    fecha_hora, errores_cita = validar_cita(
                        servicio, mascota, datos_cita["fecha_hora"]
                    )
                    if errores_cita:
                        errores.extend(errores_cita)
                        continue
                    rangos = horarios_pedido.setdefault(servicio.pk, [])
                    fin = fecha_hora + timedelta(minutes=servicio.duracion_minutos)
                    if any(fecha_hora < otro_fin and fin > otro_inicio for otro_inicio, otro_fin in rangos):
                        errores.append(f"Los horarios de {servicio.nombre} se cruzan. Elija otra hora.")
                        continue
                    rangos.append((fecha_hora, fin))
                    lineas.append(("servicio", servicio, mascota, fecha_hora, datos_cita["observaciones"]))

                total_actual = sum(
                    (linea[1].precio * linea[2] for linea in lineas if linea[0] == "producto"),
                    Decimal("0"),
                ) + sum(
                    (linea[1].precio for linea in lineas if linea[0] == "servicio"),
                    Decimal("0"),
                )
                if not errores and total_actual < Decimal("20000"):
                    errores.append("El valor minimo de compra es $20.000.")
                if not errores and lineas:
                    try:
                        with transaction.atomic():
                            pedido = Pedido.objects.create(
                                cliente=request.user, direccion_entrega=datos["direccion_entrega"],
                                metodo_pago=datos["metodo_pago"], notas=datos["notas"], total=total_actual,
                                clave_idempotencia=clave_formulario,
                            )
                    except IntegrityError:
                        pedido = Pedido.objects.filter(clave_idempotencia=clave_formulario, cliente=request.user).first()
                        if pedido:
                            return redirect("detalle_pedido", id=pedido.id)
                        raise
                    for linea in lineas:
                        if linea[0] == "producto":
                            _, producto, cantidad = linea
                            DetallePedido.objects.create(
                                pedido=pedido, producto=producto, nombre_producto=producto.nombre,
                                precio_unitario=producto.precio, cantidad=cantidad,
                            )
                            producto.stock -= cantidad
                            producto.save(update_fields=["stock"])
                        else:
                            _, servicio, mascota, fecha_hora, observaciones = linea
                            cita = Cita.objects.create(
                                cliente=request.user, mascota=mascota, servicio=servicio,
                                fecha_hora=fecha_hora, observaciones=observaciones,
                            )
                            DetallePedido.objects.create(
                                pedido=pedido, servicio=servicio, cita=cita,
                                nombre_producto=servicio.nombre, precio_unitario=servicio.precio,
                                cantidad=1,
                            )
                elif not errores:
                    errores.append("No se puede crear un pedido sin productos ni servicios.")
            if not errores:
                carrito.vaciar(request)
                request.session["clave_compra"] = str(uuid4())
                messages.success(request, f"Gracias por su compra. Su pedido #{pedido.id} fue registrado.")
                return redirect("detalle_pedido", id=pedido.id)
    return render(request, "app_pedidos/confirmar.html", {
        "items": items, "total": total, "datos": datos, "errores": errores,
        "metodos_pago": Pedido.METODOS_PAGO, "clave_compra": clave_sesion,
    })

@login_required
def mis_pedidos(request):
    return render(request, "app_pedidos/mis_pedidos.html", {"pedidos": Pedido.objects.filter(cliente=request.user)})


@login_required
def detalle_pedido(request, id):
    query = Pedido.objects.all() if es_administrador(request.user) else Pedido.objects.filter(cliente=request.user)
    pedido = get_object_or_404(query.prefetch_related("detalles"), id=id)
    return render(request, "app_pedidos/pedido_detalle.html", {"pedido": pedido})
