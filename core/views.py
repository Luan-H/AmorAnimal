import time
from django.shortcuts import render, redirect
from django.contrib import messages
from . import firebase_service
from .forms import SolicitacaoAdocaoForm, SolicitacaoVoluntarioForm

def home(request):
    agora = time.time()

    # ==========================================
    # FLUXO: SOLICITAÇÃO DE ADOÇÃO
    # ==========================================
    if request.method == 'POST' and 'solicitar_adocao' in request.POST:
        # 1. Anti-Bot: Campo Honeypot
        if request.POST.get('website_url', '').strip():
            # Bot detectado: finge sucesso mas não grava nada no Firestore
            messages.success(request, 'Sua solicitação foi recebida com sucesso! Em breve entraremos em contato.')
            return redirect('core:home')

        # 2. Anti-Bot: Rate Limit / Cooldown (30 segundos entre envios da mesma sessão)
        ultimo_envio = request.session.get('ultimo_envio_adocao', 0)
        if agora - ultimo_envio < 30:
            messages.warning(request, 'Você já enviou uma mensagem recentemente. Por favor, aguarde alguns instantes antes de enviar outra.')
            return redirect('core:home')

        form_adocao = SolicitacaoAdocaoForm(request.POST)
        if form_adocao.is_valid():
            animal_id = form_adocao.cleaned_data['animal_id']
            animal_nome = form_adocao.cleaned_data['animal_nome']
            nome_interessado = form_adocao.cleaned_data['nome_interessado']
            telefone = form_adocao.cleaned_data['telefone']
            mensagem = form_adocao.cleaned_data['mensagem']

            firebase_service.create_adocao(
                animal_id=animal_id,
                animal_nome=animal_nome,
                nome_interessado=nome_interessado,
                telefone=telefone,
                mensagem=mensagem
            )
            request.session['ultimo_envio_adocao'] = agora
            messages.success(request, f'Obrigado pelo seu interesse em adotar {animal_nome}! A equipe da ONG entrará em contato com você pelo WhatsApp.')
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

        # 2. Anti-Bot: Rate Limit / Cooldown
        ultimo_envio = request.session.get('ultimo_envio_voluntario', 0)
        if agora - ultimo_envio < 30:
            messages.warning(request, 'Você já enviou uma inscrição recentemente. Por favor, aguarde alguns instantes.')
            return redirect('core:home')

        form_voluntario = SolicitacaoVoluntarioForm(request.POST)
        if form_voluntario.is_valid():
            nome_voluntario = form_voluntario.cleaned_data['nome_voluntario']
            telefone = form_voluntario.cleaned_data['telefone']
            area_interesse = form_voluntario.cleaned_data['area_interesse']
            mensagem = form_voluntario.cleaned_data['mensagem']

            firebase_service.create_voluntario(
                nome=nome_voluntario,
                telefone=telefone,
                area_interesse=area_interesse,
                mensagem=mensagem
            )
            request.session['ultimo_envio_voluntario'] = agora
            messages.success(request, f'Muito obrigado, {nome_voluntario}! Seu cadastro de voluntário foi registrado com sucesso. Nossa equipe entrará em contato via WhatsApp!')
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


