import getpass
from django.core.management.base import BaseCommand, CommandError
from core import firebase_service


class Command(BaseCommand):
    help = 'Cria ou atualiza um usuário administrador diretamente no Firebase Firestore (usuarios_admin).'

    def add_arguments(self, parser):
        parser.add_argument('--username', type=str, help='Nome de usuário (ex: admin)')
        parser.add_argument('--password', type=str, help='Senha do administrador')
        parser.add_argument('--nome', type=str, default='', help='Nome de exibição opcional')

    def handle(self, *args, **options):
        username = options.get('username')
        password = options.get('password')
        nome = options.get('nome') or ''

        if not username:
            username = input('Usuário administrador (ex: admin): ').strip()

        clean_user = firebase_service.normalize_username(username)
        if not clean_user:
            raise CommandError('Usuário inválido. Use 3 a 50 caracteres (letras, números, ".", "_" ou "-").')

        if not nome and not options.get('username'):
            nome = input(f'Nome de exibição [{clean_user.capitalize()}]: ').strip()

        if not password:
            password = getpass.getpass('Senha: ')
            confirm = getpass.getpass('Confirme a senha: ')
            if password != confirm:
                raise CommandError('As senhas não conferem.')

        if len(password) < 6:
            raise CommandError('A senha deve ter pelo menos 6 caracteres.')

        result = firebase_service.create_or_update_admin_user(
            username=clean_user,
            password=password,
            nome=nome or clean_user.capitalize(),
            ativo=True,
        )
        self.stdout.write(
            self.style.SUCCESS(
                f'Administrador "{result["username"]}" salvo com sucesso no Firebase Firestore!'
            )
        )
