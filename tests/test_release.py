import re
import unittest
from pathlib import Path
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parents[1]

class IDs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
    def handle_starttag(self, tag, attrs):
        self.ids.extend(v for k, v in attrs if k == 'id')

class ReleaseTest(unittest.TestCase):
    def test_ui_ids_and_setup_guide(self):
        html = (ROOT / 'homepilot/web/index.html').read_text(encoding='utf-8')
        js = (ROOT / 'homepilot/web/app.js').read_text(encoding='utf-8')
        parser = IDs()
        parser.feed(html)
        self.assertEqual(len(parser.ids), len(set(parser.ids)))
        self.assertFalse(set(re.findall(r"\$\('([^']+)'\)", js)) - set(parser.ids))
        self.assertIn('Developer Mode, solo se necessario', html)
        self.assertIn('setup-dialog', parser.ids)
        self.assertNotIn('mirror-connect', html + js)

    def test_no_external_mirror_runtime(self):
        backend = (ROOT / 'homepilot/__main__.py').read_text(encoding='utf-8')
        self.assertNotIn('/api/mirror-', backend)
        self.assertIn('execute_apply', backend)
        self.assertFalse((ROOT / 'homepilot/mirror.py').exists())
