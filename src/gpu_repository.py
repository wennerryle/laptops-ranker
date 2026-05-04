import os
import pathlib as path
import polars as pl


def load_gpus() -> pl.DataFrame:
    """Load GPU benchmark data from csv file."""
    dir_path = os.path.dirname(os.path.realpath(__file__))
    return pl.read_csv(
        path.Path(dir_path, "../gpu.csv"),
        null_values="NA",
        separator=";",
    )


if __name__ == "__main__":
    df = load_gpus()
    print(df)
