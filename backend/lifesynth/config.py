"""World parameters.

Every parameter carries metadata: a description, group, range, unit, whether it can be changed
while the world runs, and, for parameters that control a biological rule, the evidence behind
that rule and a source. The frontend builds its control panel from ``WorldConfig.schema()``,
so a new parameter shows up in the UI automatically.

Evidence labels describe the *rule* a parameter controls, not its value:

* ``validated``: the rule reproduces a published pattern in the project's validation study;
* ``plausible``: the rule follows published biology but has not been checked against data here;
* ``placeholder``: a modelling convenience with no direct biological basis yet.

No value is calibrated to a real organism: units are the model's own (ticks, cell radii,
biomass units). See ``docs/odd.md`` for the full model description.
"""

from __future__ import annotations

import json
from dataclasses import MISSING, asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

EVIDENCE = ("validated", "plausible", "placeholder")

# Settings under which this version reproduces v0.1.0 exactly (same seed, same history). They are
# applied to snapshots saved by v0.1, which therefore continue as they would have run there.
LEGACY_V0_1: dict[str, Any] = {
    "kleiber_exponent": 0.75,
    "light_saturation": 0.0,
    "low_reynolds": False,
    "engulf_ratio": 0.0,
    "gut_capacity": 0.0,
    "barcode_mutation_rate": 0.0,
    "fair_birth_slots": False,
}


def P(default, desc: str, group: str, lo=None, hi=None, live: bool = False, step=None, unit: str = "",
      evidence: str = "", source: str = ""):
    if evidence and evidence not in EVIDENCE:
        raise ValueError(f"unknown evidence label '{evidence}'")
    return field(
        default=default,
        metadata={"desc": desc, "group": group, "min": lo, "max": hi, "live": live, "step": step, "unit": unit,
                  "evidence": evidence, "source": source},
    )


