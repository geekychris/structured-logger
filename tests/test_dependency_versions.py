"""SLOG-1: direct dependencies must be at or above the first fixed version.

Parses the pom.xml files (no Maven/Java needed) and resolves ${property}
versions from the pom's own <properties> and, for java-logger modules, from
the parent pom. Transitive pins are checked via <dependencyManagement>.
Run: python3 -m unittest tests.test_dependency_versions -v
"""
import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NS = "{http://maven.apache.org/POM/4.0.0}"

# (groupId:artifactId) -> minimum fixed version
MINIMUMS = {
    "org.apache.avro:avro": "1.11.4",
    "org.apache.parquet:parquet-avro": "1.15.2",
    "org.apache.kafka:kafka-clients": "3.9.2",
    "com.fasterxml.jackson.core:jackson-databind": "2.18.11",
    "com.fasterxml.jackson.core:jackson-core": "2.18.11",
    "org.apache.flink:flink-table-runtime": "1.20.4",
    "org.assertj:assertj-core": "3.27.7",
    "org.apache.hadoop:hadoop-common": "3.4.0",
}
# Pinned via spark/flink version properties
PROPERTY_MINIMUMS = {
    "spark.version": "3.5.8",
    "flink.version": "1.20.4",
}
POMS = [
    "java-logger/pom.xml",
    "java-logger/core/pom.xml",
    "java-logger/stream-processor/pom.xml",
    "java-logger/sidecar/pom.xml",
    "java-logger/demos/pom.xml",
    "spark-consumer/pom.xml",
    "flink-tutorial/examples/pom.xml",
]


def vkey(v):
    return [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", v)[:4]]


def props(path):
    root = ET.parse(path).getroot()
    p = {}
    for el in root.iterfind(f"{NS}properties/*"):
        p[el.tag.replace(NS, "")] = (el.text or "").strip()
    return root, p


def resolve(v, p):
    return re.sub(r"\$\{([^}]+)\}", lambda m: p.get(m.group(1), m.group(0)), v)


def collect():
    """Yield (pom, ga, resolved_version) for every declared dependency version."""
    _, parent_props = props(ROOT / "java-logger/pom.xml")
    for rel in POMS:
        path = ROOT / rel
        root, p = props(path)
        merged = dict(parent_props) if rel.startswith("java-logger/") else {}
        merged.update(p)
        for dep in root.iter(f"{NS}dependency"):
            g = dep.findtext(f"{NS}groupId")
            a = dep.findtext(f"{NS}artifactId")
            v = dep.findtext(f"{NS}version")
            if g and a and v:
                yield rel, f"{g}:{a}", resolve(v.strip(), merged), merged


class DependencyVersions(unittest.TestCase):
    def test_declared_versions_meet_fixed_minimums(self):
        bad = []
        for rel, ga, ver, _ in collect():
            if ga in MINIMUMS and vkey(ver) < vkey(MINIMUMS[ga]):
                bad.append(f"{rel}: {ga} {ver} < {MINIMUMS[ga]}")
        self.assertEqual([], bad, "vulnerable dependency versions:\n" + "\n".join(bad))

    def test_framework_version_properties_meet_minimums(self):
        bad = []
        for rel in POMS:
            _, p = props(ROOT / rel)
            for k, minimum in PROPERTY_MINIMUMS.items():
                if k in p and vkey(p[k]) < vkey(minimum):
                    bad.append(f"{rel}: {k}={p[k]} < {minimum}")
        self.assertEqual([], bad, "vulnerable framework versions:\n" + "\n".join(bad))


if __name__ == "__main__":
    unittest.main()
