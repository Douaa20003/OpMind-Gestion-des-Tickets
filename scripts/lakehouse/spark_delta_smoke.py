"""Temporary synthetic Delta write/read check for the local M07 storage stack."""

from __future__ import annotations

import os
import sys

from pyspark.sql import SparkSession
from pyspark.sql.types import StringType, StructField, StructType


def main(mode: str) -> None:
    endpoint = os.environ["MINIO_ENDPOINT"]
    access_key = os.environ["MINIO_ROOT_USER"]
    secret_key = os.environ["MINIO_ROOT_PASSWORD"]
    bucket = os.environ.get("LAKEHOUSE_TEST_BUCKET", "opsmind-bronze")
    table_path = f"s3a://{bucket}/_m07_smoke/delta-table"

    builder = (
        SparkSession.builder.appName("opsmind-m07-delta-smoke")
        .master("local[2]")
        .config("spark.driver.memory", "1g")
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        .config("spark.hadoop.fs.s3a.endpoint", endpoint)
        .config("spark.hadoop.fs.s3a.endpoint.region", "us-east-1")
        .config("spark.hadoop.fs.s3a.access.key", access_key)
        .config("spark.hadoop.fs.s3a.secret.key", secret_key)
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
        .config(
            "spark.hadoop.fs.s3a.aws.credentials.provider",
            "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider",
        )
        .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
    )
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    path = spark._jvm.org.apache.hadoop.fs.Path(table_path)
    fs = path.getFileSystem(spark._jsc.hadoopConfiguration())
    delta_log = spark._jvm.org.apache.hadoop.fs.Path(f"{table_path}/_delta_log")

    try:
        if mode == "write":
            schema = StructType(
                [
                    StructField("id", StringType(), nullable=False),
                    StructField("data_origin", StringType(), nullable=False),
                    StructField("source_ref", StringType(), nullable=False),
                ]
            )
            records = [
                ("smoke-001", "synthetic", "m07"),
                ("smoke-002", "synthetic", "m07"),
                ("smoke-003", "synthetic", "m07"),
            ]
            spark.createDataFrame(records, schema).write.format("delta").mode("overwrite").save(table_path)
            assert fs.exists(delta_log), "Delta transaction log directory is missing"
            files = list(fs.listStatus(delta_log))
            assert any(item.getPath().getName().endswith(".json") for item in files), (
                "Delta JSON transaction metadata is missing"
            )
            print(f"Delta write passed: {table_path}; transaction files={len(files)}")
        elif mode == "read":
            assert fs.exists(delta_log), "Delta metadata is missing after Spark test container restart"
            rows = {
                row.id
                for row in spark.read.format("delta").load(table_path).select("id").collect()
            }
            assert rows == {"smoke-001", "smoke-002", "smoke-003"}, f"Unexpected Delta rows: {rows}"
            print(f"Delta read after Spark container restart passed: rows={len(rows)}")
            assert fs.delete(path, True), "Could not remove the temporary Delta smoke table"
            assert not fs.exists(path), "Temporary Delta smoke table remains in MinIO"
            print("Temporary Delta table and transaction metadata removed.")
        elif mode == "cleanup":
            if fs.exists(path):
                fs.delete(path, True)
            print("Temporary Delta smoke path cleaned.")
        else:
            raise ValueError("mode must be write, read, or cleanup")
    finally:
        spark.stop()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: spark_delta_smoke.py write|read|cleanup")
    main(sys.argv[1])
