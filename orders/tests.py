from decimal import Decimal
from django.test import Client, TestCase
from django.urls import reverse
from store.models import Category, Product
from .models import Order


class OrderCheckoutTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Decor')
        self.product = Product.objects.create(
            category=self.category,
            name='Sofa',
            description='Comfy sofa',
            price=Decimal('12000.00'),
            stock=5,
            available=True,
        )

    def test_cod_checkout_deducts_stock_and_restricts_order_success(self):
        session = self.client.session
        session['cart'] = {str(self.product.id): 2}
        session.save()

        response = self.client.post(
            reverse('checkout'),
            {
                'name': 'Jane Doe',
                'email': 'jane@example.com',
                'phone': '9876543210',
                'address': '123 Main St',
                'city': 'Mumbai',
                'state': 'MH',
                'pincode': '400001',
                'payment_method': 'COD',
            },
        )

        order = Order.objects.get()
        self.assertRedirects(response, reverse('order_success', args=[order.id]))

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(self.client.session.get('cart'), {})

        # Owner session can view success page
        ok_resp = self.client.get(reverse('order_success', args=[order.id]))
        self.assertEqual(ok_resp.status_code, 200)

        # Separate unauthenticated session cannot enumerate order_success
        other_client = Client()
        blocked_resp = other_client.get(reverse('order_success', args=[order.id]))
        self.assertEqual(blocked_resp.status_code, 404)

    def test_track_order_requires_matching_email_or_session_ownership(self):
        order = Order.objects.create(
            customer_name='Jane Doe',
            email='jane@example.com',
            phone='9876543210',
            address='123 Main St',
            city='Mumbai',
            state='MH',
            pincode='400001',
            total_amount=Decimal('12000.00'),
            payment_method='COD',
            status='Shipped',
        )

        # Wrong email is rejected
        wrong_resp = self.client.post(
            reverse('track_order'),
            {'order_id': str(order.id), 'email': 'wrong@example.com'},
        )
        self.assertEqual(wrong_resp.status_code, 200)
        self.assertIsNone(wrong_resp.context['order'])
        self.assertIsNotNone(wrong_resp.context['error'])

        # Matching order ID + email succeeds
        ok_resp = self.client.post(
            reverse('track_order'),
            {'order_id': str(order.id), 'email': 'JANE@example.com'},
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(ok_resp.context['order'], order)
        self.assertEqual(ok_resp.context['current_step_index'], 2)

        # Separate session cannot bypass via GET ?order_id=...
        other_client = Client()
        get_blocked = other_client.get(reverse('track_order') + f'?order_id={order.id}')
        self.assertEqual(get_blocked.status_code, 200)
        self.assertIsNone(get_blocked.context['order'])
