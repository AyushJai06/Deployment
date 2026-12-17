
from django.contrib import admin
from .models import Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'customer_name',
        'total_amount',
        'payment_method',
        'status',
        'created_at'
    )

    list_filter = ('status', 'payment_method')

    search_fields = ('customer_name', 'phone', 'email')

    inlines = [OrderItemInline]
