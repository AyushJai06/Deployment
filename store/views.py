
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


def _media_response(data, content_type, etag):
    response = HttpResponse(data, content_type=content_type)
    response['ETag'] = etag
    response['Cache-Control'] = 'public, max-age=604800, stale-while-revalidate=86400'
    response['Content-Security-Policy'] = "default-src 'none'; sandbox"
    response['X-Content-Type-Options'] = 'nosniff'
    return response


def _not_modified_response(etag):
    response = HttpResponse(status=304)
    response['ETag'] = etag
    response['Cache-Control'] = 'public, max-age=604800, stale-while-revalidate=86400'
    return response


def serve_media(request, path):
    normalized = path.replace('\\', '/').lstrip('/')
    if_none_match = request.META.get('HTTP_IF_NONE_MATCH')

    meta = (
        MediaFile.objects.filter(name=normalized)
        .values('id', 'content_type', 'updated_at')
        .first()
    )
    if meta is not None:
        etag = f'"{meta["id"]}-{int(meta["updated_at"].timestamp())}"'
        if if_none_match == etag:
            return _not_modified_response(etag)
        data = (
            MediaFile.objects.filter(id=meta['id'])
            .values_list('data', flat=True)
            .first()
        )
        return _media_response(bytes(data), meta['content_type'], etag)

    media_root = Path(settings.MEDIA_ROOT).resolve()
    candidate = (media_root / normalized).resolve()
    if media_root in candidate.parents and candidate.is_file():
        stat = candidate.stat()
        etag = f'"fs-{stat.st_size}-{stat.st_mtime_ns}"'
        if if_none_match == etag:
            return _not_modified_response(etag)
        content_type = mimetypes.guess_type(str(candidate))[0] or 'application/octet-stream'
        return _media_response(candidate.read_bytes(), content_type, etag)

    raise Http404("Media file not found.")
