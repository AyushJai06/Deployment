
import stripe
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from orders.models import Order
from store.models import Product
from .models import Payment



@login_required
@require_POST
def create_checkout_session(request):

    order_id = request.session.get('pending_order_id')

    if not order_id:
        return HttpResponse("No pending order found.", status=400)

    try:
        order = Order.objects.get(id=order_id)

        allowed_orders = request.session.get('allowed_order_ids', [])
        is_owner = request.user.is_authenticated and order.user_id == request.user.id
        if not (is_owner or order.id in allowed_orders):
            return HttpResponse("Unauthorized.", status=403)

        if (
            order.payment_method != 'Online'
            or order.status != 'Pending'
            or order.payments.filter(status='Success').exists()
        ):
            return HttpResponse("Order is not eligible for online payment.", status=400)

        stripe.api_key = settings.STRIPE_SECRET_KEY

        if not stripe.api_key:
            return HttpResponse("Stripe secret key is missing.", status=500)

        amount_in_paise = int(order.total_amount * 100)

        checkout_session = stripe.checkout.Session.create(
            line_items=[{
                'price_data': {
                    'currency': 'inr',
                    'product_data': {
                        'name': f'OnStore Order #{order.id}',
                    },
                    'unit_amount': amount_in_paise,
                },
                'quantity': 1,
            }],
            mode='payment',
            success_url=request.build_absolute_uri(
                '/payment/success/'
            ) + '?session_id={CHECKOUT_SESSION_ID}',
            cancel_url=request.build_absolute_uri(
                '/payment/cancel/'
            ),
            metadata={'order_id': str(order.id)},
        )

        Payment.objects.create(
            order=order,
            stripe_session_id=checkout_session.id,
            amount=order.total_amount,
            currency='inr',
            status='Pending',
        )

        return redirect(checkout_session.url)

    except stripe.StripeError as exc:
        print("STRIPE ERROR:", str(exc))
        print("ERROR TYPE:", type(exc).__name__)

        return HttpResponse(
            "Stripe payment error. Check Django terminal.",
            status=400
        )

    except Order.DoesNotExist:
        return HttpResponse("Order not found.", status=404)


   


@csrf_exempt
@require_POST
def stripe_webhook(request):

    payload = request.body
    signature = request.META.get('HTTP_STRIPE_SIGNATURE')

    if not settings.STRIPE_WEBHOOK_SECRET:
        return HttpResponse(status=500)

    try:
        event = stripe.Webhook.construct_event(
            payload,
            signature,
            settings.STRIPE_WEBHOOK_SECRET
        )
    except (ValueError, stripe.SignatureVerificationError):
        return HttpResponse(status=400)

    if event['type'] == 'checkout.session.completed':

        session = event['data']['object']

        if session.get('payment_status') == 'paid':

            try:
                with transaction.atomic():

                    payment = Payment.objects.select_for_update().get(
                        stripe_session_id=session['id']
                    )

                    if payment.status != 'Success':

                        order = Order.objects.get(id=payment.order_id)

                        items_by_product = {
                            item.product_id: item
                            for item in order.items.all()
                        }
                        products = Product.objects.select_for_update().filter(
                            id__in=items_by_product.keys()
                        )

                        updated_products = []
                        for product in products:
                            order_item = items_by_product[product.id]
                            if product.stock < order_item.quantity:
                                raise ValueError(
                                    f"Insufficient stock for {product.name}"
                                )
                            product.stock -= order_item.quantity
                            updated_products.append(product)

                        if updated_products:
                            Product.objects.bulk_update(updated_products, ['stock'])

                        payment.status = 'Success'
                        payment.stripe_payment_intent_id = (
                            session.get('payment_intent') or ''
                        )
                        payment.save()

                        request_order = order
                        request_order.status = 'Confirmed'
                        request_order.save(update_fields=['status'])

            except Payment.DoesNotExist:
                return HttpResponse(status=404)

            except Order.DoesNotExist:
                return HttpResponse(status=404)

            except ValueError:
                return HttpResponse(status=409)

    return HttpResponse(status=200)


@login_required
def payment_success(request):
    request.session['cart'] = {}
    request.session.pop('pending_order_id', None)
    request.session.modified = True

    session_id = request.GET.get('session_id')
    payment = None
    order = None
    if session_id:
        candidate = Payment.objects.filter(
            stripe_session_id=session_id
        ).select_related('order').first()
        allowed_orders = request.session.get('allowed_order_ids', [])
        if candidate and (
            candidate.order_id in allowed_orders
            or (request.user.is_authenticated and candidate.order.user_id == request.user.id)
            or request.user.is_staff
        ):
            payment = candidate
            order = candidate.order

    return render(request, 'payment/success.html', {
        'order': order,
        'payment': payment,
    })


@login_required
def payment_cancel(request):
    return render(request, 'payment/cancel.html')
