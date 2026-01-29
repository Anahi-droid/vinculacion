import requests
from django.db import models
from django.conf import settings
from django.utils import timezone

# Create your models here.

class Meta:
    permissions = (
        ("ver_multas", "Puede ver multas"),
        ("gestionar_multas", "Puede gestionar multas"),
    )

class Autor(models.Model):
    nombre = models.CharField(max_length=150)
    apellido = models.CharField(max_length=50)
    bibliografia = models.CharField(max_length=200, blank=True, null=True)
    
    def __str__(self):
        return f"{self.nombre} {self.apellido}"
    

class Libro(models.Model):
    titulo = models.CharField(max_length=20)
    autor = models.ForeignKey(Autor, related_name="libros", on_delete=models.PROTECT)
    disponible = models.BooleanField(default=True)
    isbn = models.CharField(max_length=20, blank=True, null=True)
    descripcion = models.TextField(blank=True, null=True)
    publicacion = models.CharField(max_length=50, blank=True, null=True)
    portada = models.URLField(blank=True, null=True)

    def __str__(self):
        return f"{self.titulo} {self.autor}"
    
    # 🔹 YA EXISTENTE: importa directamente desde OpenLibrary
    def importar_desde_openlibrary(self):
        if not self.isbn:
            return False

        url = f"https://openlibrary.org/isbn/{self.isbn}.json"
        try:
            r = requests.get(url, timeout=5)
        except requests.RequestException:
            return False

        if r.status_code != 200:
            return False

        data = r.json()  # convierte a un diccionario

        # Título y publicación
        self.titulo = data.get('title', self.titulo or "")
        self.publicacion = data.get('publish_date', self.publicacion)

        # Autor
        if data.get('authors'):
            key = data['authors'][0]['key']
            try:
                autor_data = requests.get(f"https://openlibrary.org{key}.json", timeout=5).json()
            except requests.RequestException:
                autor_data = {}
            nombre = autor_data.get('name')

            if nombre:
                partes = nombre.split()
                nombre_autor = " ".join(partes[:-1]) if len(partes) > 1 else nombre
                apellido_autor = partes[-1] if len(partes) > 1 else ""

                autor_obj, _ = Autor.objects.get_or_create(
                    nombre=nombre_autor,
                    apellido=apellido_autor
                )
                self.autor = autor_obj

        # Descripción
        desc = data.get('description')
        if isinstance(desc, dict):
            desc = desc.get('value')
        self.descripcion = desc or self.descripcion or ""

        # Portada
        self.portada = f"https://covers.openlibrary.org/b/isbn/{self.isbn}-M.jpg"

        self.save()
        return True

    # 🔹 NUEVO: primero pregunta a Odoo, si no, a OpenLibrary
    def importar_desde_odoo_o_openlibrary(self):
        """
        1) Intenta traer datos del libro desde Odoo por ISBN.
           Odoo expone: /api/biblioteca/libro/<isbn>
        2) Si Odoo no lo tiene o falla, usa OpenLibrary.
        """
        if not self.isbn:
            return False

        # Base de Odoo (puedes definir ODOO_API_BASE en settings.py si quieres)
        ODOO_API_BASE = getattr(settings, "ODOO_API_BASE", "http://localhost:8069")

        # ---------- Intento con Odoo ----------
        try:
            url = f"{ODOO_API_BASE}/api/biblioteca/libro/{self.isbn}"
            resp = requests.get(url, timeout=5)
        except requests.RequestException:
            resp = None

        data = None
        if resp and resp.status_code == 200:
            try:
                data = resp.json()
            except ValueError:
                data = None

        if data:
            # Tu controller de Odoo devuelve algo tipo:
            # {
            #   "isbn": ..., "titulo": ..., "descripcion": ...,
            #   "publicacion": ..., "autor": "Nombre Apellido",
            #   "editorial": ..., "genero": ..., "estado": ...
            # }

            self.titulo = data.get("titulo") or (self.titulo or "")
            self.publicacion = data.get("publicacion") or self.publicacion
            self.descripcion = data.get("descripcion") or self.descripcion

            # Autor viene como string completo
            autor_full = data.get("autor") or ""
            if autor_full:
                partes = autor_full.split()
                nombre = " ".join(partes[:-1]) if len(partes) > 1 else autor_full
                apellido = partes[-1] if len(partes) > 1 else ""

                autor_obj, _ = Autor.objects.get_or_create(
                    nombre=nombre,
                    apellido=apellido,
                )
                self.autor = autor_obj

            self.save()
            return True

        # ---------- Fallback: OpenLibrary ----------
        return self.importar_desde_openlibrary()



class Prestamo(models.Model):
    libro = models.ForeignKey(Libro, related_name="prestamos", on_delete=models.PROTECT)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="prestamos", on_delete=models.PROTECT)
    fecha_prestamos = models.DateField(default=timezone.now)
    fecha_max = models.DateField()
    fecha_devolucion = models.DateField(blank=True, null=True)
    
    class Meta:
        permissions = (
            ("Ver_prestamos", "Puede ver prestamos"),
            ("gestionar_prestamos", "Puede gestionar prestamos"),
        )
    
    def __str__(self):
        return f"prestamo de {self.libro} a {self.usuario}"
    
    @property
    def dias_retraso(self):
        hoy = timezone.now().date()
        fecha_ref = self.fecha_devolucion or hoy

        if fecha_ref > self.fecha_max:
            return (fecha_ref - self.fecha_max).days
        return 0

    @property
    def multa_retraso(self):
        return self.dias_retraso * 0.50


class Multa(models.Model):
    prestamo = models.ForeignKey(Prestamo, related_name="multas", on_delete=models.PROTECT)
    tipo = models.CharField(
        max_length=10,
        choices=(
            ('r', 'retraso'),
            ('p', 'perdida'),
            ('d', 'deterioro'),
        )
    )
    monto = models.DecimalField(max_digits=6, decimal_places=2, default=0, blank=True)
    pagada = models.BooleanField(default=False)
    fecha = models.DateField(default=timezone.now)

    def __str__(self):
        return f"Multa {self.tipo} - {self.monto} - {self.prestamo}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)  # guarda primero

        if self.tipo == 'r' and self.monto == 0:
            self.monto = self.prestamo.multa_retraso
            super().save(update_fields=['monto'])
