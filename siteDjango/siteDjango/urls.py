"""
URL configuration for siteDjango project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path,include
from django.conf import settings
from django.conf.urls.static import static
from main.views import AuthMeView, RedefinirSenhaView
from main.views import (
    alterar_senha,
    anexo_imagem,
    confirmar_participacao,
    detalhes,
    entrar,
    inicio,
    sair,
)
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView
)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('profissional/entrar/', entrar, name='portal-profissional-login'),
    path('profissional/sair/', sair, name='portal-profissional-logout'),
    path('profissional/', inicio, name='portal-profissional-inicio'),
    path('profissional/senha/', alterar_senha, name='portal-profissional-senha'),
    path(
        'profissional/demandas/<int:demanda_id>/',
        detalhes,
        name='portal-profissional-demanda',
    ),
    path(
        'profissional/demandas/<int:demanda_id>/confirmar/',
        confirmar_participacao,
        name='portal-profissional-confirmar',
    ),
    path(
        'profissional/anexos/<int:anexo_id>/',
        anexo_imagem,
        name='portal-profissional-anexo',
    ),
    
    #Rotas de autenticação
    path('api/v1/auth/token/',TokenObtainPairView.as_view(),name='token_obtain_pair'),
    path('api/v1/auth/token/refresh',TokenRefreshView.as_view(),name='token_refresh'),
    path('api/v1/auth/me', AuthMeView.as_view(), name='auth-me'),
    path('api/v1/auth/me/', AuthMeView.as_view(), name='auth-me-slash'),
    path('api/v1/auth/redefinir-senha/', RedefinirSenhaView.as_view(), name='redefinir-senha'),

    path('api/v1/', include('main.urls')),
]


# Libera as fotos do diretório media durante o desenvolvimento
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)