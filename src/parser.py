"""Extract CPU, GPU, RAM, SSD specs from notebook product names.

Ozon names are well-structured: "Brand Model Type Size, CPU, RAM X ГБ, SSD X ГБ, GPU, OS, ..."
WB names are less predictable and may contain abbreviated or missing specs.
"""

import html
import re


def decode_html(text: str) -> str:
    """Decode HTML entities like &#34; → \"."""
    return html.unescape(text)


def _strip_trailing_punct(s: str) -> str:
    """Strip trailing commas, periods, semicolons."""
    return s.rstrip(",.;: ")


# ---------------------------------------------------------------------------
# RAM + SSD extraction (paired logic for WB-style names)
# ---------------------------------------------------------------------------


def extract_ram_and_ssd(text: str) -> tuple[int | None, int | None]:
    """Extract RAM and SSD sizes in GB from text.

    Returns (ram_gb, ssd_gb).
    Uses multiple strategies ordered by specificity.
    """
    ram: int | None = None
    ssd: int | None = None

    # Strategy 1: Ozon-style "RAM 16 ГБ, SSD 512 ГБ"
    ram_m = re.search(r"\bRAM\s+(\d+)\s*ГБ\b", text, re.IGNORECASE)
    if ram_m:
        ram = int(ram_m.group(1))

    # SSD patterns (check TB first, then GB)
    ssd_tb = re.search(r"\bSSD\s+(\d+)\s*[ТT][БбB]\b", text, re.IGNORECASE)
    if ssd_tb:
        ssd = int(ssd_tb.group(1)) * 1024

    if ssd is None:
        ssd_gb = re.search(r"\bSSD[,\s]+(?:eMMC\s+)?(\d+)\s*(?:ГБ|GB)\b", text, re.IGNORECASE)
        if ssd_gb:
            ssd = int(ssd_gb.group(1))

    # If both found, we're done
    if ram is not None and ssd is not None:
        return ram, ssd

    # Strategy 2: "X ГБ +Y ГБ" or "XГБ+YГБ" (WB style)
    plus_m = re.search(r"(\d+)\s*ГБ\s*\+\s*(\d+)\s*(?:ГБ|GB)", text, re.IGNORECASE)
    if plus_m:
        if ram is None:
            ram = int(plus_m.group(1))
        if ssd is None:
            ssd = int(plus_m.group(2))

    if ram is not None and ssd is not None:
        return ram, ssd

    # Strategy 3: "16ГБ 512ГБ" paired without + (WB style, e.g. "16ГБ 512ГБ для работы")
    if ram is None or ssd is None:
        pair_m = re.search(r"(\d+)\s*[Гг]Б\s+(\d+)\s*(?:ГБ|GB|гб)", text, re.IGNORECASE)
        if pair_m:
            if ram is None:
                ram = int(pair_m.group(1))
            if ssd is None:
                ssd = int(pair_m.group(2))

    return ram, ssd


# ---------------------------------------------------------------------------
# CPU extraction (order matters — more specific patterns first)
# ---------------------------------------------------------------------------

# Intel Core Ultra (e.g. "Intel Core Ultra 7 255HX", "Intel Core Ultra 5 125H")
_P_CPU_INTEL_CORE_ULTRA = re.compile(
    r"Intel\s+Core\s+Ultra\s+\d+\s+[A-Za-z0-9]+",
    re.IGNORECASE,
)

# Intel Core (e.g. "Intel Core i7-14650HX", "Intel Core i5-8300H", "Intel Core i3-1215U")
# Requires dash + digits to avoid matching bare "i7" without model number
_P_CPU_INTEL_CORE = re.compile(
    r"Intel\s+Core\s+i[3579]-\d+\S*",
    re.IGNORECASE,
)

# Intel Celeron / Pentium (e.g. "Intel Celeron N3350", "Intel Pentium Silver N5030")
# Model: ASCII-only chars, min 4 chars, must contain both a letter AND a digit.
# This prevents capturing garbage like "2ТБ" (Cyrillic, too short) or "i5уровень"
# ("i5" only 2 chars before Cyrillic stops the match).
_P_CPU_INTEL_CELERON = re.compile(
    r"Intel\s+(?:Celeron|Pentium(?:\s+Silver)?)\s+(?=[A-Za-z0-9\-._@]*[A-Za-z])(?=[A-Za-z0-9\-._@]*\d)[A-Za-z0-9\-._@]{4,}",
    re.IGNORECASE,
)

