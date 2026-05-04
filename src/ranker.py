"""Orchestration pipeline: load data, parse specs, match benchmarks, score, rank."""

import polars as pl

from src.cpu_repository import load_cpus
from src.gpu_repository import load_gpus
from src.ozon import load_ozon
from src.wb import load_wb
from src.parser import parse_name
from src.matcher import BenchmarkMatcher
from src.scorer import compute_scores, compute_value_score


def load_notebooks() -> pl.DataFrame:
    """Load and merge notebook listings from all sources."""
    ozon = load_ozon()
    wb = load_wb()

    # Normalize to common schema
    common_cols = ["sku", "name", "source", "price", "specialPrice", "rating", "reviews", "url", "imageCover"]

    ozon_sel = ozon.select(common_cols)
    wb_sel = wb.select(common_cols)

    return pl.concat([ozon_sel, wb_sel], how="diagonal")


def effective_price(row: dict) -> int | None:
    """Get effective price: prefer specialPrice (sale), fall back to price."""
    special = row.get("specialPrice")
    if special is not None:
        try:
            return int(special)
        except (ValueError, TypeError):
            pass
    price = row.get("price")
    if price is not None:
        try:
            return int(price)
        except (ValueError, TypeError):
            pass
    return None


def enrich_notebooks(
    df: pl.DataFrame,
    matcher: BenchmarkMatcher,
) -> pl.DataFrame:
    """Parse names, match CPU/GPU, add benchmark marks to DataFrame."""
    rows = []

    for row in df.iter_rows(named=True):
        name = row["name"]
        source = row["source"]

        # Parse specs from name
        parsed = parse_name(name, source)
        cpu_query = parsed["cpu"]
        gpu_query = parsed["gpu"]
        ram_gb = parsed["ram_gb"]
        ssd_gb = parsed["ssd_gb"]

        # Match against benchmark DBs
        cpu_db, cpu_mark = matcher.match_cpu(cpu_query)
        gpu_db, gpu_mark = matcher.match_gpu(gpu_query)

        # Compute effective price
        price = effective_price(row)

        rows.append({
            "sku": row["sku"],
            "name": name,
            "source": source,
            "price": price,
            "rating": row.get("rating"),
            "reviews": row.get("reviews"),
            "url": row["url"],
            "imageCover": row.get("imageCover"),
            # Parsed specs
            "cpu": cpu_query,
            "gpu": gpu_query,
            "ram_gb": ram_gb,
            "ssd_gb": ssd_gb,
            # Matched benchmark data
            "cpu_db": cpu_db,
            "cpu_mark": cpu_mark,
            "gpu_db": gpu_db,
            "gpu_mark": gpu_mark,
        })

    return pl.DataFrame(rows)


def filter_valid(df: pl.DataFrame) -> pl.DataFrame:
    """Filter notebooks that have usable data.

    Requires:
    - CPU match (cpu_mark not null) AND price > 0
    - cpu_mark >= 6000 (filters out weak CPUs: Celeron/Pentium/N-series below i3 level)
    - RAM: if parsed, must be 8-64 GB (filters fake 128GB and sub-8GB)
    - SSD: if parsed, must be 256-2048 GB (filters fake 2TB+ and sub-256GB)
    """
    return df.filter(
        (pl.col("cpu_mark").is_not_null())
        & (pl.col("price").is_not_null())
        & (pl.col("price") > 0)
        & (pl.col("cpu_mark") >= 6000)
        & (
            pl.col("ram_gb").is_null()
            | ((pl.col("ram_gb") >= 8) & (pl.col("ram_gb") <= 64))
        )
        & (
            pl.col("ssd_gb").is_null()
            | ((pl.col("ssd_gb") >= 256) & (pl.col("ssd_gb") <= 2048))
        ),
    )


DISPLAY_COLS = [
    "rank",
    "name",
    "source",
    "price",
    "cpu",
    "cpu_mark",
    "gpu",
    "gpu_mark",
    "ram_gb",
    "ssd_gb",
    "total_score",
    "value_score",
    "url",
]


def rank_pipeline(top_n: int = 30, sort_by: str = "performance") -> pl.DataFrame:
    """Run the full ranking pipeline.

    Args:
        top_n: Number of top notebooks to show.
        sort_by: "performance" (total_score desc) or "value" (value_score desc).

    Returns a DataFrame of top-N notebooks.
    """
    print("Loading data sources...")
    cpu_db = load_cpus()
    gpu_db = load_gpus()
    notebooks = load_notebooks()
    print(f"  CPUs: {cpu_db.height}, GPUs: {gpu_db.height}, Notebooks: {notebooks.height}")

    print("Initializing matcher...")
    matcher = BenchmarkMatcher(cpu_db, gpu_db)

    print("Parsing and matching specs...")
    enriched = enrich_notebooks(notebooks, matcher)
    print(f"  Parsed {enriched.height} notebooks")

    print("Filtering valid entries (CPU match + price)...")
    valid = filter_valid(enriched)
    print(f"  {valid.height} notebooks with CPU match and price")

    if valid.height == 0:
        print("WARNING: No valid notebooks found after filtering!")
        return valid

    print("Computing scores...")
    scored = compute_scores(valid)
    scored = compute_value_score(scored)

    if sort_by == "value":
        scored = scored.sort("value_score", descending=True)
        print(f"\nTop-{min(top_n, scored.height)} by value (score per 1k rubles):")
    else:
        scored = scored.sort("total_score", descending=True)
        print(f"\nTop-{min(top_n, scored.height)} by performance:")

    # Add rank column
    top = scored.head(top_n).with_columns(
        pl.arange(1, pl.len() + 1).alias("rank"),
    )

    display = top.select(DISPLAY_COLS)
    return display
