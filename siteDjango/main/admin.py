from django.contrib import admin
from .models import *
# Register your models here.

admin.site.register(Condominio)
@admin.register(Demanda)
class DemandaAdmin(admin.ModelAdmin):
    list_display = (
        'titulo',
        'condominio',
        'status',
        'profissionalAcionado',
        'participacaoConfirmadaEm',
    )
    list_filter = ('status', 'urgencia')


admin.site.register(HistoricoAtualizacao)
admin.site.register(Profissional)
admin.site.register(Supervisor)
admin.site.register(Anexo)
admin.site.register(Usuario)
