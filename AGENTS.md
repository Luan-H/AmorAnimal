# AGENTS.md — Mapa da Arquitetura do Projeto Amor Animal (Cuiabá)

Este arquivo centraliza a arquitetura, convenções, módulos, coleções do Firestore e configurações de deploy do projeto **Amor Animal — Prática Extensionista 1**.

---

## 1. Visão Geral & Stack Tecnológica

- **Framework Web:** Django 5.2 (Python 3.12+)
- **Banco de Dados:** 100% **Firebase Firestore** (via `firebase-admin`). **Zero SQLite** (`DATABASES = {}`), projetado para rodar sem erros em ambientes serverless *read-only* como a **Vercel**.
- **Autenticação & Sessões:**
  - Contas administrativas salvas na coleção `usuarios_admin` no Firestore com hashes `PBKDF2-SHA256` (`django.contrib.auth.hashers`).
  - Sessões armazenadas em **Cookies Assinados Criptograficamente** (`django.contrib.sessions.backends.signed_cookies`), duração de **2 horas** (`SESSION_COOKIE_AGE = 7200`, `SESSION_SAVE_EVERY_REQUEST = True`).
  - Flash messages em cookies (`CookieStorage`) com `MESSAGE_TAGS = {ERROR: 'danger'}` para Bootstrap 5.
- **Armazenamento de Imagens:** **Cloudinary** (`core/storage_service.py`) com validação estrita de extensões (`.jpg`, `.jpeg`, `.png`, `.webp`) e limite de 5MB. Fallback local em `media/` apenas para desenvolvimento sem `.env`.
- **Arquivos Estáticos em Produção:** **WhiteNoise** (`WhiteNoiseMiddleware` + `WHITENOISE_USE_FINDERS = True`), servindo `static/` diretamente na Vercel sem build script separado.
- **Frontend:** HTML5, Bootstrap 5.3.3 (`static/css/bootstrap.css`), Bootstrap Icons (CDN), jQuery 4 (`static/js/jquery-4.0.0.min.js`).
- **Identidade Visual (ONG):** Laranja `#ea7c23` (`--bs-primary`), Bege `#fdf2d6` (`--bs-light`), Preto `#181310` (`--bs-dark`).

---

## 2. Estrutura de Pastas e Arquivos Principais

```text
├── amor_animal/
│   ├── settings.py          # Configurações Django (Vercel-ready, signed cookies, WhiteNoise, Cloudinary)
│   ├── urls.py              # Roteamento raiz (delega para core.urls; sem /admin/ SQLite)
│   └── wsgi.py              # Expõe `application` e `app` (entrypoint Vercel)
├── core/
│   ├── firebase_service.py  # Cliente Firestore (env JSON/Base64 ou arquivo local) + CRUD completo + Auth admin
│   ├── storage_service.py   # Upload seguro de imagens (Cloudinary + validação extensão/tamanho)
│   ├── context_processors.py# Expõe `admin_username` e `admin_nome` da sessão nos templates
│   ├── forms.py             # Formulários Django (Login, Animal, Patrocinador, Config, Adoção, Voluntário, Admins)
│   ├── views.py             # Landing page pública + fluxo de Adoção e Voluntariado (com Honeypot + Rate Limit)
│   ├── views_painel.py      # Painel administrativo protegido por `@admin_required` + anti brute-force
│   ├── urls.py              # Todas as rotas públicas e do painel (`/painel/...`)
│   └── management/commands/
│       └── criar_admin.py   # Comando CLI: `python manage.py criar_admin` (salva no Firestore)
├── templates/
│   ├── index.html           # Site público (Hero, Sobre, O que fazemos, Antes/Depois com filtros & modal, Patrocínios, Como Ajudar, PIX copiar, Modais Adoção/Voluntário, WhatsApp flutuante)
│   └── painel/
│       ├── base_painel.html # Layout responsivo do painel com sidebar colapsável no mobile
│       ├── login.html       # Tela de login do painel
│       ├── dashboard.html   # Métricas, últimos cães, adoções e voluntários com badges de não vistos
│       ├── animal_list.html / animal_form.html
│       ├── patrocinador_list.html / patrocinador_form.html
│       ├── adocao_list.html
│       ├── voluntario_list.html
│       ├── configuracoes.html
│       └── admin_list.html  # Gestão de administradores e alteração de senha no Firestore
├── static/                  # CSS, JS e imagens estáticas da ONG
├── vercel.json              # Configuração `@vercel/python` (50mb, Python 3.12)
├── .vercelignore            # Ignora `.venv`, `.git`, `.sqlite3`, `.env`, `firebase_credentials.json`, `media/`
└── requirements.txt         # Dependências Python
```

