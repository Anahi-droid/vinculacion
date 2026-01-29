from django.test import TestCase
from django.contrib.auth.models import User, Group
from django.urls import reverse
from .models import Autor, Libro, Prestamo, Multa
from django.utils import timezone

# Create your tests here.

class MultasClienteTest(TestCase):

    # metodo antes de cada prueba
    # assertEqual verifica ==
    # assertContains verifica el contenido de la respuesta contiene un texto especifico
    def setUp(self):
        self.cliente_group = Group.objects.create(name="cliente")

        self.cliente = User.objects.create_user(username="cliente", password="12345678")
        self.cliente.groups.add(self.cliente_group)

        autor = Autor.objects.create(nombre="A", apellido="B")
        libro = Libro.objects.create(titulo="Libro", autor=autor, disponible=False)

        prestamo = Prestamo.objects.create(
            libro=libro,
            usuario=self.cliente,
            fecha_prestamos=timezone.now().date(),
            fecha_max=timezone.now().date() - timezone.timedelta(days=3)
        )

        Multa.objects.create(prestamo=prestamo, tipo="r")

    def test_cliente_solo_ve_sus_multas(self):
        self.client.login(username="cliente", password="12345678")
        response = self.client.get(reverse("multas"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Multa")


class MultasAdminTest(TestCase):

    def setUp(self):
        self.admin_group = Group.objects.create(name="administrador")

        self.admin = User.objects.create_user(username="admin", password="12345678")
        self.admin.groups.add(self.admin_group)

    def test_admin_puede_ver_multas(self):
        self.client.login(username="admin", password="12345678")
        response = self.client.get(reverse("multas"))
        self.assertEqual(response.status_code, 200)


class ReportesPDFTest(TestCase):

    def setUp(self):
        self.admin_group = Group.objects.create(name="administrador")
        self.admin = User.objects.create_user(username="admin", password="12345678")
        self.admin.groups.add(self.admin_group)

        autor = Autor.objects.create(nombre="A", apellido="B")
        libro = Libro.objects.create(titulo="Libro", autor=autor)

        Prestamo.objects.create(
            libro=libro,
            usuario=self.admin,
            fecha_prestamos=timezone.now().date(),
            fecha_max=timezone.now().date()
        )

    def test_pdf_libros_prestados(self):
        self.client.login(username="admin", password="12345678")
        r = self.client.get(reverse("reporte_libros"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")

