import os
import pathlib as path
import polars as pl

dir_path = os.path.dirname(os.path.realpath(__file__))

ozon_notebooks = pl.read_excel(
    path.Path(dir_path, "../notebooks_ozon.xlsx"),
)

print(ozon_notebooks);