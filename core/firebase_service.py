import base64
import json
import os
import re
from pathlib import Path
from datetime import datetime
import firebase_admin
from firebase_admin import credentials, firestore
from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password

_db = None


def _load_firebase_credential():
    """
    Carrega a credencial do Firebase de forma flexível (local e Vercel):
    1. Variável de ambiente FIREBASE_CREDENTIALS_JSON (JSON puro ou Base64)
    2. Variáveis separadas FIREBASE_PROJECT_ID / FIREBASE_CLIENT_EMAIL / FIREBASE_PRIVATE_KEY
    3. Arquivo local firebase_credentials.json ou *firebase-adminsdk*.json
    """
    # 1. Variável de ambiente com JSON completo (ou codificado em Base64)
    cred_json_env = os.getenv('FIREBASE_CREDENTIALS_JSON', '').strip()
    if cred_json_env:
        try:
            if cred_json_env.startswith('{'):
                cred_dict = json.loads(cred_json_env)
            else:
                decoded = base64.b64decode(cred_json_env).decode('utf-8')
                cred_dict = json.loads(decoded)
            if 'private_key' in cred_dict and isinstance(cred_dict['private_key'], str):
                cred_dict['private_key'] = cred_dict['private_key'].replace('\\n', '\n')
            return credentials.Certificate(cred_dict)
        except Exception as exc:
            print(f"Erro ao carregar FIREBASE_CREDENTIALS_JSON: {exc}")

    # 2. Variáveis separadas (útil para deploy em nuvem)
    project_id = os.getenv('FIREBASE_PROJECT_ID', '').strip()
    client_email = os.getenv('FIREBASE_CLIENT_EMAIL', '').strip()
    private_key = os.getenv('FIREBASE_PRIVATE_KEY', '').strip()
    if project_id and client_email and private_key:
        cred_dict = {
            'type': 'service_account',
            'project_id': project_id,
            'private_key': private_key.replace('\\n', '\n'),
            'client_email': client_email,
            'token_uri': 'https://oauth2.googleapis.com/token',
        }
        return credentials.Certificate(cred_dict)

    # 3. Arquivo local na raiz do projeto
    cred_path = getattr(settings, 'FIREBASE_CREDENTIALS_PATH', None)
    if not cred_path:
        cred_path = os.getenv('FIREBASE_CREDENTIALS_PATH', 'firebase_credentials.json')

    full_path = Path(cred_path)
    if not full_path.is_absolute():
        full_path = settings.BASE_DIR / cred_path

    if not full_path.exists():
        json_files = list(settings.BASE_DIR.glob('*firebase-adminsdk*.json'))
        if json_files:
            full_path = json_files[0]

    if full_path.exists():
        return credentials.Certificate(str(full_path))

    print(f"Aviso: Credenciais do Firebase não encontradas em env nem em {full_path}")
    return None


def get_firestore_client():
    global _db
    if _db is not None:
        return _db

    if not firebase_admin._apps:
        cred = _load_firebase_credential()
        if not cred:
            return None
        firebase_admin.initialize_app(cred)

    _db = firestore.client()
    return _db


def is_valid_doc_id(doc_id):
    """Valida se o ID possui formato seguro para evitar injeções ou quebras no Firestore."""
    return bool(doc_id and isinstance(doc_id, str) and re.match(r'^[a-zA-Z0-9_\-\.]{1,100}$', doc_id))


def format_whatsapp_digits(telefone):
    """Extrai apenas dígitos do telefone e garante DDI 55 (Brasil) sem duplicação."""
    digits = re.sub(r'\D', '', str(telefone or ''))
    if not digits:
        return ''
    if digits.startswith('55') and len(digits) in (12, 13):
        return digits
    if digits.startswith('0'):
        digits = digits.lstrip('0')
    return f'55{digits}'


# ==========================================
# AUTENTICAÇÃO DE ADMINISTRADORES (FIRESTORE)
# ==========================================
def normalize_username(username):
    """Normaliza e valida nome de usuário para usar como ID seguro no Firestore."""
    if not username or not isinstance(username, str):
        return None
    clean = username.strip().lower()
    if not re.match(r'^[a-z0-9_.\-]{3,50}$', clean):
        return None
    return clean


