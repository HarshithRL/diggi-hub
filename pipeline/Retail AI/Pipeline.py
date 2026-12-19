# Databricks notebook source
# MAGIC %md
# MAGIC ### Considered Sources and Data

# COMMAND ----------

from pyspark.sql.functions import regexp_extract, col

base_path = "/Volumes/harshith_r/bronze/landing/northvale/bronze/"

# Recursively list all files using binaryFile format (fast, Spark-distributed)
files_df = (
    spark.read.format("binaryFile")
    .option("recursiveFileLookup", "true")
    .load(base_path)
    .select("path", "length", "modificationTime")
)

# Extract the folder name (last directory component) and file name from each file path
files_df = files_df.withColumn(
    "full_folder",
    regexp_extract("path", r"^(.*)/[^/]+$", 1)
).withColumn(
    "folder",
    regexp_extract("path", r"/([^/]+)/[^/]+$", 1)
).withColumn(
    "file_name",
    regexp_extract("path", r"/([^/]+)$", 1)
)

# Group by folder and collect file names as a list (folder -> [file_names])
from pyspark.sql.functions import collect_list

result_df = files_df.groupBy("folder").agg(collect_list("file_name").alias("file_names"))

# Convert to a Python dictionary: {folder_name: [file_names]}
folder_file_map = {row["folder"]: row["file_names"] for row in result_df.collect()}

# Extract source and table from the path: .../source/table/file
files_df = files_df.withColumn(
    "source",
    regexp_extract("path", r"/([^/]+)/[^/]+/[^/]+$", 1)
).withColumn(
    "table",
    regexp_extract("path", r"/([^/]+)/[^/]+$", 1)
)

from pyspark.sql.functions import collect_list, struct

# Group by source and table, collect file names
result_df = files_df.groupBy("source", "table").agg(collect_list("file_name").alias("file_names"))

# Build nested dict: {source: {table: [file_names]}}
from collections import defaultdict
source_table_map = defaultdict(dict)
for row in result_df.collect():
    source_table_map[row["source"]][row["table"]] = row["file_names"]

# Display in the requested format: source : table : [file names]
for source in sorted(source_table_map):
    print(f"📁 {source}")
    for table in sorted(source_table_map[source]):
        files = source_table_map[source][table]
        print(f"   📂 {table} : {files}")
    print()

source_table_map

# COMMAND ----------



# COMMAND ----------

# MAGIC %md
# MAGIC ### Source to bronze

# COMMAND ----------

