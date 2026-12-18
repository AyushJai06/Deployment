import os
from django.contrib import admin
from django.urls import path, include
from store.views import serve_media

admin_path = os.environ.get('ADMIN_URL', 'admin').strip('/') or 'admin'

urlpatterns = [
    path(f'{admin_path}/', admin.site.urls),

    path('', include('store.urls')),
    path('accounts/', include('accounts.urls')),
    path('cart/', include('cart.urls')),
    path('orders/', include('orders.urls')),
    path('payment/', include('payment.urls')),
    path('media/<path:path>', serve_media, name='serve_media'),
]