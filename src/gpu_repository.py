import os
import pathlib as path
import polars as pl

dir_path = os.path.dirname(os.path.realpath(__file__))

df_gpus = pl.read_csv(
    path.Path(dir_path, "../gpu.csv"),
    null_values="NA",
    separator=";"
)

print(df_gpus);