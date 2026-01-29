from django.http import HttpResponseForbidden

def grupo_requerido(grupo):
    def decorador(view_func):
        def _wrapped(request, *args, **kwargs): # reemplaza a la vista original.
            if request.user.is_superuser:
                return view_func(request, *args, **kwargs)

            if request.user.groups.filter(name=grupo).exists():
                return view_func(request, *args, **kwargs)

            return HttpResponseForbidden(f"⛔ No tienes permiso. Solo el grupo {grupo} puede realizar esta acción.")
        return _wrapped
    return decorador
