"""Command line: ``lifesynth serve | run | bench | export-archetypes``."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path

from . import __version__
from .config import WorldConfig


def _config(args) -> WorldConfig:
    cfg = WorldConfig.from_file(args.config) if getattr(args, "config", None) else WorldConfig()
    overrides = {}
    for key in ("seed", "preset"):
        val = getattr(args, key, None)
        if val is not None:
            overrides[key] = val
    for item in getattr(args, "set", None) or []:
        k, _, v = item.partition("=")
        overrides[k.strip()] = json.loads(v) if v and v[0] in "[{0123456789-tf" else v
    if overrides:
        cfg.update(overrides, live_only=False)
    return cfg


def cmd_serve(args) -> None:
    import uvicorn

    from .server import SimulationHost, create_app
    from .world import World

    world = World.load(args.load) if args.load else None
    readonly = args.readonly or os.environ.get("LIFESYNTH_READONLY") == "1"
    host = SimulationHost(config=_config(args), world=world, tps=args.tps, frame_hz=args.fps, readonly=readonly)
    app = create_app(host, static_dir=Path(args.static) if args.static else None)
    print(f"Lifesynth Cell {__version__}: http://{args.host}:{args.port}  (WebSocket /ws, lab /ws/lab)")
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


def cmd_run(args) -> None:
    from . import phylo
    from .world import World

    cfg = _config(args)
    if args.load:
        world = World.load(args.load)
        if args.genealogy:
            world.start_genealogy()
    else:
        world = World(cfg, genealogy=args.genealogy)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    report = max(1, args.ticks // 20)
    # The history is written as it is sampled, so a run of any length keeps its whole time series
    # (the in-memory history only keeps the latest samples).
    with open(out / "history.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        keys: list[str] = []
        last_tick = -1  # tick of the last sample written

        def flush() -> None:
            nonlocal keys, last_tick
            new = []
            for r in reversed(world.history):
                if r["tick"] <= last_tick:
                    break
                new.append(r)
            for r in reversed(new):
                if not keys:
                    keys = [k for k in r if k != "cell_types"]
                    writer.writerow(keys + [f"cells_type{i}" for i in range(len(r["cell_types"]))])
                writer.writerow([r.get(k, "") for k in keys] + r["cell_types"])
                last_tick = r["tick"]

        flush()
        for i in range(args.ticks):
            world.step()
            flush()
            if (i + 1) % report == 0 and not args.quiet:
                s = world.history[-1] if world.history else {}
                rate = (i + 1) / (time.perf_counter() - t0)
                print(f"tick {world.tick:>8}  pop {s.get('population', 0):>5}  species {s.get('species', 0):>4}  "
                      f"mean cells {s.get('mean_cells', 0):>5}  gen {s.get('max_generation', 0):>4}  ({rate:.0f} tps)")
    (out / "species.json").write_text(json.dumps(world.species.tree(min_peak=1), indent=1), encoding="utf-8")
    # Standard formats for phylogenetics software (see phylo.py).
    (out / "phylogeny.csv").write_text(phylo.species_alife_csv(world.species), encoding="utf-8")
    (out / "tree.nwk").write_text(phylo.species_newick(world.species, world.tick), encoding="utf-8")
    (out / "population.csv").write_text(phylo.population_csv(world), encoding="utf-8")
    written = ["history.csv", "species.json", "phylogeny.csv", "tree.nwk", "population.csv"]
    if world.genealogy is not None:
        with open(out / "genealogy.csv", "w", newline="", encoding="utf-8") as fh:
            phylo.write_genealogy_csv(world, fh)
        written.append("genealogy.csv")
    (out / "events.json").write_text(json.dumps(list(world.events), indent=1), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps({"config": cfg.to_dict(), **world.summary()}, indent=1,
                                                 default=str), encoding="utf-8")
    world.save(out / "snapshot.npz")
    print(f"wrote {out}/{', '.join(written)}, events.json, summary.json, snapshot.npz "
          f"in {time.perf_counter() - t0:.1f}s")


def cmd_bench(args) -> None:
    from .world import World

    world = World(_config(args))
    t0 = time.perf_counter()
    world.step(args.ticks)
    dt = time.perf_counter() - t0
    print(f"{args.ticks} ticks in {dt:.2f}s = {1000 * dt / args.ticks:.2f} ms/tick, "
          f"population {len(world.orgs)}, cells {int(world.orgs.n_cells.sum())}")


def cmd_export_archetypes(args) -> None:
    from . import celltypes, presets

    data = {"version": __version__, "cell_types": celltypes.describe(), **presets.describe(),
            "cell_spacing": 1.84}
    Path(args.out).write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"wrote {args.out}")


PARAMS_START, PARAMS_END = "<!-- params:start -->", "<!-- params:end -->"


def cmd_params(args) -> None:
    """Print the parameter table, or rewrite it in place between the markers of a Markdown file."""
    from .config import WorldConfig

    table = WorldConfig.markdown_table()
    if not args.write:
        print(table, end="")
        return
    path = Path(args.write)
    text = path.read_text(encoding="utf-8")
    head, _, rest = text.partition(PARAMS_START)
    _, _, tail = rest.partition(PARAMS_END)
    if not rest:
        raise SystemExit(f"{path} has no {PARAMS_START} ... {PARAMS_END} markers")
    path.write_text(f"{head}{PARAMS_START}\n{table}{PARAMS_END}{tail}", encoding="utf-8", newline="\n")
    print(f"updated the parameter table in {path}")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="lifesynth", description="Lifesynth Cell artificial-life lab")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def world_args(sp):
        sp.add_argument("--config", help="TOML/JSON file with WorldConfig parameters")
        sp.add_argument("--seed", type=int)
        sp.add_argument("--preset", choices=["ecosystem", "primordial", "predator_prey", "phagotrophy"])
        sp.add_argument("--set", action="append", metavar="KEY=VALUE", help="override any parameter")
        sp.add_argument("--load", help="start from a snapshot (.npz)")

    s = sub.add_parser("serve", help="run the live server")
    world_args(s)
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--tps", type=float, default=30.0, help="ticks per second at 1x speed")
    s.add_argument("--fps", type=float, default=20.0, help="frames per second sent to browsers")
    s.add_argument("--readonly", action="store_true", help="disable controls (public demo)")
    s.add_argument("--static", help="directory with the built frontend")
    s.set_defaults(fn=cmd_serve)

    r = sub.add_parser("run", help="headless experiment; writes CSV/JSON results")
    world_args(r)
    r.add_argument("--ticks", type=int, default=20000)
    r.add_argument("--out", default="runs/latest")
    r.add_argument("--quiet", action="store_true")
    r.add_argument("--genealogy", action="store_true",
                   help="record every organism born and write genealogy.csv (ALife standard, both parents)")
    r.set_defaults(fn=cmd_run)

    b = sub.add_parser("bench", help="measure simulation speed")
    world_args(b)
    b.add_argument("--ticks", type=int, default=2000)
    b.set_defaults(fn=cmd_bench)

    e = sub.add_parser("export-archetypes", help="write archetype body plans as JSON (used by Blender)")
    e.add_argument("--out", default="archetypes.json")
    e.set_defaults(fn=cmd_export_archetypes)

    pa = sub.add_parser("params", help="print every parameter with its unit, evidence and source (Markdown)")
    pa.add_argument("--write", metavar="FILE", help="replace the table between the params markers in FILE")
    pa.set_defaults(fn=cmd_params)

    args = p.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
