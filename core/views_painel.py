from functools import wraps
import time
from django.shortcuts import render, redirect
from django.contrib import messages
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.urls import reverse
from . import firebase_service
from . import storage_service
from .forms import (
    LoginForm,
    AnimalForm,
    PatrocinadorForm,
    ConfiguracaoForm,
    AdminCreateForm,
    AlterarSenhaForm,
)


def _get_client_ip(request):
    """Extrai o IP real do cliente (suporta proxy da Vercel via X-Forwarded-For)."""
    xff = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', 'unknown')


def admin_required(view_func):
    """
    Decorator que protege rotas do painel usando exclusivamente a sessão
    em cookie assinado + conta autenticada no Firebase Firestore (sem SQLite).
    """
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.session.get('admin_username'):
            login_url = reverse('core:painel_login')
            next_path = request.get_full_path()
            if next_path and next_path.startswith('/painel/'):
                return redirect(f'{login_url}?next={next_path}')
            return redirect('core:painel_login')
        return view_func(request, *args, **kwargs)
    return _wrapped


# ==========================================
# AUTENTICAÇÃO (FIREBASE + ANTI BRUTE-FORCE)
# ==========================================
def painel_login(request):
    if request.session.get('admin_username'):
        return redirect('core:painel_dashboard')

    agora = time.time()
    client_ip = _get_client_ip(request)
    cache_key_lock = f'login_lock_{client_ip}'
    cache_key_tries = f'login_tries_{client_ip}'

    bloqueado_sessao = request.session.get('login_bloqueado_ate', 0)
    bloqueado_ip = cache.get(cache_key_lock, 0)
    bloqueado_ate = max(bloqueado_sessao, bloqueado_ip)

    if bloqueado_ate > agora:
        segundos = int(bloqueado_ate - agora)
        messages.error(
            request,
            f'Muitas tentativas incorretas. Acesso temporariamente travado. Aguarde {segundos} segundos.'
        )
        return render(request, 'painel/login.html', {'form': LoginForm()})

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username']
            password = form.cleaned_data['password']
            admin_data = firebase_service.verify_admin_credentials(username, password)

            if admin_data is not None:
                # Limpa contadores e grava sessão autenticada no cookie assinado
                request.session.cycle_key()
                request.session['admin_username'] = admin_data['username']
                request.session['admin_nome'] = admin_data['nome']
                request.session['login_tentativas'] = 0
                request.session['login_bloqueado_ate'] = 0
                cache.delete(cache_key_tries)
                cache.delete(cache_key_lock)

                messages.success(request, f'Bem-vindo(a), {admin_data["nome"]}!')

                next_url = request.GET.get('next', '')
                if next_url and next_url.startswith('/painel/') and not next_url.startswith('//'):
                    return redirect(next_url)
                return redirect('core:painel_dashboard')
            else:
                tentativas = max(
                    request.session.get('login_tentativas', 0),
                    cache.get(cache_key_tries, 0),
                ) + 1
                request.session['login_tentativas'] = tentativas
                cache.set(cache_key_tries, tentativas, timeout=300)

                if tentativas >= 5:
                    lock_until = agora + 300  # 5 minutos
                    request.session['login_bloqueado_ate'] = lock_until
                    cache.set(cache_key_lock, lock_until, timeout=300)
                    messages.error(
                        request,
                        'Limite de 5 tentativas excedido! O painel foi bloqueado por 5 minutos por segurança.'
                    )
                else:
                    restantes = 5 - tentativas
                    messages.error(
                        request,
                        f'Usuário ou senha incorretos. ({restantes} tentativa(s) restante(s)).'
                    )
    else:
        form = LoginForm()

    return render(request, 'painel/login.html', {'form': form})


def painel_logout(request):
    request.session.flush()
    messages.info(request, 'Você saiu do painel com segurança.')
    return redirect('core:painel_login')


# ==========================================
# DASHBOARD
# ==========================================
@admin_required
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
    adocoes_nao_vistas = sum(1 for a in adocoes if a.get('status') == 'Não visto')
    total_voluntarios = len(voluntarios)
    voluntarios_nao_vistos = sum(1 for v in voluntarios if v.get('status') == 'Não visto')

    context = {
        'total_animais': total_animais,
        'adotados': adotados,
        'disponiveis': disponiveis,
        'total_patrocinadores': total_patrocinadores,
        'total_adocoes': total_adocoes,
        'adocoes_nao_vistas': adocoes_nao_vistas,
        'total_voluntarios': total_voluntarios,
        'voluntarios_nao_vistos': voluntarios_nao_vistos,
        'ultimos_animais': animais[:4],
        'ultimas_adocoes': adocoes[:4],
        'ultimos_voluntarios': voluntarios[:4],
    }
    return render(request, 'painel/dashboard.html', context)


