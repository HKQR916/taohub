import unittest
from unittest.mock import Mock,patch
import logos

class LogosTests(unittest.TestCase):
    def test_opaque_reference_hides_upstream_query_and_rejects_credentials(self):
        ref=logos.reference('https://cdn.example/logo.png?private=example','a'*32,{'url':'http://tvh.local:9981'},b'secret')
        self.assertRegex(ref,r'^/channel-logo/[a-f0-9]{16}/[a-f0-9]{32}/[a-f0-9]{32}$')
        self.assertNotIn('private',ref)
        for url in ['file:///private/file','https://user:password@example/logo.png','http://example:22/logo.png','javascript:alert(1)']:
            self.assertIsNone(logos.reference(url,'a'*32,{'url':'http://tvh.local'},b'secret'))
    def test_private_dns_and_unknown_signature_never_connect(self):
        ref=logos.reference('http://example/logo.png','a'*32,{'url':'http://tvh.local'},b'secret')
        with patch.object(logos.socket,'getaddrinfo',return_value=[(2,1,6,'',('127.0.0.1',80))]),patch.object(logos.socket,'create_connection') as connect:
            with self.assertRaises(ValueError):logos.read(*ref.split('/')[2:])
            connect.assert_not_called()
        with self.assertRaises(FileNotFoundError):logos.read('0'*16,'a'*32,'0'*32)
    def test_public_image_uses_pinned_address_and_bounds_mime_and_size(self):
        ref=logos.reference('http://example/logo.png','b'*32,{'url':'http://tvh.local'},b'secret')
        response=Mock(status=200);response.getheader.return_value='image/png';response.read.return_value=b'png'
        connection=Mock();connection.getresponse.return_value=response
        with patch.object(logos.socket,'getaddrinfo',return_value=[(2,1,6,'',('93.184.216.34',80))]),patch.object(logos.socket,'create_connection') as connect,patch.object(logos.http.client,'HTTPConnection',return_value=connection):
            self.assertEqual(logos.read(*ref.split('/')[2:]),(b'png','image/png'))
            connect.assert_called_with(('93.184.216.34',80),timeout=8)
            response.getheader.return_value='text/html'
            with self.assertRaises(ValueError):logos.read(*ref.split('/')[2:])
            response.getheader.return_value='image/png';response.read.return_value=b'x'*(2*1024*1024+1)
            with self.assertRaises(ValueError):logos.read(*ref.split('/')[2:])
    def test_redirect_is_revalidated_before_private_address(self):
        ref=logos.reference('http://example/logo.png','c'*32,{'url':'http://tvh.local'},b'secret')
        response=Mock(status=302);response.getheader.return_value='http://internal/logo.png'
        connection=Mock();connection.getresponse.return_value=response
        answers=[[(2,1,6,'',('93.184.216.34',80))],[(2,1,6,'',('192.168.1.4',80))]]
        with patch.object(logos.socket,'getaddrinfo',side_effect=answers),patch.object(logos.socket,'create_connection') as connect,patch.object(logos.http.client,'HTTPConnection',return_value=connection):
            with self.assertRaises(ValueError):logos.read(*ref.split('/')[2:])
            self.assertEqual(connect.call_count,1)
