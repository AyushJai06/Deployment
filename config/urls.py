from django.contrib import admin
from django.urls import path, include
from store.views import serve_media

urlpatterns = [
    path('admin/', admin.site.urls),

    path('', include('store.urls')),
    path('accounts/', include('accounts.urls')),
    path('cart/', include('cart.urls')),
    path('orders/', include('orders.urls')),
    path('payment/', include('payment.urls')),
    path('media/<path:path>', serve_media, name='serve_media'),
]