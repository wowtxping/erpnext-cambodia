import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'apps' / 'knitwear_shipping'))


class DriveLinkTests(unittest.TestCase):
    def test_valid_link_is_preserved_and_permissions_are_unverified(self):
        from knitwear_shipping.domain.drive_link import validate_drive_link
        link = 'https://drive.google.com/file/d/example/view?resourcekey=synthetic-key'
        result = validate_drive_link(link)
        self.assertEqual(result.link, link)
        self.assertEqual(result.status, 'unverified')
        self.assertNotIn('synthetic-key', repr(result))

    def test_absent_link_is_distinct_from_unverified(self):
        from knitwear_shipping.domain.drive_link import validate_drive_link
        for link in (None, ''):
            with self.subTest(link=link):
                result = validate_drive_link(link)
                self.assertIsNone(result.link)
                self.assertEqual(result.status, 'absent')

    def test_docs_and_explicit_default_port(self):
        from knitwear_shipping.domain.drive_link import validate_drive_link
        for link in ('https://docs.google.com/document/d/example/edit',
                     'https://drive.google.com:443/file/d/example/view?resourcekey=a%2Bb'):
            with self.subTest(link=link):
                self.assertEqual(validate_drive_link(link).link, link)

    def test_rejects_unsafe_or_malformed_links_without_echoing_secrets(self):
        from knitwear_shipping.domain.drive_link import validate_drive_link
        bad = (42, ' ', 'http://drive.google.com/file', 'javascript:alert(1)',
               '//drive.google.com/file', 'https://drive.google.com.evil.test/file',
               'https://evil.test@drive.google.com/file',
               'https://drive.google.com@evil.test/file',
               'https://drive.google.com:444/file', 'https://drive.google.com:/file',
               'https://drive.google.com.:443/file', 'https://DRIVE.google.com/file',
               'https://drive.google.com\\@evil.test/file',
               'https://drive.google.com/file\n?resourcekey=synthetic-secret',
               'https://drive.google.com/file%0a?resourcekey=synthetic-secret',
               'https://drive.google.com/file%5cfoo', 'https://drive.google.com/file%ZZ',
               'https://drive.google.com/file%', 'https://drive.google.com/file%FF',
               'https://drive.google.com/file\u200bfoo')
        for link in bad:
            with self.subTest(link=link):
                with self.assertRaises(ValueError) as caught:
                    validate_drive_link(link)
                self.assertNotIn('synthetic-secret', str(caught.exception))
