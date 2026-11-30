from django import forms

class LoginForm(forms.Form):
    username = forms.CharField(
        label='Usuário',
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': 'Digite seu usuário',
            'required': True
        })
    )
    password = forms.CharField(
        label='Senha',
        widget=forms.PasswordInput(attrs={
            'class': 'form-control form-control-lg',
            'placeholder': 'Digite sua senha',
            'required': True
        })
    )

class AnimalForm(forms.Form):
    STATUS_CHOICES = [
        ('Disponível', 'Disponível para Adoção'),
        ('Em Tratamento', 'Em Tratamento / Recuperação'),
        ('Adotado', 'Adotado (Final Feliz)'),
    ]

    nome = forms.CharField(
        label='Nome do Animal',
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ex: Negão, Vitória, Pretinha...',
            'required': True
        })
    )
    historia = forms.CharField(
        label='História / Descrição do Resgate',
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Conte um pouco sobre como ele foi resgatado e a evolução dele...'
        })
    )
    status_adocao = forms.ChoiceField(
        label='Status Atual',
        choices=STATUS_CHOICES,
        initial='Disponível',
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    foto_antes = forms.ImageField(
        label='Foto do Antes (Resgate)',
        required=False,
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'})
    )
    foto_depois = forms.ImageField(
        label='Foto do Depois (Transformação)',
        required=False,
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'})
    )

class PatrocinadorForm(forms.Form):
    nome = forms.CharField(
        label='Nome da Empresa / Parceiro',
        max_length=150,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ex: MedPort, PetMarket...',
            'required': True
        })
    )
    link_externo = forms.URLField(
        label='Link do Instagram ou Site',
        required=False,
        widget=forms.URLInput(attrs={
            'class': 'form-control',
            'placeholder': 'https://www.instagram.com/empresa'
        })
    )
    logotipo = forms.ImageField(
        label='Logotipo da Empresa',
        required=False,
        widget=forms.FileInput(attrs={'class': 'form-control', 'accept': 'image/*'})
    )
    ativo = forms.BooleanField(
        label='Exibir no site?',
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'})
    )

class ConfiguracaoForm(forms.Form):
    hero_titulo = forms.CharField(
        label='Título Principal (Hero)',
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'required': True})
    )
    hero_subtitulo = forms.CharField(
        label='Frase de Impacto (Subtítulo)',
        max_length=255,
        widget=forms.TextInput(attrs={'class': 'form-control', 'required': True})
    )
    sobre_titulo = forms.CharField(
        label='Título da Seção Sobre',
        max_length=150,
        widget=forms.TextInput(attrs={'class': 'form-control', 'required': True})
    )
    sobre_texto_1 = forms.CharField(
        label='Texto Sobre (Primeiro Parágrafo)',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'required': True})
    )
    sobre_texto_2 = forms.CharField(
        label='Texto Sobre (Segundo Parágrafo)',
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'required': True})
    )
    chave_pix = forms.CharField(
        label='Chave PIX para Doações',
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'required': True})
    )
    instagram_usuario = forms.CharField(
        label='Nome do Usuário no Instagram (Ex: @amoranimal.cuiaba)',
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control', 'required': True})
    )
    instagram_link = forms.URLField(
        label='Link Completo do Instagram',
        widget=forms.URLInput(attrs={'class': 'form-control', 'required': True})
    )
    whatsapp_numero = forms.CharField(
        label='Número do WhatsApp exibido (Ex: (65) 9 8119-3351)',
        max_length=50,
        widget=forms.TextInput(attrs={'class': 'form-control', 'required': True})
    )
    whatsapp_link = forms.URLField(
        label='Link direto da conversa no WhatsApp (wa.me)',
        widget=forms.URLInput(attrs={'class': 'form-control', 'required': True})
    )

class SolicitacaoAdocaoForm(forms.Form):
    animal_id = forms.CharField(max_length=100, widget=forms.HiddenInput())
    animal_nome = forms.CharField(max_length=100, widget=forms.HiddenInput())
    nome_interessado = forms.CharField(
        label='Seu Nome Completo',
        max_length=120,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Digite seu nome completo',
            'required': True
        })
    )
    telefone = forms.CharField(
        label='Seu WhatsApp (com DDD)',
        max_length=30,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ex: (65) 99999-9999',
            'required': True
        })
    )
    mensagem = forms.CharField(
        label='Mensagem ou motivo do interesse (opcional)',
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Conte se já tem outros animais, onde mora...'
        })
    )
    # Campo Honeypot Anti-Bot (invisível para humanos, preenchido apenas por bots)
    website_url = forms.CharField(required=False, widget=forms.HiddenInput())

class SolicitacaoVoluntarioForm(forms.Form):
    AREAS_CHOICES = [
        ('Eventos e Feiras de Adoção', 'Eventos e Feiras de Adoção'),
        ('Resgate e Transporte', 'Resgate e Transporte'),
        ('Lar Temporário', 'Lar Temporário'),
        ('Divulgação e Redes Sociais', 'Divulgação e Redes Sociais'),
        ('Apoio Geral e Doações', 'Apoio Geral e Doações'),
    ]

    nome_voluntario = forms.CharField(
        label='Seu Nome Completo',
        max_length=120,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Digite seu nome completo',
            'required': True
        })
    )
    telefone = forms.CharField(
        label='Seu WhatsApp (com DDD)',
        max_length=30,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ex: (65) 99999-9999',
            'required': True
        })
    )
    area_interesse = forms.ChoiceField(
        label='Como gostaria de colaborar?',
        choices=AREAS_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    mensagem = forms.CharField(
        label='Conte um pouco sobre sua disponibilidade (opcional)',
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Ex: Tenho finais de semana livres, tenho carro...'
        })
    )
    # Campo Honeypot Anti-Bot
    website_url = forms.CharField(required=False, widget=forms.HiddenInput())


class AdminCreateForm(forms.Form):
    username = forms.CharField(
        label='Usuário de Acesso',
        min_length=3,
        max_length=50,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ex: maria.ong',
            'required': True,
        })
    )
    nome = forms.CharField(
        label='Nome de Exibição',
        max_length=80,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Ex: Maria Silva',
        })
    )
    password = forms.CharField(
        label='Senha',
        min_length=6,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Mínimo 6 caracteres',
            'required': True,
        })
    )
    confirm_password = forms.CharField(
        label='Confirmar Senha',
        min_length=6,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Repita a senha',
            'required': True,
        })
    )

    def clean(self):
        cleaned = super().clean()
        pw = cleaned.get('password')
        cpw = cleaned.get('confirm_password')
        if pw and cpw and pw != cpw:
            self.add_error('confirm_password', 'As senhas não conferem.')
        return cleaned


class AlterarSenhaForm(forms.Form):
    senha_atual = forms.CharField(
        label='Senha Atual',
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Digite sua senha atual',
            'required': True,
        })
    )
    nova_senha = forms.CharField(
        label='Nova Senha',
        min_length=6,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Mínimo 6 caracteres',
            'required': True,
        })
    )
    confirmar_nova_senha = forms.CharField(
        label='Confirmar Nova Senha',
        min_length=6,
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Repita a nova senha',
            'required': True,
        })
    )

    def clean(self):
        cleaned = super().clean()
        pw = cleaned.get('nova_senha')
        cpw = cleaned.get('confirmar_nova_senha')
        if pw and cpw and pw != cpw:
            self.add_error('confirmar_nova_senha', 'A confirmação da nova senha não confere.')
        return cleaned



