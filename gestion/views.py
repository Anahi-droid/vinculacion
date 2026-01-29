from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User # modelo Django, crear/buscar
from django.utils import timezone # hora del servidor
from django.conf import settings # acc conf
from django.http import HttpResponse
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.contrib.auth.models import Group
from django.views import View
from django.shortcuts import redirect
from .models import Libro, Autor, Prestamo, Multa
from .utils import generar_multas_vencidas
from .decorators import grupo_requerido
from django.http import HttpResponseForbidden
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from django.db.models import Count

from django.http import JsonResponse
from django.views.decorators.http import require_GET
from .models import Libro
from django.views.decorators.csrf import csrf_exempt



@require_GET
def api_libro_por_isbn(request, isbn):

    # Autor por defecto si viene desde OpenLibrary
    autor_default, _ = Autor.objects.get_or_create(
        nombre="OpenLibrary",
        apellido=""
    )

    # Buscar o crear el libro en Django
    libro, created = Libro.objects.get_or_create(
        isbn=isbn,
        defaults={
            "autor": autor_default,
            "titulo": "Importando...",
        },
    )

    # Si es nuevo o está con datos vacíos, completar desde OpenLibrary
    if created or not libro.titulo or libro.titulo == "Importando...":
        libro.importar_desde_openlibrary()

    data = {
        "found": True,
        "isbn": libro.isbn,
        "titulo": libro.titulo,
        "descripcion": libro.descripcion,
        "publicacion": libro.publicacion,
        "autor_nombre": libro.autor.nombre if libro.autor else "",
        "autor_apellido": libro.autor.apellido if libro.autor else "",
        "portada": libro.portada,
    }
    return JsonResponse(data, status=200)


import json

@csrf_exempt
def api_libros_list_create(request):
    
    if request.method == "GET":
        libros = Libro.objects.select_related("autor").all()
        data = []
        for l in libros:
            data.append({
                "id": l.id,
                "isbn": l.isbn,
                "titulo": l.titulo,
                "descripcion": l.descripcion,
                "publicacion": l.publicacion,
                "autor_nombre": l.autor.nombre if l.autor else "",
                "autor_apellido": l.autor.apellido if l.autor else "",
            })
        return JsonResponse(data, safe=False, status=200)

    if request.method == "POST":
        try:
            body = json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return JsonResponse({"error": "JSON inválido"}, status=400)

        isbn = body.get("isbn")
        titulo = body.get("titulo")
        autor_nombre = body.get("autor_nombre")
        autor_apellido = body.get("autor_apellido")

        if not isbn or not titulo:
            return JsonResponse({"error": "isbn y titulo son obligatorios"}, status=400)

        # crear/obtener autor
        autor = None
        if autor_nombre or autor_apellido:
            from .models import Autor
            autor, _ = Autor.objects.get_or_create(
                nombre=autor_nombre or "",
                apellido=autor_apellido or "",
            )

        libro = Libro.objects.create(
            isbn=isbn,
            titulo=titulo,
            descripcion=body.get("descripcion", ""),
            publicacion=body.get("publicacion", ""),
            autor=autor,
        )

        return JsonResponse({"id": libro.id, "message": "Libro creado correctamente"}, status=201)

    return JsonResponse({"error": "Método no permitido"}, status=405)


@csrf_exempt
def api_libro_detail_update_delete(request, pk):

    try:
        libro = Libro.objects.select_related("autor").get(pk=pk)
    except Libro.DoesNotExist:
        return JsonResponse({"error": "Libro no encontrado"}, status=404)

    if request.method == "GET":
        data = {
            "id": libro.id,
            "isbn": libro.isbn,
            "titulo": libro.titulo,
            "descripcion": libro.descripcion,
            "publicacion": libro.publicacion,
            "autor_nombre": libro.autor.nombre if libro.autor else "",
            "autor_apellido": libro.autor.apellido if libro.autor else "",
        }
        return JsonResponse(data, status=200)

    if request.method == "PUT":
        try:
            body = json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return JsonResponse({"error": "JSON inválido"}, status=400)

        libro.titulo = body.get("titulo", libro.titulo)
        libro.descripcion = body.get("descripcion", libro.descripcion)
        libro.publicacion = body.get("publicacion", libro.publicacion)

        autor_nombre = body.get("autor_nombre")
        autor_apellido = body.get("autor_apellido")
        if autor_nombre or autor_apellido:
            from .models import Autor
            autor, _ = Autor.objects.get_or_create(
                nombre=autor_nombre or "",
                apellido=autor_apellido or "",
            )
            libro.autor = autor

        libro.save()
        return JsonResponse({"message": "Libro actualizado correctamente"}, status=200)

    if request.method == "DELETE":
        libro.delete()
        return JsonResponse({"message": "Libro eliminado correctamente"}, status=200)

    return JsonResponse({"error": "Método no permitido"}, status=405)


class ImportarLibroISBN(View):
    def post(self, request):
        isbn = request.POST.get("isbn", "").strip()

        if isbn:
            autor_default, _ = Autor.objects.get_or_create(nombre="OpenLibrary", apellido="")
            libro, _ = Libro.objects.get_or_create(
                isbn=isbn,
                defaults={"autor": autor_default, "titulo": "Importando..."}
            )
            
            libro.importar_desde_odoo_o_openlibrary()

        return redirect("libros")


