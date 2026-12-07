"""Optional public reference inputs. Only the fixed TAXII catalog may use the network."""

from datetime import datetime, timezone
import http.client
import json
from urllib.parse import urlsplit

from .observations import Observation, PACKAGE, digest, export, vet


def public_report(catalog, capture_id, payload):
    """Verify one admitted capture. Project only the identity of a public report."""
    import stix2
    from misp_stix_converter import MISPtoSTIX21Parser
    from pymisp import MISPEvent

    vet(catalog, "#PublicReference")
    capture = catalog["captures"][capture_id]
    if digest(payload) != capture["contentSHA256"]:
        raise ValueError("reference capture digest mismatch")
    source = catalog["sources"][capture["sourceID"]]
    record = json.loads(payload)
    if source["format"] == "misp-json":
        event = record["Event"]
        allowed = {"uuid", "info", "date", "distribution", "published", "publish_timestamp",
                   "timestamp", "Orgc", "Attribute"}
        if (event.keys() - allowed or event.get("published") is not True
                or str(event.get("distribution")) != "3" or event.get("Attribute")):
            raise ValueError("expected published, all-community event metadata only")
        model = MISPEvent()
        model.load({"Event": event})
        converter = MISPtoSTIX21Parser()
        converter.parse_misp_event(model)
        reports = [obj for obj in converter.bundle.objects if obj.type == "report"]
        if converter.errors or converter.warnings or len(reports) != 1:
            raise ValueError("MISP report conversion incomplete")
        report = reports[0]
        scope = "misp"
    else:
        if (record.get("type") != "report" or record.get("spec_version") != "2.1"
                or record.get("object_marking_refs") or record.get("granular_markings")):
            raise ValueError("expected public STIX 2.1 report metadata")
        report = stix2.parse(record, allow_custom=False)
        scope = "oasis-open"
    # The same report ID can be compared across formats without following object_refs.
    return Observation(kind="reference", scope=scope, source=capture["locator"],
                       channel=source["format"], revision=capture["revision"],
                       observedAt=capture["retrievedAt"], run=catalog["runID"],
                       digest=capture["contentSHA256"], entity=digest(report.id.encode()))


class _CatalogConnection:
    """No credentials, redirects, arbitrary URLs, object endpoints or mutation methods."""

    def get(self, url, headers):
        if url != "https://attack-taxii.mitre.org/api/v21/collections/":
            raise ValueError("only the public MITRE collection index is permitted")
        endpoint = urlsplit(url)
        conn = http.client.HTTPSConnection(endpoint.hostname, timeout=10)
        try:
            conn.request("GET", endpoint.path, headers=headers)
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError(f"TAXII collection index returned {response.status}")
            data = response.read(1_048_577)
            if len(data) > 1_048_576:
                raise ValueError("oversized TAXII collection index")
            result = json.loads(data)
            if result.get("more") or result.get("next") or not result.get("collections"):
                raise ValueError("incomplete TAXII collection index")
            self.sha = digest(data)
            return result
        finally:
            conn.close()


def collections(run):
    from taxii2client.v21 import ApiRoot

    root = export(PACKAGE, "taxiiRoot")
    connection = _CatalogConnection()
    entries = ApiRoot(root, conn=connection).collections
    stamp = datetime.now(timezone.utc).isoformat()
    if not entries or any(not entry.can_read for entry in entries):
        raise ValueError("incomplete public collection coverage")
    return [Observation(kind="collection", scope="mitre", channel="taxii-2.1",
                        source=root + "collections/", revision=None, observedAt=stamp,
                        run=run, digest=connection.sha, entity=digest(entry.id.encode()))
            for entry in entries]
