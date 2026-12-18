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
        self.assertIn('ETag', response)
        self.assertEqual(
            response['Content-Security-Policy'],
            "default-src 'none'; sandbox",
        )
        self.assertEqual(response['X-Content-Type-Options'], 'nosniff')

        cached_resp = self.client.get(
            product.image.url,
            HTTP_IF_NONE_MATCH=response['ETag'],
        )
        self.assertEqual(cached_resp.status_code, 304)

    @override_settings(DEBUG=False)
    def test_admin_static_css_served_by_whitenoise(self):
        response = self.client.get('/static/admin/css/base.css')
        self.assertEqual(response.status_code, 200)

    @override_settings(DEBUG=False)
    def test_theme_assets_served_and_toggle_rendered(self):
        css_resp = self.client.get('/static/css/theme.css')
        js_resp = self.client.get('/static/js/theme.js')
        slider_resp = self.client.get('/static/js/slider.js')
        home_resp = self.client.get('/')
        self.assertEqual(css_resp.status_code, 200)
        self.assertEqual(js_resp.status_code, 200)
        self.assertEqual(slider_resp.status_code, 200)
        self.assertEqual(home_resp.status_code, 200)
        self.assertContains(home_resp, 'id="theme-toggle"')
        self.assertIn('Content-Security-Policy-Report-Only', home_resp)


class StoreSearchAndCategoryFilterTests(TestCase):
    def setUp(self):
        self.furniture = Category.objects.create(name='Furniture')
        self.lighting = Category.objects.create(name='Lighting')
        self.sofa = Product.objects.create(
            category=self.furniture,
            name='Velvet Sofa',
            description='Comfortable living room seating',
            price=Decimal('15000.00'),
            stock=2,
            available=True,
        )
        self.lamp = Product.objects.create(
            category=self.lighting,
            name='Desk Lamp',
            description='LED study light',
            price=Decimal('799.00'),
            stock=5,
            available=True,
        )

    def test_filter_by_category(self):
        response = self.client.get(f'/?category={self.lighting.id}')
        self.assertEqual(response.status_code, 200)
        products = list(response.context['products'])
        self.assertEqual(products, [self.lamp])

    def test_search_by_keyword_and_category_name(self):
        response = self.client.get('/?q=Furniture')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['products']), [self.sofa])

    def test_invalid_category_param_handled_safely(self):
        response = self.client.get('/?category=abc')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.context['products']), {self.sofa, self.lamp})

    def test_product_list_page_supports_sorting(self):
        response = self.client.get('/products/?sort=price_asc')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['products']), [self.lamp, self.sofa])
