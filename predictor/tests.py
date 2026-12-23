from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase


class AdminLoginThemeTests(SimpleTestCase):
    def test_admin_login_uses_nexus_brand_and_theme(self):
        response = self.client.get("/admin/login/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "NEXUS")
        self.assertContains(response, "Administrator login")
        self.assertContains(response, 'href="/static/predictor/admin.css"')
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')

    def test_admin_login_keeps_csrf_protection(self):
        response = self.client.get("/admin/login/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="csrfmiddlewaretoken"')


class AdminDashboardThemeTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_superuser(
            username="roadguard-ui-test",
            email="roadguard-ui-test@localhost",
            password="test-only-password",
        )
        self.client.force_login(self.user)

    def test_authenticated_admin_sees_nexus_overview(self):
        response = self.client.get("/admin/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Operations overview")
        self.assertContains(response, "NOT CONNECTED")
        self.assertContains(response, "NOT TRAINED")
        self.assertContains(response, "UNKNOWN")
        self.assertContains(response, "Administration")
        self.assertContains(response, "predictor/admin.css")
