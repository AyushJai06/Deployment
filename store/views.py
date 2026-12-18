
import mimetypes
from pathlib import Path
from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import render, get_object_or_404
from .models import MediaFile, Product


def home(request):
    products = Product.objects.filter(
        available=True
    ).order_by('-created_at')

    return render(request, 'home.html', {
        'products': products
    })


def product_detail(request, product_id):
    product = get_object_or_404(
        Product,
        id=product_id,
        available=True
    )

    return render(request, 'product_detail.html', {
        'product': product
    })


def serve_media(request, path):
    normalized = path.replace('\\', '/').lstrip('/')
    media = MediaFile.objects.filter(name=normalized).first()
    if media is not None:
        response = HttpResponse(bytes(media.data), content_type=media.content_type)
        response['Cache-Control'] = 'public, max-age=86400'
        return response

    media_root = Path(settings.MEDIA_ROOT).resolve()
    candidate = (media_root / normalized).resolve()
    if media_root in candidate.parents and candidate.is_file():
        content_type = mimetypes.guess_type(str(candidate))[0] or 'application/octet-stream'
        response = HttpResponse(candidate.read_bytes(), content_type=content_type)
        response['Cache-Control'] = 'public, max-age=86400'
        return response

    raise Http404("Media file not found.")