def _bootstrap_admin_from_env_if_empty(db):
    """
    Se não houver nenhum administrador na coleção usuarios_admin e as variáveis
    ADMIN_DEFAULT_USER / ADMIN_DEFAULT_PASSWORD estiverem definidas, cria automaticamente.
    """
    default_user = normalize_username(os.getenv('ADMIN_DEFAULT_USER', ''))
    default_pass = os.getenv('ADMIN_DEFAULT_PASSWORD', '')
    if not default_user or not default_pass:
        return False

    existing = list(db.collection('usuarios_admin').limit(1).stream())
    if existing:
        return False

    now = datetime.now().isoformat()
    db.collection('usuarios_admin').document(default_user).set({
        'username': default_user,
        'nome': default_user.capitalize(),
        'password_hash': make_password(default_pass),
        'ativo': True,
        'criado_em': now,
        'atualizado_em': now,
        'ultimo_login': '',
    })
    return True


def get_admin_user(username):
    """Retorna os dados de um administrador pelo username (ou None)."""
    clean_user = normalize_username(username)
    if not clean_user:
        return None
    db = get_firestore_client()
    if not db:
        return None
    doc = db.collection('usuarios_admin').document(clean_user).get()
    if doc.exists:
        data = doc.to_dict()
        data['id'] = doc.id
        return data
    return None


def verify_admin_credentials(username, password):
    """
    Valida usuário e senha contra a coleção usuarios_admin do Firestore.
    Usa check_password do Django (PBKDF2-SHA256 com comparação em tempo constante).
    """
    if not username or not password:
        return None

    clean_user = normalize_username(username)
    if not clean_user:
        return None

    db = get_firestore_client()
    if not db:
        return None

    _bootstrap_admin_from_env_if_empty(db)

    doc_ref = db.collection('usuarios_admin').document(clean_user)
    doc = doc_ref.get()
    if not doc.exists:
        return None

    user_data = doc.to_dict()
    if not user_data.get('ativo', True):
        return None

    stored_hash = user_data.get('password_hash', '')
    if stored_hash and check_password(password, stored_hash):
        try:
            doc_ref.update({'ultimo_login': datetime.now().isoformat()})
        except Exception:
            pass
        return {
            'username': user_data.get('username', clean_user),
            'nome': user_data.get('nome') or clean_user,
        }
    return None


def create_or_update_admin_user(username, password=None, password_hash=None, nome='', ativo=True):
    """Cria ou atualiza um usuário administrador na coleção usuarios_admin do Firestore."""
    clean_user = normalize_username(username)
    if not clean_user:
        raise ValueError('Usuário inválido. Use de 3 a 50 caracteres (letras, números, ".", "_" ou "-").')

    db = get_firestore_client()
    if not db:
        raise RuntimeError('Não foi possível conectar ao Firebase Firestore.')

    doc_ref = db.collection('usuarios_admin').document(clean_user)
    existing = doc_ref.get()
    now = datetime.now().isoformat()

    if password:
        final_hash = make_password(password)
    elif password_hash:
        final_hash = password_hash
    elif existing.exists:
        final_hash = existing.to_dict().get('password_hash', '')
    else:
        raise ValueError('Uma senha é obrigatória para criar um novo administrador.')

    payload = {
        'username': clean_user,
        'nome': (nome or clean_user).strip()[:80],
        'password_hash': final_hash,
        'ativo': bool(ativo),
        'atualizado_em': now,
    }
    if not existing.exists:
        payload['criado_em'] = now
        payload['ultimo_login'] = ''
        doc_ref.set(payload)
    else:
        doc_ref.update(payload)

    return {'username': clean_user, 'nome': payload['nome'], 'ativo': payload['ativo']}


def list_admin_users():
    """Lista todos os administradores cadastrados (sem retornar hashes de senha)."""
    db = get_firestore_client()
    if not db:
        return []
    docs = db.collection('usuarios_admin').stream()
    admins = []
    for doc in docs:
        data = doc.to_dict()
        admins.append({
            'username': data.get('username', doc.id),
            'nome': data.get('nome') or doc.id,
            'ativo': data.get('ativo', True),
            'criado_em': data.get('criado_em', ''),
            'ultimo_login': data.get('ultimo_login', ''),
        })
    admins.sort(key=lambda u: u['username'])
    return admins


def delete_admin_user(username):
    """Remove um administrador do Firestore."""
    clean_user = normalize_username(username)
    if not clean_user:
        return False
    db = get_firestore_client()
    if not db:
        return False
    db.collection('usuarios_admin').document(clean_user).delete()
    return True


# ==========================================
# CRUD: ANIMAIS
# ==========================================
def get_animais(status_filter=None):
    """Retorna lista de dicionários com todos os animais."""
    db = get_firestore_client()
    if not db:
        return []

    col = db.collection('animais')
    if status_filter:
        query = col.where(filter=firestore.FieldFilter('status_adocao', '==', status_filter))
    else:
        query = col

    docs = query.stream()
    animais = []
    for doc in docs:
        data = doc.to_dict()
        data['id'] = doc.id
        animais.append(data)
    animais.sort(key=lambda a: a.get('criado_em', ''), reverse=True)
    return animais


