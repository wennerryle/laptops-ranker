import polars as pl
from typing import Final

# Схема для процессоров
CPU_SCHEMA: Final = {
    "name": pl.String,

    # higher is better
    "mark": pl.Float64,

    # lower is better
    "rank": pl.Int64,

    # higher is better
    "value": pl.Float64,
}

# Схема для видеокарт
GPU_SCHEMA: Final = {
    "name": pl.String,

    # higher is better
    "passmarkG3dMark": pl.Float64,

    # lower is better
    "rank": pl.Int64,

    # higher is better
    "value": pl.Float64,
    "priceUsd": pl.Float64
}

# Схема для ноутбуков
NOTEBOOK_SCHEMA: Final = {
    "sku": pl.Int64,
    "name": pl.String,
    "specialPrice": pl.Float64,
    "price": pl.Float64,
    "url": pl.String,
    "imageCover": pl.String,
    "rating": pl.Float64,
    "reviews": pl.Int64
}