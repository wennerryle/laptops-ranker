"""Normalize hardware metrics and compute weighted performance scores."""

import polars as pl


# ---------------------------------------------------------------------------
# Scoring weights (tuned for frontend development / office work)
# ---------------------------------------------------------------------------

WEIGHT_RAM: float = 0.40
WEIGHT_CPU: float = 0.30
WEIGHT_SSD: float = 0.20
WEIGHT_GPU: float = 0.10


# ---------------------------------------------------------------------------
# Individual metric normalization (0–100 scale)
# ---------------------------------------------------------------------------


def percentile_rank(values: pl.Series) -> pl.Series:
    """Compute percentile rank (0–100) for a column of numeric values.

    Uses average rank for ties. Nulls get 0.
    """
    n = len(values)
    valid_mask = values.is_not_null()
    n_valid = int(valid_mask.sum())

    if n_valid <= 1:
        return pl.Series("pct", [0.0] * n, dtype=pl.Float64)

    # Rank within the full series (nulls ranked last)
    ranks = values.rank(method="average", descending=False)

    # percentile = (rank - 1) / (n_valid - 1) * 100
    pcts = ((ranks - 1) / (n_valid - 1) * 100).clip(0, 100)

    # Set nulls to 0 using zip_with
    zeros = pl.Series("z", [0.0] * n, dtype=pl.Float64)
    pcts = pcts.cast(pl.Float64).zip_with(valid_mask, zeros)

    return pcts


# ---------------------------------------------------------------------------
# Composite scoring
# ---------------------------------------------------------------------------


def compute_scores(df: pl.DataFrame) -> pl.DataFrame:
    """Add normalized scores and composite score to notebooks DataFrame.

    Expects columns: cpu_mark, gpu_mark, ram_gb, ssd_gb
    Adds columns: cpu_score, gpu_score, ram_score, ssd_score, total_score
    """
    # RAM score: clamp(GB / 32 * 100, 0, 100), null -> 0
    df = df.with_columns(
        ram_score=pl.when(pl.col("ram_gb").is_not_null())
        .then((pl.col("ram_gb") / 32.0 * 100.0).clip(0.0, 100.0))
        .otherwise(pl.lit(0.0)),
    )

    # SSD score: capacity-based tiers, null -> 0
    df = df.with_columns(
        ssd_score=pl.when(pl.col("ssd_gb").is_null())
        .then(pl.lit(0.0))
        .when(pl.col("ssd_gb") >= 1024)
        .then(pl.lit(100.0))
        .when(pl.col("ssd_gb") >= 512)
        .then(pl.lit(75.0))
        .when(pl.col("ssd_gb") >= 256)
        .then(pl.lit(50.0))
        .when(pl.col("ssd_gb") >= 128)
        .then(pl.lit(25.0))
        .otherwise(pl.lit(0.0)),
    )

    # CPU percentile score (relative to matched dataset)
    valid_cpu = df.filter(pl.col("cpu_mark").is_not_null())
    if valid_cpu.height > 1:
        cpu_pcts = percentile_rank(df["cpu_mark"])
        df = df.with_columns(cpu_score=cpu_pcts)
    else:
        df = df.with_columns(cpu_score=pl.lit(0.0, dtype=pl.Float64))

    # GPU percentile score (relative to matched dataset)
    valid_gpu = df.filter(pl.col("gpu_mark").is_not_null())
    if valid_gpu.height > 1:
        gpu_pcts = percentile_rank(df["gpu_mark"])
        df = df.with_columns(gpu_score=gpu_pcts)
    else:
        df = df.with_columns(gpu_score=pl.lit(0.0, dtype=pl.Float64))

    # Composite weighted score
    df = df.with_columns(
        total_score=(
            WEIGHT_RAM * pl.col("ram_score")
            + WEIGHT_CPU * pl.col("cpu_score")
            + WEIGHT_SSD * pl.col("ssd_score")
            + WEIGHT_GPU * pl.col("gpu_score")
        ).round(1),
    )

    return df


def compute_value_score(df: pl.DataFrame) -> pl.DataFrame:
    """Add value score (performance per ruble) to notebooks DataFrame.

    Expects columns: total_score, price (effective price)
    Adds column: value_score
    """
    df = df.with_columns(
        value_score=(
            pl.col("total_score") / (pl.col("price") / 1000.0)
        ).round(2),
    )
    return df
