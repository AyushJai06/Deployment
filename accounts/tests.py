from decimal import Decimal
import os
from unittest.mock import patch
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse
import config.urls as root_urls
from orders.models import Order
from .models import UserProfile


class AccountSecurityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='alice',
            password='strong-password-123',
        )

    def test_login_blocks_external_next_redirect(self):
        response = self.client.post(
            reverse('login') + '?next=https://evil.example.com/phish',
            {'username': 'alice', 'password': 'strong-password-123'},
        )
        self.assertRedirects(response, reverse('home'), fetch_redirect_response=False)

    def test_login_allows_local_next_redirect(self):
        response = self.client.post(
            reverse('login') + '?next=/cart/',
            {'username': 'alice', 'password': 'strong-password-123'},
        )
        self.assertRedirects(response, '/cart/', fetch_redirect_response=False)

    def test_brute_force_login_triggers_axes_lockout(self):
        login_url = reverse('login')
        for _ in range(5):
            self.client.post(
                login_url,
                {'username': 'alice', 'password': 'wrong-password'},
            )

        locked_resp = self.client.post(
            login_url,
            {'username': 'alice', 'password': 'strong-password-123'},
        )
        self.assertEqual(locked_resp.status_code, 429)

    def test_profile_displays_orders_and_updates_personal_details(self):
        self.client.force_login(self.user)
        order = Order.objects.create(
            user=self.user,
            customer_name='Alice',
            email='alice@example.com',
            phone='9876543210',
            address='221B Baker St',
            city='Mumbai',
            state='MH',
            pincode='400001',
            total_amount=Decimal('1499.00'),
            payment_method='COD',
            status='Confirmed',
        )

        # Update personal details
        post_resp = self.client.post(
            reverse('profile'),
            {
                'full_name': 'Alice Verma',
                'email': 'alice@example.com',
                'phone': '9876543210',
                'address': '42 Park Avenue',
                'city': 'Pune',
                'state': 'Maharashtra',
                'pincode': '411001',
            },
        )
        self.assertRedirects(post_resp, reverse('profile'))

        self.user.refresh_from_db()
        profile = UserProfile.objects.get(user=self.user)
        self.assertEqual(self.user.email, 'alice@example.com')
        self.assertEqual(profile.full_name, 'Alice Verma')
        self.assertEqual(profile.phone, '9876543210')
        self.assertEqual(profile.address, '42 Park Avenue')
        self.assertEqual(profile.city, 'Pune')
        self.assertEqual(profile.state, 'Maharashtra')
        self.assertEqual(profile.pincode, '411001')

        get_resp = self.client.get(reverse('profile'))
        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(get_resp.context['orders_count'], 1)
        self.assertEqual(get_resp.context['total_spent'], Decimal('1499.00'))
        self.assertContains(get_resp, f'Order #{order.id}')
        self.assertContains(get_resp, '42 Park Avenue')

    def test_profile_rejects_invalid_phone_or_pincode(self):
        self.client.force_login(self.user)
        resp = self.client.post(
            reverse('profile'),
            {
                'full_name': 'Alice',
                'email': 'alice@example.com',
                'phone': 'abc',
                'address': 'Street 1',
                'city': 'Pune',
                'state': 'MH',
                'pincode': '12',
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context['form'].errors)
        self.assertIn('phone', resp.context['form'].errors)
        self.assertIn('pincode', resp.context['form'].errors)

    def test_register_creates_user_and_logs_in(self):
        response = self.client.post(
            reverse('register'),
            {
                'username': 'newshopper',
                'password1': 'UniqueStrongPassword!99',
                'password2': 'UniqueStrongPassword!99',
            },
        )
        self.assertRedirects(response, reverse('home'))
        created = User.objects.get(username='newshopper')
        self.assertTrue(UserProfile.objects.filter(user=created).exists())
        self.assertEqual(int(self.client.session['_auth_user_id']), created.id)

    @override_settings(DEBUG=False)
    @patch.dict(os.environ, {'ENABLE_ADMIN': ''}, clear=False)
    def test_admin_disabled_in_production_by_default(self):
        patterns = root_urls.build_urlpatterns()
        routes = [str(p.pattern) for p in patterns]
        self.assertNotIn('admin/', routes)