def get_animal_by_id(animal_id):
    """Busca um animal específico pelo ID."""
    if not is_valid_doc_id(animal_id):
        return None
    db = get_firestore_client()
    if not db:
        return None
    doc = db.collection('animais').document(animal_id).get()
    if doc.exists:
        data = doc.to_dict()
        data['id'] = doc.id
        return data
    return None


def create_animal(nome, historia, foto_antes_url, foto_depois_url, status_adocao='Disponível'):
    """Cria um novo animal no Firestore."""
    db = get_firestore_client()
    if not db:
        return None
    doc_ref = db.collection('animais').document()
    payload = {
        'nome': nome,
        'historia': historia,
        'foto_antes_url': foto_antes_url,
        'foto_depois_url': foto_depois_url,
        'status_adocao': status_adocao,
        'criado_em': datetime.now().isoformat(),
    }
    doc_ref.set(payload)
    payload['id'] = doc_ref.id
    return payload


def update_animal(animal_id, data):
    """Atualiza os dados de um animal existente."""
    if not is_valid_doc_id(animal_id):
        return False
    db = get_firestore_client()
    if not db:
        return False
    data['atualizado_em'] = datetime.now().isoformat()
    db.collection('animais').document(animal_id).update(data)
    return True


def delete_animal(animal_id):
    """Exclui um animal do Firestore."""
    if not is_valid_doc_id(animal_id):
        return False
    db = get_firestore_client()
    if not db:
        return False
    db.collection('animais').document(animal_id).delete()
    return True


# ==========================================
# CRUD: PATROCINADORES
# ==========================================
def get_patrocinadores(apenas_ativos=True):
    """Retorna lista de patrocinadores."""
    db = get_firestore_client()
    if not db:
        return []

    col = db.collection('patrocinadores')
    if apenas_ativos:
        query = col.where(filter=firestore.FieldFilter('ativo', '==', True))
    else:
        query = col

    docs = query.stream()
    patrocinadores = []
    for doc in docs:
        data = doc.to_dict()
        data['id'] = doc.id
        patrocinadores.append(data)
    patrocinadores.sort(key=lambda p: p.get('nome', '').lower())
    return patrocinadores


def get_patrocinador_by_id(patrocinador_id):
    """Busca um patrocinador específico pelo ID."""
    if not is_valid_doc_id(patrocinador_id):
        return None
    db = get_firestore_client()
    if not db:
        return None
    doc = db.collection('patrocinadores').document(patrocinador_id).get()
    if doc.exists:
        data = doc.to_dict()
        data['id'] = doc.id
        return data
    return None


def create_patrocinador(nome, link_externo, logotipo_url, ativo=True):
    """Cria um novo patrocinador no Firestore."""
    db = get_firestore_client()
    if not db:
        return None
    doc_ref = db.collection('patrocinadores').document()
    payload = {
        'nome': nome,
        'link_externo': link_externo,
        'logotipo_url': logotipo_url,
        'ativo': ativo,
        'criado_em': datetime.now().isoformat(),
    }
    doc_ref.set(payload)
    payload['id'] = doc_ref.id
    return payload


def update_patrocinador(patrocinador_id, data):
    """Atualiza os dados de um patrocinador existente."""
    if not is_valid_doc_id(patrocinador_id):
        return False
    db = get_firestore_client()
    if not db:
        return False
    data['atualizado_em'] = datetime.now().isoformat()
    db.collection('patrocinadores').document(patrocinador_id).update(data)
    return True


def delete_patrocinador(patrocinador_id):
    """Exclui um patrocinador."""
    if not is_valid_doc_id(patrocinador_id):
        return False
    db = get_firestore_client()
    if not db:
        return False
    db.collection('patrocinadores').document(patrocinador_id).delete()
    return True


# ==========================================
# REGISTRO DE PEDIDOS DE ADOÇÃO
# ==========================================
def create_adocao(animal_id, animal_nome, nome_interessado, telefone, mensagem=""):
    """Registra uma manifestação de interesse em adoção."""
    db = get_firestore_client()
    if not db:
        return None
    doc_ref = db.collection('adocoes').document()
    payload = {
        'animal_id': str(animal_id)[:100],
        'animal_nome': str(animal_nome)[:100],
        'nome_interessado': str(nome_interessado)[:120],
        'telefone': str(telefone)[:30],
        'mensagem': str(mensagem)[:500],
        'data_solicitacao': datetime.now().isoformat(),
        'status': 'Não visto'  # 'Não visto', 'Em contato', 'Adotado'
    }
    doc_ref.set(payload)
    payload['id'] = doc_ref.id
    return payload


