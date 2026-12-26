"""The Phase 1 biology: light response, overdamped swimming, food vacuoles, engulfment, upkeep."""

import io
import json

import numpy as np
import pytest

from lifesynth import brain as B
from lifesynth.config import WorldConfig
from lifesynth.presets import seed_archetype
from lifesynth.world import VM_UPKEEP, World, light_response


def test_light_response_saturates_and_is_inhibited():
    light = np.linspace(0.0, 2.0, 81)
    f = light_response(light, 0.6, 0.15)
    assert f[0] == 0.0
    assert light_response(np.array([1.0]), 0.6, 0.15)[0] == pytest.approx(1.0)  # noon sunlight = 1
    assert np.all(np.diff(f[:20]) > 0)  # rises in dim light...
    assert f[light.searchsorted(2.0)] < f.max()  # ...and falls in very bright light
    assert np.array_equal(light_response(light, 0.0, 0.15), light)  # saturation 0 = linear (v0.1)


@pytest.mark.parametrize("low_reynolds", [True, False])
def test_overdamped_cells_do_not_coast(low_reynolds):
    w = World(WorldConfig.from_dict({"seed": 4, "preset": "primordial", "low_reynolds": low_reynolds}))
    w.step(2)
    w.orgs.vel[:] = 100.0  # a violent push
    w.step(1)
    speed = np.hypot(*w.orgs.vel.T).max()
    if low_reynolds:
        assert speed < 2.0  # velocity follows thrust; the push is forgotten at once
    else:
        assert speed > 50.0  # with inertia, most of the push survives one tick


def _duel(prey_key: str) -> tuple[World, np.ndarray]:
    w = World(WorldConfig.from_dict({"seed": 2, "preset": "primordial"}), seed_life=False)
    seed_archetype(w, "engulfer", 1, pos=np.array([[0.0, 0.0]]), jitter=0.0)
    seed_archetype(w, prey_key, 1, pos=np.array([[2.0, 0.0]]), jitter=0.0)
    out = np.zeros((2, B.N_OUT), np.float32)
    out[0, B.OUT["attack"]] = 1.0
    return w, out


def _attack(w: World, out: np.ndarray, tries: int = 40) -> tuple[np.ndarray, object]:
    oi, ci, _cpos, _cr = w.cell_positions()
    contact = (np.array([0]), np.array([int(np.nonzero(oi == 1)[0][0])]))
    for _ in range(tries):
        ctx = w._derive()
        engulfed = w._predation(ctx, out, oi, ci, contact)
        if engulfed.any():
            return engulfed, ctx
    return engulfed, ctx


def test_small_prey_is_swallowed_whole_without_losing_matter():
    w, out = _duel("luca")  # a unicell lighter than one engulfer cell
    before, food = w.total_biomass(), len(w.food)
    engulfed, ctx = _attack(w, out)
    assert engulfed[1] and not engulfed[0]
    assert w.orgs.gut[0] > 0  # the meal is in the food vacuole, not yet in the reserve
    w._remove_dead(w.orgs.health <= 0, ctx, engulfed)
    assert len(w.orgs) == 1 and len(w.food) == food  # no corpse is left behind
    assert int(w.orgs.kills[0]) == 1 and w.counters["kills"] == 1
    assert w.total_biomass() == pytest.approx(before, abs=1e-9)


def test_colonies_are_a_refuge_from_engulfers():
    w, out = _duel("volvocella")  # a colony heavier than one engulfer cell
    engulfed, _ = _attack(w, out)
    assert not engulfed.any()


def test_full_vacuoles_stop_feeding_and_digestion_fills_the_reserve():
    w = World(WorldConfig.from_dict({"seed": 1, "preset": "primordial"}))
    ctx = w._derive()
    O = w.orgs
    O.gut[:] = w.cfg.gut_capacity * ctx.mass  # full
    assert not w._hungry(ctx).any()
    O.energy[:] = 0.0
    ctx.thrust = ctx.turn = np.zeros(len(O))
    gi = w.env.nearest_inside(w.env.index(O.pos))
    w._metabolism(ctx, np.zeros((len(O), B.N_OUT), np.float32), gi)
    digested = w.cfg.digestion_rate * ctx.mass  # at 20 C, Q10 = 1
    assert np.allclose(w.cfg.gut_capacity * ctx.mass - O.gut, digested)


