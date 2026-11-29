import mimetypes

from django.db import transaction
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.renderers import BaseRenderer
from rest_framework.response import Response

from ..models import Anexo, Demanda
from ..permissions import CanReadAssignedProfessionalAttachments
from ..serializers import AnexoSerializer
from ..tenant import gestor_id_do_usuario


class BinaryFileRenderer(BaseRenderer):
    media_type = '*/*'
    format = 'binary'
    render_style = 'binary'
    charset = None

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return data


class AnexoViewSet(viewsets.ModelViewSet):
    serializer_class = AnexoSerializer
    permission_classes = [CanReadAssignedProfessionalAttachments]
    parser_classes = (MultiPartParser, FormParser)

    def get_queryset(self):
        if self.request.user.role == 'PROFISSIONAL':
            return Anexo.objects.filter(
                Q(demanda__profissionalAcionado__conta=self.request.user)
                | Q(historico__demanda__profissionalAcionado__conta=self.request.user)
            ).select_related('demanda', 'historico__demanda')
        gestor_id = gestor_id_do_usuario(self.request.user)
        return Anexo.objects.filter(
            Q(demanda__condominio__usuario_id=gestor_id)
            | Q(historico__demanda__condominio__usuario_id=gestor_id)
        ).select_related('demanda', 'historico__demanda')

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        demanda = serializer.validated_data.get('demanda')
        historico = serializer.validated_data.get('historico')
        gestor_id = gestor_id_do_usuario(request.user)
        if demanda and demanda.condominio.usuario_id != gestor_id:
            raise PermissionDenied("Você não pode anexar arquivos a demandas de outro gestor.")
        if historico and historico.demanda.condominio.usuario_id != gestor_id:
            raise PermissionDenied("Você não pode anexar arquivos a demandas de outro gestor.")

        with transaction.atomic():
            if demanda:
                demanda = get_object_or_404(
                    Demanda.objects.select_for_update(),
                    pk=demanda.pk,
                    condominio__usuario_id=gestor_id,
                )
                fotos_existentes = demanda.anexos.filter(
                    Q(arquivo__iendswith='.jpg')
                    | Q(arquivo__iendswith='.jpeg')
                    | Q(arquivo__iendswith='.png')
                    | Q(arquivo__iendswith='.webp')
                ).count()
                if fotos_existentes >= 5:
                    raise ValidationError({
                        'demanda': 'Cada demanda pode ter no máximo 5 fotos.'
                    })
                serializer.save(demanda=demanda)
            else:
                serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=['get'],
        url_path='arquivo',
        renderer_classes=[BinaryFileRenderer],
    )
    def arquivo(self, request, pk=None):
        anexo = self.get_object()
        content_type, _ = mimetypes.guess_type(anexo.arquivo.name)
        return FileResponse(
            anexo.arquivo.open('rb'),
            content_type=content_type or 'application/octet-stream',
            as_attachment=False,
        )