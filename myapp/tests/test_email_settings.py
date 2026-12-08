import os
import runpy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch


class EmailSettingsTest(TestCase):
    def test_smtp_tls_environment_flag(self):
        settings_file = Path(__file__).resolve().parents[1] / "settings.py"
        for value, expected in [("False", False), ("True", True)]:
            with self.subTest(value=value), patch.dict(os.environ, EMAIL_USE_TLS=value):
                configured = runpy.run_path(str(settings_file))
                self.assertIs(configured["EMAIL_USE_TLS"], expected)
