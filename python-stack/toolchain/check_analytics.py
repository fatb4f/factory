"""Exercise the Arrow to Ibis to DuckDB conversion used by the candidate."""

import ibis
import pyarrow as pa

connection = ibis.duckdb.connect()
values = connection.create_table("observations", pa.table({"value": [1, 2, 3]}))
if values.value.sum().to_pyarrow().as_py() != 6:
    raise ValueError("Arrow aggregation did not reproduce the expected sum")
