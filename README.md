# Notebook Ranking Pipeline

Пайплайн для ранжирования ноутбуков с [Ozon](https://ozon.ru) и [Wildberries](https://wildberries.ru) по производительности для frontend-разработки.

Загружает каталоги ноутбуков, извлекает характеристики (CPU, GPU, RAM, SSD) из названий товаров, мэтчит их с бенчмарками Passmark и строит рейтинг по взвешенной оценке.

## Установка

```bash
uv sync
```

## Источники данных

- CPU Rank: https://www.cpubenchmark.net/cpu-list/all
- GPU Rank: https://www.videocardbenchmark.net/gpu_list.php
- Ozon & Wb: https://chromewebstore.google.com/detail/market-ninja-%D0%B0%D0%BD%D0%B0%D0%BB%D0%B8%D1%82%D0%B8%D0%BA%D0%B0-%D0%B8/kplkdiajcfmgalajncepldhihbhkninm?hl=en

## Использование

```bash
# Топ-30 по производительности (по умолчанию)
uv run python main.py

# Топ-50 по производительности
uv run python main.py -n 50

# Топ-20 по соотношению цена/качество
uv run python main.py -n 20 -s value
```

## Как работает

```mermaid
flowchart LR
    A[cpu.csv<br/>gpu.csv<br/>ozon.xlsx<br/>wb.xlsx] --> B[Parse<br/>regex extraction]
    B --> C[Match<br/>rapidfuzz vs benchmarks]
    C --> D[Filter<br/>cpu_mark ≥ 6000<br/>RAM 8–64 GB<br/>SSD 256–2048 GB]
    D --> E[Score<br/>weighted composite]
    E --> F[Rank<br/>performance / value]
```

### 1. Загрузка данных

| Источник | Записей | Файл |
|---|---|---|
| CPU бенчмарки | 5 872 | `cpu.csv` |
| GPU бенчмарки | 2 808 | `gpu.csv` |
| Ozon ноутбуки | 2 512 | `notebooks_ozon.xlsx` |
| Wildberries ноутбуки | 4 996 | `notebooks_wb.xlsx` |
| **Итого** | **7 508** | |

### 2. Извлечение характеристик

Парсер извлекает CPU, GPU, RAM, SSD из названий товаров через regex:

- **CPU** — `Intel Core Ultra 9 275HX`, `AMD Ryzen 7 7840HS`, `Apple M5`
- **GPU** — `RTX 5060`, `Radeon RX 6600M`, `Iris Xe Graphics`
- **RAM/SSD** — `16 ГБ + 512 ГБ`, `RAM 32 ГБ, SSD 1024 ГБ`

Ozon: структурированные названия, парсинг надёжный.
Wildberries: частично структурированные, нужен fallback-парсер.

### 3. Мэтчинг с бенчмарками

Fuzzy match через `rapidfuzz` (threshold ≥ 75). Имена нормализуются перед сравнением:
- Strip clock speed (`@ 2.40GHz`)
- Strip `Laptop GPU`, `(Mobile)`, VRAM
- Fix spacing (`H 255` → `H255`)

### 4. Фильтрация

| Критерий | Порог | Зачем |
|---|---|---|
| CPU mark | ≥ 6 000 | Отсекает Celeron/Pentium/N-серии ниже i3 |
| RAM | 8–64 GB | Отсекает мусор (128 GB — фейк) и слабые (≤4 GB) |
| SSD | 256–2048 GB | Отсекает фейк (2+ TB) и слабые (≤128 GB) |
| Цена | > 0 | Убирает товары без цены |

Результат: ~7 500 → ~1 700 валидных (23%).

### 5. Скоринг

Взвешенный composite score для frontend-разработки:

```
score = 0.40 × RAM + 0.30 × CPU + 0.20 × SSD + 0.10 × GPU
```

| Метрика | Вес | Нормализация | Обоснование |
|---|---|---|---|
| RAM | 40% | `clamp(GB / 32 × 100, 0, 100)` | VS Code + Chrome + Slack + Node.js |
| CPU | 30% | Percentile rank Passmark | `npm install`, webpack/vite builds |
| SSD | 20% | Tier-based (256→25, 512→75, 1024→100) | `node_modules`, проектные файлы |
| GPU | 10% | Percentile rank Passmark G3D | Ненеобходим, но приятен |

**Value score** = `total_score / (price / 1000)` — оценка на каждый потраченный 1 000₽.

### 6. Результат

Таблица с колонками: `rank`, `name`, `source`, `price`, `cpu`, `cpu_mark`, `gpu`, `gpu_mark`, `ram_gb`, `ssd_gb`, `total_score`, `value_score`, `url`.

## Структура проекта

```
src/
  cpu_repository.py  — загрузка CPU бенчмарков из csv
  gpu_repository.py  — загрузка GPU бенчмарков из csv
  ozon.py            — загрузка каталога Ozon из xlsx
  wb.py              — загрузка каталога Wildberries из xlsx
  parser.py          — regex-извлечение CPU/GPU/RAM/SSD
  matcher.py         — fuzzy match через rapidfuzz
  scorer.py          — нормализация и composite score
  ranker.py          — оркестрация пайплайна, фильтрация
  main.py            — CLI entry point
  schemas.py         — (устарел) Pydantic схемы
```

## Проблемы и ограничения

### Парсинг

- **Apple M5 GPU** — нет `Apple M5` в `gpu.csv`, GPU не мэтчится
- **AMD Ryzen AI (Zen 5)** — паттерн `AMD Ryzen AI HX 370` не обрабатывается
- **Intel N95/N200** — fuzzy match иногда мэтчит N4200→N200 (mark 4590 вместо 2157)
- **Мусорные названия WB** — `"Ноутбук для работы 32ГБ 2ТБ"` с N4200 за 11k₽ — цены и характеристики фейковые, фильтр по cpu_mark отсекает часть, но не все

### Скоринг

- **Percentile rank** — относительная метрика, при изменении выборки перестраивается. Возможно лучше absolute scaling
- **Нет дедупликации** — один и тот же ноут может быть и на Ozon, и на WB с разной ценой
- **Нет данных о дисплее** — Hz и размер важны для dev-опыта, но не извлекаются из названия

### Данные

- **Статичные файлы** — каталоги `notebooks_ozon.xlsx` / `notebooks_wb.xlsx` не обновляются автоматически
- **Скраппинг заблокирован** — Ozon и WB используют Cloudflare antibot, нужны Playwright или прокси
- **Нет типов SSD** — NVMe vs SATA неизвестны, все считаются равными при одинаковой ёмкости

## Лицензия

MIT
