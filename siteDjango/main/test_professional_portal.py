from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient
from django.core.files.uploadedfile import SimpleUploadedFile

from main.models import (
    Anexo,
    Condominio,
    Demanda,
    HistoricoAtualizacao,
    Profissional,
)


Usuario = get_user_model()


def imagem_png(nome='foto.png'):
    conteudo = BytesIO()
    Image.new('RGB', (12, 12), color='teal').save(conteudo, format='PNG')
    return SimpleUploadedFile(nome, conteudo.getvalue(), content_type='image/png')


class ProfessionalPortalTests(TestCase):
    def setUp(self):
        self.media_dir = TemporaryDirectory()
        self.addCleanup(self.media_dir.cleanup)
        self.override_media = override_settings(MEDIA_ROOT=self.media_dir.name)
        self.override_media.enable()
        self.addCleanup(self.override_media.disable)

        self.gestor = Usuario.objects.create_user(
            username='gestor', password='SenhaForte-123!'
        )
        self.profissional_user = Usuario.objects.create_user(
            username='eletricista',
            password='123456',
            role='PROFISSIONAL',
        )
        self.profissional = Profissional.objects.create(
            usuario=self.gestor,
            conta=self.profissional_user,
            nome='Eletricista',
            especialidade='Elétrica',
            telefone='11999990000',
        )
        self.outro_user = Usuario.objects.create_user(
            username='outro-profissional',
            password='123456',
            role='PROFISSIONAL',
        )
        self.outro_profissional = Profissional.objects.create(
            usuario=self.gestor,
            conta=self.outro_user,
            nome='Encanador',
            especialidade='Hidráulica',
        )
        self.condominio = Condominio.objects.create(
            usuario=self.gestor,
            nome='Condomínio de teste',
            endereco='Rua de teste, 10',
            cidade='João Pessoa',
            estado='PB',
            cep='58000-000',
        )
        self.demanda = Demanda.objects.create(
            condominio=self.condominio,
            titulo='Trocar lâmpadas',
            descricao='Lâmpadas do corredor',
            criadoPor=self.gestor,
            profissionalAcionado=self.profissional,
        )
        self.demanda_de_outro = Demanda.objects.create(
            condominio=self.condominio,
            titulo='Vazamento',
            descricao='Vazamento no banheiro',
            criadoPor=self.gestor,
            profissionalAcionado=self.outro_profissional,
        )

    def test_professional_can_only_view_assigned_demands(self):
        self.assertTrue(self.client.login(username='eletricista', password='123456'))

        response = self.client.get(reverse('portal-profissional-inicio'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Trocar lâmpadas')
        self.assertNotContains(response, 'Vazamento')

        other_demand = self.client.get(
            reverse(
                'portal-profissional-demanda',
                kwargs={'demanda_id': self.demanda_de_outro.pk},
            )
        )
        self.assertEqual(other_demand.status_code, 404)

    def test_participation_confirmation_is_recorded_without_changing_status(self):
        self.client.login(username='eletricista', password='123456')
        response = self.client.post(
            reverse(
                'portal-profissional-confirmar',
                kwargs={'demanda_id': self.demanda.pk},
            )
        )

        self.assertRedirects(
            response,
            reverse(
                'portal-profissional-demanda',
                kwargs={'demanda_id': self.demanda.pk},
            ),
        )
        self.demanda.refresh_from_db()
        self.assertIsNotNone(self.demanda.participacaoConfirmadaEm)
        self.assertEqual(self.demanda.status, 'PENDENTE')

    def test_first_password_warning_remains_until_optional_change(self):
        self.client.login(username='eletricista', password='123456')
        dashboard = self.client.get(reverse('portal-profissional-inicio'))
        self.assertContains(dashboard, 'Altere sua senha inicial')

        response = self.client.post(
            reverse('portal-profissional-senha'),
            {
                'senha_atual': '123456',
                'nova_senha': 'UmaSenhaForte-9!',
                'confirmar_senha': 'UmaSenhaForte-9!',
            },
        )
        self.assertRedirects(response, reverse('portal-profissional-inicio'))
        self.profissional_user.refresh_from_db()
        self.assertTrue(self.profissional_user.senha_redefinida)
        self.assertTrue(self.profissional_user.check_password('UmaSenhaForte-9!'))
        self.assertNotContains(
            self.client.get(reverse('portal-profissional-inicio')),
            'Altere sua senha inicial',
        )

    def test_professional_can_load_assigned_demand_images_only(self):
        anexo = Anexo.objects.create(
            demanda=self.demanda,
            arquivo=imagem_png(),
        )
        self.client.login(username='eletricista', password='123456')
        response = self.client.get(
            reverse('portal-profissional-anexo', kwargs={'anexo_id': anexo.pk})
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/png')

        self.client.logout()
        self.client.login(username='outro-profissional', password='123456')
        forbidden = self.client.get(
            reverse('portal-profissional-anexo', kwargs={'anexo_id': anexo.pk})
        )
        self.assertEqual(forbidden.status_code, 404)

    def test_manager_can_create_image_attachment_with_valid_limits(self):
        client = APIClient()
        client.force_authenticate(self.gestor)
        image = imagem_png()
        expected_image = image.read()
        image.seek(0)
        response = client.post(
            '/api/v1/anexos/',
            {'demanda': self.demanda.pk, 'arquivo': image},
            format='multipart',
        )

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(self.demanda.anexos.count(), 1)
        self.assertTrue(response.data['arquivo'].endswith('/arquivo/'))
        image_response = client.get(
            f'/api/v1/anexos/{response.data["id"]}/arquivo/',
            HTTP_ACCEPT='image/*',
        )
        self.assertEqual(image_response.status_code, 200)
        self.assertEqual(image_response['Content-Type'], 'image/png')
        self.assertEqual(b''.join(image_response.streaming_content), expected_image)

    def test_existing_history_attachments_can_still_be_uploaded(self):
        historico = HistoricoAtualizacao.objects.create(
            demanda=self.demanda,
            usuario=self.gestor,
            descricaoAlteracao='Atualização existente',
        )
        client = APIClient()
        client.force_authenticate(self.gestor)
        response = client.post(
            '/api/v1/anexos/',
            {
                'historico': historico.pk,
                'arquivo': SimpleUploadedFile(
                    'relatorio.txt',
                    b'anexo historico',
                    content_type='text/plain',
                ),
            },
            format='multipart',
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(historico.anexos.count(), 1)

    def test_manager_cannot_upload_non_image_or_more_than_five_photos(self):
        client = APIClient()
        client.force_authenticate(self.gestor)
        invalid = client.post(
            '/api/v1/anexos/',
            {
                'demanda': self.demanda.pk,
                'arquivo': SimpleUploadedFile(
                    'documento.txt',
                    b'nao e uma imagem',
                    content_type='text/plain',
                ),
            },
            format='multipart',
        )
        self.assertEqual(invalid.status_code, 400)

        for _ in range(5):
            response = client.post(
                '/api/v1/anexos/',
                {'demanda': self.demanda.pk, 'arquivo': imagem_png()},
                format='multipart',
            )
            self.assertEqual(response.status_code, 201, response.data)

        over_limit = client.post(
            '/api/v1/anexos/',
            {'demanda': self.demanda.pk, 'arquivo': imagem_png()},
            format='multipart',
        )
        self.assertEqual(over_limit.status_code, 400)
        self.assertEqual(self.demanda.anexos.count(), 5)

    def test_manager_cannot_upload_photo_over_configured_size_limit(self):
        client = APIClient()
        client.force_authenticate(self.gestor)
        with patch('main.serializers.anexo_serializer.MAX_IMAGE_SIZE', 10):
            response = client.post(
                '/api/v1/anexos/',
                {'demanda': self.demanda.pk, 'arquivo': imagem_png()},
                format='multipart',
            )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.demanda.anexos.count(), 0)

    def test_professional_can_read_assigned_image_but_cannot_upload(self):
        anexo = Anexo.objects.create(
            demanda=self.demanda,
            arquivo=imagem_png(),
        )
        client = APIClient()
        client.force_authenticate(self.profissional_user)
        image_response = client.get(
            f'/api/v1/anexos/{anexo.pk}/arquivo/'
        )
        self.assertEqual(image_response.status_code, 200)

        upload_response = client.post(
            '/api/v1/anexos/',
            {'demanda': self.demanda.pk, 'arquivo': imagem_png()},
            format='multipart',
        )
        self.assertEqual(upload_response.status_code, 403)

    def test_existing_professional_can_be_enabled_without_replacing_record(self):
        existing = Profissional.objects.create(
            usuario=self.gestor,
            nome='Cadastro legado',
            especialidade='Pintura',
        )
        client = APIClient()
        client.force_authenticate(self.gestor)

        response = client.patch(
            f'/api/v1/profissionais/{existing.pk}/',
            {'username': 'pintor'},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        existing.refresh_from_db()
        self.assertEqual(existing.nome, 'Cadastro legado')
        self.assertEqual(existing.conta.username, 'pintor')
        self.assertEqual(existing.conta.role, 'PROFISSIONAL')
        self.assertTrue(existing.conta.check_password('123456'))

    def test_enabling_existing_professional_reactivates_portal_account(self):
        self.profissional_user.is_active = False
        self.profissional_user.save(update_fields=['is_active'])
        client = APIClient()
        client.force_authenticate(self.gestor)

        response = client.patch(
            f'/api/v1/profissionais/{self.profissional.pk}/',
            {'username': 'eletricista-ativo'},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.profissional_user.refresh_from_db()
        self.assertTrue(self.profissional_user.is_active)
        self.assertTrue(response.data['portalHabilitado'])

    def test_demand_forecast_preserves_selected_time(self):
        client = APIClient()
        client.force_authenticate(self.gestor)

        response = client.patch(
            f'/api/v1/demandas/{self.demanda.pk}/',
            {'previsaoConclusao': '2030-05-04T17:45:00'},
            format='json',
        )

        self.assertEqual(response.status_code, 200, response.data)
        self.demanda.refresh_from_db()
        self.assertEqual(
            timezone.localtime(self.demanda.previsaoConclusao).strftime(
                '%Y-%m-%d %H:%M'
            ),
            '2030-05-04 17:45',
        )
