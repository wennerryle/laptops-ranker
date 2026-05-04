"""Fuzzy match extracted CPU/GPU names against benchmark databases.

Uses rapidfuzz to find the best match with configurable threshold.
Normalizes names before matching to handle naming convention differences.
"""

import re

import polars as pl
from rapidfuzz import process, fuzz


# ---------------------------------------------------------------------------
# Name normalization
# ---------------------------------------------------------------------------


def normalize_cpu_query(text: str) -> str:
    """Normalize extracted CPU name for matching against benchmark DB."""
    s = text.strip()
    # "AMD Ryzen 7 H 255" → "AMD Ryzen 7 H255"
    s = re.sub(r"(\bH\b)\s+(\d)", r"\1\2", s)
    return s


def normalize_cpu_db(text: str) -> str:
    """Normalize CPU benchmark DB name for matching."""
    s = text.strip()
    # Strip clock speed: "@ 2.40GHz" or "@2.40GHz"
    s = re.sub(r"\s*@\s*[\d.]+\s*(?:MHz|GHz)", "", s)
    # "Apple M1 8 Core 3200 MHz" → "Apple M1 8 Core" (already stripped MHz above)
    s = re.sub(r"\s+\d+\s+Core\s*$", "", s)
    return s.strip()


def normalize_gpu_query(text: str) -> str:
    """Normalize extracted GPU name for matching against benchmark DB."""
    s = text.strip()
    # "NVIDIA GeForce RTX 5060" → "GeForce RTX 5060"
    s = re.sub(r"^NVIDIA\s+", "", s, flags=re.IGNORECASE)
    return s


def normalize_gpu_db(text: str) -> str:
    """Normalize GPU benchmark DB name for matching."""
    s = text.strip()
    # "GeForce RTX 5060 Laptop GPU" → "GeForce RTX 5060"
    s = re.sub(r"\s+Laptop\s+GPU\s*$", "", s, flags=re.IGNORECASE)
    # "GeForce RTX 3050 4GB Laptop GPU" → strip VRAM too
    s = re.sub(r"\s+\d+\s*GB\s*$", "", s, flags=re.IGNORECASE)
    # "GeForce GTX 1050 Ti (Mobile)" → "GeForce GTX 1050 Ti"
    s = re.sub(r"\s*\((?:Mobile|Max-Q(?:\s+Design)?)\)\s*$", "", s, flags=re.IGNORECASE)
    return s.strip()


# ---------------------------------------------------------------------------
# Matcher
# ---------------------------------------------------------------------------

# Minimum fuzzy score to accept a match (0-100)
DEFAULT_MATCH_THRESHOLD = 75


class BenchmarkMatcher:
    """Matches extracted hardware names against benchmark databases."""

    def __init__(
        self,
        cpu_db: pl.DataFrame,
        gpu_db: pl.DataFrame,
        match_threshold: int = DEFAULT_MATCH_THRESHOLD,
    ):
        self.cpu_db = cpu_db
        self.gpu_db = gpu_db
        self.match_threshold = match_threshold

        # Pre-normalize benchmark DB names (plain string lists for rapidfuzz)
        self.cpu_norm_names: list[str] = []
        self.cpu_norm_to_original: dict[str, str] = {}
        for row in cpu_db.iter_rows(named=True):
            norm = normalize_cpu_db(row["name"])
            self.cpu_norm_names.append(norm)
            self.cpu_norm_to_original[norm] = row["name"]

        self.gpu_norm_names: list[str] = []
        self.gpu_norm_to_original: dict[str, str] = {}
        for row in gpu_db.iter_rows(named=True):
            norm = normalize_gpu_db(row["name"])
            self.gpu_norm_names.append(norm)
            self.gpu_norm_to_original[norm] = row["name"]

        # Build lookup dicts for mark values (keyed by original DB name)
        self.cpu_mark: dict[str, float] = {}
        for row in cpu_db.iter_rows(named=True):
            mark = row.get("mark")
            if mark is not None:
                try:
                    self.cpu_mark[row["name"]] = float(mark)
                except (ValueError, TypeError):
                    pass

        self.gpu_mark: dict[str, float] = {}
        for row in gpu_db.iter_rows(named=True):
            mark = row.get("passmarkG3dMark")
            if mark is not None:
                try:
                    self.gpu_mark[row["name"]] = float(mark)
                except (ValueError, TypeError):
                    pass

    def match_cpu(self, cpu_query: str) -> tuple[str | None, float | None]:
        """Match CPU name against benchmark DB.

        Returns (db_name, mark) or (None, None) if no match.
        """
        if cpu_query is None:
            return None, None

        query = normalize_cpu_query(cpu_query)

        result = process.extractOne(
            query,
            self.cpu_norm_names,
            scorer=fuzz.ratio,
            score_cutoff=self.match_threshold,
        )

        if result is None:
            return None, None

        matched_norm = result[0]
        db_name = self.cpu_norm_to_original.get(matched_norm)
        mark = self.cpu_mark.get(db_name) if db_name else None

        return db_name, mark

    def match_gpu(self, gpu_query: str) -> tuple[str | None, float | None]:
        """Match GPU name against benchmark DB.

        Returns (db_name, mark) or (None, None) if no match.
        """
        if gpu_query is None:
            return None, None

        query = normalize_gpu_query(gpu_query)

        result = process.extractOne(
            query,
            self.gpu_norm_names,
            scorer=fuzz.ratio,
            score_cutoff=self.match_threshold,
        )

        if result is None:
            return None, None

        matched_norm = result[0]
        db_name = self.gpu_norm_to_original.get(matched_norm)
        mark = self.gpu_mark.get(db_name) if db_name else None

        return db_name, mark
