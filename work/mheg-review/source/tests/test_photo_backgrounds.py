"""Background assets stay authenticated and limited to explicit numeric JPEG paths."""
import unittest
import test_access as fixture

class PhotoHTTPTests(unittest.TestCase):
    setUpClass=classmethod(fixture.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(fixture.AccessTests.tearDownClass.__func__)
    setUp=fixture.AccessTests.setUp
    tearDown=fixture.AccessTests.tearDown
    request=fixture.AccessTests.request
    def test_all_numbered_photos_are_protected_and_only_existing_numeric_jpegs_are_served(self):
        self.assertEqual(self.request('/backgrounds/168.jpg')[0],401)
        for number in [1,7,8,77,145,146,158,159,168]:
            code,body,headers=self.request(f'/backgrounds/{number}.jpg',user='viewer')
            self.assertEqual(code,200);self.assertEqual(headers['Content-Type'],'image/jpeg');self.assertTrue(body.startswith(b'\xff\xd8'))
        for path in ['/backgrounds/169.jpg','/backgrounds/0001.jpg','/backgrounds/1.png','/backgrounds/../access.json']:
            self.assertEqual(self.request(path,user='viewer')[0],404)
