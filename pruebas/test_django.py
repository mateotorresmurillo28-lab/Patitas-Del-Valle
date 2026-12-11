"""Casos de integración con el TestCase incluido en Django."""
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from app_catalogo.models import Categoria, Producto
from app_pedidos.models import Pedido


class FlujosPrincipalesTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.categoria = Categoria.objects.create(nombre="Pruebas Django")
        cls.producto = Producto.objects.create(
            nombre="Alimento ficticio", precio="25000", stock=4,
            categoria=cls.categoria,
        )
        cls.usuario = get_user_model().objects.create_user(
            username="ana_django", email="ana.django@correo.example", password="ClaveSegura#2026"
        )

    def test_portada_carga_con_diseno(self):
        respuesta = self.client.get(reverse("inicio"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Patitas del Valle")

    def test_catalogo_publico_muestra_producto(self):
        respuesta = self.client.get(reverse("lista_productos"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, self.producto.nombre)

    def test_producto_no_disponible_no_sale_en_catalogo(self):
        self.producto.disponible = False
        self.producto.save()
        respuesta = self.client.get(reverse("lista_productos"))
        self.assertNotContains(respuesta, self.producto.nombre)

    def test_perfil_sin_sesion_redirige_al_login(self):
        respuesta = self.client.get(reverse("perfil"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("/usuarios/login/", respuesta.url)

    def test_perfil_con_sesion_responde_ok(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse("perfil")).status_code, 200)

    def test_carrito_rechaza_get_para_agregar(self):
        respuesta = self.client.get(reverse("agregar_al_carrito", args=[self.producto.id]))
        self.assertEqual(respuesta.status_code, 405)

    def test_cliente_no_puede_inicializar_catalogo(self):
        Group.objects.get_or_create(name="Cliente")
        self.usuario.groups.add(Group.objects.get(name="Cliente"))
        self.client.force_login(self.usuario)
        respuesta = self.client.get(reverse("inicializar"))
        self.assertRedirects(respuesta, reverse("inicio"))

    def test_pedido_solo_es_visible_para_su_dueno(self):
        pedido = Pedido.objects.create(
            cliente=self.usuario, direccion_entrega="Calle Ficticia 10", total="25000"
        )
        otro = get_user_model().objects.create_user(
            username="luis_django", password="ClaveSegura#2026"
        )
        self.client.force_login(otro)
        respuesta = self.client.get(reverse("detalle_pedido", args=[pedido.id]))
        self.assertEqual(respuesta.status_code, 404)
