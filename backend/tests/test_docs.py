"""The documentation stays in step with the code."""

from pathlib import Path

import pytest

from lifesynth.cli import PARAMS_END, PARAMS_START
from lifesynth.config import EVIDENCE, LEGACY_V0_1, WorldConfig

ROOT = Path(__file__).resolve().parents[2]
ODD = ROOT / "docs" / "odd.md"
LEGACY = ROOT / "experiments" / "legacy_v0_1.toml"


@pytest.mark.skipif(not ODD.exists(), reason="docs are not part of this checkout")
def test_parameter_table_in_odd_is_current():
    text = ODD.read_text(encoding="utf-8")
    table = text.split(PARAMS_START, 1)[1].split(PARAMS_END, 1)[0].strip()
    assert table == WorldConfig.markdown_table().strip(), "run: lifesynth params --write docs/odd.md"


def test_every_biological_rule_has_an_evidence_label():
    for p in WorldConfig().schema():
        assert p["evidence"] in ("", *EVIDENCE)
        if p["evidence"] in ("validated", "plausible") and p["group"] in ("light", "chemistry", "physiology"):
            assert p["source"] or p["name"] in ("photodamage", "plant_efficiency", "meat_efficiency"), p["name"]


@pytest.mark.skipif(not LEGACY.exists(), reason="experiments are not part of this checkout")
def test_legacy_experiment_file_matches_the_legacy_settings():
    cfg = WorldConfig.from_file(LEGACY)
    assert {k: getattr(cfg, k) for k in LEGACY_V0_1} == LEGACY_V0_1
