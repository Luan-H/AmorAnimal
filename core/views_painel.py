import time
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from . import firebase_service
from . import storage_service
from .forms import LoginForm, AnimalForm, PatrocinadorForm, ConfiguracaoForm


# ==========================================
# AUTENTICAÇÃO COM PROTEÇÃO ANTI BRUTE-FORCE
# ==========================================
def painel_login(request):
    if request.user.is_authenticated:
        return redirect('core:painel_dashboard')

    agora = time.time()
    bloqueado_ate = request.session.get('login_bloqueado_ate', 0)
    if bloqueado_ate > agora:
        segundos = int(bloqueado_ate - agora)
        messages.error(request, f'Muitas tentativas incorretas. Acesso temporariamente travado. Aguarde {segundos} segundos.')
        return render(request, 'painel/login.html', {'form': LoginForm()})

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            user = authenticate(request, username=username, password=password)
            if user is not None:
                login(request, user)
                # Reseta contador de tentativas
                request.session['login_tentativas'] = 0
                request.session['login_bloqueado_ate'] = 0
                messages.success(request, f'Bem-vindo(a), {user.username}!')
                return redirect('core:painel_dashboard')
            else:
                tentativas = request.session.get('login_tentativas', 0) + 1
                request.session['login_tentativas'] = tentativas
                if tentativas >= 5:
                    request.session['login_bloqueado_ate'] = agora + 300  # 5 minutos
                    messages.error(request, 'Limite de 5 tentativas excedido! O painel foi bloqueado por 5 minutos por segurança.')
                else:
                    restantes = 5 - tentativas
                    messages.error(request, f'Usuário ou senha incorretos. ({restantes} tentativa(s) restante(s)).')
    else:
        form = LoginForm()

    return render(request, 'painel/login.html', {'form': form})

def painel_logout(request):
    logout(request)
    messages.info(request, 'Você saiu do painel com segurança.')
    return redirect('core:painel_login')

# ==========================================
# DASHBOARD
# ==========================================
@login_required(login_url='core:painel_login')
def painel_dashboard(request):
    animais = firebase_service.get_animais()
    patrocinadores = firebase_service.get_patrocinadores(apenas_ativos=False)
    adocoes = firebase_service.get_adocoes()
    voluntarios = firebase_service.get_voluntarios()

    total_animais = len(animais)
    adotados = sum(1 for a in animais if a.get('status_adocao') == 'Adotado')
    disponiveis = sum(1 for a in animais if a.get('status_adocao') == 'Disponível')
    total_patrocinadores = len(patrocinadores)
    total_adocoes = len(adocoes)
    total_voluntarios = len(voluntarios)

    context = {
        'total_animais': total_animais,
        'adotados': adotados,
        'disponiveis': disponiveis,
        'total_patrocinadores': total_patrocinadores,
        'total_adocoes': total_adocoes,
        'total_voluntarios': total_voluntarios,
        'ultimos_animais': animais[:4],
        'ultimas_adocoes': adocoes[:4],
        'ultimos_voluntarios': voluntarios[:4],
    }
    return render(request, 'painel/dashboard.html', context)

# ==========================================
# GESTÃO DE ANIMAIS
# ==========================================
@login_required(login_url='core:painel_login')
def animal_list(request):
    animais = firebase_service.get_animais()
    return render(request, 'painel/animal_list.html', {'animais': animais})

@login_required(login_url='core:painel_login')
def animal_create(request):
    if request.method == 'POST':
        form = AnimalForm(request.POST, request.FILES)
        if form.is_valid():
            nome = form.cleaned_data['nome']
            historia = form.cleaned_data['historia']
            status_adocao = form.cleaned_data['status_adocao']

            foto_antes_url = ''
            foto_depois_url = ''

            if 'foto_antes' in request.FILES:
                foto_antes_url = storage_service.upload_image(request.FILES['foto_antes'], folder='animais')
            if 'foto_depois' in request.FILES:
                foto_depois_url = storage_service.upload_image(request.FILES['foto_depois'], folder='animais')

            firebase_service.create_animal(
                nome=nome,
                historia=historia,
                foto_antes_url=foto_antes_url,
                foto_depois_url=foto_depois_url,
                status_adocao=status_adocao
            )
            messages.success(request, f'O cãozinho "{nome}" foi cadastrado com sucesso!')
            return redirect('core:animal_list')
    else:
        form = AnimalForm()

    return render(request, 'painel/animal_form.html', {'form': form, 'titulo': 'Cadastrar Novo Animal'})

@login_required(login_url='core:painel_login')
def animal_edit(request, animal_id):
    animal = firebase_service.get_animal_by_id(animal_id)
    if not animal:
        messages.error(request, 'Animal não encontrado.')
        return redirect('core:animal_list')

    if request.method == 'POST':
        form = AnimalForm(request.POST, request.FILES)
        if form.is_valid():
            data_to_update = {
                'nome': form.cleaned_data['nome'],
                'historia': form.cleaned_data['historia'],
                'status_adocao': form.cleaned_data['status_adocao'],
            }

            if 'foto_antes' in request.FILES:
                data_to_update['foto_antes_url'] = storage_service.upload_image(request.FILES['foto_antes'], folder='animais')
            if 'foto_depois' in request.FILES:
                data_to_update['foto_depois_url'] = storage_service.upload_image(request.FILES['foto_depois'], folder='animais')

            firebase_service.update_animal(animal_id, data_to_update)
            messages.success(request, f'Dados de "{form.cleaned_data["nome"]}" atualizados com sucesso!')
            return redirect('core:animal_list')
    else:
        initial_data = {
            'nome': animal.get('nome', ''),
            'historia': animal.get('historia', ''),
            'status_adocao': animal.get('status_adocao', 'Disponível'),
        }
        form = AnimalForm(initial=initial_data)

    context = {
        'form': form,
        'animal': animal,
        'titulo': f'Editar {animal.get("nome")}',
    }
    return render(request, 'painel/animal_form.html', context)

