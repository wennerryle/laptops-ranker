"""Notebook ranking tool — find the best notebooks for frontend development."""

import argparse

from src.ranker import rank_pipeline


def main():
    parser = argparse.ArgumentParser(
        description="Rank notebooks by performance for frontend development work.",
    )
    parser.add_argument(
        "-n", "--top",
        type=int,
        default=30,
        help="Number of top notebooks to show (default: 30)",
    )
    parser.add_argument(
        "-s", "--sort",
        choices=["performance", "value"],
        default="performance",
        help="Sort by 'performance' (total_score) or 'value' (score per ruble) (default: performance)",
    )
    args = parser.parse_args()

    result = rank_pipeline(top_n=args.top, sort_by=args.sort)

    if result.height == 0:
        print("No notebooks found.")
        return

    # Print formatted results
    print(result)

    print("Result saved into output.xlsx")

    result.write_excel("./output.xlsx")


if __name__ == "__main__":
    main()
