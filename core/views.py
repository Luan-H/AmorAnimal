import re
import time
from django.shortcuts import render, redirect
from django.contrib import messages
from django.core.cache import cache
from . import firebase_service
from .forms import SolicitacaoAdocaoForm, SolicitacaoVoluntarioForm


def _get_client_ip(request):
    """Extrai o IP real do cliente (suporta proxy da Vercel via X-Forwarded-For)."""
    xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', 'unknown')


def _is_rate_limited(request, action_key, cooldown_seconds=30):
    """Verifica cooldown tanto na sessão (cookie) quanto no cache por IP."""
    agora = time.time()
    session_key = f'ultimo_envio_{action_key}'
    ip_key = f'rl_{action_key}_{_get_client_ip(request)}'

    ultimo_sessao = request.session.get(session_key, 0)
    ultimo_ip = cache.get(ip_key, 0)
    return (agora - max(ultimo_sessao, ultimo_ip)) < cooldown_seconds


def _mark_submission(request, action_key, cooldown_seconds=30):
    """Registra timestamp do envio na sessão e no cache por IP."""
    agora = time.time()
    request.session[f'ultimo_envio_{action_key}'] = agora
    cache.set(f'rl_{action_key}_{_get_client_ip(request)}', agora, timeout=cooldown_seconds)


def home(request):
    # ==========================================
    # FLUXO: SOLICITAÇÃO DE ADOÇÃO
    # ==========================================
    if request.method == 'POST' and 'solicitar_adocao' in request.POST:
        # 1. Anti-Bot: Campo Honeypot
        if request.POST.get('website_url', '').strip():
            messages.success(request, 'Sua solicitação foi recebida com sucesso! Em breve entraremos em contato.')
            return redirect('core:home')

        # 2. Anti-Bot: Rate Limit / Cooldown (sessão + IP)
        if _is_rate_limited(request, 'adocao', cooldown_seconds=30):
            messages.warning(
                request,
                'Você já enviou uma solicitação recentemente. Por favor, aguarde alguns instantes antes de enviar outra.'
            )
            return redirect('core:home')

        form_adocao = SolicitacaoAdocaoForm(request.POST)
        if form_adocao.is_valid():
            animal_id = form_adocao.cleaned_data['animal_id']
            animal_nome = form_adocao.cleaned_data['animal_nome']
            nome_interessado = form_adocao.cleaned_data['nome_interessado'].strip()
            telefone = form_adocao.cleaned_data['telefone'].strip()
            mensagem = form_adocao.cleaned_data['mensagem'].strip()

            # Validação de ID seguro e telefone mínimo (pelo menos 8 dígitos)
            if not firebase_service.is_valid_doc_id(animal_id):
                messages.error(request, 'Animal selecionado inválido. Recarregue a página e tente novamente.')
                return redirect('core:home')

            if len(re.sub(r'\D', '', telefone)) < 8:
                messages.error(request, 'Por favor, informe um número de WhatsApp válido com DDD.')
                return redirect('core:home')

            firebase_service.create_adocao(
                animal_id=animal_id,
                animal_nome=animal_nome,
                nome_interessado=nome_interessado,
                telefone=telefone,
                mensagem=mensagem
            )
            _mark_submission(request, 'adocao', cooldown_seconds=30)
            messages.success(
                request,
                f'Obrigado pelo seu interesse em adotar {animal_nome}! A equipe da ONG entrará em contato com você pelo WhatsApp.'
            )
            return redirect('core:home')
        else:
            messages.error(request, 'Por favor, preencha corretamente os campos para solicitar a adoção.')

    # ==========================================
    # FLUXO: CADASTRO DE VOLUNTÁRIO
    # ==========================================
    if request.method == 'POST' and 'solicitar_voluntario' in request.POST:
        # 1. Anti-Bot: Campo Honeypot
        if request.POST.get('website_url', '').strip():
            messages.success(request, 'Agradecemos sua disposição em nos ajudar! Entraremos em contato.')
            return redirect('core:home')

        # 2. Anti-Bot: Rate Limit / Cooldown (sessão + IP)
        if _is_rate_limited(request, 'voluntario', cooldown_seconds=30):
            messages.warning(
                request,
                'Você já enviou uma inscrição recentemente. Por favor, aguarde alguns instantes.'
            )
            return redirect('core:home')

        form_voluntario = SolicitacaoVoluntarioForm(request.POST)
        if form_voluntario.is_valid():
            nome_voluntario = form_voluntario.cleaned_data['nome_voluntario'].strip()
            telefone = form_voluntario.cleaned_data['telefone'].strip()
            area_interesse = form_voluntario.cleaned_data['area_interesse']
            mensagem = form_voluntario.cleaned_data['mensagem'].strip()

            if len(re.sub(r'\D', '', telefone)) < 8:
                messages.error(request, 'Por favor, informe um número de WhatsApp válido com DDD.')
                return redirect('core:home')

            firebase_service.create_voluntario(
                nome=nome_voluntario,
                telefone=telefone,
                area_interesse=area_interesse,
                mensagem=mensagem
            )
            _mark_submission(request, 'voluntario', cooldown_seconds=30)
            messages.success(
                request,
                f'Muito obrigado, {nome_voluntario}! Seu cadastro de voluntário foi registrado com sucesso. Nossa equipe entrará em contato via WhatsApp!'
            )
            return redirect('core:home')
        else:
            messages.error(request, 'Por favor, preencha corretamente os dados do formulário de voluntariado.')

    animais = firebase_service.get_animais()
    patrocinadores = firebase_service.get_patrocinadores(apenas_ativos=True)
    config = firebase_service.get_configuracoes()

    context = {
        'animais': animais,
        'patrocinadores': patrocinadores,
        'config': config,
    }
    return render(request, 'index.html', context)