def test_gene_lab_upkeep_raises_basal_cost():
    w = World(WorldConfig.from_dict({"seed": 1, "preset": "primordial"}))
    O = w.orgs
    ctx = w._derive()
    ctx.thrust = ctx.turn = np.zeros(len(O))
    out = np.zeros((len(O), B.N_OUT), np.float32)
    gi = w.env.nearest_inside(w.env.index(O.pos))
    O.health[:] = 1.0
    O.energy[:] = e0 = 0.5 * ctx.storage
    w._metabolism(ctx, out, gi)
    cost1 = e0 - O.energy
    O.energy[:] = e0
    ctx.vm[:, VM_UPKEEP] = 2.0
    w._metabolism(ctx, out, gi)
    assert np.allclose(e0 - O.energy, 2.0 * cost1)


def test_kill_credit_fades_with_the_pain():
    w = World(WorldConfig.from_dict({"seed": 1, "preset": "primordial"}))
    w.step(1)
    O = w.orgs
    O.attacker[:2] = int(O.id[5])
    O.pain[0], O.pain[1] = 1.0, 0.04
    w.step(1)
    assert O.attacker[0] == O.id[5] and O.attacker[1] == -1


def test_v1_snapshots_load_and_keep_v1_rules():
    w = World(WorldConfig.from_dict({"seed": 6, "preset": "primordial"}))
    w.step(20)
    buf = io.BytesIO()
    w.save(buf)
    buf.seek(0)
    with np.load(buf, allow_pickle=False) as data:
        arrays = {k: data[k] for k in data.files}
    meta = json.loads(bytes(arrays.pop("meta")).decode("utf-8"))
    meta["version"] = 1
    for key in ("light_saturation", "photoinhibition", "low_reynolds", "engulf_ratio", "gut_capacity",
                "digestion_rate", "barcode_mutation_rate"):
        meta["config"].pop(key)
    meta["config"]["kleiber_exponent"] = 0.75
    arrays = {k: v for k, v in arrays.items() if not k.endswith(("_barcode", "_parent2", "_gut"))}
    arrays["org_vmult"][:, VM_UPKEEP] = 0.5  # a strain that grew at half speed in v0.1
    arrays["meta"] = np.frombuffer(json.dumps(meta).encode("utf-8"), np.uint8)
    old = io.BytesIO()
    np.savez(old, **arrays)
    old.seek(0)
    v1 = World.load(old)
    assert np.allclose(v1.orgs.vmult[:, VM_UPKEEP], 2.0)
    assert (v1.orgs.parent2 == -1).all() and (v1.orgs.gut == 0).all()
    cfg = v1.cfg
    assert (cfg.engulf_ratio, cfg.gut_capacity, cfg.light_saturation, cfg.low_reynolds) == (0.0, 0.0, 0.0, False)
    v1.step(10)


@pytest.mark.parametrize("fair", [True, False])
def test_free_places_in_a_full_dish_go_to_budding_and_mating_alike(fair):
    w = World(WorldConfig.from_dict({"seed": 5, "fair_birth_slots": fair, "stats_interval": 1000}))
    w.step(1)
    O, cfg = w.orgs, w.cfg
    n = len(O)
    cfg.max_organisms = n + 20  # room for 20 births
    # Everyone is mature, old enough and well fed, so everyone is ready to reproduce...
    O.repro_timer[:] = 0
    O.age[:] = np.maximum(O.age, cfg.min_repro_age)
    O.energy[:] = 1e3
    # ...and half of them are paired up to mate.
    pairs = [(i, i + 1) for i in range(0, n // 2, 2)]
    w._mating = lambda *args: pairs
    before = dict(w.counters)
    w.step(1)
    births, matings, deaths, blocked = (w.counters[k] - before[k] for k in ("births", "matings", "deaths",
                                                                           "births_blocked"))
    assert 0 < births <= 20 + deaths
    assert blocked > 0
    if fair:
        assert 0 < matings < births  # budding parents and mated pairs both get places
    else:
        assert matings == 0  # v0.1: budding parents took every place


def test_reseeding_is_counted_in_the_statistics():
    cfg = {"seed": 2, "initial_organisms": 3, "stats_interval": 10}
    on = World(WorldConfig.from_dict(cfg))
    on.step(60)
    assert on.totals["reseeds"] + on.counters["reseeds"] == 1  # at tick 50, with 3 organisms left
    assert sum(r["reseeds"] for r in on.history) == 1
    off = World(WorldConfig.from_dict({**cfg, "auto_reseed": False}))
    off.step(60)
    assert off.totals["reseeds"] + off.counters["reseeds"] == 0