def get_adocoes():
    """Retorna todas as manifestações de interesse em adoção."""
    db = get_firestore_client()
    if not db:
        return []
    docs = db.collection('adocoes').order_by('data_solicitacao', direction=firestore.Query.DESCENDING).stream()
    adocoes = []
    for doc in docs:
        data = doc.to_dict()
        data['id'] = doc.id
        status = data.get('status')
        if not status or status == 'Pendente':
            data['status'] = 'Não visto'
        elif status == 'Contatado':
            data['status'] = 'Em contato'
        elif status == 'Concluído':
            data['status'] = 'Adotado'
        data['telefone_wa'] = format_whatsapp_digits(data.get('telefone', ''))
        adocoes.append(data)
    return adocoes


def update_adocao_status(adocao_id, novo_status):
    """Atualiza o status de um pedido de adoção ('Não visto', 'Em contato', 'Adotado')."""
    if not is_valid_doc_id(adocao_id):
        return False
    db = get_firestore_client()
    if not db:
        return False
    doc_ref = db.collection('adocoes').document(adocao_id)
    doc_ref.update({'status': novo_status})
    return True


def delete_adocao(adocao_id):
    """Exclui um pedido de adoção."""
    if not is_valid_doc_id(adocao_id):
        return False
    db = get_firestore_client()
    if not db:
        return False
    db.collection('adocoes').document(adocao_id).delete()
    return True


# ==========================================
# REGISTRO DE VOLUNTÁRIOS
# ==========================================
def create_voluntario(nome, telefone, area_interesse="Geral", mensagem=""):
    """Registra uma manifestação de interesse em voluntariado."""
    db = get_firestore_client()
    if not db:
        return None
    doc_ref = db.collection('voluntarios').document()
    payload = {
        'nome': str(nome)[:120],
        'telefone': str(telefone)[:30],
        'area_interesse': str(area_interesse)[:100],
        'mensagem': str(mensagem)[:500],
        'data_cadastro': datetime.now().isoformat(),
        'status': 'Não visto'  # 'Não visto', 'Em contato', 'Ativo'
    }
    doc_ref.set(payload)
    payload['id'] = doc_ref.id
    return payload


def get_voluntarios():
    """Retorna todos os voluntários cadastrados."""
    db = get_firestore_client()
    if not db:
        return []
    docs = db.collection('voluntarios').order_by('data_cadastro', direction=firestore.Query.DESCENDING).stream()
    voluntarios = []
    for doc in docs:
        data = doc.to_dict()
        data['id'] = doc.id
        status = data.get('status')
        if not status or status == 'Pendente':
            data['status'] = 'Não visto'
        data['telefone_wa'] = format_whatsapp_digits(data.get('telefone', ''))
        voluntarios.append(data)
    return voluntarios


def update_voluntario_status(voluntario_id, novo_status):
    """Atualiza o status de um voluntário ('Não visto', 'Em contato', 'Ativo')."""
    if not is_valid_doc_id(voluntario_id):
        return False
    db = get_firestore_client()
    if not db:
        return False
    doc_ref = db.collection('voluntarios').document(voluntario_id)
    doc_ref.update({'status': novo_status})
    return True


def delete_voluntario(voluntario_id):
    """Exclui um registro de voluntário."""
    if not is_valid_doc_id(voluntario_id):
        return False
    db = get_firestore_client()
    if not db:
        return False
    db.collection('voluntarios').document(voluntario_id).delete()
    return True


# ==========================================
# CONFIGURAÇÕES E TEXTOS INSTITUCIONAIS
# ==========================================
CONFIG_PADRAO = {
    'hero_titulo': 'Amor Animal',
    'hero_subtitulo': 'Resgatando e transformando a vida de animais em Cuiabá.',
    'sobre_titulo': 'Sobre a ONG',
    'sobre_texto_1': (
        'Há aproximadamente 5 anos, alguns protetores independentes se reuniram '
        'com o propósito de formar uma organização não governamental (ONG) que tornasse '
        'possível assistir, com um pouco mais de dignidade, cães em estado de abandono e vulnerabilidade.'
    ),
    'sobre_texto_2': (
        'A Associação Amor Animal atua como entidade que oferta serviços de forma continuada, '
        'permanente e planejada, direcionados à prevenção e mitigação da vulnerabilidade de animais '
        'abandonados, captando doações de pessoas físicas e/ou jurídicas, dos setores privados e/ou '
        'públicos e atua também de forma proativa com informações e conhecimento sobre as causas e '
        'impactos negativos do abandono de animais na sociedade.'
    ),
    'chave_pix': '49.671.733/0001-47',
    'instagram_usuario': '@amoranimal.cuiaba',
    'instagram_link': 'https://www.instagram.com/amoranimal.cuiaba',
    'whatsapp_numero': '(65) 9 8119-3351',
    'whatsapp_link': 'https://wa.me/5565981193351?text=Ol%C3%A1%2C%20vim%20do%20site%21',
}


