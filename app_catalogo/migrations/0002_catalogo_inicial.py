from decimal import Decimal

from django.db import migrations


CATEGORIAS = [
    ("Alimentos y snacks", "Alimento diario, snacks y premios para perros y gatos."),
    ("Juguetes", "Juegos para activar la mente y compartir en familia."),
    ("Accesorios", "Collares, correas, camas, platos y esenciales para casa."),
    ("Higiene y cuidado", "Baño, cepillado y cuidado diario de piel y pelaje."),
    ("Salud y bienestar", "Productos de bienestar y cuidado responsable."),
    ("Paseo y viaje", "Artículos para salir con seguridad y comodidad."),
]

PRODUCTOS = [
    ("Alimentos y snacks", "Concentrado adulto de pollo 8 kg", "Nutrición completa para acompañar sus días activos.", "139000", 18),
    ("Alimentos y snacks", "Concentrado para gato adulto 3 kg", "Alimento crujiente para gatos adultos. Presentación resellable.", "79500", 16),
    ("Alimentos y snacks", "Concentrado cachorro raza mediana 2 kg", "Croquetas pequeñas para sus primeras aventuras.", "48900", 20),
    ("Alimentos y snacks", "Snacks dentales para perro x 7", "Premios masticables para consentir entre comidas.", "24900", 32),
    ("Alimentos y snacks", "Premios suaves sabor salmón para gato", "Bocados pequeños para jugar y premiar.", "18900", 25),
    ("Juguetes", "Pelota texturizada para perro", "Pelota ligera para buscar, morder y jugar.", "16900", 30),
    ("Juguetes", "Cuerda trenzada para morder", "Cuerda resistente para juegos compartidos.", "14900", 22),
    ("Juguetes", "Rascador de cartón para gato", "Un rincón propio para rascar y descansar.", "32900", 12),
    ("Juguetes", "Ratón de tela con sonido", "Juguete liviano para estimular su curiosidad.", "11900", 27),
    ("Juguetes", "Juguete dispensador de premios", "Convierte la hora del snack en un juego.", "28900", 14),
    ("Accesorios", "Collar ajustable talla M", "Collar suave con broche seguro y ajuste cómodo.", "27900", 20),
    ("Accesorios", "Correa reflectiva de 1,5 m", "Control y visibilidad para sus paseos diarios.", "35900", 15),
    ("Accesorios", "Plato antideslizante acero 700 ml", "Fácil de limpiar y estable durante la comida.", "31900", 17),
    ("Accesorios", "Cama acolchada talla M", "Superficie suave para tomar una buena siesta.", "89900", 8),
    ("Accesorios", "Pañoleta estampada talla ajustable", "Un detalle cómodo para sus salidas especiales.", "19900", 18),
    ("Higiene y cuidado", "Shampoo suave de avena 500 ml", "Limpieza delicada para perros y gatos.", "36900", 16),
    ("Higiene y cuidado", "Cepillo desenredante mediano", "Ayuda a retirar pelo suelto durante el cepillado.", "23900", 12),
    ("Higiene y cuidado", "Toallitas húmedas para mascotas x 50", "Limpieza práctica de patas y pelaje.", "17900", 24),
    ("Higiene y cuidado", "Arena sanitaria aglomerante 10 kg", "Arena para la rutina diaria de gatos.", "42900", 14),
    ("Salud y bienestar", "Botiquín básico de paseo", "Estuche para tener lo esencial organizado al salir.", "45900", 7),
    ("Salud y bienestar", "Bálsamo protector para almohadillas", "Cuidado tópico para almohadillas resecas.", "25900", 11),
    ("Salud y bienestar", "Comedero lento para perro", "Plato con relieves para hacer más pausada la comida.", "32900", 9),
    ("Paseo y viaje", "Arnés acolchado talla M", "Arnés ajustable para paseos cómodos.", "58900", 13),
    ("Paseo y viaje", "Bolsas para paseo x 120", "Bolsas resistentes en rollos fáciles de llevar.", "13900", 40),
    ("Paseo y viaje", "Bebedero portátil 500 ml", "Botella con dispensador para hidratarse fuera de casa.", "28900", 18),
    ("Paseo y viaje", "Guacal de transporte talla S", "Transportador ventilado para traslados cortos.", "129000", 5),
]

SERVICIOS = [
    ("Baño y cepillado canino", "PELUQUERIA", "Baño, secado y cepillado con manejo amable.", "65000", 90),
    ("Baño higiénico para gatos", "PELUQUERIA", "Sesión tranquila de higiene y secado cuidadoso.", "58000", 60),
    ("Consulta veterinaria general", "VETERINARIA", "Revisión general y orientación para su familia.", "70000", 30),
    ("Vacunación y desparasitación", "VETERINARIA", "Atención programada para su plan de bienestar.", "60000", 30),
    ("Paseo acompañado de una hora", "PASEO", "Un paseo supervisado para estirar las patitas.", "28000", 60),
    ("Corte de uñas", "PELUQUERIA", "Cuidado breve para que camine cómodo.", "22000", 30),
]


def cargar_catalogo(apps, schema_editor):
    Categoria = apps.get_model("app_catalogo", "Categoria")
    Producto = apps.get_model("app_catalogo", "Producto")
    Servicio = apps.get_model("app_catalogo", "Servicio")

    categorias = {}
    for nombre, descripcion in CATEGORIAS:
        categoria, _ = Categoria.objects.using(schema_editor.connection.alias).get_or_create(
            nombre=nombre, defaults={"descripcion": descripcion}
        )
        categorias[nombre] = categoria

    for nombre_categoria, nombre, descripcion, precio, stock in PRODUCTOS:
        Producto.objects.using(schema_editor.connection.alias).get_or_create(
            nombre=nombre,
            defaults={
                "categoria_id": categorias[nombre_categoria].pk,
                "descripcion": descripcion,
                "precio": Decimal(precio),
                "stock": stock,
                "disponible": True,
            },
        )

    for nombre, tipo, descripcion, precio, duracion in SERVICIOS:
        Servicio.objects.using(schema_editor.connection.alias).get_or_create(
            nombre=nombre,
            defaults={
                "tipo": tipo,
                "descripcion": descripcion,
                "precio": Decimal(precio),
                "duracion_minutos": duracion,
                "activo": True,
            },
        )


class Migration(migrations.Migration):
    dependencies = [("app_catalogo", "0001_initial")]

    operations = [migrations.RunPython(cargar_catalogo, migrations.RunPython.noop)]