@dataclass
class WorldConfig:
    # ------------------------------------------------------------------ world
    seed: int = P(7, "Random seed. The same seed and config give the same history.", "world")
    preset: str = P(
        "ecosystem",
        "Starting community: 'ecosystem' (designed archetypes + the ancestral protist), 'primordial' (the "
        "unicellular ancestor only), 'predator_prey', or 'phagotrophy' (the ancestor plus a predator that "
        "swallows small cells whole).",
        "world",
    )
    dish_radius: float = P(150.0, "Radius of the virtual petri dish.", "world", 60, 400, unit="cell radii")
    grid_size: int = P(96, "Resolution of the chemical/light fields.", "world", 32, 256, unit="cells per side")
    total_biomass: float = P(
        12000.0, "Total matter in the closed dish: dissolved nutrients + food + organisms.", "world", 1000, 50000,
        unit="biomass units",
    )
    initial_organisms: int = P(140, "Organisms seeded at t=0.", "world", 0, 2000)
    initial_algae: int = P(700, "Algae particles seeded at t=0.", "world", 0, 5000)
    max_organisms: int = P(1400, "Hard population cap (performance guard). Births beyond it are refused and "
                                 "counted as births_blocked.", "world", 50, 10000)
    fair_birth_slots: bool = P(
        True, "At the population cap, budding parents and mated pairs compete for the free places at random. "
        "Off = budding parents go first, as in v0.1, so mating stops in a full dish.", "world", live=True,
        evidence="placeholder",
    )
    max_food: int = P(3500, "Cap on algae + detritus particles.", "world", 100, 20000)
    auto_reseed: bool = P(
        True, "When fewer than 5 organisms are left, re-seed a new lineage of the ancestral protist every 50 ticks "
        "('abiogenesis'). Each re-seed is counted as reseeds in the statistics.", "world", live=True
    )

    # ------------------------------------------------------------------ light (energy source)
    light_intensity: float = P(1.0, "Sunlight intensity.", "light", 0.0, 2.0, live=True, step=0.05,
                               unit="x noon sunlight")
    day_length: int = P(1800, "Ticks per day/night cycle.", "light", 200, 20000, live=True, step=100, unit="ticks")
    night_light: float = P(0.08, "Light level at midnight relative to noon.", "light", 0.0, 1.0, live=True,
                           step=0.02, unit="x noon sunlight")
    light_pattern: str = P("patches", "Spatial light pattern: 'uniform', 'gradient' or 'patches'.", "light")
    light_patch_speed: float = P(1.0, "Drift speed of bright patches.", "light", 0.0, 5.0, live=True, step=0.1)
    light_attenuation: float = P(
        2.0, "Self-shading coefficient k (Lambert-Beer): photosynthesisers in one patch share its light.", "light",
        0.0, 10.0, live=True, step=0.1, evidence="plausible", source="Lambert-Beer law of light absorption",
    )
    light_saturation: float = P(
        0.6, "Light level I_k above which photosynthesis levels off (P-I curve). 0 = linear in light, as in "
        "v0.1.", "light", 0.0, 2.0, live=True, step=0.05, unit="x noon sunlight", evidence="plausible",
        source="Jassby & Platt 1976",
    )
    photoinhibition: float = P(
        0.15, "Photoinhibition beta: how fast photosynthesis falls in very bright light.", "light", 0.0, 1.0,
        live=True, step=0.01, unit="per unit light", evidence="plausible", source="Platt, Gallegos & Harrison 1980",
    )

    # ------------------------------------------------------------------ chemistry
    nutrient_diffusion: float = P(
        0.18, "Diffusion coefficient of dissolved nutrients (Fick's law).", "chemistry", 0.0, 0.24, live=True,
        step=0.01, unit="per tick", evidence="plausible", source="Fick's law of diffusion",
    )
    michaelis_k: float = P(
        0.35, "Half-saturation constant K for nutrient uptake (Michaelis-Menten / Monod).", "chemistry", 0.01, 5.0,
        live=True, step=0.05, unit="nutrient units", evidence="plausible", source="Monod 1949",
    )
    pheromone_diffusion: float = P(0.2, "Pheromone diffusion coefficient.", "chemistry", 0.0, 0.24, live=True,
                                   unit="per tick", evidence="plausible", source="Fick's law of diffusion")
    pheromone_decay: float = P(0.02, "Pheromone decay per tick.", "chemistry", 0.0, 0.5, live=True,
                               unit="per tick", evidence="placeholder")

    # ------------------------------------------------------------------ producers & decomposers
    algae_growth: float = P(
        0.03, "Max relative growth rate of algae (logistic growth).", "ecology", 0.0, 0.05, live=True, step=0.001,
        unit="per tick", evidence="plausible", source="Verhulst logistic growth",
    )
    algae_max_energy: float = P(2.0, "Carrying capacity of a single algae particle.", "ecology", 0.5, 10.0,
                                unit="biomass units", evidence="placeholder")
    algae_seed_rate: float = P(3.0, "New algae seeds per tick at full light.", "ecology", 0.0, 20.0, live=True,
                               unit="seeds per tick", evidence="placeholder")
    algae_seed_energy: float = P(0.25, "Biomass of a new algae seed.", "ecology", 0.05, 2.0,
                                 unit="biomass units", evidence="placeholder")
    algae_decay: float = P(0.0003, "Natural decay of algae (returns nutrients).", "ecology", 0.0, 0.01,
                           unit="per tick", evidence="placeholder")
    meat_decay: float = P(
        0.0015, "Decomposition rate of detritus/corpses into nutrients.", "ecology", 0.0, 0.05, live=True,
        step=0.0005, unit="per tick", evidence="plausible", source="first-order decomposition (Olson 1963)",
    )

    # ------------------------------------------------------------------ physiology
    temperature: float = P(
        20.0, "Temperature. Metabolism and digestion scale by Q10^((T-20)/10).", "physiology", 0.0, 40.0,
        live=True, step=0.5, unit="C",
    )
    q10: float = P(2.0, "Q10 temperature coefficient of metabolism.", "physiology", 1.0, 4.0, live=True, step=0.1,
                   evidence="plausible", source="Q10 of about 2-3 for metabolic rates (Gillooly et al. 2001)")
    basal_metabolism: float = P(
        0.0022, "Maintenance coefficient k in basal cost = k * upkeep^b per tick.", "physiology", 0.0, 0.02,
        live=True, step=0.0002, unit="biomass units per tick", evidence="plausible", source="DeLong et al. 2010",
    )
    kleiber_exponent: float = P(
        1.0, "Allometric exponent b of maintenance cost. 1 = every cell pays its own way, as in protists; "
        "0.75 = Kleiber's law for animals (the v0.1 default).", "physiology", 0.5, 1.0, evidence="plausible",
        source="DeLong et al. 2010; Kleiber 1932",
    )
    photosynthesis_rate: float = P(
        0.016, "Biomass fixed per photocyte per tick at noon sunlight and saturating nutrients.", "physiology",
        0.0, 0.05, live=True, step=0.0005, unit="biomass units per tick", evidence="plausible",
        source="light response x Monod uptake",
    )
    cell_biomass: float = P(0.6, "Structural biomass of one unit-size cell.", "physiology", 0.2, 5.0,
                            unit="biomass units", evidence="placeholder")
    cell_storage: float = P(3.0, "Energy reserve capacity per cell.", "physiology", 0.5, 10.0,
                            unit="biomass units", evidence="placeholder")
    lipocyte_storage: float = P(5.0, "Extra reserve per lipocyte.", "physiology", 0.0, 20.0,
                                unit="biomass units", evidence="placeholder")
    growth_interval: int = P(40, "Minimum ticks between two cell divisions during development.", "physiology", 1,
                             500, unit="ticks", evidence="placeholder")
    eat_rate: float = P(0.06, "Biomass a phagocyte can ingest per tick.", "physiology", 0.0, 0.5,
                        unit="biomass units per tick", evidence="plausible", source="Holling 1959")
    attack_rate: float = P(0.04, "Biomass a phagocyte can bite from prey per tick. Biting only: engulfment is set "
                           "by engulf_ratio, so a dish without predation needs both at 0.", "physiology", 0.0, 0.5,
                           unit="biomass units per tick", evidence="plausible", source="Holling 1959")
    bite_damage: float = P(0.5, "Tissue damage per unit of biomass bitten (relative to body mass).", "physiology",
                           0.0, 5.0, live=True, evidence="placeholder")
    size_refuge: bool = P(True, "Size refuge: prey over 4x the predator's mass cannot be bitten.", "physiology",
                          live=True, evidence="plausible", source="Boraas et al. 1998")
    engulf_ratio: float = P(
        1.0, "Gape limit: prey up to this multiple of the mass of one of the predator's cells, without spines, can "
        "be swallowed whole. 0 = biting only, as in v0.1. attack_rate does not affect engulfment.", "physiology",
        0.0, 3.0, live=True, step=0.05,
        unit="x predator cell mass",
        evidence="plausible", source="Hansen, Bjornsen & Hansen 1994",
    )
    gut_capacity: float = P(
        0.3, "Food-vacuole capacity. An organism whose vacuoles hold more than this stops eating until it has "
        "digested (handling time, Holling type II). 0 = instant digestion, as in v0.1.", "physiology", 0.0, 3.0,
        live=True, step=0.05, unit="x body mass", evidence="plausible", source="Holling 1959",
    )
    digestion_rate: float = P(
        0.01, "Food digested per tick (scaled by Q10), into free reserve space only.", "physiology", 0.001, 0.2,
        live=True, step=0.001, unit="x body mass per tick", evidence="plausible", source="Holling 1959",
    )
    photodamage: float = P(
        0.002, "Health lost per tick at full light per doubling of ROS (Gene Lab strains with weak ROS defence).",
        "physiology", 0.0, 0.05, live=True, step=0.0005, evidence="plausible",
    )
    spine_damage: float = P(0.6, "Damage reflected to an attacker that bites a spinocyte.", "physiology", 0.0, 5.0,
                            evidence="placeholder")
    plant_efficiency: float = P(
        0.6, "Max assimilation efficiency for algae (herbivores).", "physiology", 0.05, 1.0, live=True,
        evidence="plausible",
    )
    meat_efficiency: float = P(
        0.85, "Max assimilation efficiency for meat (carnivores).", "physiology", 0.05, 1.0, live=True,
        evidence="plausible",
    )
    movement_cost: float = P(0.0015, "Energy cost per unit of flagellar effort.", "physiology", 0.0, 0.02,
                             unit="biomass units per tick", evidence="placeholder")
    min_repro_age: int = P(150, "Minimum age before reproduction.", "physiology", 0, 5000, unit="ticks",
                           evidence="placeholder")
    repro_cooldown: int = P(160, "Ticks between two reproductions.", "physiology", 0, 5000, unit="ticks",
                            evidence="placeholder")

    # ------------------------------------------------------------------ evolution
    mutation_scale: float = P(
        1.0, "Multiplier on every lineage's evolved mutation rate.", "evolution", 0.0, 5.0, live=True, step=0.1
    )
    speciation_threshold: float = P(
        0.09, "Genetic distance from the founder genome that defines a new species.", "evolution", 0.02, 1.0,
        live=True, step=0.01, evidence="placeholder",
    )
    sexual_reproduction: bool = P(True, "Allow mating and recombination between compatible organisms.", "evolution",
                                  live=True)
    mate_compatibility: float = P(
        0.12, "Max trait distance for two organisms to mate (reproductive isolation).", "evolution", 0.0, 1.0,
        live=True, evidence="placeholder",
    )
    barcode_mutation_rate: float = P(
        0.002, "Substitution rate of the neutral DNA barcode (64 sites, inherited from one parent).", "evolution",
        0.0, 0.05, live=True, step=0.0005, unit="per site per generation", evidence="plausible",
        source="Kimura 1968; Jukes & Cantor 1969",
    )

    # ------------------------------------------------------------------ physics (low Reynolds number)
    low_reynolds: bool = P(
        True, "Overdamped swimming: velocity follows thrust at once and stops when thrust stops. Off = the v0.1 "
        "model with momentum.", "physics", live=True, evidence="plausible", source="Purcell 1977",
    )
    thrust_force: float = P(0.25, "Force per unit of flagellar capacity.", "physics", 0.0, 2.0, live=True,
                            evidence="placeholder")
    turn_torque: float = P(0.25, "Torque per unit of flagellar capacity.", "physics", 0.0, 2.0, live=True,
                           evidence="placeholder")
    drag: float = P(0.4, "Viscous (Stokes) drag coefficient.", "physics", 0.01, 5.0, live=True,
                    evidence="plausible", source="Stokes' law")
    angular_drag: float = P(0.5, "Rotational drag coefficient.", "physics", 0.01, 5.0, live=True,
                            evidence="plausible", source="Stokes' law")

    # ------------------------------------------------------------------ bookkeeping
    stats_interval: int = P(30, "Ticks between two statistics samples.", "world", 1, 1000, unit="ticks")

    # ---------------------------------------------------------------- helpers
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> WorldConfig:
        cfg = cls()
        cfg.update(data, live_only=False)
        return cfg

    @classmethod
    def from_file(cls, path: str | Path) -> WorldConfig:
        path = Path(path)
        text = path.read_text(encoding="utf-8")
        if path.suffix.lower() == ".json":
            data = json.loads(text)
        else:
            try:
                import tomllib  # type: ignore[import-not-found]
            except ModuleNotFoundError:  # Python 3.10
                import tomli as tomllib  # type: ignore[no-redef]
            data = tomllib.loads(text)
        # Allow either a flat file or one with a [world] table.
        flat: dict[str, Any] = {}
        for key, value in data.items():
            if isinstance(value, dict):
                flat.update(value)
            else:
                flat[key] = value
        return cls.from_dict(flat)

    def update(self, changes: dict[str, Any], live_only: bool = True) -> dict[str, Any]:
        """Validate and apply ``changes``. Returns the values actually applied."""
        applied: dict[str, Any] = {}
        by_name = {f.name: f for f in fields(self)}
        for key, value in changes.items():
            f = by_name.get(key)
            if f is None:
                raise KeyError(f"unknown parameter '{key}'")
            meta = f.metadata
            if live_only and not meta.get("live"):
                raise PermissionError(f"parameter '{key}' cannot be changed while the world runs")
            default = f.default if f.default is not MISSING else None
            if isinstance(default, bool):
                value = bool(value)
            elif isinstance(default, int):
                value = int(round(float(value)))
            elif isinstance(default, float):
                value = float(value)
            elif isinstance(default, str):
                value = str(value)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                if meta.get("min") is not None:
                    value = max(meta["min"], value)
                if meta.get("max") is not None:
                    value = min(meta["max"], value)
            setattr(self, key, value)
            applied[key] = value
        return applied

    @classmethod
    def markdown_table(cls) -> str:
        """All parameters as a Markdown table (default, unit, range, evidence, source), for docs/odd.md."""
        rows = ["| Group | Parameter | Default | Unit | Range | Live | Evidence | Source | Meaning |",
                "|---|---|---|---|---|---|---|---|---|"]
        for f in fields(cls):
            m = f.metadata
            rng = "" if m.get("min") is None else f"{m['min']} to {m['max']}"
            desc = m["desc"].replace("|", "\\|")
            cells = [m["group"], f"`{f.name}`", f.default, m.get("unit", ""), rng, "yes" if m.get("live") else "",
                     m.get("evidence", ""), m.get("source", ""), desc]
            rows.append("| " + " | ".join(str(c) for c in cells) + " |")
        return "\n".join(rows) + "\n"

    def schema(self) -> list[dict[str, Any]]:
        out = []
        for f in fields(self):
            m = dict(f.metadata)
            value = getattr(self, f.name)
            out.append(
                {
                    "name": f.name,
                    "type": type(value).__name__,
                    "value": value,
                    "default": f.default,
                    **m,
                }
            )
        return out
