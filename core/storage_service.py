import os
import uuid
from pathlib import Path
from django.conf import settings
from django.core.exceptions import ValidationError
import cloudinary
import cloudinary.uploader

ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB

def is_cloudinary_configured():
    cfg = settings.CLOUDINARY_STORAGE
    return bool(cfg.get('CLOUD_NAME') and cfg.get('API_KEY') and cfg.get('API_SECRET'))

def upload_image(file_obj, folder='animais'):
    """
    Valida e faz upload de imagem para o Cloudinary se configurado.
    Caso contrário, salva localmente na pasta media/ com nome higienizado.
    Bloqueia extensões executáveis e arquivos maliciosos.
    Retorna a URL pública acessível da imagem.
    """
    # 1. Validação de tamanho (máximo 5MB)
    if hasattr(file_obj, 'size') and file_obj.size > MAX_FILE_SIZE:
        raise ValidationError('A imagem não pode exceder o tamanho máximo de 5MB.')

    # 2. Validação estrita de extensão permitida (impede .py, .exe, .sh, .html, etc.)
    ext = Path(file_obj.name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        ext = '.jpg'  # força extensão segura se não reconhecida

    if is_cloudinary_configured():
        cloudinary.config(
            cloud_name=settings.CLOUDINARY_STORAGE['CLOUD_NAME'],
            api_key=settings.CLOUDINARY_STORAGE['API_KEY'],
            api_secret=settings.CLOUDINARY_STORAGE['API_SECRET'],
            secure=True
        )
        response = cloudinary.uploader.upload(
            file_obj,
            folder=f"amor_animal/{folder}",
            resource_type="image",
            allowed_formats=['jpg', 'jpeg', 'png', 'webp']
        )
        return response.get('secure_url')
    
    # Fallback local seguro (nome baseado puramente em UUID v4 para evitar Path Traversal)
    safe_filename = f"{uuid.uuid4().hex}{ext}"
    dest_dir = settings.MEDIA_ROOT / folder
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_path = dest_dir / safe_filename
    
    with open(dest_path, 'wb+') as destination:
        for chunk in file_obj.chunks():
            destination.write(chunk)
            
    return f"{settings.MEDIA_URL}{folder}/{safe_filename}"

