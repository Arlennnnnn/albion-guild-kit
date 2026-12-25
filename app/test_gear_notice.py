import base64, sqlite3, unittest
from gear_notice import GearNotice

PNG = b'\x89PNG\r\n\x1a\n' + b'\x00' * 20
JPG = b'\xff\xd8\xff' + b'\x00' * 20


def b64(raw):
    return 'data:image/png;base64,' + base64.b64encode(raw).decode()


class GearNoticeTest(unittest.TestCase):
    def setUp(self):
        self.n = GearNotice(sqlite3.connect(':memory:'))

    def test_empty(self):
        self.assertEqual(self.n.summary(), dict(has_rules=False, images=0, updated=0.0))
        self.assertEqual(self.n.full()['images'], [])

    def test_rules(self):
        self.n.save_rules('  1. 死亡截图\r\n2. 48 小时内  ')
        self.assertEqual(self.n.rules(), '1. 死亡截图\n2. 48 小时内')
        self.assertTrue(self.n.summary()['has_rules'])
        with self.assertRaises(ValueError):
            self.n.save_rules('x' * 4001)

    def test_images(self):
        self.n.add_image(b64(PNG), '岛屋二楼')
        full = self.n.add_image(b64(JPG), '  ' + '长' * 80)
        self.assertEqual([i['caption'] for i in full['images']], ['岛屋二楼', '长' * 60])
        self.assertTrue(full['images'][1]['src'].startswith('data:image/jpeg;base64,'))
        a, b = [i['id'] for i in full['images']]
        full = self.n.edit_image(b, move=-1)
        self.assertEqual([i['id'] for i in full['images']], [b, a])
        full = self.n.edit_image(a, caption='新说明')
        self.assertEqual(full['images'][1]['caption'], '新说明')
        full = self.n.edit_image(b, delete=True)
        self.assertEqual([i['id'] for i in full['images']], [a])
        self.assertEqual(self.n.summary()['images'], 1)
        with self.assertRaises(ValueError):
            self.n.edit_image('nope', delete=True)

    def test_bad_images(self):
        with self.assertRaises(ValueError):
            self.n.add_image(b64(b'GIF89a' + b'\x00' * 10))
        with self.assertRaises(ValueError):
            self.n.add_image('not-base64!!')
        with self.assertRaises(ValueError):
            self.n.add_image(b64(PNG + b'\x00' * (900 * 1024)))
        for _ in range(8):
            self.n.add_image(b64(PNG))
        with self.assertRaises(ValueError):
            self.n.add_image(b64(PNG))


if __name__ == '__main__':
    unittest.main()
