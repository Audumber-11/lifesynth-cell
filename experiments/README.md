# Experiments

Each `.toml` file states a hypothesis and the parameters that test it. Run one headless:

```bash
lifesynth run --config experiments/primordial.toml --ticks 60000 --out runs/primordial
```

This writes `runs/<name>/history.csv` (time series), `species.json` (phylogeny), `events.json`
(milestones), `summary.json` and `snapshot.npz`. Open the snapshot in the live viewer with
`lifesynth serve --load runs/<name>/snapshot.npz`.

| File | Question |
|---|---|
| `baseline.toml` | Reference ecosystem: how long do all trophic levels coexist? |
| `primordial.toml` | How fast does multicellularity evolve from a single-celled ancestral protist? |
| `size_refuge_off.toml` | Is predation with a size refuge what drives multicellularity? (Boraas et al. 1998). Control: `size_refuge_on.toml` |
| `phagotrophy.toml` | Does a predator that swallows single cells whole select for colonies? Compare with `primordial.toml` |
| `warming.toml` | How do +10 °C (Q10 = 2) and a higher metabolic bill reshape the food web? |
| `eutrophication.toml` | Does doubling dissolved nutrients stabilise or destabilise the ecosystem (paradox of enrichment)? |
| `asexual_only.toml` | Does sex speed up adaptation here (Fisher–Muller)? |
| `legacy_v0_1.toml` | The v0.1.0 rules, to reproduce older runs exactly or to see what the Phase 1 biology changed |

Use several seeds (`--seed 1`, `--seed 2`, …) before drawing conclusions. Evolution is stochastic.
Share results with the **Experiment report** issue template.
