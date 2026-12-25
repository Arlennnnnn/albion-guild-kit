import unittest
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import urlsplit,parse_qs
from member_portal import MemberPortal


class MemberLinks(unittest.TestCase):
    def setUp(self):
        self.portal=MemberPortal.__new__(MemberPortal)
        self.portal.d=SimpleNamespace(access=SimpleNamespace(public_url=''),port=8766)

    def test_public_member_link_keeps_activation_and_admin_separate(self):
        self.portal.d.access.public_url='https://admin.guild.example'
        with patch.dict('os.environ',{'GUILDKIT_MEMBER_SITE_URL':'https://guild.example/'}):
            self.assertEqual(self.portal.website_url(),'https://guild.example/')
            first=urlsplit(self.portal.website_url('test-ticket'))
            second=urlsplit(self.portal.website_url('test-ticket'))
            self.assertEqual(first.fragment,'activate=test-ticket')
            self.assertEqual(first.netloc,'guild.example')
            self.assertIn('open',parse_qs(first.query))
            self.assertNotEqual(first.query,second.query)
            self.assertNotIn('test-ticket',first.query)
            self.assertEqual(self.portal.d.access.public_url,'https://admin.guild.example')

    def test_existing_local_link_remains_when_not_configured(self):
        with patch.dict('os.environ',{'GUILDKIT_MEMBER_SITE_URL':''}):
            self.assertEqual(self.portal.website_url(),'http://127.0.0.1:8766/members/')

    def test_invalid_member_destinations_are_rejected(self):
        for origin in ('http://guild.example','https://guild.example/path','https://user@guild.example','https://guild.example?x=1'):
            with self.subTest(origin=origin),patch.dict('os.environ',{'GUILDKIT_MEMBER_SITE_URL':origin}):
                with self.assertRaises(ValueError):self.portal.website_url()