def get_configuracoes():
    """Retorna as configurações e textos institucionais da ONG."""
    db = get_firestore_client()
    if not db:
        return CONFIG_PADRAO.copy()

    doc = db.collection('configuracoes').document('institucional').get()
    if doc.exists:
        dados = doc.to_dict()
        cfg = CONFIG_PADRAO.copy()
        cfg.update(dados)
        return cfg
    return CONFIG_PADRAO.copy()


def save_configuracoes(dados):
    """Salva configurações e textos da ONG no Firestore."""
    db = get_firestore_client()
    if not db:
        return False
    dados['atualizado_em'] = datetime.now().isoformat()
    db.collection('configuracoes').document('institucional').set(dados, merge=True)
    return True


def seed_initial_data_if_empty():
    """Popula os 3 cães e 4 patrocinadores originais no Firestore se ainda estiver vazio."""
    db = get_firestore_client()
    if not db:
        return False

    # 1. Animais
    animais_existentes = list(db.collection('animais').limit(1).stream())
    if not animais_existentes:
        animais_base = [
            {
                'nome': 'Negão',
                'historia': 'Resgatado em situação de rua extrema, recebeu todos os tratamentos veterinários e hoje está totalmente recuperado e saudável.',
                'foto_antes_url': '/static/img/ne-antes.jpeg',
                'foto_depois_url': '/static/img/ne-depois.jpeg',
                'status_adocao': 'Disponível',
                'criado_em': datetime.now().isoformat(),
            },
            {
                'nome': 'Vitória',
                'historia': 'Sobreviveu a graves maus-tratos, passou por reabilitação completa e com muito carinho recuperou a alegria de viver.',
                'foto_antes_url': '/static/img/vi-antes.jpeg',
                'foto_depois_url': '/static/img/vi-depois.jpeg',
                'status_adocao': 'Disponível',
                'criado_em': datetime.now().isoformat(),
            },
            {
                'nome': 'Pretinha',
                'historia': 'Acolhida após abandono, foi tratada contra desnutrição e hoje é dócil, brincalhona e pronta para uma família amorosa.',
                'foto_antes_url': '/static/img/antes.jpeg',
                'foto_depois_url': '/static/img/depois.jpeg',
                'status_adocao': 'Disponível',
                'criado_em': datetime.now().isoformat(),
            },
        ]
        for a in animais_base:
            db.collection('animais').document().set(a)

    # 2. Patrocinadores
    patrocinadores_existentes = list(db.collection('patrocinadores').limit(1).stream())
    if not patrocinadores_existentes:
        patrocinadores_base = [
            {
                'nome': 'MedPort',
                'link_externo': 'https://www.instagram.com/clinicamedport/',
                'logotipo_url': '/static/img/medport_img.jpg',
                'ativo': True,
                'criado_em': datetime.now().isoformat(),
            },
            {
                'nome': 'PetSee',
                'link_externo': 'https://www.instagram.com/petsee_pet/',
                'logotipo_url': '/static/img/petsee_img.jpg',
                'ativo': True,
                'criado_em': datetime.now().isoformat(),
            },
            {
                'nome': 'PetMarket',
                'link_externo': 'https://www.instagram.com/petmarketcuiaba/',
                'logotipo_url': '/static/img/petmarket_img.jpg',
                'ativo': True,
                'criado_em': datetime.now().isoformat(),
            },
            {
                'nome': 'Ministério Público de Mato Grosso',
                'link_externo': 'https://www.instagram.com/mpemt/',
                'logotipo_url': '/static/img/mpmt_img.jpg',
                'ativo': True,
                'criado_em': datetime.now().isoformat(),
            },
        ]
        for p in patrocinadores_base:
            db.collection('patrocinadores').document().set(p)

    # 3. Configurações
    cfg_doc = db.collection('configuracoes').document('institucional').get()
    if not cfg_doc.exists:
        save_configuracoes(CONFIG_PADRAO)

    return True
