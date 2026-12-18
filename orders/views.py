
import time
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.shortcuts import render, redirect, get_object_or_404
from django.http import Http404
from django.db import transaction
from django.db.models import Q
from decimal import Decimal

from .models import Order, OrderItem
from accounts.models import UserProfile
from store.models import Product
from payment.views import create_checkout_session


@login_required
def checkout(request):

    cart = request.session.get('cart', {})

    if not cart:
        return redirect('cart_detail')

    cart_ids = [int(pid) for pid in cart.keys() if str(pid).isdigit()]
    if not cart_ids:
        return redirect('cart_detail')

    products = Product.objects.filter(
        id__in=cart_ids,
        available=True
    )

    cart_items = []
    total = Decimal('0.00')

    for product in products:

        quantity = int(cart.get(str(product.id), 0))

        if quantity <= 0:
            continue

        subtotal = product.price * quantity

        cart_items.append({
            'product': product,
            'quantity': quantity,
            'subtotal': subtotal
        })

        total += subtotal

    if not cart_items:
        return redirect('cart_detail')

    user_profile = UserProfile.objects.filter(user=request.user).first()
    initial_data = {
        'name': (user_profile.full_name if user_profile else '') or request.user.get_full_name() or '',
        'email': request.user.email or '',
        'phone': user_profile.phone if user_profile else '',
        'address': user_profile.address if user_profile else '',
        'city': user_profile.city if user_profile else '',
        'state': user_profile.state if user_profile else '',
        'pincode': user_profile.pincode if user_profile else '',
    }

    if request.method == 'POST':

        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        phone = request.POST.get('phone', '').strip()
        address = request.POST.get('address', '').strip()
        city = request.POST.get('city', '').strip()
        state = request.POST.get('state', '').strip()
        pincode = request.POST.get('pincode', '').strip()

        payment_method = request.POST.get(
            'payment_method', 'COD'
        )

        if payment_method not in ['COD', 'Online']:
            payment_method = 'COD'

        if not all([
            name, email, phone, address,
            city, state, pincode
        ]):
            return render(request, 'orders/checkout.html', {
                'cart_items': cart_items,
                'total': total,
                'error': 'Please fill in all fields.'
            })

        try:

            with transaction.atomic():

                product_ids = [
                    item['product'].id
                    for item in cart_items
                ]

                locked_products = {
                    p.id: p
                    for p in Product.objects.select_for_update().filter(
                        id__in=product_ids,
                        available=True
                    )
                }

                # Check product availability and stock
                for item in cart_items:

                    product = locked_products.get(
                        item['product'].id
                    )

                    if not product or product.stock < item['quantity']:
                        raise ValueError(
                            f"Insufficient stock for "
                            f"{item['product'].name}."
                        )

                # Create order
                order = Order.objects.create(
                    user=request.user if request.user.is_authenticated else None,
                    customer_name=name,
                    email=email,
                    phone=phone,
                    address=address,
                    city=city,
                    state=state,
                    pincode=pincode,
                    total_amount=total,
                    payment_method=payment_method
                )

                # Create order items and batch stock updates
                order_items = []
                updated_products = []
                for item in cart_items:
                    product = locked_products[item['product'].id]
                    order_items.append(
                        OrderItem(
                            order=order,
                            product=product,
                            quantity=item['quantity'],
                            price=product.price,
                        )
                    )
                    if payment_method == 'COD':
                        product.stock -= item['quantity']
                        updated_products.append(product)

                OrderItem.objects.bulk_create(order_items)
                if updated_products:
                    Product.objects.bulk_update(updated_products, ['stock'])

        except ValueError as error:

            return render(request, 'orders/checkout.html', {
                'cart_items': cart_items,
                'total': total,
                'error': str(error)
            })

        # Grant current session access to view this order's confirmation
        allowed_orders = request.session.get('allowed_order_ids', [])
        if order.id not in allowed_orders:
            allowed_orders.append(order.id)
            request.session['allowed_order_ids'] = allowed_orders
            request.session.modified = True

        # Online payment through Stripe
        if payment_method == 'Online':

            request.session['pending_order_id'] = order.id
            request.session.modified = True

            # Pass the original POST request to Stripe view
            return create_checkout_session(request)

        # Cash on Delivery
        request.session['cart'] = {}
        request.session.modified = True

        return redirect(
            'order_success',
            order_id=order.id
        )

    return render(request, 'orders/checkout.html', {
        'cart_items': cart_items,
        'total': total,
        'form_data': initial_data,
    })


