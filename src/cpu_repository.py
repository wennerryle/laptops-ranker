import os
import pathlib as path
import polars as pl


def load_cpus() -> pl.DataFrame:
    """Load CPU benchmark data from csv file."""
    dir_path = os.path.dirname(os.path.realpath(__file__))
    df = pl.read_csv(
        path.Path(dir_path, "../cpu.csv"),
        null_values="NA",
        separator=";",
    )
    # Clean comma-formatted numbers in mark column (e.g., "2,430" -> 2430)
    df = df.with_columns(
        pl.col("mark")
        .str.replace_all(",", "")
        .cast(pl.Float64, strict=False),
    )
    return df


if __name__ == "__main__":
    df = load_cpus()
    print(df)
