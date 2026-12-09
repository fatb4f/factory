"""Disposable dlt probe, invoked only in a temporary working directory."""


def check():
    import dlt
    from dlt.common.schema.exceptions import DataValidationError
    from dlt.pipeline.exceptions import PipelineStepFailed

    pipeline = dlt.pipeline(
        pipeline_name="fixture",
        pipelines_dir="./pipelines",
        destination=dlt.destinations.duckdb(credentials="./fixture.duckdb"),
        dataset_name="qualification",
    )
    row = {"id": 1, "revision": "v1"}
    options = {"table_name": "releases", "primary_key": "id", "write_disposition": "merge"}
    pipeline.run([row], **options)
    pipeline.run([row], schema_contract="freeze", **options)
    try:
        pipeline.run([{**row, "surprise": "drift"}], schema_contract="freeze", **options)
    except PipelineStepFailed as exc:
        cause = exc
        while cause and not isinstance(cause, DataValidationError):
            cause = cause.__cause__ or cause.__context__
        if not cause:
            raise
    else:
        raise AssertionError("dlt accepted a new column")
    with pipeline.sql_client() as client:
        if client.execute_sql("SELECT id, revision FROM releases") != [(1, "v1")]:
            raise AssertionError("retry or rejected schema modified the retained row")


if __name__ == "__main__":
    check()
