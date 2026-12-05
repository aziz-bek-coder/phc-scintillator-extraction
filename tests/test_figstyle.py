"""The shared figure style: design names map to one fixed style, and save() writes both
formats with the provenance in the metadata."""

from __future__ import annotations

import pytest

from phcscint import figstyle as fs


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("bare readout", "bare"),
        ("flat face", "bare"),
        ("reference PhC", "reference"),
        ("ref_lyso_air_fine_M9", "reference"),
        ("optimised: early photons", "early"),
        ("opt_early_lyso_grease_fine_M9", "early"),
        ("optimised: single pass", "single_pass"),
        ("opt_single_pass_lyso_grease_fine_M9", "single_pass"),
    ],
)
def test_every_name_the_jobs_use_maps_to_its_design(name, key) -> None:
    assert fs.design_key(name) == key


def test_designs_have_distinct_colours_and_the_bare_face_is_dashed() -> None:
    colours = [c for _, c, _, _ in fs.DESIGNS.values()]
    assert len(set(colours)) == len(colours)
    assert fs.DESIGNS["bare"][2] == "--"


def test_save_writes_pdf_and_png_with_provenance(tmp_path) -> None:
    fig, axes = fs.figure(fs.ONE_COLUMN_IN, 2.0)
    axes[0, 0].plot([0, 1], [0, 1], **fs.style("early"))
    fs.save(fig, "probe", "run 123", out_dir=tmp_path)
    assert (tmp_path / "probe.pdf").stat().st_size > 0
    png = (tmp_path / "probe.png").read_bytes()
    assert b"run 123" in png
