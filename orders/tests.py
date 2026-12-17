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
