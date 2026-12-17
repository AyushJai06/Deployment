from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from store.models import Category, Product


class CartTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Furniture')
        self.product = Product.objects.create(
            category=self.category,
            name='Lamp',
            description='Desk lamp',
            price=Decimal('499.00'),
            stock=2,
            available=True,
        )

    def test_add_to_cart_requires_post(self):
        response = self.client.get(reverse('add_to_cart', args=[self.product.id]))
        self.assertEqual(response.status_code, 405)

    def test_add_to_cart_respects_stock_and_filters_unavailable(self):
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