# Intel N-series with "Alder Lake" prefix (e.g. "Intel Alder Lake N95")
_P_CPU_INTEL_ALDER_LAKE = re.compile(
    r"Intel\s+Alder\s+Lake\s+N\d+",
    re.IGNORECASE,
)

# Intel N-series standalone (e.g. "Intel N95", "Intel N150", "Intel N5095", "Intel N4000")
_P_CPU_INTEL_N = re.compile(
    r"\bIntel\s+N\d+\b",
    re.IGNORECASE,
)

# AMD Ryzen (e.g. "AMD Ryzen 7 H255", "AMD Ryzen 5 2500U", "AMD Ryzen 7 5825U",
#             "AMD Ryzen 5 5600H", "AMD Ryzen 7 7840HS", "AMD Ryzen 7 H 255",
#             "AMD Ryzen 9 HX 370")
# Optional letter prefix (H, HX, HS, U) + 3-4 digits + optional trailing letters.
# Requiring 3+ digits prevents capturing RAM values like "16" from "AMD Ryzen 5 16 ГБ".
_P_CPU_AMD_RYZEN = re.compile(
    r"AMD\s+Ryzen\s+\d+\s+(?:(?:HX|HS|H|U)\s+)?\d{3,4}[A-Za-z]*",
    re.IGNORECASE,
)

# Apple M-series (e.g. "Apple M5", "Apple M3 Pro")
_P_CPU_APPLE = re.compile(
    r"\bApple\s+M\d+\s*(?:Pro|Max|Ultra)?\b",
    re.IGNORECASE,
)

# Qualcomm Snapdragon (e.g. "Qualcomm Snapdragon X X1-26-100")
_P_CPU_QUALCOMM = re.compile(
    r"Qualcomm\s+Snapdragon\s+\S+(?:\s+\S+)?",
    re.IGNORECASE,
)

_CPU_PATTERNS: list[re.Pattern] = [
    _P_CPU_INTEL_CORE_ULTRA,
    _P_CPU_INTEL_CORE,
    _P_CPU_INTEL_CELERON,
    _P_CPU_INTEL_ALDER_LAKE,
    _P_CPU_INTEL_N,
    _P_CPU_AMD_RYZEN,
    _P_CPU_APPLE,
    _P_CPU_QUALCOMM,
]


def extract_cpu(text: str) -> str | None:
    """Extract CPU model name from text. Returns raw text for fuzzy matching."""
    for pattern in _CPU_PATTERNS:
        m = pattern.search(text)
        if m:
            return _strip_trailing_punct(m.group(0).strip())
    return None


def extract_cpu_wb_fallback(text: str) -> str | None:
    """Extract abbreviated CPU from WB names as a fallback."""
    # Try "i5-1240P" style (requires dash + 4 digits minimum)
    m = re.search(r"(?<!\w)(i[3579]-\d{4}\w*)", text, re.IGNORECASE)
    if m:
        return f"Intel Core {m.group(1)}"

    # Try "N5095" standalone (must not be part of a longer word)
    m = re.search(r"(?<!\w)(N\d{3,5})(?!\w)", text, re.IGNORECASE)
    if m:
        return f"Intel {m.group(1)}"

    # Try "AMD R5 5500U" / "AMD R7 7840HS" style (require model digits)
    m = re.search(r"\bAMD\s+R([357])\s*\d{3,}", text, re.IGNORECASE)
    if m:
        return f"AMD Ryzen {m.group(1)}"

    return None


# ---------------------------------------------------------------------------
# GPU extraction
# ---------------------------------------------------------------------------

# NVIDIA GeForce RTX/GTX/MX with model (captures Ti, Super, etc.)
_P_GPU_NVIDIA_GF = re.compile(
    r"NVIDIA\s+GeForce\s+(RTX|GTX|MX)\s+\d+(?:\s*Ti)?(?:\s*Super)?",
    re.IGNORECASE,
)

