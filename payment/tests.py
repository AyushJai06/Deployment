from decimal import Decimal
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.urls import reverse
from orders.models import Order, OrderItem
from store.models import Category, Product
from .models import Payment


class PaymentTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Decor')
        self.product = Product.objects.create(
            category=self.category,
            name='Table',
            description='Wooden table',
            price=Decimal('3000.00'),
            stock=4,
            available=True,
        )
        self.order = Order.objects.create(
            customer_name='Jane Doe',
            email='jane@example.com',
            phone='9876543210',
            address='123 Main St',
            city='Mumbai',
            state='MH',
            pincode='400001',
            total_amount=Decimal('3000.00'),
            payment_method='Online',
        )
        OrderItem.objects.create(
            order=self.order,
            product=self.product,
            quantity=1,
            price=self.product.price,
        )
        self.payment = Payment.objects.create(
            order=self.order,
            stripe_session_id='cs_test_123',
            amount=Decimal('3000.00'),
        )

    def test_payment_success_clears_cart(self):
        session = self.client.session
        session['cart'] = {str(self.product.id): 1}
        session['pending_order_id'] = self.order.id
        session.save()

        response = self.client.get(reverse('payment_success') + '?session_id=cs_test_123')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session.get('cart'), {})
        self.assertNotIn('pending_order_id', self.client.session)

    @override_settings(STRIPE_WEBHOOK_SECRET=None)
    def test_webhook_returns_500_when_secret_missing(self):
        response = self.client.post(
            reverse('stripe_webhook'),
            data=b'{}',
            content_type='application/json',
        )
        self.assertEqual(response.status_code, 500)

    @override_settings(STRIPE_WEBHOOK_SECRET='whsec_test')
    @patch('payment.views.stripe.Webhook.construct_event')
    def test_webhook_confirms_order_and_deducts_stock(self, mock_construct):
        mock_construct.return_value = {
            'type': 'checkout.session.completed',
            'data': {
                'object': {
                    'id': 'cs_test_123',
                    'payment_status': 'paid',
                    'payment_intent': 'pi_test_456',
                }
            },
        }

        response = self.client.post(
            reverse('stripe_webhook'),
            data=b'{}',
            content_type='application/json',
            HTTP_STRIPE_SIGNATURE='sig_test',
        )
        self.assertEqual(response.status_code, 200)

        self.payment.refresh_from_db()
        self.order.refresh_from_db()
        self.product.refresh_from_db()

        self.assertEqual(self.payment.status, 'Success')
        self.assertEqual(self.payment.stripe_payment_intent_id, 'pi_test_456')
        self.assertEqual(self.order.status, 'Confirmed')
        self.assertEqual(self.product.stock, 3)
