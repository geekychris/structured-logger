#!/usr/bin/env python3
"""
SLOG-2: structured-logging-core 1.1.0 must be publishable to hitorro-maven.

The java-logger reactor (com.logging:*:1.1.0) is what enterprise social's
social-app depends on, but nothing in the repo can publish it: the parent pom
has no distributionManagement and there are no documented release steps.
"""

import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARENT_POM = ROOT / "java-logger" / "pom.xml"
NS = {"m": "http://maven.apache.org/POM/4.0.0"}


class ReleaseConfigTest(unittest.TestCase):
    def test_parent_pom_declares_distribution_to_hitorro_maven(self):
        root = ET.parse(PARENT_POM).getroot()
        repo = root.find("m:distributionManagement/m:repository", NS)
        self.assertIsNotNone(
            repo, "java-logger/pom.xml has no distributionManagement/repository")
        url = (repo.findtext("m:url", default="", namespaces=NS) or "").lower()
        self.assertIn("hitorro-maven", url)

    def test_release_steps_documented(self):
        docs = [ROOT / "README.md", ROOT / "BUILD_GUIDE.md",
                ROOT / "java-logger" / "README.md",
                ROOT / "java-logger" / "BUILD_GUIDE.md"]
        text = "\n".join(p.read_text(errors="ignore") for p in docs if p.exists())
        # assertTrue, not assertRegex: assertRegex dumps the whole document
        # into the failure message, which is noise (and trips output filters).
        self.assertTrue(re.search(r"hitorro-maven", text, re.I),
                        "no release steps mention hitorro-maven")


if __name__ == "__main__":
    unittest.main()
