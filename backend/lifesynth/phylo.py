"""Family trees in standard formats, for analysis in other software.

* :func:`species_alife_csv`: the species tree in the ALife phylogeny data standard
  (Lalejini et al. 2019): one row per species with ``id``, ``ancestor_list``, ``origin_time``
  and ``destruction_time`` (``inf`` while the species is alive), plus descriptive columns.
* :func:`species_newick`: the same tree in Newick format, which ete, Bio.Phylo, R's ape and
  iTOL can read. Species arise by budding, so the parent species lives on after a daughter
  splits off; each speciation is written as a fork into the daughter and the continuing
  parent, and every species is one leaf. Branch lengths are in ticks. Unrelated lineages
  (several founders, or life re-seeded after a collapse) give one tree per line.
* :func:`population_csv`: the living organisms, with both parents and their DNA barcode.
* :func:`write_genealogy_csv`: every organism born since recording started, in the ALife
  standard, with both parents as ancestors (see ``World(..., genealogy=True)``).

The barcode is a neutral 64-nucleotide marker (see ``genome.py``), so the barcodes of a sample
can be aligned and used to rebuild the tree, and the result compared with the true tree.
"""

from __future__ import annotations

import csv
import io
from typing import IO

import numpy as np

from .genome import barcode_dna


def _kept(registry, min_peak: int) -> set[int]:
    """Species to export: alive, or once at least ``min_peak`` strong, plus all their ancestors."""
    sp = registry.species
    keep = {sid for sid, s in sp.items() if s.count > 0 or s.peak >= min_peak}
    for sid in list(keep):
        p = sp[sid].parent
        while p in sp and p not in keep:
            keep.add(p)
            p = sp[p].parent
    return keep


def _barcode(founder) -> str:
    bc = getattr(founder, "barcode", None)
    return barcode_dna(bc[0]) if bc is not None and len(bc) else ""


def species_alife_csv(registry, min_peak: int = 0) -> str:
    sp = registry.species
    keep = _kept(registry, min_peak)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "ancestor_list", "origin_time", "destruction_time", "name", "alive", "peak", "total_born",
                "cells", "diet", "barcode"])
    for sid in sorted(keep, key=lambda s: (sp[s].born, s)):
        s = sp[sid]
        anc = f"[{s.parent}]" if s.parent in keep else "[NONE]"
        w.writerow([sid, anc, s.born, "inf" if s.extinct is None else s.extinct, s.name, s.count, s.peak, s.total,
                    s.cells, round(float(s.diet), 3), _barcode(s.founder)])
    return buf.getvalue()


def _label(s) -> str:
    return "'" + f"sp{s.id} {s.name}".replace("'", "''") + "'"


def _write_node(node: dict) -> str:
    """Serialise a nested node without recursion (trees can be deep)."""
    out: list[str] = []
    stack: list[tuple[dict, int]] = [(node, 0)]
    while stack:
        n, k = stack.pop()
        kids = n["children"]
        if kids and k == 0:
            out.append("(")
        if kids and k < len(kids):
            if k > 0:
                out.append(",")
            stack.append((n, k + 1))
            stack.append((kids[k], 0))
            continue
        if kids:
            out.append(")")
        out.append(f"{n['name']}:{n['length']}")
    return "".join(out)


def species_newick(registry, now: int, min_peak: int = 0) -> str:
    sp = registry.species
    keep = _kept(registry, min_peak)
    daughters: dict[int, list[int]] = {sid: [] for sid in keep}
    roots = []
    for sid in sorted(keep, key=lambda s: (sp[s].born, s)):
        p = sp[sid].parent
        if p in keep:
            daughters[p].append(sid)
        else:
            roots.append(sid)
    trees = []
    for root in roots:
        top: list[dict] = []
        stack = [(root, sp[root].born, top)]
        while stack:
            sid, start, holder = stack.pop()
            s = sp[sid]
            end = now if s.extinct is None else s.extinct
            t_prev = start
            for d in daughters[sid]:
                t = max(sp[d].born, t_prev)
                fork = {"name": "", "length": t - t_prev, "children": []}
                holder.append(fork)
                stack.append((d, t, fork["children"]))  # the daughter's lineage
                holder = fork["children"]  # ... and the parent's continuation share the fork
                t_prev = t
            holder.append({"name": _label(s), "length": max(end - t_prev, 0), "children": []})
        trees.append(_write_node(top[0]) + ";")
    return "\n".join(trees) + ("\n" if trees else "")


def population_csv(world) -> str:
    from .genome import decode_traits

    O = world.orgs
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["id", "parent", "parent2", "generation", "born", "species", "strain", "cells", "size", "diet",
                "barcode"])
    tr = decode_traits(O.traits) if len(O) else {"size": [], "diet": []}
    for i in range(len(O)):
        w.writerow([int(O.id[i]), int(O.parent[i]), int(O.parent2[i]), int(O.generation[i]), int(O.born[i]),
                    int(O.species[i]), int(O.strain[i]), int(O.n_cells[i]), round(float(tr["size"][i]), 3),
                    round(float(tr["diet"][i]), 3), barcode_dna(O.barcode[i])])
    return buf.getvalue()


def write_genealogy_csv(world, fh: IO[str]) -> int:
    """Write every recorded organism (ALife standard, one row per organism). Returns the row count."""
    g = world.genealogy
    if g is None:
        raise ValueError("genealogy recording is off: create the world with World(cfg, genealogy=True)")
    if not g["births"]:
        return 0
    ids = np.concatenate([b[0] for b in g["births"]])
    par = np.concatenate([b[1] for b in g["births"]])
    par2 = np.concatenate([b[2] for b in g["births"]])
    born = np.concatenate([np.full(len(b[0]), b[3], np.int64) for b in g["births"]])
    species = np.concatenate([b[4] for b in g["births"]])
    barcode = np.concatenate([b[5] for b in g["births"]])
    died = {}
    for dead_ids, tick in g["deaths"]:
        for i in dead_ids.tolist():
            died[i] = tick
    known = set(ids.tolist())
    w = csv.writer(fh, lineterminator="\n")
    w.writerow(["id", "ancestor_list", "origin_time", "destruction_time", "species", "barcode"])
    for k in range(len(ids)):
        anc = [str(int(p)) for p in (par[k], par2[k]) if p >= 0 and int(p) in known]
        i = int(ids[k])
        w.writerow([i, "[" + ",".join(anc) + "]" if anc else "[NONE]", int(born[k]), died.get(i, "inf"),
                    int(species[k]), barcode_dna(barcode[k])])
    return len(ids)
