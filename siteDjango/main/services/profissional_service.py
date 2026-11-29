from django.db import transaction
from rest_framework.exceptions import PermissionDenied
from ..models import Profissional, Supervisor, Usuario


SENHA_INICIAL_PROFISSIONAL = '123456'


def _gestor_responsavel(usuario):
    if usuario.role == 'GESTOR':
        return usuario
    if usuario.role == 'SUPERVISOR':
        try:
            return Supervisor.objects.only('gestor_id').get(usuario=usuario).gestor
        except Supervisor.DoesNotExist:
            raise PermissionDenied("Supervisor sem gestor associado.")
    raise PermissionDenied("Apenas gestores e supervisores podem gerenciar profissionais.")

class ProfissionalService:
    
    @staticmethod
    @transaction.atomic
    def criar_profissional(this_usuario, dados_validados):
        gestor = _gestor_responsavel(this_usuario)
        username = dados_validados.pop('username', None)
        profissional = Profissional.objects.create(usuario=gestor, **dados_validados)
        if username:
            conta = Usuario.objects.create_user(
                username=username,
                password=SENHA_INICIAL_PROFISSIONAL,
                role='PROFISSIONAL',
            )
            profissional.conta = conta
            profissional.save(update_fields=['conta'])
        return profissional

    @staticmethod
    @transaction.atomic
    def atualizar_profissional(this_usuario, profissional, dados_novos):
        if profissional.usuario != _gestor_responsavel(this_usuario):
            raise PermissionDenied("Este profissional não está cadastrado na base do seu gestor.")
        username = dados_novos.pop('username', None)
        if username:
            if profissional.conta_id:
                profissional.conta.username = username
                profissional.conta.is_active = True
                profissional.conta.save(update_fields=['username', 'is_active'])
            else:
                conta = Usuario.objects.create_user(
                    username=username,
                    password=SENHA_INICIAL_PROFISSIONAL,
                    role='PROFISSIONAL',
                )
                profissional.conta = conta
                profissional.save(update_fields=['conta'])

        for campo, valor in dados_novos.items():
            setattr(profissional, campo, valor)
            
        profissional.save()
        return profissional

    @staticmethod
    def deletar_profissional(this_usuario, profissional):
        if profissional.usuario != _gestor_responsavel(this_usuario):
            raise PermissionDenied("Você não tem autorização para excluir este profissional.")
        if profissional.conta_id:
            profissional.conta.is_active = False
            profissional.conta.save(update_fields=['is_active'])
        profissional.delete()