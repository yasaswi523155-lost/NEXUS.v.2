import unittest

from roadguard import create_app


class ApplicationFactoryTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "DATABASE_PATH": ":memory:",
                "SECRET_KEY": "test-key",
            }
        )
        self.client = self.app.test_client()

    def test_dashboard_renders_foundation_status(self):
        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"NOT CONNECTED", response.data)
        self.assertIn(b"EXPERIMENTAL RULES", response.data)
        self.assertIn(b"MODEL NOT CONFIGURED", response.data)
        self.assertIn(b'id="locate-laptop"', response.data)
        self.assertIn(b"LOCAL BROWSER LOCATION", response.data)
        self.assertIn(b"GPS NOT PROVIDED", response.data)

    def test_standalone_dashboard_serves_auto_risk_page(self):
        response = self.client.get("/nexus-dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "text/html")
        self.assertIn(b"NEXUS AI Assistant", response.data)
        self.assertIn(b"HIGH ACCIDENT RISK: TAKE ACTION", response.data)
        self.assertNotIn(b"Select a demo scenario", response.data)

    def test_health_checks_database_connection(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"status": "ok", "database": "connected"},
        )

    def test_all_frontend_pages_render_with_shared_navigation(self):
        paths = [
            "/",
            "/dashboard",
            "/live-monitoring",
            "/ai-modules",
            "/sensors",
            "/risk",
            "/driver-monitoring",
            "/people-animals",
            "/alerts",
            "/analytics",
            "/logs",
            "/login",
            "/gantry-sensing",
            "/vehicle-tracking",
            "/accident-detection",
            "/risk-prediction",
            "/privacy-telemetry",
            "/system-settings",
            "/hotspot-map",
            "/weather-monitoring",
        ]

        for path in paths:
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertIn(b"Main navigation", response.data)
                self.assertIn(b"OPERATOR VIEW", response.data)
                self.assertIn(b'id="risk-chatbot"', response.data)
                self.assertIn(b'id="theme-toggle"', response.data)

    def test_requested_modules_are_available_in_shared_navigation(self):
        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)
        for label in (
            "Gantry sensing",
            "Vehicle tracking",
            "Accident detection",
            "Risk analysis",
            "Driver monitoring",
            "Privacy &amp; telemetry",
            "Emergency alerts",
            "System settings",
        ):
            with self.subTest(label=label):
                self.assertIn(label.encode(), response.data)

    def test_navigation_marks_current_page(self):
        response = self.client.get("/risk-prediction")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'href="/risk-prediction" aria-current="page"', response.data)

    def test_tracking_page_does_not_fabricate_gps_markers(self):
        response = self.client.get("/vehicle-tracking")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"GPS NOT PROVIDED", response.data)
        self.assertIn(b"No markers or routes are fabricated", response.data)
        self.assertIn(b'id="locate-laptop"', response.data)
        self.assertIn(b"LOCAL BROWSER LOCATION", response.data)
        self.assertIn(b"This is separate from vehicle GPS", response.data)
        self.assertIn(b'id="laptop-map-marker"', response.data)
        self.assertIn(b"LAPTOP LOCATION \xc2\xb7 NOT A VEHICLE", response.data)

    def test_unknown_page_returns_404(self):
        response = self.client.get("/not-a-roadguard-page")

        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
