"""Where the light leaves the crystal: first-pass transmission vs polar angle for the M4
fine tables (light: plotting only, reads downloaded tables).

Per outside medium, two panels:
  left:  T(theta), averaged over phi, for the flat face (Fresnel) and every table;
  right: its contribution to E(100 ps), T(theta) w(theta) sin(theta) / 2 per radian
         (derivation 05, eq. 1), whose area is the early-photon yield.
Run: python scripts/plot_angular_transmission.py --lut <medium>:<label>:<lut-run-id> ...
Writes docs/figures/m4_angular_transmission.pdf/.png.
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess

import numpy as np

from phcscint import figstyle as fs
from phcscint.fresnel import unpolarised_transmittance
from phcscint.lut import LUT
from phcscint.optimize import early_weight
from phcscint.provenance import REPO_ROOT

TAU_PS, LZ_UM = 100.0, 20000.0


def load(run: str) -> LUT:
    dest = REPO_ROOT / "results" / "lut" / run
    if not (dest / "summary.json").exists():
        subprocess.run(
            ["gh", "run", "download", run, "-n", "lut-result", "-D", str(dest)], check=True
        )
    return LUT.load(dest / json.loads((dest / "summary.json").read_text())["lut_file"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lut", nargs="+", required=True, help="medium:label:lut-run-id")
    args = ap.parse_args()
    specs = [s.split(":", 2) for s in args.lut]
    media = list(dict.fromkeys(m for m, _, _ in specs))
    fig, axes = fs.figure(fs.TWO_COLUMN_IN, 2.2 * len(media), nrows=len(media), ncols=2,
                          sharex=True)  # fmt: skip
    runs = []
    for row, medium in enumerate(media):
        luts = [(label, run, load(run)) for m, label, run in specs if m == medium]
        runs += [run for _, run, _ in luts]
        n1, n2 = luts[0][2].config.n1, luts[0][2].config.n2
        weight = early_weight(TAU_PS, LZ_UM, n1)
        th = np.radians(np.linspace(0.05, 89.95, 1800))
        w = np.array([weight(float(t)) for t in th])
        flat = unpolarised_transmittance(n1, n2, th)
        ax_t, ax_e = axes[row]
        ax_t.plot(np.degrees(th), flat, **fs.style("bare", lw=0.9))
        ax_e.plot(np.degrees(th), flat * w * np.sin(th) / 2, **fs.style("bare", lw=0.9))
        for label, _, lut in luts:
            # phi average over the wedge by the trapezoid rule (C4v)
            t_phi = np.trapezoid(lut.T.sum(axis=-1), lut.phi, axis=1) / (math.pi / 4)
            wl = np.array([weight(float(t)) for t in lut.theta])
            st = fs.style(fs.design_key(label))
            ax_t.plot(np.degrees(lut.theta), t_phi, **st)
            ax_e.plot(np.degrees(lut.theta), t_phi * wl * np.sin(lut.theta) / 2, **st)
        theta_c = math.degrees(math.asin(n2 / n1))
        for ax in (ax_t, ax_e):
            fs.reference_line(ax, x=theta_c)
            ax.text(theta_c, 0.97, r" $\theta_c$", color=fs.MUTED, fontsize=7, va="top",
                    transform=ax.get_xaxis_transform())  # fmt: skip
            ax.set_xlim(0, 90)
            ax.set_ylim(bottom=0)
            if row == len(media) - 1:
                ax.set_xlabel(r"polar angle in the crystal $\theta$ (deg)")
        ax_t.set_ylabel(f"LYSO → {medium}\nfirst-pass transmission $T$")
        ax_t.set_ylim(0, 1.05)
        ax_e.set_ylabel(r"$\mathrm{d}E_{100\,\mathrm{ps}}/\mathrm{d}\theta$ (rad$^{-1}$)")
    axes[0, 0].legend(loc="lower left", bbox_to_anchor=(0.0, 0.12))
    fs.panel_labels(axes)
    fs.save(fig, "m4_angular_transmission",
            f"M4 fine lookup tables (order 9, theta 1 deg x phi 5 deg), runs {', '.join(runs)}; "
            "scripts/plot_angular_transmission.py")  # fmt: skip


if __name__ == "__main__":
    main()
