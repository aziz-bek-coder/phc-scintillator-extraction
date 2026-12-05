"""One figure style for every figure in docs/figures (plotting only, no physics).

- Sizes follow two-column journals: one column 3.4 in, two columns 7.0 in.
- Serif text (STIX, matching math), 8 pt; ticks inside on all four sides; no grid.
- Every design keeps one colour and one line style in every figure (DESIGNS). The
  three hues are the validated reference categorical palette (blue, orange, aqua;
  colour-vision-deficiency check passed for all pairs); line style is the second
  encoding, so no curve is identified by colour alone. The bare face is black, dashed.
- No titles inside the figure: the caption belongs to the text. Run IDs and the git
  commit go into the file metadata instead (save()).
- Each figure is written as PDF (vector, for the note) and PNG (300 dpi, for GitHub).
"""

from __future__ import annotations

import string
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from phcscint.provenance import FIGURES_DIR, git_commit  # noqa: E402

ONE_COLUMN_IN = 3.4
TWO_COLUMN_IN = 7.0

INK = "#1a1a1a"  # text, axes and the bare face
MUTED = "#6b6b6b"  # reference lines (critical angle, transit times, thresholds)
BAND_ALPHA = 0.22

# design key -> (label, colour, line style, marker)
DESIGNS: dict[str, tuple[str, str, str, str]] = {
    "bare": ("bare face", INK, "--", "o"),
    "reference": ("reference PhC", "#2a78d6", "-", "s"),
    "early": ("optimised: early photons", "#eb6834", "-", "o"),
    "single_pass": ("optimised: single pass", "#1baf7a", "-.", "D"),
}

# ordered, non-design series (incidences, wavelengths, starts, grids): one sequential
# hue, light to dark, so order reads as order and never collides with a design colour
SEQUENTIAL = ("#9ec5f0", "#5d9ee6", "#2a78d6", "#1d5aa6", "#123d73", "#0a2447")


def design_key(name: str) -> str:
    """Design key of a case or label name used by the jobs ("reference PhC", "opt_early_...")."""
    n = name.lower()
    if "bare" in n or "flat" in n:
        return "bare"
    if "single" in n:
        return "single_pass"
    if "early" in n:
        return "early"
    if "ref" in n:
        return "reference"
    raise KeyError(name)


def style(key: str, **kw: Any) -> dict[str, Any]:
    """matplotlib keyword arguments for a design's line."""
    label, color, ls, _ = DESIGNS[key]
    return {"color": color, "ls": ls, "label": label, **kw}


def sequential(n: int) -> list[str]:
    """n colours from SEQUENTIAL, spread over its range (light to dark)."""
    if n == 1:
        return [SEQUENTIAL[3]]
    idx = [round(i * (len(SEQUENTIAL) - 1) / (n - 1)) for i in range(n)]
    return [SEQUENTIAL[i] for i in idx]


def apply() -> None:
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["STIXGeneral", "DejaVu Serif"],
            "mathtext.fontset": "stix",
            "font.size": 8,
            "axes.labelsize": 8,
            "axes.titlesize": 8,
            "legend.fontsize": 7,
            "xtick.labelsize": 7,
            "ytick.labelsize": 7,
            "axes.linewidth": 0.6,
            "axes.edgecolor": INK,
            "axes.labelcolor": INK,
            "text.color": INK,
            "xtick.color": INK,
            "ytick.color": INK,
            "xtick.direction": "in",
            "ytick.direction": "in",
            "xtick.top": True,
            "ytick.right": True,
            "xtick.minor.visible": True,
            "ytick.minor.visible": True,
            "xtick.major.size": 3,
            "ytick.major.size": 3,
            "xtick.minor.size": 1.5,
            "ytick.minor.size": 1.5,
            "xtick.major.width": 0.6,
            "ytick.major.width": 0.6,
            "xtick.minor.width": 0.5,
            "ytick.minor.width": 0.5,
            "lines.linewidth": 1.2,
            "lines.markersize": 4,
            "errorbar.capsize": 2,
            "axes.grid": False,
            "legend.frameon": False,
            "legend.handlelength": 2.2,
            "figure.dpi": 150,
            "savefig.dpi": 300,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.02,
            "pdf.fonttype": 42,
            "axes.prop_cycle": plt.cycler(color=SEQUENTIAL[2:]),
        }
    )


def figure(width_in: float = TWO_COLUMN_IN, height_in: float = 2.4, nrows: int = 1,
           ncols: int = 1, **kw: Any):  # fmt: skip
    apply()
    return plt.subplots(nrows, ncols, figsize=(width_in, height_in), squeeze=False,
                        layout="constrained", **kw)  # fmt: skip


def panel_labels(axes, x: float = -0.02, y: float = 1.02) -> None:
    """(a), (b), ... at the top left of each panel, outside the frame."""
    for ax, letter in zip(list(getattr(axes, "flat", axes)), string.ascii_lowercase, strict=False):
        ax.text(x, y, f"({letter})", transform=ax.transAxes, ha="right", va="bottom",
                fontsize=9)  # fmt: skip


def reference_line(ax, x: float | None = None, y: float | None = None, **kw: Any) -> None:
    opts = {"color": MUTED, "lw": 0.6, "ls": ":", "zorder": 0, **kw}
    if x is not None:
        ax.axvline(x, **opts)
    if y is not None:
        ax.axhline(y, **opts)


def zero_line(ax) -> None:
    ax.axhline(0, color=INK, lw=0.5, zorder=0)


def save(fig, name: str, sources: str, out_dir: Path = FIGURES_DIR) -> Path:
    """docs/figures/<name>.pdf and .png; sources (runs, result files) and the commit go
    into the metadata of both files."""
    out_dir.mkdir(parents=True, exist_ok=True)
    note = f"{sources}; commit {git_commit()}"
    fig.savefig(
        out_dir / f"{name}.pdf",
        metadata={"Subject": note, "Creator": "phcscint", "CreationDate": None},
    )
    fig.savefig(out_dir / f"{name}.png", metadata={"Description": note})
    plt.close(fig)
    print(f"docs/figures/{name}.pdf, .png  ({note})")
    return out_dir / f"{name}.png"