@login_required(login_url='core:painel_login')
def animal_delete(request, animal_id):
    if request.method == 'POST':
        animal = firebase_service.get_animal_by_id(animal_id)
        nome = animal.get('nome') if animal else 'Animal'
        firebase_service.delete_animal(animal_id)
        messages.success(request, f'"{nome}" foi removido do sistema.')
    return redirect('core:animal_list')

# ==========================================
# GESTÃO DE PATROCINADORES
# ==========================================
@login_required(login_url='core:painel_login')
def patrocinador_list(request):
    patrocinadores = firebase_service.get_patrocinadores(apenas_ativos=False)
    return render(request, 'painel/patrocinador_list.html', {'patrocinadores': patrocinadores})

@login_required(login_url='core:painel_login')
def patrocinador_create(request):
    if request.method == 'POST':
        form = PatrocinadorForm(request.POST, request.FILES)
        if form.is_valid():
            nome = form.cleaned_data['nome']
            link_externo = form.cleaned_data['link_externo']
            ativo = form.cleaned_data['ativo']

            logotipo_url = ''
            if 'logotipo' in request.FILES:
                logotipo_url = storage_service.upload_image(request.FILES['logotipo'], folder='patrocinadores')

            firebase_service.create_patrocinador(
                nome=nome,
                link_externo=link_externo,
                logotipo_url=logotipo_url,
                ativo=ativo
            )
            messages.success(request, f'Patrocinador "{nome}" adicionado com sucesso!')
            return redirect('core:patrocinador_list')
    else:
        form = PatrocinadorForm()

    return render(request, 'painel/patrocinador_form.html', {'form': form, 'titulo': 'Adicionar Patrocinador'})

@login_required(login_url='core:painel_login')
def patrocinador_delete(request, patrocinador_id):
    if request.method == 'POST':
        firebase_service.delete_patrocinador(patrocinador_id)
        messages.success(request, 'Patrocinador removido com sucesso.')
    return redirect('core:patrocinador_list')

# ==========================================
# GESTÃO DE ADOÇÕES
# ==========================================
@login_required(login_url='core:painel_login')
def adocao_list(request):
    adocoes = firebase_service.get_adocoes()
    return render(request, 'painel/adocao_list.html', {'adocoes': adocoes})

@login_required(login_url='core:painel_login')
def adocao_update_status(request, adocao_id):
    if request.method == 'POST':
        novo_status = request.POST.get('status')
        status_validos = ['Não visto', 'Em contato', 'Adotado']
        if novo_status in status_validos:
            firebase_service.update_adocao_status(adocao_id, novo_status)
            messages.success(request, f'Status do pedido atualizado para "{novo_status}".')
        else:
            messages.error(request, 'Status inválido informado.')
    return redirect('core:adocao_list')

@login_required(login_url='core:painel_login')
def adocao_delete(request, adocao_id):
    if request.method == 'POST':
        firebase_service.delete_adocao(adocao_id)
        messages.success(request, 'Pedido de adoção excluído com sucesso.')
    return redirect('core:adocao_list')

# ==========================================
# GESTÃO DE VOLUNTÁRIOS
# ==========================================
@login_required(login_url='core:painel_login')
def voluntario_list(request):
    voluntarios = firebase_service.get_voluntarios()
    return render(request, 'painel/voluntario_list.html', {'voluntarios': voluntarios})

@login_required(login_url='core:painel_login')
def voluntario_update_status(request, voluntario_id):
    if request.method == 'POST':
        novo_status = request.POST.get('status')
        status_validos = ['Não visto', 'Em contato', 'Ativo']
        if novo_status in status_validos:
            firebase_service.update_voluntario_status(voluntario_id, novo_status)
            messages.success(request, f'Status do voluntário atualizado para "{novo_status}".')
        else:
            messages.error(request, 'Status inválido informado.')
    return redirect('core:voluntario_list')

@login_required(login_url='core:painel_login')
def voluntario_delete(request, voluntario_id):
    if request.method == 'POST':
        firebase_service.delete_voluntario(voluntario_id)
        messages.success(request, 'Registro de voluntário excluído com sucesso.')
    return redirect('core:voluntario_list')

# ==========================================
# CONFIGURAÇÕES E TEXTOS DO SITE
# ==========================================
@login_required(login_url='core:painel_login')
def painel_configuracoes(request):
    config = firebase_service.get_configuracoes()

    if request.method == 'POST':
        form = ConfiguracaoForm(request.POST)
        if form.is_valid():
            firebase_service.save_configuracoes(form.cleaned_data)
            messages.success(request, 'Textos e informações da ONG foram atualizados na página inicial!')
            return redirect('core:painel_configuracoes')
        else:
            messages.error(request, 'Por favor, verifique os campos do formulário.')
    else:
        form = ConfiguracaoForm(initial=config)

    return render(request, 'painel/configuracoes.html', {'form': form})