# NVIDIA without GeForce prefix (e.g. "NVIDIA GTX 1060-P106")
_P_GPU_NVIDIA_NO_GF = re.compile(
    r"NVIDIA\s+(RTX|GTX|MX)\s+\S+",
    re.IGNORECASE,
)

# AMD Radeon with optional model number (e.g. "AMD Radeon 780M", "AMD Radeon Graphics",
#                                     "AMD Radeon RX 6600M")
_P_GPU_AMD = re.compile(
    r"AMD\s+Radeon\s+(?:RX\s+)?\S+",
    re.IGNORECASE,
)

# Intel integrated graphics (UHD, Iris Xe, Arc, HD)
_P_GPU_INTEL = re.compile(
    r"Intel\s+(?:UHD\s+Graphics(?:\s+\d+)?|Iris\s+Xe\s+Graphics|Arc\s+Graphics|HD\s+Graphics\s+\d+)",
    re.IGNORECASE,
)

# Qualcomm Adreno
_P_GPU_QUALCOMM = re.compile(
    r"Qualcomm\s+Adreno",
    re.IGNORECASE,
)

_GPU_PATTERNS: list[re.Pattern] = [
    _P_GPU_NVIDIA_GF,
    _P_GPU_NVIDIA_NO_GF,
    _P_GPU_AMD,
    _P_GPU_INTEL,
    _P_GPU_QUALCOMM,
]


def extract_gpu(text: str) -> str | None:
    """Extract GPU model name from text. Returns raw text for fuzzy matching."""
    for pattern in _GPU_PATTERNS:
        m = pattern.search(text)
        if m:
            raw = _strip_trailing_punct(m.group(0).strip())
            # Strip "для ноутбуков" suffix
            raw = re.sub(r"\s+для\s+ноутбуков", "", raw, flags=re.IGNORECASE)
            # Strip VRAM suffix like "(4 Гб)"
            raw = re.sub(r"\s*\(\d+\s*Г[Бб]\)\s*", "", raw)
            return raw
    return None


def infer_gpu_from_cpu(cpu: str | None) -> str | None:
    """Infer integrated GPU from CPU model when no discrete GPU is found."""
    if cpu is None:
        return None
    cpu_upper = cpu.upper()

    # Apple M-series: integrated Apple GPU
    if re.match(r"Apple\s+M\d+", cpu, re.IGNORECASE):
        return cpu  # same name used in GPU benchmark DB

    # Intel Core with Iris Xe (11th+ gen mobile)
    if re.search(r"Intel\s+Core\s+i[3579]-\d{4}[A-Z]", cpu, re.IGNORECASE):
        return "Intel Iris Xe Graphics"

    # AMD Ryzen with Radeon (most mobile Ryzen have integrated Radeon)
    if re.search(r"AMD\s+Ryzen\s+\d+", cpu, re.IGNORECASE):
        return "AMD Radeon Graphics"

    # Intel N-series: Intel UHD
    if re.search(r"Intel\s+N\d+", cpu, re.IGNORECASE):
        return "Intel UHD Graphics"

    # Intel Celeron/Pentium: Intel HD/UHD
    if re.search(r"Intel\s+(?:Celeron|Pentium)", cpu, re.IGNORECASE):
        return "Intel HD Graphics"

    return None


# ---------------------------------------------------------------------------
# Main parser
# ---------------------------------------------------------------------------


def parse_name(name: str, source: str = "ozon") -> dict:
    """Parse notebook product name to extract hardware specs.

    Returns dict with: cpu, gpu, ram_gb, ssd_gb.
    Values are None if not found.
    """
    text = decode_html(name)

    cpu = extract_cpu(text)
    if cpu is None:
        cpu = extract_cpu_wb_fallback(text)

    gpu = extract_gpu(text)
    if gpu is None:
        gpu = infer_gpu_from_cpu(cpu)

    ram_gb, ssd_gb = extract_ram_and_ssd(text)

    return {
        "cpu": cpu,
        "gpu": gpu,
        "ram_gb": ram_gb,
        "ssd_gb": ssd_gb,
    }