@grupo_requerido("administrador")
def reporte_libros_prestados(request):

    prestamos = Prestamo.objects.select_related('libro','usuario').all()

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'inline; filename="libros_prestados.pdf"'

    p = canvas.Canvas(response, pagesize=letter)
    y = 750

    p.setFont("Helvetica-Bold", 14)
    p.drawString(200, y, "REPORTE GENERAL DE LIBROS PRESTADOS")
    y -= 40

    p.setFont("Helvetica", 10)
    for pr in prestamos:
        texto = f"{pr.libro.titulo} → {pr.usuario.username} | {pr.fecha_prestamos} - {pr.fecha_max}"
        p.drawString(40, y, texto)
        y -= 15
        if y < 50:
            p.showPage()
            y = 750

    p.save()
    return response


@grupo_requerido("administrador")
def reporte_usuarios_multados(request):

    data = Multa.objects.values(
        'prestamo__usuario__username'
    ).annotate(total=Count('id'))

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'inline; filename="usuarios_multados.pdf"'

    p = canvas.Canvas(response, pagesize=letter)
    y = 750

    p.setFont("Helvetica-Bold", 14)
    p.drawString(200, y, "USUARIOS CON MULTAS")
    y -= 40

    p.setFont("Helvetica", 11)
    for d in data:
        p.drawString(60, y, f"{d['prestamo__usuario__username']} → {d['total']} multas")
        y -= 20

    p.save()
    return response

@grupo_requerido("administrador")
def reporte_multas_por_usuario(request):

    usuarios = User.objects.all()

    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'inline; filename="multas_por_usuario.pdf"'

    p = canvas.Canvas(response, pagesize=letter)
    y = 750

    for u in usuarios:
        multas = Multa.objects.filter(prestamo__usuario=u)

        if multas.exists():
            p.setFont("Helvetica-Bold", 12)
            p.drawString(50, y, f"Usuario: {u.username}")
            y -= 20

            p.setFont("Helvetica", 10)
            for m in multas:
                p.drawString(70, y, f"{m.tipo} | {m.fecha} | ${m.monto}")
                y -= 15
                if y < 60:
                    p.showPage()
                    y = 750
            y -= 20

    p.save()
    return response



    
def index(request):
    generar_multas_vencidas()
    titulo2 = "Hola Mundo"
    title = settings.TITLE
    return render(request, 'gestion/templates/home.html', {'titulo': title, 't': titulo2})


def libros(request):
    libros = Libro.objects.all()
    return render(request, 'gestion/templates/libros.html', {'libros': libros} )

@grupo_requerido("bodeguero")
def crear_libro(request):
    autores = Autor.objects.all()
    if request.method == "POST":
        titulo =  request.POST.get('titulo')
        autor_id =  request.POST.get('autor')
        
        if titulo and autor_id:
            autor = get_object_or_404(Autor, id=autor_id)
            Libro.objects.create(titulo=titulo, autor=autor)
            return redirect('libros')
    return render(request, 'gestion/templates/crear_libro.html', {'autores': autores})

def lista_autores(request):
    autores = Autor.objects.all()
    return render(request, 'gestion/templates/autores.html', {'autores': autores} )

@grupo_requerido("administrador")
def crear_autor(request, id=None):
    if id == None:
        autor = None
        modo = 'crear'
    else:
        autor = get_object_or_404(Autor, id=id)
        modo = 'editar'
        
    if request.method == 'POST':
        nombre = request.POST.get('nombre')
        apellido = request.POST.get('apellido')
        bibliografia = request.POST.get('bibliografia')
        if autor == None:
            Autor.objects.create(nombre=nombre, apellido=apellido, bibliografia=bibliografia)
        else:
            autor.apellido = apellido
            autor.nombre = nombre
            autor.bibliografia = bibliografia
            autor.save()
        return redirect('lista_autores')
    context = {'autor': autor,
               'titulo': 'Editar Autor' if modo == 'editar' else 'Crear Autor',
               'texto_boton': 'Guardar cambios' if modo == 'editar' else 'Crear'}
    return render(request, 'gestion/templates/crear_autores.html', context)

def lista_prestamos(request):
    prestamos = Prestamo.objects.all()
    return render(request, 'gestion/templates/prestamos.html', {'prestamos': prestamos} )

@grupo_requerido("bibliotecario")
def crear_prestamo(request):
    libros = Libro.objects.filter(disponible=True)
    usuarios = User.objects.all()

    if request.method == 'POST':
        libro_id = request.POST.get('libro')
        usuario_id = request.POST.get('usuario')
        fecha_prestamo = request.POST.get('fecha_prestamo')

        if libro_id and usuario_id and fecha_prestamo:
            libro = get_object_or_404(Libro, id=libro_id)
            usuario = get_object_or_404(User, id=usuario_id)

            fecha_max = timezone.now().date() + timezone.timedelta(days=7)

            Prestamo.objects.create(
                libro=libro,
                usuario=usuario,
                fecha_prestamos=fecha_prestamo,
                fecha_max=fecha_max
            )

            libro.disponible = False
            libro.save()

            return redirect('lista_prestamos')

    fecha = timezone.now().date().isoformat()
    return render(request, 'gestion/templates/crear_prestamo.html', {
        'libros': libros,
        'usuarios': usuarios,
        'fecha': fecha
    })


