"""Regenerate every figure in docs/figures with one command (light: about a minute).

  python scripts/make_figures.py [--tag <release-tag>] [--laptop-benchmark]

1. Makes sure the merged outputs of every quoted remote run are in results/<job>/<run>/,
   fetching the release asset with scripts/data_bundle.py if any run is missing.
2. With --laptop-benchmark, reruns the laptop RCWA timing (results/m1_rcwa_benchmark.json):
   it times the machine it runs on, so it is off by default.
3. Runs the figure scripts. Every figure uses the style of phcscint.figstyle and is
   written as PDF (for the note) and PNG (for GitHub); run IDs and the commit go into the
   file metadata. scripts/redraw_job_figures.py redraws the figures of the remote jobs
   from their merged outputs; the others are the M1 Fresnel check, the M4 angular
   transmission, the key figure and the M5 period scan.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RELEASE_TAG = "results-2026-12-06"

LIGHT_SCRIPTS = [
    ["scripts/redraw_job_figures.py"],
    ["scripts/fresnel_vs_rcwa.py"],
    [
        "scripts/plot_angular_transmission.py",
        "--lut",
        "grease:reference PhC:38931698470",
        "grease:optimised, early photons:38931708295",
        "grease:optimised, single pass:38931717766",
        "air:reference PhC:38931726855",
        "air:optimised, early photons:38949348290",
    ],
    ["scripts/key_figure.py", "--run", "grease:38936853588", "air:38953882816"],
    [
        "scripts/m5_period_scan.py",
        "--run",
        "18x4:47553061356",
        "--run",
        "36x8:47554641833",
        "--run",
        "36x8:47556646785",
        "--run",
        "72x16:47557908335",
    ],  # fmt: skip
]


def run(cmd: list[str]) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run([sys.executable, *cmd], cwd=REPO, check=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default=RELEASE_TAG, help="release holding the run outputs")
    ap.add_argument("--laptop-benchmark", action="store_true")
    args = ap.parse_args()
    run(["scripts/data_bundle.py", "fetch", "--tag", args.tag])
    if args.laptop_benchmark:
        run(["scripts/benchmark_rcwa.py"])
    for cmd in LIGHT_SCRIPTS:
        run(cmd)
    print("all figures regenerated; review `git status` and `git diff --stat docs/figures`")


if __name__ == "__main__":
    main()
