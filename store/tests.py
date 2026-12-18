from io import BytesIO
from decimal import Decimal
from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from .models import Category, MediaFile, Product


def make_test_png():
    buf = BytesIO()
    Image.new('RGB', (10, 10), color='blue').save(buf, format='PNG')
    return buf.getvalue()


class StoreMediaAndStaticTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Lighting')

    @override_settings(DEBUG=False)
    def test_product_image_upload_stored_in_db_and_served_in_prod(self):
        png_bytes = make_test_png()
        uploaded = SimpleUploadedFile(
            'test_lamp.png',
            png_bytes,
            content_type='image/png',
        )
        product = Product.objects.create(
            category=self.category,
            name='Studio Lamp',
            description='Warm desk lamp',
            price=Decimal('999.00'),
            image=uploaded,
            stock=3,
            available=True,
        )

        self.assertTrue(MediaFile.objects.filter(name=product.image.name).exists())
        self.assertTrue(product.image.url.startswith('/media/products/'))

        response = self.client.get(product.image.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'image/png')
        self.assertEqual(response.content, png_bytes)

    @override_settings(DEBUG=False)
    def test_admin_static_css_served_by_whitenoise(self):
        response = self.client.get('/static/admin/css/base.css')
        self.assertEqual(response.status_code, 200)
