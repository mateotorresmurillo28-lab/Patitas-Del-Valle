from django.contrib import admin
from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from app_catalogo.models import Producto
from .models import DetallePedido, Pedido

class DetallePedidoInline(admin.TabularInline):
    model = DetallePedido
    extra = 0
    readonly_fields = ("producto", "servicio", "cita", "nombre_producto", "precio_unitario", "cantidad")
    can_delete = False
    def has_add_permission(self, request, obj=None):
        return False


class PedidoAdminForm(forms.ModelForm):
    class Meta:
        model = Pedido
        fields = "__all__"

    def clean_estado(self):
        estado_nuevo = self.cleaned_data["estado"]
        if not self.instance.pk:
            raise ValidationError("Los pedidos se crean desde una compra confirmada.")
        estado_anterior = Pedido.objects.get(pk=self.instance.pk).estado
        transiciones = {
            "PENDIENTE": {"PAGADO", "CANCELADO"},
            "PAGADO": {"ENVIADO", "CANCELADO"},
            "ENVIADO": {"ENTREGADO"},
            "ENTREGADO": set(),
            "CANCELADO": set(),
        }
        if estado_nuevo != estado_anterior and estado_nuevo not in transiciones[estado_anterior]:
            raise ValidationError("El cambio de estado no está permitido.")
        return estado_nuevo

@admin.register(Pedido)
class PedidoAdmin(admin.ModelAdmin):
    form = PedidoAdminForm
    list_display = ("id", "cliente", "resumen_productos", "creado_en", "metodo_pago", "total", "estado")
    list_filter = ("estado", "metodo_pago")
    search_fields = ("id", "cliente__username", "cliente__email", "direccion_entrega", "detalles__nombre_producto")
    list_select_related = ("cliente",)
    readonly_fields = ("total",)
    inlines = [DetallePedidoInline]

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("detalles")

    @admin.display(description="Artículos del pedido")
    def resumen_productos(self, obj):
        return ", ".join(
            f"{detalle.nombre_producto} × {detalle.cantidad}"
            for detalle in obj.detalles.all()
        ) or "Sin artículos"

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            estado_anterior = (
                Pedido.objects.select_for_update().get(pk=obj.pk).estado if change else None
            )
            super().save_model(request, obj, form, change)
            if estado_anterior != "CANCELADO" and obj.estado == "CANCELADO":
                cantidades = {}
                for detalle in obj.detalles.select_related("cita"):
                    if detalle.producto_id:
                        cantidades[detalle.producto_id] = cantidades.get(detalle.producto_id, 0) + detalle.cantidad
                    if detalle.cita and detalle.cita.estado in ("SOLICITADA", "CONFIRMADA"):
                        detalle.cita.estado = "CANCELADA"
                        detalle.cita.save(update_fields=["estado"])
                for producto_id, cantidad in cantidades.items():
                    Producto.objects.select_for_update().filter(pk=producto_id).update(stock=F("stock") + cantidad)


@admin.register(DetallePedido)
class DetallePedidoAdmin(admin.ModelAdmin):
    list_display = ("pedido", "nombre_producto", "producto", "servicio", "cantidad", "precio_unitario")
    readonly_fields = ("pedido", "producto", "servicio", "cita", "nombre_producto", "precio_unitario", "cantidad")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
