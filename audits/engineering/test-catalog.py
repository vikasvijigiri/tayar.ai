import copy
import unittest
from pathlib import Path

import yaml

from validate_catalog import REQUIRED, validate

CATALOG = Path(__file__).resolve().parents[2] / "catalog-info.yaml"


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.documents = list(yaml.safe_load_all(CATALOG.read_text(encoding="utf-8")))

    def test_real_catalog_source_contracts(self):
        self.assertEqual(set(validate(self.documents)), REQUIRED)

    def test_missing_resource_rejected(self):
        with self.assertRaises(ValueError):
            validate(self.documents[:-1])

    def test_duplicate_entity_rejected(self):
        with self.assertRaises(ValueError):
            validate(self.documents + [copy.deepcopy(self.documents[0])])

    def test_missing_dependency_and_owner_rejected(self):
        candidate = copy.deepcopy(self.documents)
        candidate[1]["spec"]["dependsOn"] = []
        with self.assertRaises(ValueError):
            validate(candidate)
        candidate = copy.deepcopy(self.documents)
        candidate[1]["spec"]["owner"] = ""
        with self.assertRaises(ValueError):
            validate(candidate)

    def test_untrusted_external_links_rejected(self):
        candidate = copy.deepcopy(self.documents)
        candidate[0]["metadata"]["links"][0]["url"] = "https://example.invalid"
        with self.assertRaises(ValueError):
            validate(candidate)


if __name__ == "__main__":
    unittest.main()
