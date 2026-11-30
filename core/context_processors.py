def painel_context(request):
    """Expõe dados leves da sessão do administrador para os templates do painel."""
    return {
        'admin_username': request.session.get('admin_username'),
        'admin_nome': request.session.get('admin_nome') or request.session.get('admin_username'),
    }
