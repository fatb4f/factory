"""Offline interoperability qualification. All references are synthetic."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from subprocess import CalledProcessError

from .observations import compare, digest, record_counts, snapshot, validated
from .references import _CatalogConnection, collections, public_report


UUID = "93c49ac4-49fd-4c91-b231-ed01e1d41011"
MISP = {"Event": {"info": "Public reference", "uuid": UUID, "date": "2026-11-30",
                  "distribution": "3", "timestamp": "1796032800", "published": True,
                  "publish_timestamp": "1796032800", "Attribute": [],
                  "Orgc": {"name": "Example", "uuid": "467b8417-0e9c-4219-93a1-061a00cc0988"}}}
STIX = {"type": "report", "spec_version": "2.1", "id": "report--" + UUID,
        "created": "2026-11-30T10:00:00Z", "modified": "2026-11-30T10:00:00Z",
        "published": "2026-11-30T10:00:00Z", "name": "Public reference",
        "object_refs": ["identity--467b8417-0e9c-4219-93a1-061a00cc0988"]}


def capture(value):
    payload = json.dumps(value).encode()
    fmt = "misp-json" if "Event" in value else "stix-2.1"
    url = "https://example.org/reports"
    catalog = {"schema": "factory.cyber-incidents.acquisition/v0.1", "runID": "example",
               "sources": {"public": {"kind": "reference-catalog", "publisher": "Example",
                                      "channel": "reports", "format": fmt, "transport": "https",
                                      "locator": url}},
               "captures": {"record": {"sourceID": "public", "locator": url, "revision": "1",
                                       "contentSHA256": digest(payload), "lineageKey": "example",
                                       "retrievedAt": "2026-11-30T11:00:00Z",
                                       "availability": {"state": "unknown", "reason": "fixture"}}},
               "gaps": []}
    return catalog, "record", payload


class Interop(unittest.TestCase):
    def test_xonsh_entrypoint(self):
        sys.path.insert(0, str(Path("projects/cyber-incidents/upstream-monitor").resolve()))
        from test_weekly import candidate
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "candidate.json"
            path.write_text(json.dumps(candidate()))
            raw = subprocess.check_output([
                "xonsh", "--no-rc", "-D", "SHELL_TYPE=none", "monitoring/defensive/weekly.xsh",
                str(path), "--snapshot-dir", tmp,
            ])
            result = json.loads(raw)
            self.assertEqual(result["observationCounts"]["release"], 4)
            self.assertEqual(result["observationCounts"]["release-channel-check"], 1)
            self.assertGreater(result["observationCounts"]["citation"], 0)
            self.assertEqual(len(list(Path(tmp).glob("*.parquet"))), 1)

    def test_formats_and_history(self):
        a, b = [public_report(*capture(value)) for value in (STIX, MISP)]
        self.assertEqual(a.entity, b.entity)
        self.assertNotEqual(a.digest, b.digest)
        with tempfile.TemporaryDirectory() as tmp:
            old = snapshot([a, b, b], tmp, "one")
            new = snapshot([a.model_copy(update={"observedAt": "2026-12-07T12:00:00Z",
                                                 "revision": "2"})], tmp, "two")
            with self.assertRaises(FileExistsError):
                snapshot([a], tmp, "one")
            result = compare([old, new])
            self.assertEqual(result["crossFormatReportIDs"], 1)
            self.assertEqual(len(result["weekly"]), 3)
            self.assertEqual(result["weekly"][0]["week"], "2026-11-30")
            self.assertEqual(result["weekly"][-1]["week"], "2026-12-07")
            self.assertEqual(sum(r["observations"] for r in result["weekly"]), 3)

    def test_rejections(self):
        catalog, key, payload = capture(STIX)
        with self.assertRaises(ValueError):
            public_report(catalog, key, payload + b" ")
        for change in ({"published": False}, {"distribution": "0"}, {"Attribute": [{}]}):
            with self.assertRaises(ValueError):
                public_report(*capture({"Event": {**MISP["Event"], **change}}))
        with self.assertRaises(ValueError):
            public_report(*capture({**STIX, "type": "indicator"}))
        row = public_report(*capture(STIX))
        with self.assertRaises(CalledProcessError):
            validated([row.model_copy(update={"scope": "misp"})])

    @patch("http.client.HTTPSConnection")
    def test_taxii_index_only(self, connection):
        with self.assertRaises(ValueError):
            _CatalogConnection().get("https://example.org/collections/", {})
        connection.assert_not_called()
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"collections": [
            {"id": UUID, "title": "Public catalog", "can_read": True, "can_write": False}
        ]}).encode()
        row, = validated(collections("fixture"))
        self.assertEqual(row.channel, "taxii-2.1")
        self.assertEqual(connection.return_value.request.call_args.args, ("GET", "/api/v21/collections/"))
        response.status = 302
        with self.assertRaises(ValueError):
            collections("fixture")
        response.status = 200
        response.read.return_value = b'{"more":true}'
        with self.assertRaises(ValueError):
            collections("fixture")

    @patch("opentelemetry.metrics.get_meter")
    def test_bounded_telemetry(self, meter):
        record_counts({"release": 5})
        meter.return_value.create_counter.return_value.add.assert_called_once_with(
            5, {"factory.monitoring.kind": "release"})


if __name__ == "__main__":
    unittest.main()
