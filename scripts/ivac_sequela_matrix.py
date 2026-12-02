"""Project a caller-authorized matrix into Review Desk records."""
from collections.abc import Mapping, Set

import ibis
import pyarrow as pa

import ivac_regulatory as regulatory
import ivac_workbench as workbench
from personal.ivac.workbench.generated.sequela_matrix import MatrixTransport


COLUMNS = {
    "report-item": "gp",
    "legal-criterion": "law",
    "treating-assessment": "gp",
    "internal-opinion": "ivac",
    "formal-decision": "ivac",
    "clinical-assessment": "assessments",
    "research": "research",
    "daily-function": "daily",
    "claimant-account": "daily",
    "review-question": "review",
}

ROLE_LABELS = {
    "report-item": "Report entry",
    "claimant-account": "Claimant account",
    "treating-assessment": "Treating assessment",
    "internal-opinion": "Internal medical opinion",
    "formal-decision": "Formal decision",
}

STANCE_LABELS = {
    "contrary": "Contrary evidence",
    "unresolved": "Unresolved",
    "population-context": "Population research",
}


def _ordered_positions(matrix):
    """Query the verified snapshot index with original items preceding proposals."""
    basis = ["caller-authorized matrix rows and role-checked references"]
    table_name = "matrix_index"
    index = [
        {
            "rowID": row["id"],
            "sourcePosition": position,
            "proposed": row["origin"] == "additional-hypothesis",
        }
        for position, row in enumerate(matrix["rows"])
    ]
    source = {
        "id": table_name,
        "snapshotDigest": regulatory.digest(regulatory.exact_json(matrix).encode()),
        "provenance": basis,
        "admissibility": {
            "state": "admitted",
            "authority": "caller-scope-provider",
            "basis": basis,
        },
    }
    grain = {"keys": ["rowID"], "unit": "sequela-matrix-item"}
    steps = [{
        "kind": "order",
        "by": [
            {"field": "proposed", "direction": "asc"},
            {"field": "sourcePosition", "direction": "asc"},
        ],
    }]
    request = {
        "apiVersion": "factory.analytics-ir/v1",
        "kind": "AnalyticalRequest",
        "id": "ivac-sequela-matrix-items",
        "source": source,
        "grain": grain,
        "operations": steps,
    }
    plan = {
        "apiVersion": request["apiVersion"],
        "kind": "RelationalPlan",
        "id": request["id"],
        "request": request,
        "steps": steps,
        "outputGrain": grain,
        "provenance": {
            "authority": "contracts/personal/ivac/workbench/sequela_matrix.cue",
            "basis": basis,
        },
    }
    schema = pa.schema([
        ("rowID", pa.string()), ("sourcePosition", pa.int64()), ("proposed", pa.bool_())
    ])
    con = ibis.duckdb.connect()
    try:
        table = con.create_table(table_name, pa.Table.from_pylist(index, schema=schema))
        expression = workbench.execute_plan(plan, {table_name: table}).expression
        return expression.to_pyarrow()["sourcePosition"].to_pylist()
    finally:
        con.disconnect()


def _record(row):
    columns = {name: [] for name in ("law", "gp", "ivac", "assessments", "research", "daily", "review")}
    for link in row["links"]:
        role = link["role"]
        labels = (ROLE_LABELS.get(role), STANCE_LABELS.get(link["stance"]))
        text = " · ".join(part for part in (*labels, link["text"]) if part)
        cell = {"text": text, "refs": list(link["refs"])}
        if "reintegration" in row:
            cell.update(role=role, stance=link["stance"])
            for key in ("facets", "contextualRoles"):
                if key in link:
                    cell[key] = link[key]
        columns[COLUMNS[role]].append(cell)
    matrix = {
        "origin": "report" if row["origin"] == "report-item" else "proposed",
        "anchor": row["anchor"],
        "columns": columns,
    }
    if "reintegration" in row:
        matrix["reintegration"] = row["reintegration"]
    return {
        "id": row["id"],
        "title": row["label"],
        "collection": "Sequela matrix",
        "matrix": matrix,
    }


def project(matrix, *, case_id: str, snapshot_id: str, authorized_records: Mapping[str, Set[str]]):
    """Render a verified private source graph within an explicit caller scope.

    The caller supplies a previously verified matrix and the record IDs and
    permitted roles resolved for this case, snapshot and viewer. Presence of a
    row ID permits its narrative; every linked ID also requires the cited role.
    """
    if (matrix["caseID"], matrix["snapshotID"]) != (case_id, snapshot_id):
        raise PermissionError("incompatible matrix scope")
    if not isinstance(authorized_records, Mapping):
        raise PermissionError("matrix scope unavailable")
    workbench.cue_validate(matrix, "#ReportReviewMatrix")
    matrix = MatrixTransport.model_validate(matrix).model_dump(mode="json", exclude_unset=True)
    for row in matrix["rows"]:
        if not isinstance(authorized_records.get(row["id"]), Set):
            raise PermissionError("matrix row outside authorized scope")
        for link in row["links"]:
            contextual_roles = link.get("contextualRoles", {})
            for ref in link["refs"]:
                expected_role = contextual_roles.get(ref, link["role"])
                roles = authorized_records.get(ref)
                if not isinstance(roles, Set) or expected_role not in roles:
                    raise PermissionError("matrix reference outside authorized role or scope")
    return [_record(matrix["rows"][position]) for position in _ordered_positions(matrix)]
