from django.utils import timezone
from .models import Prestamo, Multa

def generar_multas_vencidas():
    hoy = timezone.now().date()

    prestamos_vencidos = Prestamo.objects.filter(
        fecha_max__lt=hoy
    )

    for p in prestamos_vencidos:
        if p.dias_retraso > 0 and not Multa.objects.filter(prestamo=p, tipo='r').exists():
            Multa.objects.create(prestamo=p, tipo='r')