def detalle_prestamo(request):
    pass

@login_required
def lista_multas(request):

    user = request.user

    # CLIENTE → solo ve SUS multas
    if user.groups.filter(name="cliente").exists():
        multas = Multa.objects.filter(prestamo__usuario=user).order_by('-fecha')

    # BIBLIOTECARIO / ADMIN → ven todas
    elif user.groups.filter(name__in=["bibliotecario", "administrador"]).exists():
        multas = Multa.objects.all().order_by('-fecha')

    # OTROS → no pueden entrar
    else:
        return HttpResponseForbidden("No tienes permisos para ver multas")

    return render(request, 'gestion/templates/multas.html', {'multas': multas})


def crear_multa(request):
    pass


def registro(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            usuario = form.save()

            grupo = Group.objects.get(name="cliente")
            usuario.groups.add(grupo)

            login(request, usuario)
            return redirect('index')
    else:
        form = UserCreationForm()
    return render(request, 'gestion/templates/registration/registro.html', {'form': form})

@grupo_requerido("bibliotecario")
def devolver_prestamo(request, prestamo_id):
    prestamo = get_object_or_404(Prestamo, id=prestamo_id)

    if not prestamo.fecha_devolucion:
        prestamo.fecha_devolucion = timezone.now().date()
        prestamo.save()

        prestamo.libro.disponible = True
        prestamo.libro.save()

        if prestamo.dias_retraso > 0:
            Multa.objects.create(prestamo=prestamo, tipo='r')

    return redirect('lista_prestamos')

# Create your views here.

from django.views.generic import ListView, CreateView, UpdateView, DeleteView, DetailView
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.urls import reverse_lazy

class LibroListView(LoginRequiredMixin, ListView):
    model = Libro
    template_name = 'gestion/templates/libros_view.html'
    context_object_name = 'libros'
    paginate_by =20

    def post(self, request, *args, **kwargs):
        isbn = request.POST.get('isbn')
        if isbn:
            libro, _ = Libro.objects.get_or_create(titulo="Nuevo", autor_id=1)
            libro.isbn = isbn
            libro.importar_desde_openlibrary()
        return redirect('libros')

class LibroDetalleView(LoginRequiredMixin, DetailView):
    model = Libro
    template_name = 'gestion/templates/detalle_libros.html'
    context_object_name = 'libros'

class LibroCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    model = Libro
    fields = ['titulo', 'autor', 'disponible']
    template_name = 'gestion/templates/crear_libros.html'
    success_url = reverse_lazy('libro_list') # click url
    permission_required = 'gestion.add_libro' # permiso por defecto de django

class LibroUpdateView(LoginRequiredMixin, UpdateView, PermissionRequiredMixin):
    model = Libro
    fields = ['titulo', 'autor']
    template_name = 'gestion/templates/editar_libros.html'
    success_url = reverse_lazy('libro_list') 
    permission_required = 'gestion.change_libro' # actualizar, permiso de actualizar

class LibroDeleteView(LoginRequiredMixin, DeleteView, PermissionRequiredMixin):
    model = Libro
    template_name = 'gestion/templates/delete_libros.html'
    success_url = reverse_lazy('libro_list') 
    permission_required = 'gestion.delete_libro'


from django.shortcuts import render, redirect, get_object_or_404
from django import forms
from .models import Libro

class LibroForm(forms.ModelForm):
    class Meta:
        model = Libro
        fields = ["titulo", "autor", "isbn", "publicacion", "descripcion", "disponible"]


def libros_view(request):
    libros = Libro.objects.select_related("autor").all()
    return render(request, "libros.html", {"libros": libros})


def crear_libro_view(request):
    if request.method == "POST":
        form = LibroForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("libros")
    else:
        form = LibroForm()

    ctx = {
        "form": form,
        "titulo_pagina": "Crear libro",
        "texto_boton": "Guardar",
    }
    return render(request, "libro_form.html", ctx)


def editar_libro_view(request, id):
    libro = get_object_or_404(Libro, pk=id)

    if request.method == "POST":
        form = LibroForm(request.POST, instance=libro)
        if form.is_valid():
            form.save()
            return redirect("libros")
    else:
        form = LibroForm(instance=libro)

    ctx = {
        "form": form,
        "titulo_pagina": "Editar libro",
        "texto_boton": "Actualizar",
    }
    return render(request, "libro_form.html", ctx)

from django.db.models import ProtectedError
from django.contrib import messages


def eliminar_libro_view(request, id):
    libro = get_object_or_404(Libro, pk=id)

    try:
        libro.delete()
        messages.success(request, "Libro eliminado correctamente.")
    except ProtectedError:
        messages.error(
            request,
            "No se puede eliminar este libro porque tiene préstamos registrados."
        )

    return redirect("libros")