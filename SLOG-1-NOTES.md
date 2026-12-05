# SLOG-1 dependency upgrade notes (PR description)

Not verified by a Maven build (no java/mvn in the agent environment); poms parse and `python3 -m unittest tests.test_dependency_versions` passes. Run `mvn -f java-logger/pom.xml verify`, `mvn -f spark-consumer/pom.xml package`, `mvn -f flink-tutorial/examples/pom.xml package` in CI.
Checked on Maven Central: flink-connector-kafka 3.4.0-1.20, iceberg-spark-runtime-3.5_2.12 1.4.2 (Spark 3.5 runtime exists from 1.4.0), kafka-clients 3.9.2, zookeeper 3.7.2, aircompressor 2.0.3, kerby 2.1.2, dnsjava 3.6.0, guava 33.7.2-jre all exist.

## Choices
- Guava is pinned to `33.7.2-jre`, not `-android`: same advisory fixes, and Hadoop/Spark/Flink expect the JRE flavor APIs.
- Jetty stays on 9.4.x (`9.4.58.v20250814`, last 9.4 release on Central): 12.x is jakarta-only and incompatible with Hadoop/Spark's javax.servlet. This fixes jetty-server (>=9.4.57), jetty-xml and the fixed jetty-http advisories up to 9.4.52/9.4.57. Not reachable on this line: jetty-security 9.4.63 (not published to Central), jetty-http 12.0.12 (GHSA-qh8g-58pp-2wxh) and 9.4.60 (GHSA-355h-qmc2-wpwf).
- spark-network-common is covered by spark 3.5.8 (pinned explicitly in spark-consumer).
- kafka-clients, avro, jackson-databind pinned in spark-consumer and flink examples, since Spark/Flink connectors pull older ones transitively.
- Kerby pinned for kerb-server and kerby-asn1 only; other kerby modules come from Hadoop.

## Triage (no fixed version)
Recommend, after confirming reachability: `cws vulns not-affected <finding id> --reason "..."` or `cws vulns accept <finding id> --reason "..." --until 30d` for:
- log4j:log4j 1.2.17 (GHSA-65fg-84f6-3jq3, -2qrg-x229-3v8q, -f7vh-qwp3-x37m, -w9p3-5cr8-m3jj, -fp5r-v3w9-4333): no fix in 1.x; remove by upgrading what brings it in; the code uses slf4j, not log4j 1.x
- zookeeper GHSA-r978-9m6m-6gm6; jetty-http GHSA-wjpw-4j6x-6rwh; jetty-server GHSA-7p3p-8qv8-m2vh
- lz4-java GHSA-cmp6-m4wj-q63q, -mcr4-qmvw-px4g, -xx22-p4ch-683r, -4v53-57pg-c464, -6cx8-rjf8-pr8g, -gm45-99xc-r7wv, -343h-94h5-c4wr
- net.i2p.crypto:eddsa GHSA-p53j-g8pw-4w5f