---

## 3. Coleções do Firebase Firestore

| Coleção | Chave / ID | Campos Principais |
| :--- | :--- | :--- |
| `usuarios_admin` | `username` (normalizado) | `username`, `nome`, `password_hash` (`pbkdf2_sha256`), `ativo`, `criado_em`, `atualizado_em`, `ultimo_login` |
| `animais` | Auto ID | `nome`, `historia`, `foto_antes_url`, `foto_depois_url`, `status_adocao` (`Disponível`, `Em Tratamento`, `Adotado`), `criado_em`, `atualizado_em` |
| `patrocinadores` | Auto ID | `nome`, `link_externo`, `logotipo_url`, `ativo`, `criado_em`, `atualizado_em` |
| `adocoes` | Auto ID | `animal_id`, `animal_nome`, `nome_interessado`, `telefone`, `mensagem`, `data_solicitacao`, `status` (`Não visto`, `Em contato`, `Adotado`) |
| `voluntarios` | Auto ID | `nome`, `telefone`, `area_interesse`, `mensagem`, `data_cadastro`, `status` (`Não visto`, `Em contato`, `Ativo`) |
| `configuracoes` | `institucional` | `hero_titulo`, `hero_subtitulo`, `sobre_titulo`, `sobre_texto_1`, `sobre_texto_2`, `chave_pix`, `instagram_usuario`, `instagram_link`, `whatsapp_numero`, `whatsapp_link` |

---

## 4. Rotas da Aplicação (`core/urls.py`)

- **Público:**
  - `GET / POST /` → `core:home` (site institucional + submissão de adoção e voluntariado)
- **Autenticação Painel:**
  - `GET / POST /painel/login/` → `core:painel_login`
  - `GET /painel/logout/` → `core:painel_logout`
- **Painel Administrativo (todas protegidas por `@admin_required`):**
  - `/painel/` → `core:painel_dashboard`
  - `/painel/animais/`, `/novo/`, `/<id>/editar/`, `/<id>/excluir/`
  - `/painel/patrocinadores/`, `/novo/`, `/<id>/editar/`, `/<id>/excluir/`
  - `/painel/adocoes/`, `/<id>/status/`, `/<id>/excluir/`
  - `/painel/voluntarios/`, `/<id>/status/`, `/<id>/excluir/`
  - `/painel/administradores/`, `/alterar-senha/`, `/<username>/excluir/`
  - `/painel/configuracoes/` → `core:painel_configuracoes`

---

## 5. Segurança Implementada

- **Anti-Bot (Adoção & Voluntariado):** Campo honeypot invisível (`website_url`) com descarte silencioso + Rate Limiting de 30s por sessão e por IP (`LocMemCache`).
- **Anti Brute-Force (Login):** Bloqueio de 5 minutos após 5 tentativas inválidas por sessão e IP.
- **Autenticação & Cookies:** Cookies assinados `HttpOnly`, `SameSite=Lax`, `Secure=True` em produção HTTPS, `cycle_key()` no login, validação de `next` para impedir Open Redirect.
- **CSRF & Verbos HTTP:** Todas as mutações e exclusões exigem `POST` + token CSRF; `CSRF_TRUSTED_ORIGINS` inclui `https://*.vercel.app`.
- **Sanitização:** Validação de IDs de documentos (`is_valid_doc_id`), limites de caracteres em todos os formulários, normalização de telefones para `wa.me` (`format_whatsapp_digits`), uploads restritos a imagens ≤ 5MB com UUIDv4, e `rel="noopener noreferrer"` em todos os links externos.

---

## 6. Variáveis de Ambiente para Deploy na Vercel

| Variável | Obrigatória na Vercel | Descrição |
| :--- | :---: | :--- |
| `FIREBASE_CREDENTIALS_JSON` | **Sim** | Conteúdo JSON do `firebase_credentials.json` (ou versão Base64) |
| `SECRET_KEY` | **Sim (recomendado)** | Chave secreta longa e fixa do Django (mantém sessões válidas entre cold starts) |
| `CLOUDINARY_CLOUD_NAME` | **Sim** | Cloud Name do Cloudinary |
| `CLOUDINARY_API_KEY` | **Sim** | API Key do Cloudinary |
| `CLOUDINARY_API_SECRET` | **Sim** | API Secret do Cloudinary |
| `ADMIN_DEFAULT_USER` / `ADMIN_DEFAULT_PASSWORD` | Opcional | Cria admin automaticamente caso `usuarios_admin` esteja vazia |
| `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` | Opcional | Extras se usar domínio próprio além de `.vercel.app` |
