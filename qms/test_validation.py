"""The user requirements in qms/validation.py are a controlled list (ISO 13485 4.1.6): each ID is
unique, and every automated test it cites exists, so the OQ traces each requirement to real tests."""

import importlib
from collections import Counter

from django.test import SimpleTestCase

from .validation import REQUIREMENTS


class RequirementListTests(SimpleTestCase):
    def test_requirement_ids_are_unique(self):
        counts = Counter(r[0] for r in REQUIREMENTS)
        duplicates = sorted(rid for rid, n in counts.items() if n > 1)
        self.assertEqual(duplicates, [], "Duplicate requirement IDs in qms/validation.py")

    def test_requirement_ids_follow_the_pattern(self):
        bad = [r[0] for r in REQUIREMENTS
               if not (r[0].startswith("URS-") and r[0][4:].isdigit())]
        self.assertEqual(bad, [])

    def test_every_cited_test_exists(self):
        missing = []
        for rid, _area, _text, _risk, tests, _manual in REQUIREMENTS:
            for test_id in tests:
                module_name, class_name, method_name = test_id.rsplit(".", 2)
                try:
                    module = importlib.import_module(f"qms.{module_name}")
                    getattr(getattr(module, class_name), method_name)
                except (ImportError, AttributeError):
                    missing.append(f"{rid}: {test_id}")
        self.assertEqual(missing, [], "Requirements cite tests that do not exist")
