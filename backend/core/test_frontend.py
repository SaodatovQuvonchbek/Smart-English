from django.test import SimpleTestCase, override_settings

@override_settings(DEBUG=True)
class SameOriginFrontendTests(SimpleTestCase):
    def test_debug_server_serves_the_pwa_and_api_client_on_same_origin(self):
        page=self.client.get('/',HTTP_HOST='localhost')
        self.assertEqual(page.status_code,200)
        self.assertContains(page,'api-client.js')
        client=self.client.get('/api-client.js',HTTP_HOST='localhost')
        self.assertEqual(client.status_code,200)
        self.assertContains(client,'/auth/token/')
