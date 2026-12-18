
import mimetypes
from pathlib import Path
from django.conf import settings
from django.db.models import Q
from django.http import Http404, HttpResponse
from django.shortcuts import render, get_object_or_404
from .models import Category, MediaFile, Product


SORT_OPTIONS = {
    'newest': '-created_at',
    'price_asc': 'price',
    'price_desc': '-price',
    'name': 'name',
}


def _get_filtered_products(request):
    categories = Category.objects.order_by('name')
    selected_category = request.GET.get('category', '').strip()
    search_query = request.GET.get('q', '').strip()
    sort = request.GET.get('sort', 'newest').strip()
    if sort not in SORT_OPTIONS:
        sort = 'newest'

    products = Product.objects.filter(
        available=True
    ).select_related('category').order_by(SORT_OPTIONS[sort])

    selected_category_id = None
    if selected_category.isdigit():
        selected_category_id = int(selected_category)
        products = products.filter(category_id=selected_category_id)

    if search_query:
        products = products.filter(
            Q(name__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(category__name__icontains=search_query)
        )

    return {
        'products': products,
        'categories': categories,
        'selected_category': selected_category_id,
        'search_query': search_query,
        'sort': sort,
    }


def home(request):
    return render(request, 'home.html', _get_filtered_products(request))


def product_list(request):
    return render(request, 'store/product_list.html', _get_filtered_products(request))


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
