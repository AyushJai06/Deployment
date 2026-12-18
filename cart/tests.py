from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from store.models import Category, Product


class CartTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='cartuser',
            password='strong-password-123',
        )
        self.category = Category.objects.create(name='Furniture')
        self.product = Product.objects.create(
            category=self.category,
            name='Lamp',
            description='Desk lamp',
            price=Decimal('499.00'),
            stock=2,
            available=True,
        )

    def test_cart_requires_login(self):
        cart_resp = self.client.get(reverse('cart_detail'))
        self.assertRedirects(cart_resp, f"{reverse('login')}?next={reverse('cart_detail')}")

        add_resp = self.client.post(reverse('add_to_cart', args=[self.product.id]))
        product_url = reverse('product_detail', args=[self.product.id])
        self.assertRedirects(
            add_resp,
            f"{reverse('login')}?next={product_url}",
            fetch_redirect_response=False,
        )

    def test_add_to_cart_requires_post(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('add_to_cart', args=[self.product.id]))
        self.assertEqual(response.status_code, 405)

    def test_add_to_cart_respects_stock_and_filters_unavailable(self):
        self.client.force_login(self.user)
        url = reverse('add_to_cart', args=[self.product.id])
        self.client.post(url)
        self.client.post(url)
        self.client.post(url)  # exceeds stock=2

        self.assertEqual(self.client.session['cart'][str(self.product.id)], 2)

        self.product.available = False
        self.product.save(update_fields=['available'])

        response = self.client.get(reverse('cart_detail'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['cart_items'], [])
