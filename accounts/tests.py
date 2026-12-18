from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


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
