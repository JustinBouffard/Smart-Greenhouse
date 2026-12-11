import sys
from awsglue.utils import getResolvedOptions
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.context import SparkContext
from pyspark.sql import functions as F

args = getResolvedOptions(sys.argv, ["JOB_NAME", "RAW_PATH", "CURATED_PATH"])
sc = SparkContext()
glue = GlueContext(sc)
spark = glue.spark_session
spark.conf.set("spark.sql.session.timeZone", "UTC")
spark.conf.set("spark.sql.parquet.outputTimestampType", "TIMESTAMP_MILLIS")
spark.conf.set("spark.sql.sources.partitionColumnTypeInference.enabled", "false")
job = Job(glue)
job.init(args["JOB_NAME"], args)

# Must match the JSON payload published by the Pi.
# temp_high and soil_low are numeric state flags (0 or 1), calculated
# on the Pi using the assignment hysteresis thresholds:
# temp_high: set at >=27 C, clear at <=25 C
# soil_low: set at <25%, clear at >=30%
SCHEMA = {
    "device_id": "string",
    "ts": "bigint",
    "temperature_c": "double",
    "soil_moisture_pct": "double",
    "pump_seconds": "int",
    "fan_seconds": "int",
    "pump_reason": "string",
    "fan_reason": "string",
    "temp_high": "int",
    "soil_low": "int",
}
GLUE_TYPES = {"string": "string", "bigint": "long", "double": "double", "int": "int"}

# Bookmarked read: each run only sees raw files it has not processed yet.
dyf = glue.create_dynamic_frame.from_options(
    connection_type="s3",
    connection_options={"paths": [args["RAW_PATH"]], "recurse": True},
    format="json",
    transformation_ctx="raw_src",
)

if dyf.count() > 0:
    present = set(dyf.toDF().columns)
    dyf = dyf.resolveChoice(
        specs=[(c, "cast:" + GLUE_TYPES[t]) for c, t in SCHEMA.items() if c in present]
    )
    df = dyf.toDF()
    for c, t in SCHEMA.items():
        if c in df.columns:
            df = df.withColumn(c, F.col(c).cast(t))
        else:
            df = df.withColumn(c, F.lit(None).cast(t))
    if df.filter(F.col("device_id").isNull() | F.col("ts").isNull()).limit(1).count():
        raise ValueError("Raw telemetry is missing a valid device_id or ts")

    # ts may be epoch seconds or milliseconds
    secs = F.when(F.col("ts") > 100000000000, F.col("ts") / 1000).otherwise(F.col("ts"))
    df = df.withColumn("event_time", secs.cast("timestamp"))
    df = df.select(*SCHEMA.keys(), "event_time")

    # Deduplicate on (device_id, ts): within this batch, then against curated data
    df = df.dropDuplicates(["device_id", "ts"])
    import boto3
    from urllib.parse import urlparse

    curated = urlparse(args["CURATED_PATH"])
    objects = boto3.client("s3").list_objects_v2(
        Bucket=curated.netloc, Prefix=curated.path.lstrip("/"), MaxKeys=1
    )
    if objects.get("KeyCount", 0):
        seen = spark.read.parquet(args["CURATED_PATH"]).select("device_id", "ts").distinct()
        df = df.join(seen, ["device_id", "ts"], "left_anti")

    df = (
        df.withColumn("year", F.date_format("event_time", "yyyy"))
          .withColumn("month", F.date_format("event_time", "MM"))
          .withColumn("day", F.date_format("event_time", "dd"))
    )
    (df.write.mode("append")
       .partitionBy("year", "month", "day")
       .parquet(args["CURATED_PATH"]))
else:
    print("No new raw files to process.")

job.commit()
