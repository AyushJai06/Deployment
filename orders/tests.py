from decimal import Decimal
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse
from accounts.models import UserProfile
from store.models import Category, Product
from .models import Order


class OrderCheckoutTests(TestCase):
    def setUp(self):
        cache.clear()
        self.buyer = User.objects.create_user(
            username='orderbuyer',
            password='pw-secret-123',
        )
        self.other_user = User.objects.create_user(
            username='otherbuyer',
            password='pw-secret-456',
        )
        self.category = Category.objects.create(name='Decor')
        self.product = Product.objects.create(
            category=self.category,
            name='Sofa',
            description='Comfy sofa',
            price=Decimal('12000.00'),
            stock=5,
            available=True,
        )

    def test_orders_require_login(self):
        checkout_resp = self.client.get(reverse('checkout'))
        self.assertRedirects(checkout_resp, f"{reverse('login')}?next={reverse('checkout')}")

        orders_resp = self.client.get(reverse('my_orders'))
        self.assertRedirects(orders_resp, f"{reverse('login')}?next={reverse('my_orders')}")

    def test_cod_checkout_deducts_stock_and_restricts_order_success(self):
        self.client.force_login(self.buyer)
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
        self.assertEqual(order.user, self.buyer)

        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)
        self.assertEqual(self.client.session.get('cart'), {})

        # Owner session can view success page
        ok_resp = self.client.get(reverse('order_success', args=[order.id]))
        self.assertEqual(ok_resp.status_code, 200)

        # Another authenticated user cannot view someone else's order_success
        other_client = Client()
        other_client.force_login(self.other_user)
        blocked_resp = other_client.get(reverse('order_success', args=[order.id]))
        self.assertEqual(blocked_resp.status_code, 404)

    def test_my_orders_shows_user_orders_and_email_lookup(self):
        user_order = Order.objects.create(
            user=self.buyer,
            customer_name='Buyer One',
            email='buyer@example.com',
            phone='9876543210',
            address='123 Main St',
            city='Mumbai',
            state='MH',
            pincode='400001',
            total_amount=Decimal('12000.00'),
            payment_method='COD',
            status='Shipped',
        )
        guest_order = Order.objects.create(
            customer_name='Guest Two',
            email='guest@example.com',
            phone='9876543211',
            address='456 Side St',
            city='Pune',
            state='MH',
            pincode='411001',
            total_amount=Decimal('500.00'),
            payment_method='COD',
            status='Confirmed',
        )

        # Logged-in user automatically sees their own orders and status
        self.client.force_login(self.buyer)
        resp = self.client.get(reverse('my_orders'))
        self.assertEqual(resp.status_code, 200)
        cards = resp.context['order_cards']
        self.assertEqual([c['order'] for c in cards], [user_order])
        self.assertEqual(cards[0]['step_index'], 2)

        # Another logged-in user does not see buyer's order, rejects wrong email, unlocks matching email
        other_client = Client()
        other_client.force_login(self.other_user)
        wrong_resp = other_client.post(
            reverse('my_orders'),
            {'order_id': str(guest_order.id), 'email': 'wrong@example.com'},
        )
        self.assertEqual(wrong_resp.status_code, 200)
        self.assertEqual(wrong_resp.context['order_cards'], [])
        self.assertIsNotNone(wrong_resp.context['error'])

        ok_resp = other_client.post(
            reverse('my_orders'),
            {'order_id': str(guest_order.id), 'email': 'GUEST@example.com'},
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertEqual(
            [c['order'] for c in ok_resp.context['order_cards']],
            [guest_order],
        )
        self.assertEqual(ok_resp.context['order_cards'][0]['step_index'], 1)

        # Legacy /orders/track/ redirects to /orders/my-orders/
        redirect_resp = other_client.get(reverse('track_order'))
        self.assertRedirects(redirect_resp, reverse('my_orders'))

    def test_my_orders_lookup_rate_limit(self):
        cache.clear()
        order = Order.objects.create(
            customer_name='Guest',
            email='guest@example.com',
            phone='9876543211',
            address='456 Side St',
            city='Pune',
            state='MH',
            pincode='411001',
            total_amount=Decimal('500.00'),
            payment_method='COD',
        )
        client = Client()
        client.force_login(self.buyer)
        for _ in range(5):
            client.post(
                reverse('my_orders'),
                {'order_id': str(order.id), 'email': 'wrong@example.com'},
            )

        throttled = client.post(
            reverse('my_orders'),
            {'order_id': str(order.id), 'email': 'guest@example.com'},
        )
        self.assertEqual(throttled.status_code, 200)
        self.assertIn('Too many lookup attempts', throttled.context['error'])
        self.assertEqual(throttled.context['order_cards'], [])

    def test_checkout_prefills_saved_user_profile(self):
        self.buyer.email = 'saved@example.com'
        self.buyer.save(update_fields=['email'])
        UserProfile.objects.create(
            user=self.buyer,
            full_name='Saved Buyer',
            phone='9988776655',
            address='99 Residency Rd',
            city='Bengaluru',
            state='KA',
            pincode='560001',
        )

        self.client.force_login(self.buyer)
        session = self.client.session
        session['cart'] = {str(self.product.id): 1}
        session.save()

        resp = self.client.get(reverse('checkout'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.context['form_data']['name'], 'Saved Buyer')
        self.assertEqual(resp.context['form_data']['email'], 'saved@example.com')
        self.assertEqual(resp.context['form_data']['phone'], '9988776655')
        self.assertEqual(resp.context['form_data']['pincode'], '560001')
