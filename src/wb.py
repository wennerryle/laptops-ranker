import os
import pathlib as path
import polars as pl


def load_wb() -> pl.DataFrame:
    """Load Wildberries notebook listings from xlsx file."""
    dir_path = os.path.dirname(os.path.realpath(__file__))
    df = pl.read_excel(
        path.Path(dir_path, "../notebooks_wb.xlsx"),
    )
    # Add source column for tracking
    df = df.with_columns(pl.lit("wb").alias("source"))
    return df


if __name__ == "__main__":
    df = load_wb()
    print(df)