@login_required
def order_success(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id
    )

    allowed_orders = request.session.get('allowed_order_ids', [])
    is_owner = request.user.is_authenticated and order.user_id == request.user.id
    if not (request.user.is_staff or is_owner or order.id in allowed_orders):
        raise Http404("Order not found.")

    return render(request, 'orders/success.html', {
        'order': order
    })


ORDER_TIMELINE = ['Pending', 'Confirmed', 'Shipped', 'Delivered']
LOOKUP_FAILURE_LIMIT = 5
LOOKUP_WINDOW_SECONDS = 600


def _client_ip(request):
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR', '')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', 'unknown')


def _lookup_rate_key(request):
    return f"order_lookup_failures:{_client_ip(request)}"


def _recent_failures(request):
    now = time.time()
    cutoff = now - LOOKUP_WINDOW_SECONDS
    session_failures = [
        ts for ts in request.session.get('order_lookup_failures', []) if ts > cutoff
    ]
    ip_failures = [
        ts for ts in cache.get(_lookup_rate_key(request), []) if ts > cutoff
    ]
    return max(len(session_failures), len(ip_failures)), session_failures, ip_failures


def _record_lookup_failure(request, session_failures, ip_failures):
    now = time.time()
    session_failures = session_failures + [now]
    ip_failures = ip_failures + [now]
    request.session['order_lookup_failures'] = session_failures
    request.session.modified = True
    cache.set(_lookup_rate_key(request), ip_failures, timeout=LOOKUP_WINDOW_SECONDS)


@login_required
def my_orders(request):
    error = None
    order_id_input = ''
    email_input = ''
    allowed_orders = list(request.session.get('allowed_order_ids', []))

    user_profile = UserProfile.objects.filter(user=request.user).first()
    initial_data = {
        'name': (user_profile.full_name if user_profile else '') or request.user.get_full_name() or '',
        'email': request.user.email or '',
        'phone': user_profile.phone if user_profile else '',
        'address': user_profile.address if user_profile else '',
        'city': user_profile.city if user_profile else '',
        'state': user_profile.state if user_profile else '',
        'pincode': user_profile.pincode if user_profile else '',
    }

    if request.method == 'POST':
        order_id_input = request.POST.get('order_id', '').strip().lstrip('#')
        email_input = request.POST.get('email', '').strip()

        failure_count, session_failures, ip_failures = _recent_failures(request)
        if failure_count >= LOOKUP_FAILURE_LIMIT:
            error = 'Too many lookup attempts. Please wait a few minutes and try again.'
        elif not order_id_input.isdigit() or not email_input:
            error = 'Please enter a valid Order ID and the checkout email address.'
        else:
            found_order = Order.objects.filter(
                id=int(order_id_input),
                email__iexact=email_input,
            ).first()
            if found_order:
                if found_order.id not in allowed_orders:
                    allowed_orders.append(found_order.id)
                    request.session['allowed_order_ids'] = allowed_orders
                request.session.pop('order_lookup_failures', None)
                request.session.modified = True
                cache.delete(_lookup_rate_key(request))
            else:
                _record_lookup_failure(request, session_failures, ip_failures)
                error = 'No order found matching that Order ID and email.'

    if not allowed_orders and not request.user.is_authenticated:
        orders = []
    else:
        query = Q(id__in=allowed_orders)
        if request.user.is_authenticated:
            query |= Q(user=request.user)

        orders = (
            Order.objects.filter(query)
            .prefetch_related('items__product')
            .order_by('-created_at')
            .distinct()
        )

    order_cards = [
        {
            'order': order,
            'step_index': ORDER_TIMELINE.index(order.status)
            if order.status in ORDER_TIMELINE
            else -1,
        }
        for order in orders
    ]

    return render(request, 'orders/my_orders.html', {
        'order_cards': order_cards,
        'error': error,
        'order_id_input': order_id_input,
        'email_input': email_input,
        'timeline': ORDER_TIMELINE,
    })


def track_order(request):
    return redirect('my_orders')
