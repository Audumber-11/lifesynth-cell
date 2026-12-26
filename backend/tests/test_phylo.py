"""Second parent, neutral barcode and family-tree exports."""

import io
import re

import numpy as np

from lifesynth import api, phylo
from lifesynth.config import WorldConfig
from lifesynth.genome import barcode_differences, barcode_dna
from lifesynth.world import World


def _world(**kw) -> World:
    return World(WorldConfig.from_dict({"seed": 5, "initial_organisms": 60, **kw}), genealogy=True)


def test_barcode_is_inherited_and_neutral():
    a = _world(barcode_mutation_rate=0.0)
    b = _world(barcode_mutation_rate=0.0)
    # Scramble every barcode in one world: with the clock stopped, nothing else may change.
    b.orgs.barcode[:] = np.random.default_rng(1).integers(0, 2**63, b.orgs.barcode.shape, dtype=np.uint64)
    a.step(600)
    b.step(600)
    assert len(a.orgs) == len(b.orgs) > 0
    assert np.array_equal(a.orgs.pos, b.orgs.pos)
    # Without mutation, every child carries its (first) parent's barcode exactly.
    births = a.genealogy["births"]
    bc = {int(i): row for ids, _p, _q, _t, _s, rows in births for i, row in zip(ids, rows, strict=True)}
    for ids, par, _q, _t, _s, _rows in births[1:]:
        for i, p in zip(ids, par, strict=True):
            if p in bc:
                assert np.array_equal(bc[int(i)], bc[int(p)])


def test_barcode_mutates_at_the_set_rate():
    w = _world(barcode_mutation_rate=0.01)
    w.step(1500)
    births = w.genealogy["births"]
    bc = {int(i): row for ids, _p, _q, _t, _s, rows in births for i, row in zip(ids, rows, strict=True)}
    pairs = [(bc[int(i)], bc[int(p)]) for ids, par, _q, _t, _s, _r in births[1:]
             for i, p in zip(ids, par, strict=True) if int(p) in bc]
    assert len(pairs) > 100
    diffs = barcode_differences(np.array([c for c, _ in pairs]), np.array([p for _, p in pairs]))
    # 64 sites x 0.01 = 0.64 expected substitutions per birth (Poisson; a few hit the same site twice).
    assert 0.45 < diffs.mean() < 0.8
    assert len(barcode_dna(pairs[0][0])) == 64 and set(barcode_dna(pairs[0][0])) <= set("ACGT")


def test_second_parent_is_recorded():
    w = _world(preset="primordial")
    w.step(5)
    O = w.orgs
    ctx = w._derive()
    O.energy[:] = ctx.storage  # everyone can afford a child...
    O.repro_timer[:] = 10_000  # ...but only the mated pair reproduces
    n0, a, b = len(O), int(O.id[0]), int(O.id[1])
    w._reproduce(ctx, np.zeros(n0, bool), [(0, 1)])
    assert len(O) == n0 + 1
    assert (int(O.parent[-1]), int(O.parent2[-1])) == (a, b)
    assert int(w.genealogy["births"][-1][2][0]) == b
    assert (O.parent2[:-1] == -1).all()  # budded and founding organisms have one parent


def _newick_leaves(text: str) -> list[str]:
    return re.findall(r"'((?:[^']|'')*)'", text)


def test_species_tree_exports_agree():
    w = World(WorldConfig.from_dict({"seed": 3, "preset": "primordial", "speciation_threshold": 0.03}))
    w.step(3000)
    sp = w.species.species
    assert len(sp) > 3, "the test needs some speciation"
    nwk = phylo.species_newick(w.species, w.tick)
    lines = [ln for ln in nwk.splitlines() if ln]
    assert all(ln.endswith(";") and ln.count("(") == ln.count(")") for ln in lines)
    labels = _newick_leaves(nwk)
    assert sorted(int(lb.split()[0][2:]) for lb in labels) == sorted(sp)  # every species is one leaf
    assert not re.search(r":-", nwk)  # no negative branch lengths
    csv_text = phylo.species_alife_csv(w.species)
    rows = [r.split(",") for r in csv_text.strip().splitlines()]
    assert rows[0][:4] == ["id", "ancestor_list", "origin_time", "destruction_time"]
    ids = {r[0] for r in rows[1:]}
    for r in rows[1:]:
        anc = r[1].strip("[]")
        assert anc == "NONE" or anc in ids
    assert len(lines) == sum(r[1] == "[NONE]" for r in rows[1:])  # one Newick tree per root


def test_genealogy_csv_and_api_exports():
    w = _world()
    w.step(800)
    buf = io.StringIO()
    n = phylo.write_genealogy_csv(w, buf)
    rows = buf.getvalue().strip().splitlines()
    assert n == len(rows) - 1 > len(w.orgs)
    ids = {r.split(",")[0] for r in rows[1:]}
    for r in rows[1:]:
        anc = r.split(",")[1].strip('"[]')
        assert anc == "NONE" or all(a in ids for a in anc.split(","))
    for kind in ("newick", "alife", "population"):
        out = api.export(w, kind)
        assert out["text"] and out["filename"].startswith("lifesynth-")
    detail = api.organism_detail(w, int(w.orgs.id[0]))
    assert len(detail["barcode"]) == 64 and "parent2" in detail


def test_headless_run_keeps_the_whole_history(tmp_path, monkeypatch):
    """`lifesynth run` streams every statistics sample to history.csv, beyond the in-memory limit."""
    import collections
    import csv

    from lifesynth import cli
    from lifesynth import world as world_mod

    real_init = world_mod.World.__init__

    def small_memory(self, *a, **k):
        real_init(self, *a, **k)
        self.history = collections.deque(maxlen=5)

    monkeypatch.setattr(world_mod.World, "__init__", small_memory)
    cli.main(["run", "--ticks", "300", "--seed", "3", "--set", "stats_interval=10", "--out", str(tmp_path),
              "--quiet"])
    rows = list(csv.DictReader(open(tmp_path / "history.csv", encoding="utf-8")))
    assert [int(r["tick"]) for r in rows] == list(range(10, 301, 10))
    assert "births_blocked" in rows[0]


def test_births_blocked_by_the_population_cap_are_counted():
    w = World(WorldConfig(seed=4, max_organisms=60, stats_interval=50))  # starts above the cap
    w.step(600)
    assert w.totals["births"] == 0
    assert w.totals["births_blocked"] > 0
    free = World(WorldConfig(seed=4, stats_interval=50))
    free.step(100)
    assert free.totals["births_blocked"] == 0
