from django.test import SimpleTestCase, override_settings

@override_settings(DEBUG=True)
class SameOriginFrontendTests(SimpleTestCase):
    def test_debug_server_serves_the_pwa_and_api_client_on_same_origin(self):
        page=self.client.get('/',HTTP_HOST='localhost')
        self.assertEqual(page.status_code,200)
        page_body=b''.join(page.streaming_content).decode('utf-8') if page.streaming else page.content.decode('utf-8')
        self.assertIn('api-client.js',page_body)
        self.assertIn('ux-refresh.css',page_body)
        client=self.client.get('/api-client.js',HTTP_HOST='localhost')
        self.assertEqual(client.status_code,200)
        self.assertContains(client,'/auth/token/')
        stylesheet=self.client.get('/ux-refresh.css',HTTP_HOST='localhost')
        self.assertEqual(stylesheet.status_code,200)
        self.assertContains(stylesheet,'skip-link')
