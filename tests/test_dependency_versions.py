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
# Transitive pins that every build root must carry in <dependencyManagement>.
# root pom -> {ga: minimum}. Jetty stays on the 9.4 line (12.x is jakarta-only).
_COMMON = {
    "io.netty:netty-bom": "4.1.137",
    "com.fasterxml.jackson.core:jackson-core": "2.18.11",
    "com.fasterxml.jackson.core:jackson-databind": "2.18.11",
    "org.apache.kafka:kafka-clients": "3.9.2",
    "org.apache.avro:avro": "1.11.4",
    "commons-io:commons-io": "2.14.0",
    "org.apache.commons:commons-lang3": "3.18.0",
    "org.apache.commons:commons-compress": "1.26.0",
    "org.xerial.snappy:snappy-java": "1.1.10.9",
    "org.lz4:lz4-java": "1.8.1",
    "com.google.guava:guava": "33.7.2",
}
_HADOOPISH = {
    "com.google.protobuf:protobuf-java": "3.25.5",
    "org.apache.logging.log4j:log4j-core": "2.25.4",
    "org.apache.logging.log4j:log4j-api": "2.25.5",
    "org.codehaus.jettison:jettison": "1.5.4",
    "commons-beanutils:commons-beanutils": "1.11.0",
    "org.apache.commons:commons-configuration2": "2.15.0",
    "org.apache.ivy:ivy": "2.5.2",
    "com.nimbusds:nimbus-jose-jwt": "9.37.4",
    "org.apache.zookeeper:zookeeper": "3.7.2",
    "org.eclipse.jetty:jetty-server": "9.4.57",
    "org.eclipse.jetty:jetty-security": "9.4.57",
    "org.eclipse.jetty:jetty-xml": "9.4.52",
    "org.eclipse.jetty:jetty-http": "9.4.57",
    "io.airlift:aircompressor": "2.0.3",
    "org.apache.kerby:kerb-server": "2.1.2",
    "org.apache.kerby:kerby-asn1": "2.1.2",
    "dnsjava:dnsjava": "3.6.0",
}
REQUIRED_PINS = {
    "java-logger/pom.xml": {**_COMMON, **_HADOOPISH, "org.apache.flink:flink-table-api-java": "1.20.4"},
    "spark-consumer/pom.xml": {**_COMMON, **_HADOOPISH,
                               "org.apache.spark:spark-network-common_2.12": "3.5.8"},
    "flink-tutorial/examples/pom.xml": {**_COMMON, "org.apache.flink:flink-table-api-java": "1.20.4"},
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
    """Numeric components only, so 4.1.137.Final / 33.7.2-jre / 9.4.57.v20241219 compare right."""
    nums = [int(x) for x in re.findall(r"\d+", v.split("-")[0])]
    return nums + [0] * (4 - len(nums))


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


def collect_managed():
    """Like collect(), but only <dependencyManagement> entries (BOM imports included)."""
    _, parent_props = props(ROOT / "java-logger/pom.xml")
    for rel in POMS:
        root, p = props(ROOT / rel)
        merged = dict(parent_props) if rel.startswith("java-logger/") else {}
        merged.update(p)
        for dep in root.iterfind(f"{NS}dependencyManagement/{NS}dependencies/{NS}dependency"):
            g, a, v = (dep.findtext(f"{NS}{t}") for t in ("groupId", "artifactId", "version"))
            if g and a and v:
                yield rel, f"{g}:{resolve(a, merged)}", resolve(v.strip(), merged), merged


class DependencyVersions(unittest.TestCase):
    def test_declared_versions_meet_fixed_minimums(self):
        bad = []
        for rel, ga, ver, _ in collect():
            if ga in MINIMUMS and vkey(ver) < vkey(MINIMUMS[ga]):
                bad.append(f"{rel}: {ga} {ver} < {MINIMUMS[ga]}")
        self.assertEqual([], bad, "vulnerable dependency versions:\n" + "\n".join(bad))

    def test_dependency_management_pins_present_and_fixed(self):
        bad = []
        pins = {}
        for rel, ga, ver, _ in collect_managed():
            pins[(rel, ga)] = ver
        for rel, required in REQUIRED_PINS.items():
            for ga, minimum in required.items():
                ver = pins.get((rel, ga))
                if ver is None:
                    bad.append(f"{rel}: {ga} is not pinned (need >= {minimum})")
                elif vkey(ver) < vkey(minimum):
                    bad.append(f"{rel}: {ga} pinned {ver} < {minimum}")
        self.assertEqual([], bad, "missing or vulnerable pins:\n" + "\n".join(bad))

    def test_vkey_handles_qualifiers(self):
        self.assertGreater(vkey("4.1.137.Final"), vkey("4.1.87.Final"))
        self.assertGreater(vkey("9.4.58.v20250814"), vkey("9.4.57"))
        self.assertGreater(vkey("33.7.2-jre"), vkey("32.0.0"))
        self.assertLess(vkey("1.1.10.4"), vkey("1.1.10.9"))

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
