from django.urls import path
from django.contrib.auth import views as auth_views
from . import views
from .views import ImportarLibroISBN, LibroListView

urlpatterns = [
    path("", views.index, name="index"),

    # Path class view (opcional)
    path('libros_list/', LibroListView.as_view(), name="libros_list"),
    
    # Gestión Usuarios
    path('login/', auth_views.LoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name="logout"),
    
    # Cambio de contraseña
    path('password/change', auth_views.PasswordChangeView.as_view(), name="password_change"),
    path('password/change/done', auth_views.PasswordChangeDoneView.as_view(), name="password_change_done"),
    
    path('registro/', views.registro, name="registro"),

    # Libros
    path('libros/', views.libros, name="libros"),
    path('libros/nuevo/', views.crear_libro, name="crear_libro"),
    path("libros/nuevo/", views.crear_libro_view, name="crear_libro"),
    path("libros/<int:id>/editar/", views.editar_libro_view, name="editar_libro"),
    path("libros/<int:id>/eliminar/", views.eliminar_libro_view, name="eliminar_libro"),

    # IMPORTAR LIBRO (ESTA ES LA ÚNICA CORRECTA)
    path('libros/importar/', ImportarLibroISBN.as_view(), name="importar_libro"),

    # Autores
    path('autores/', views.lista_autores, name="lista_autores"),
    path('autores/nuevo/', views.crear_autor, name="crear_autores"),
    path('autores/<int:id>/editar/', views.crear_autor, name="editar_autor"),
    
    # Prestamos
    path('prestamos/', views.lista_prestamos, name="lista_prestamos"),
    path('prestamos/nuevo/', views.crear_prestamo, name="crear_prestamo"),
    path('prestamos/<int:id>', views.detalle_prestamo, name="detalle_prestamo"),
    path('prestamos/devolver/<int:prestamo_id>/', views.devolver_prestamo, name='devolver_prestamo'),

    # Multas
    path('multas/', views.lista_multas, name="multas"),
    path('multas/nuevo/<int:prestamo_id>', views.crear_multa, name="crear_multa"),

    # Reportes
    path('reportes/libros-prestados/', views.reporte_libros_prestados, name='reporte_libros'),
    path('reportes/usuarios-multados/', views.reporte_usuarios_multados, name='reporte_usuarios'),
    path('reportes/multas-por-usuario/', views.reporte_multas_por_usuario, name='reporte_multas'),

    # API para Odoo
    path("api/libros/<str:isbn>/", views.api_libro_por_isbn, name="api_libro_por_isbn"),

    path("api/libros/", views.api_libros_list_create, name="api_libros_list_create"),
    path("api/libros/<int:pk>/detail/", views.api_libro_detail_update_delete, name="api_libro_detail_update_delete"),

]
