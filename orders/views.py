
from django.shortcuts import render, redirect, get_object_or_404
from django.http import Http404
from django.db import transaction
from decimal import Decimal

from .models import Order, OrderItem
from store.models import Product
from payment.views import create_checkout_session


def checkout(request):

    cart = request.session.get('cart', {})

    if not cart:
        return redirect('cart_detail')

    products = Product.objects.filter(
        id__in=cart.keys(),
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

                # Create order items
                for item in cart_items:

                    product = locked_products[
                        item['product'].id
                    ]

                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=item['quantity'],
                        price=product.price
                    )

                    # Reduce stock immediately for COD only
                    if payment_method == 'COD':

                        product.stock -= item['quantity']

                        product.save(
                            update_fields=['stock']
                        )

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
        'total': total
    })


def order_success(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id
    )

    allowed_orders = request.session.get('allowed_order_ids', [])
    if not (request.user.is_staff or order.id in allowed_orders):
        raise Http404("Order not found.")

    return render(request, 'orders/success.html', {
        'order': order
    })


ORDER_TIMELINE = ['Pending', 'Confirmed', 'Shipped', 'Delivered']


def track_order(request):
    order = None
    error = None
    order_id_input = ''
    email_input = ''
    allowed_orders = request.session.get('allowed_order_ids', [])

    if request.method == 'POST':
        order_id_input = request.POST.get('order_id', '').strip().lstrip('#')
        email_input = request.POST.get('email', '').strip()

        if not order_id_input.isdigit() or not email_input:
            error = 'Please enter a valid Order ID and the checkout email address.'
        else:
            order = (
                Order.objects.filter(id=int(order_id_input), email__iexact=email_input)
                .prefetch_related('items__product')
                .first()
            )
            if not order:
                error = 'No order found matching that Order ID and email.'
    else:
        raw_id = request.GET.get('order_id', '').strip().lstrip('#')
        if raw_id.isdigit():
            order_id_input = raw_id
            requested_id = int(raw_id)
            if request.user.is_staff or requested_id in allowed_orders:
                order = (
                    Order.objects.filter(id=requested_id)
                    .prefetch_related('items__product')
                    .first()
                )

    current_step_index = -1
    if order and order.status in ORDER_TIMELINE:
        current_step_index = ORDER_TIMELINE.index(order.status)

    return render(request, 'orders/track_order.html', {
        'order': order,
        'error': error,
        'order_id_input': order_id_input,
        'email_input': email_input,
        'timeline': ORDER_TIMELINE,
        'current_step_index': current_step_index,
        'recent_order_ids': list(reversed(allowed_orders)),
    })
