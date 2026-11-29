from pathlib import Path
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers
from rest_framework.reverse import reverse
from ..models import Anexo


MAX_IMAGE_SIZE = 100 * 1024 * 1024
ALLOWED_IMAGE_FORMATS = {
    '.jpg': 'JPEG',
    '.jpeg': 'JPEG',
    '.png': 'PNG',
    '.webp': 'WEBP',
}


class AnexoSerializer(serializers.ModelSerializer):
    arquivo = serializers.FileField()
    isFoto = serializers.ReadOnlyField(source='is_foto')

    class Meta:
        model = Anexo
        fields = ['id', 'demanda', 'historico', 'arquivo', 'dataCriacao', 'isFoto']
        read_only_fields = ['id', 'dataCriacao']

    def to_representation(self, anexo):
        data = super().to_representation(anexo)
        request = self.context.get('request')
        data['arquivo'] = reverse(
            'anexo-arquivo',
            kwargs={'pk': anexo.pk},
            request=request,
        )
        return data

    def validate(self, attrs):
        arquivo = attrs.get('arquivo')
        if attrs.get('demanda') is None or arquivo is None:
            return attrs

        extensao = Path(arquivo.name).suffix.lower()
        formato_esperado = ALLOWED_IMAGE_FORMATS.get(extensao)
        if formato_esperado is None:
            raise serializers.ValidationError(
                'Envie uma imagem JPG, JPEG, PNG ou WEBP.'
            )
        if arquivo.size > MAX_IMAGE_SIZE:
            raise serializers.ValidationError(
                'Cada foto pode ter no máximo 100 MB.'
            )

        try:
            imagem = Image.open(arquivo)
            formato_real = imagem.format
            imagem.verify()
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
            raise serializers.ValidationError('O arquivo enviado não é uma imagem válida.')
        finally:
            arquivo.seek(0)

        if formato_real != formato_esperado:
            raise serializers.ValidationError(
                'A extensão do arquivo não corresponde ao formato da imagem.'
            )
        return attrs