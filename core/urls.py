from django.urls import path
from . import views
from . import views_painel

app_name = 'core'

urlpatterns = [
    # Site Público
    path('', views.home, name='home'),

    # Painel Administrativo Amigável
    path('painel/login/', views_painel.painel_login, name='painel_login'),
    path('painel/logout/', views_painel.painel_logout, name='painel_logout'),
    path('painel/', views_painel.painel_dashboard, name='painel_dashboard'),

    # Gestão de Animais
    path('painel/animais/', views_painel.animal_list, name='animal_list'),
    path('painel/animais/novo/', views_painel.animal_create, name='animal_create'),
    path('painel/animais/<str:animal_id>/editar/', views_painel.animal_edit, name='animal_edit'),
    path('painel/animais/<str:animal_id>/excluir/', views_painel.animal_delete, name='animal_delete'),

    # Gestão de Patrocinadores
    path('painel/patrocinadores/', views_painel.patrocinador_list, name='patrocinador_list'),
    path('painel/patrocinadores/novo/', views_painel.patrocinador_create, name='patrocinador_create'),
    path('painel/patrocinadores/<str:patrocinador_id>/editar/', views_painel.patrocinador_edit, name='patrocinador_edit'),
    path('painel/patrocinadores/<str:patrocinador_id>/excluir/', views_painel.patrocinador_delete, name='patrocinador_delete'),

    # Solicitações de Adoção
    path('painel/adocoes/', views_painel.adocao_list, name='adocao_list'),
    path('painel/adocoes/<str:adocao_id>/status/', views_painel.adocao_update_status, name='adocao_update_status'),
    path('painel/adocoes/<str:adocao_id>/excluir/', views_painel.adocao_delete, name='adocao_delete'),

    # Gestão de Voluntários
    path('painel/voluntarios/', views_painel.voluntario_list, name='voluntario_list'),
    path('painel/voluntarios/<str:voluntario_id>/status/', views_painel.voluntario_update_status, name='voluntario_update_status'),
    path('painel/voluntarios/<str:voluntario_id>/excluir/', views_painel.voluntario_delete, name='voluntario_delete'),

    # Gestão de Administradores (Firebase)
    path('painel/administradores/', views_painel.admin_list, name='admin_list'),
    path('painel/administradores/alterar-senha/', views_painel.admin_change_password, name='admin_change_password'),
    path('painel/administradores/<str:username>/excluir/', views_painel.admin_delete, name='admin_delete'),

    # Configurações e Textos da ONG
    path('painel/configuracoes/', views_painel.painel_configuracoes, name='painel_configuracoes'),
]
