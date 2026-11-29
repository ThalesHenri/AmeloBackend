import mimetypes

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http import FileResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from ..models import Anexo, Demanda, Profissional


def _profissional_do_usuario(user):
    if user.is_authenticated and user.role == 'PROFISSIONAL':
        try:
            return user.perfil_profissional
        except Profissional.DoesNotExist:
            return None
    return None


def entrar(request):
    if request.user.is_authenticated and _profissional_do_usuario(request.user):
        return redirect('portal-profissional-inicio')

    erro = None
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user and user.role == 'PROFISSIONAL' and _profissional_do_usuario(user):
            login(request, user)
            return redirect('portal-profissional-inicio')
        erro = 'Usuário ou senha inválidos, ou acesso ao portal ainda não habilitado.'

    return render(request, 'main/professional_login.html', {'erro': erro})


@login_required
def sair(request):
    if request.method != 'POST':
        return HttpResponseForbidden()
    logout(request)
    return redirect('portal-profissional-login')


@login_required
def inicio(request):
    profissional = _profissional_do_usuario(request.user)
    if profissional is None:
        return HttpResponseForbidden()

    demandas = Demanda.objects.filter(
        profissionalAcionado=profissional
    ).select_related('condominio').order_by('-dataAbertura')
    return render(
        request,
        'main/professional_dashboard.html',
        {'profissional': profissional, 'demandas': demandas},
    )


@login_required
def detalhes(request, demanda_id):
    profissional = _profissional_do_usuario(request.user)
    if profissional is None:
        return HttpResponseForbidden()

    demanda = get_object_or_404(
        Demanda.objects.filter(
            profissionalAcionado=profissional
        ).select_related('condominio').prefetch_related('anexos'),
        pk=demanda_id,
    )
    return render(
        request,
        'main/professional_demand_detail.html',
        {'profissional': profissional, 'demanda': demanda},
    )


@login_required
def confirmar_participacao(request, demanda_id):
    if request.method != 'POST':
        return HttpResponseForbidden()
    profissional = _profissional_do_usuario(request.user)
    if profissional is None:
        return HttpResponseForbidden()

    demanda = get_object_or_404(
        Demanda,
        pk=demanda_id,
        profissionalAcionado=profissional,
    )
    if demanda.participacaoConfirmadaEm is None:
        Demanda.objects.filter(
            pk=demanda.pk,
            profissionalAcionado=profissional,
            participacaoConfirmadaEm__isnull=True,
        ).update(participacaoConfirmadaEm=timezone.now())
        messages.success(request, 'Sua participação foi confirmada.')
    else:
        messages.info(request, 'Sua participação já está confirmada.')
    return redirect('portal-profissional-demanda', demanda_id=demanda.pk)


@login_required
def alterar_senha(request):
    profissional = _profissional_do_usuario(request.user)
    if profissional is None:
        return HttpResponseForbidden()

    erro = None
    if request.method == 'POST':
        senha_atual = request.POST.get('senha_atual', '')
        nova_senha = request.POST.get('nova_senha', '')
        confirmar_senha = request.POST.get('confirmar_senha', '')

        if not request.user.check_password(senha_atual):
            erro = 'A senha atual está incorreta.'
        elif nova_senha != confirmar_senha:
            erro = 'A nova senha e a confirmação não coincidem.'
        else:
            try:
                validate_password(nova_senha, request.user)
            except ValidationError as validation_error:
                erro = ' '.join(validation_error.messages)
            else:
                request.user.set_password(nova_senha)
                request.user.senha_redefinida = True
                request.user.save(update_fields=['password', 'senha_redefinida'])
                update_session_auth_hash(request, request.user)
                messages.success(request, 'Senha alterada com sucesso.')
                return redirect('portal-profissional-inicio')

    return render(
        request,
        'main/professional_password.html',
        {'profissional': profissional, 'erro': erro},
    )


@login_required
def anexo_imagem(request, anexo_id):
    profissional = _profissional_do_usuario(request.user)
    if profissional is None:
        return HttpResponseForbidden()
    anexo = get_object_or_404(
        Anexo.objects.filter(demanda__profissionalAcionado=profissional),
        pk=anexo_id,
    )
    content_type, _ = mimetypes.guess_type(anexo.arquivo.name)
    return FileResponse(
        anexo.arquivo.open('rb'),
        content_type=content_type or 'application/octet-stream',
        as_attachment=False,
    )