# ==========================================
# GESTÃO DE ANIMAIS
# ==========================================
@admin_required
def animal_list(request):
    animais = firebase_service.get_animais()
    return render(request, 'painel/animal_list.html', {'animais': animais})


@admin_required
def animal_create(request):
    if request.method == 'POST':
        form = AnimalForm(request.POST, request.FILES)
        if form.is_valid():
            nome = form.cleaned_data['nome']
            historia = form.cleaned_data['historia']
            status_adocao = form.cleaned_data['status_adocao']

            foto_antes_url = ''
            foto_depois_url = ''

            try:
                if 'foto_antes' in request.FILES:
                    foto_antes_url = storage_service.upload_image(request.FILES['foto_antes'], folder='animais')
                if 'foto_depois' in request.FILES:
                    foto_depois_url = storage_service.upload_image(request.FILES['foto_depois'], folder='animais')
            except ValidationError as exc:
                messages.error(request, exc.message)
                return render(request, 'painel/animal_form.html', {'form': form, 'titulo': 'Cadastrar Novo Animal'})
            except Exception:
                messages.error(request, 'Erro ao enviar imagem. Verifique se o arquivo é uma foto válida (JPG, PNG ou WEBP até 5MB).')
                return render(request, 'painel/animal_form.html', {'form': form, 'titulo': 'Cadastrar Novo Animal'})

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


@admin_required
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

            try:
                if 'foto_antes' in request.FILES:
                    data_to_update['foto_antes_url'] = storage_service.upload_image(request.FILES['foto_antes'], folder='animais')
                if 'foto_depois' in request.FILES:
                    data_to_update['foto_depois_url'] = storage_service.upload_image(request.FILES['foto_depois'], folder='animais')
            except ValidationError as exc:
                messages.error(request, exc.message)
                return render(request, 'painel/animal_form.html', {'form': form, 'animal': animal, 'titulo': f'Editar {animal.get("nome")}'})
            except Exception:
                messages.error(request, 'Erro ao enviar imagem. Verifique o formato (JPG, PNG ou WEBP até 5MB).')
                return render(request, 'painel/animal_form.html', {'form': form, 'animal': animal, 'titulo': f'Editar {animal.get("nome")}'})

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


@admin_required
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
@admin_required
def patrocinador_list(request):
    patrocinadores = firebase_service.get_patrocinadores(apenas_ativos=False)
    return render(request, 'painel/patrocinador_list.html', {'patrocinadores': patrocinadores})


@admin_required
def patrocinador_create(request):
    if request.method == 'POST':
        form = PatrocinadorForm(request.POST, request.FILES)
        if form.is_valid():
            nome = form.cleaned_data['nome']
            link_externo = form.cleaned_data['link_externo']
            ativo = form.cleaned_data['ativo']

            logotipo_url = ''
            try:
                if 'logotipo' in request.FILES:
                    logotipo_url = storage_service.upload_image(request.FILES['logotipo'], folder='patrocinadores')
            except ValidationError as exc:
                messages.error(request, exc.message)
                return render(request, 'painel/patrocinador_form.html', {'form': form, 'titulo': 'Adicionar Patrocinador'})
            except Exception:
                messages.error(request, 'Erro ao enviar logotipo. Use uma imagem válida (JPG, PNG ou WEBP até 5MB).')
                return render(request, 'painel/patrocinador_form.html', {'form': form, 'titulo': 'Adicionar Patrocinador'})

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


@admin_required
def patrocinador_edit(request, patrocinador_id):
    patrocinador = firebase_service.get_patrocinador_by_id(patrocinador_id)
    if not patrocinador:
        messages.error(request, 'Patrocinador não encontrado.')
        return redirect('core:patrocinador_list')

    if request.method == 'POST':
        form = PatrocinadorForm(request.POST, request.FILES)
        if form.is_valid():
            data_to_update = {
                'nome': form.cleaned_data['nome'],
                'link_externo': form.cleaned_data['link_externo'],
                'ativo': form.cleaned_data['ativo'],
            }
            try:
                if 'logotipo' in request.FILES:
                    data_to_update['logotipo_url'] = storage_service.upload_image(request.FILES['logotipo'], folder='patrocinadores')
            except ValidationError as exc:
                messages.error(request, exc.message)
                return render(request, 'painel/patrocinador_form.html', {'form': form, 'patrocinador': patrocinador, 'titulo': f'Editar {patrocinador.get("nome")}'})
            except Exception:
                messages.error(request, 'Erro ao enviar logotipo. Use uma imagem válida (JPG, PNG ou WEBP até 5MB).')
                return render(request, 'painel/patrocinador_form.html', {'form': form, 'patrocinador': patrocinador, 'titulo': f'Editar {patrocinador.get("nome")}'})

            firebase_service.update_patrocinador(patrocinador_id, data_to_update)
            messages.success(request, f'Patrocinador "{form.cleaned_data["nome"]}" atualizado com sucesso!')
            return redirect('core:patrocinador_list')
    else:
        form = PatrocinadorForm(initial={
            'nome': patrocinador.get('nome', ''),
            'link_externo': patrocinador.get('link_externo', ''),
            'ativo': patrocinador.get('ativo', True),
        })

    return render(request, 'painel/patrocinador_form.html', {
        'form': form,
        'patrocinador': patrocinador,
        'titulo': f'Editar {patrocinador.get("nome")}',
    })


