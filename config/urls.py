import os
from django.conf import settings
from django.contrib import admin
from django.urls import path, include
from store.views import serve_media


def build_urlpatterns():
    patterns = [
        path('', include('store.urls')),
        path('accounts/', include('accounts.urls')),
        path('cart/', include('cart.urls')),
        path('orders/', include('orders.urls')),
        path('payment/', include('payment.urls')),
        path('media/<path:path>', serve_media, name='serve_media'),
    ]
    if settings.DEBUG or os.environ.get('ENABLE_ADMIN', '').lower() in ('true', '1', 'yes'):
        admin_path = os.environ.get('ADMIN_URL', 'admin').strip('/') or 'admin'
        patterns.insert(0, path(f'{admin_path}/', admin.site.urls))
    return patterns


urlpatterns = build_urlpatterns()