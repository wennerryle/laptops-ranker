# Notebook Ranking Pipeline

## Goal

Build a pipeline that loads notebook listings from Ozon and Wildberries, extracts hardware specs (CPU, GPU, RAM, SSD) from product names, matches them against Passmark benchmark databases, and produces a ranked list optimized for frontend development work.

## Data Sources

| Source | File | Rows | Key Fields |
|---|---|---|---|
| CPU benchmarks | `cpu.csv` | 5,872 | `name`, `mark`, `rank` |
| GPU benchmarks | `gpu.csv` | 2,808 | `name`, `passmarkG3dMark`, `rank` |
| Ozon notebooks | `notebooks_ozon.xlsx` | 2,512 | `name`, `price`, `specialPrice`, `rating`, `reviews` |
| WB notebooks | `notebooks_wb.xlsx` | 4,996 | `name`, `price`, `specialPrice`, `rating`, `reviews`, `Brand` |

## Scoring Formula

For frontend development / office work:

```
score = 0.40 × RAM_norm + 0.30 × CPU_norm + 0.20 × SSD_norm + 0.10 × GPU_norm
```

- **RAM (40%)** — VS Code, Chrome, Slack, Node.js eat 16GB quickly
- **CPU (30%)** — npm install, webpack/vite build speed
- **SSD (20%)** — node_modules read/write speed, only NVMe from 500GB+
- **GPU (10%)** — nice to have, not critical for frontend dev

## Pipeline Architecture

```mermaid
flowchart TD
    A[Load Data Sources] --> B[Parse Notebook Names]
    B --> C[Extract CPU candidates]
    B --> D[Extract GPU candidates]
    B --> E[Extract RAM amount]
    B --> F[Extract SSD info]
    C --> G[Fuzzy Match CPU vs cpu.csv]
    D --> H[Fuzzy Match GPU vs gpu.csv]
    G --> I[Normalize CPU mark to 0-100]
    H --> J[Normalize GPU mark to 0-100]
    E --> K[Score RAM: 8GB=25, 16GB=50, 32GB+=100]
    F --> L[Score SSD: type + capacity tiers]
    I --> M[Apply Weights]
    J --> M
    K --> M
    L --> M
    M --> N[Filter: drop if no CPU or GPU match]
    N --> O[Rank by performance score]
    N --> P[Rank by value: score / price]
    O --> Q[Output top notebooks]
    P --> Q
```

## Module Structure

```
src/
  cpu_repository.py    # refactor: return DataFrame instead of print
  gpu_repository.py    # refactor: return DataFrame instead of print
  ozon.py              # refactor: return DataFrame instead of print
  wb.py                # refactor: return DataFrame instead of print
  schemas.py           # extend with new fields
  parser.py            # NEW: regex extraction from notebook names
  matcher.py           # NEW: fuzzy match vs benchmark DBs using rapidfuzz
  scorer.py            # NEW: normalize + weighted score calculation
  ranker.py            # NEW: orchestration pipeline + main entry point
```

## Parsing Strategy

### CPU Extraction Patterns

- `Intel Core i[3579]-XXXXX` → e.g., `i7-13700H`
- `AMD Ryzen [3579] XXXX` → e.g., `Ryzen 5 5600H`
- `Apple M[1-5]` → e.g., `M5`
- `Intel Celeron NXXXX`, `Intel Pentium`
- Abbreviated forms: `R5 5600H`, `i5-12450H`

### GPU Extraction Patterns

- `RTX XXXX`, `GTX XXXX` → NVIDIA
- `Radeon RX XXXX`, `Radeon XXXX` → AMD
- `Iris Xe`, `UHD Graphics XXXX` → Intel integrated
- `Apple M[1-5]` GPU → deduced from CPU

### RAM Extraction

- Pattern: `(\d+)\s*(?:GB|ГБ|гб)` → integer GB value

### SSD Extraction

- Pattern: `(\d+)\s*(?:GB|ГБ|TB|ТБ)` + `SSD|NVMe|PCIe` keywords

## Matching Strategy

1. Extract candidate CPU/GPU text fragments from notebook name using regex
2. For each candidate, run `rapidfuzz.process.extract()` against benchmark DB names
3. Accept match only if `score >= 80` (tunable threshold)
4. If no match passes threshold → mark as unmatched → filtered out later

## Scoring Details

| Metric | Normalization | Notes |
|---|---|---|
| CPU mark | Log-scale 0-100 based on percentile rank across all matched notebooks | Higher Passmark = better |
| GPU mark | Log-scale 0-100 based on percentile rank across all matched notebooks | Higher G3D = better |
| RAM | `clamp(GB / 32 * 100, 0, 100)` | 8GB=25, 16GB=50, 32GB=100 |
| SSD | `NVMe 1TB+=100, NVMe 512GB=75, NVMe 256GB=50, SATA 512GB=40, SATA 256GB=25, unknown=0` | Capacity tiers |

## Output

Top-N table with columns: `rank`, `name`, `source` (Ozon/WB), `price`, `cpu`, `cpu_mark`, `gpu`, `gpu_mark`, `ram`, `ssd`, `score`, `value_score`, `url`

## Known Limitations

- Many WB notebook names are too generic (e.g., "Ноутбук 32ГБ 2ТБ SSD Intel мощ…") — these will be filtered out because CPU/GPU cannot be reliably identified
- Display refresh rate and battery life cannot be extracted from product names — would need detailed specs from product pages
- Matching is approximate — some false positives/negatives are expected, tunable via threshold