@admin_required
def patrocinador_delete(request, patrocinador_id):
    if request.method == 'POST':
        firebase_service.delete_patrocinador(patrocinador_id)
        messages.success(request, 'Patrocinador removido com sucesso.')
    return redirect('core:patrocinador_list')


# ==========================================
# GESTÃO DE ADOÇÕES
# ==========================================
@admin_required
def adocao_list(request):
    adocoes = firebase_service.get_adocoes()
    return render(request, 'painel/adocao_list.html', {'adocoes': adocoes})


@admin_required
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


@admin_required
def adocao_delete(request, adocao_id):
    if request.method == 'POST':
        firebase_service.delete_adocao(adocao_id)
        messages.success(request, 'Pedido de adoção excluído com sucesso.')
    return redirect('core:adocao_list')


# ==========================================
# GESTÃO DE VOLUNTÁRIOS
# ==========================================
@admin_required
def voluntario_list(request):
    voluntarios = firebase_service.get_voluntarios()
    return render(request, 'painel/voluntario_list.html', {'voluntarios': voluntarios})


@admin_required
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


@admin_required
def voluntario_delete(request, voluntario_id):
    if request.method == 'POST':
        firebase_service.delete_voluntario(voluntario_id)
        messages.success(request, 'Registro de voluntário excluído com sucesso.')
    return redirect('core:voluntario_list')


# ==========================================
# GESTÃO DE ADMINISTRADORES (FIREBASE)
# ==========================================
@admin_required
def admin_list(request):
    admins = firebase_service.list_admin_users()
    create_form = AdminCreateForm()
    senha_form = AlterarSenhaForm()

    if request.method == 'POST':
        create_form = AdminCreateForm(request.POST)
        if create_form.is_valid():
            username = create_form.cleaned_data['username']
            nome = create_form.cleaned_data['nome']
            password = create_form.cleaned_data['password']
            try:
                res = firebase_service.create_or_update_admin_user(
                    username=username,
                    password=password,
                    nome=nome,
                    ativo=True,
                )
                messages.success(request, f'Administrador "{res["username"]}" salvo com sucesso no Firebase!')
                return redirect('core:admin_list')
            except ValueError as exc:
                messages.error(request, str(exc))
        else:
            for field_errors in create_form.errors.values():
                for err in field_errors:
                    messages.error(request, err)

    return render(request, 'painel/admin_list.html', {
        'admins': admins,
        'create_form': create_form,
        'senha_form': senha_form,
    })


@admin_required
def admin_change_password(request):
    if request.method == 'POST':
        form = AlterarSenhaForm(request.POST)
        if form.is_valid():
            current_username = request.session.get('admin_username')
            senha_atual = form.cleaned_data['senha_atual']
            nova_senha = form.cleaned_data['nova_senha']

            verified = firebase_service.verify_admin_credentials(current_username, senha_atual)
            if not verified:
                messages.error(request, 'A senha atual informada está incorreta.')
                return redirect('core:admin_list')

            firebase_service.create_or_update_admin_user(
                username=current_username,
                password=nova_senha,
                nome=verified.get('nome', current_username),
                ativo=True,
            )
            messages.success(request, 'Sua senha foi atualizada com sucesso no Firebase!')
        else:
            for field_errors in form.errors.values():
                for err in field_errors:
                    messages.error(request, err)
    return redirect('core:admin_list')


@admin_required
def admin_delete(request, username):
    if request.method == 'POST':
        current_username = request.session.get('admin_username')
        clean_target = firebase_service.normalize_username(username)
        admins = firebase_service.list_admin_users()

        if clean_target == current_username:
            messages.error(request, 'Você não pode excluir o próprio usuário enquanto está logado.')
        elif len(admins) <= 1:
            messages.error(request, 'Não é possível remover o único administrador restante do sistema.')
        elif clean_target:
            firebase_service.delete_admin_user(clean_target)
            messages.success(request, f'Administrador "{clean_target}" removido com sucesso.')
    return redirect('core:admin_list')


# ==========================================
# CONFIGURAÇÕES E TEXTOS DO SITE
# ==========================================
@admin_required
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
