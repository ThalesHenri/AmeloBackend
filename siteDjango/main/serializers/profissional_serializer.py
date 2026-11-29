from rest_framework import serializers
from ..models import Profissional
from django.contrib.auth import get_user_model

Usuario = get_user_model()

class ProfissionalSerializer(serializers.ModelSerializer):
    username = serializers.CharField(
        required=False,
        write_only=True,
        max_length=150,
        trim_whitespace=True,
    )
    usernameAcesso = serializers.SerializerMethodField()
    portalHabilitado = serializers.SerializerMethodField()

    class Meta:
        model = Profissional
        fields = [
            'id', 'usuario', 'nome', 'especialidade', 'telefone',
            'username', 'usernameAcesso', 'portalHabilitado',
        ]
        read_only_fields = ['usuario', 'usernameAcesso', 'portalHabilitado']

    def get_usernameAcesso(self, profissional):
        return profissional.conta.username if profissional.conta_id else None

    def get_portalHabilitado(self, profissional):
        return bool(profissional.conta_id and profissional.conta.is_active)

    def validate_username(self, value):
        users = Usuario.objects.filter(username__iexact=value)
        if self.instance and self.instance.conta_id:
            users = users.exclude(pk=self.instance.conta_id)
        if users.exists():
            raise serializers.ValidationError('Este username já está em uso.')
        return value