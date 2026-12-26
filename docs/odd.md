# Lifesynth Cell: model description (ODD protocol)

This is a description of the dish model in the **ODD** format (Overview, Design concepts, Details),
the standard way to describe individual-based models so that others can understand and re-implement
them (*Grimm et al. 2006, 2010, 2020*). The equations are in [biology.md](biology.md), the Gene Lab
in [systems-biology.md](systems-biology.md), and the code in `backend/lifesynth/`. The parameter
table at the end is generated from the code (`lifesynth params`), so it is always current.

---

## 1. Purpose and patterns

**Purpose.** Lifesynth Cell is an individual-based eco-evolutionary simulator: a virtual petri dish
for *in silico* experimental evolution and teaching. It explores how cellular organisation,
multicellularity, food webs, behaviour and speciation can arise from published rules of cell
physiology and ecology, and how a change at the level of genes (made in the Gene Lab) carries
through to ecology. It is **not calibrated** to a real organism: units are the model's own, so it
can illustrate principles and suggest hypotheses, but not predict measurements.

**Patterns** used to judge whether the model is fit for this purpose:

1. The Gene Lab cell reproduces the bacterial growth law: ribosome fraction rises linearly with
   growth rate (*Scott et al. 2010*).
2. Growth saturates with nutrient concentration (Michaelis–Menten / Monod).
3. A neutral marker diverges like a molecular clock (*Kimura 1968*).
4. Predator and prey populations oscillate with the predator lagging the prey, and enrichment
   changes the oscillations (*Rosenzweig 1971*).
5. Predation by a gape-limited engulfer selects unicells to form colonies (*Boraas, Seale &
   Boxhorn 1998*).

## 2. Entities, state variables and scales

| Entity | State variables |
|---|---|
| **Organism** (the agent) | position, velocity, heading and turning rate; energy reserve; food in vacuoles; health; pain; age; generation; species; both parents; the organism that last wounded it; children and kills; Gene Lab strain and its six multipliers |
| ↳ its **genome** | 10 trait genes (size, pigment, diet, reproduction threshold, offspring investment, lifespan, mutation rate and size, clock frequency, growth reserve); a body plan of up to 12 cell genes `(parent, direction, type)`; recurrent-network weights (27 inputs, 12 hidden, 5 outputs); a neutral 64-nucleotide barcode |
| ↳ its **cells** | type (7 types), position on a hex lattice, direction |
| **Food particle** | position, biomass, kind (algae or detritus) |
| **Environment** | circular dish; grids of dissolved nutrients, pheromone, light and shading; the day–night clock and drifting light patches |
| **Species** | id, parent species, founder genome, origin and extinction tick, current and peak count |

**Scales.** One step is one *tick*; a day lasts `day_length` ticks (1800 by default). Length is in
cell radii (the dish radius is 150), and matter is in biomass units that dissolved nutrients and
organic matter share. These units are not mapped to real ones.

## 3. Process overview and scheduling

Each tick, in this order (`World._step`):

1. **Derive** body properties from genomes and cells (size, mass, capacities, reserve capacity).
2. **Sense**: each organism reads 27 inputs (energy, health, local light, nutrients and pheromone,
   the nearest food and organism and their direction, kinship, gradients, pain, a clock, speed).
3. **Think**: every recurrent network updates at once (thrust, turn, attack, mate, pheromone).
4. **Move**: overdamped swimming plus Brownian motion; the dish wall confines.
5. **Collide**: cells of different organisms push apart; touching pairs are recorded.
6. **Photosynthesise**: photocytes and algae fix dissolved nutrients with light.
7. **Feed**: phagocytes ingest touching algae and detritus into their food vacuoles.
8. **Prey**: attacking phagocytes swallow small touching prey whole, or bite larger ones.
9. **Metabolise**: vacuoles are digested into the reserve; basal, swimming, signalling and repair
   costs are paid and returned to the water; health falls if the bill cannot be paid.
10. **Die**: organisms with no health, or chosen by the Gompertz–Makeham ageing hazard.
11. **Mate**: touching, willing, compatible pairs are matched.
12. **Develop**: organisms with spare energy add their next cell.
13. **Reproduce**: mated pairs and ready organisms (budding) produce one-cell offspring.
14. **Remove the dead**: corpses become detritus (swallowed prey leave none).
15. **Food dynamics**: algae grow, seed and decay; detritus decomposes.
16. **Environment**: diffusion of nutrients and pheromone; light is updated every 4 ticks.

Updates within a step are synchronous and vectorised. When demand exceeds supply (a shared
nutrient pool, a victim bitten by several predators), every claimant gets the same fraction.
Engulfment is resolved one predator–prey pair at a time in a fixed order, at most one prey per
predator and one predator per prey each tick.

## 4. Design concepts

- **Basic principles**: a closed matter cycle with light as the only energy input; Michaelis–Menten
  uptake; a saturating light response; metabolic rate that scales with cell number and
  temperature (Q10); overdamped swimming at low Reynolds number; food vacuoles that impose a
  handling time (Holling type II); gape-limited engulfment; Gompertz–Makeham ageing; species defined
  by genetic distance from a founder.
- **Emergence**: multicellularity and division of labour, trophic structure, population cycles,
  behaviour, speciation and phylogeny all emerge; none is imposed.
- **Adaptation and objectives**: there is no explicit objective. Behaviour comes from evolved
  networks, and fitness is survival and reproduction.
- **Learning and prediction**: none. The recurrent hidden state is a short-term memory only.
- **Sensing**: local, within a range that grows with the number of eyespot cells (oculocytes).
- **Interaction**: direct (collision, predation, mating) and indirect (shared nutrients, shading,
  pheromones, food).
- **Stochasticity**: mutation, initial positions, Brownian motion, the ageing hazard, capture
  success, and which would-be births get the free places at the population cap. All draws come
  from one seeded generator, so a seed and a configuration fix the whole history.
- **Collectives**: a colony of attached cells is one individual; species are collectives defined
  by genetic distance.
- **Observation**: statistics every `stats_interval` ticks (`history.csv`, including how many births the
  population cap blocked and how often the dish was re-seeded), the species registry and
  milestone events, the species tree as Newick or in the ALife standard, the living population with
  barcodes, an optional record of every birth (`lifesynth run --genealogy`), and snapshots.

## 5. Initialisation

A **preset** chooses the founding community: `ecosystem` (designed archetypes and the ancestral
protist), `primordial` (the ancestral protist only), `predator_prey`, or `phagotrophy` (the ancestral
protist and an engulfer). `initial_organisms` founders are split between the preset's archetypes,
placed at random, and paid for from the dissolved nutrients; `initial_algae` algae are added; the
rest of `total_biomass` is spread evenly as dissolved nutrients. Founders have hand-designed
genomes and hand-wired brains (`presets.py`); each archetype's barcode is derived from its name.

## 6. Input data

None. Light is generated by the model.

## 7. Submodels

Each submodel's equations, parameters and references are in [biology.md](biology.md): light and
self-shading (§2), uptake and photosynthesis (§3), diffusion (§4), metabolism and digestion (§5),
cell types (§6), development (§7), reproduction (§8), heredity (§9), the brain (§10), locomotion
(§11), feeding, engulfment and biting (§12), homeostasis and ageing (§13), and speciation and the
barcode (§14). The Gene Lab virtual cell, and how it sets a strain's six multipliers, is in
[systems-biology.md](systems-biology.md).

## 8. Reproducibility

- The same seed and configuration give the same history (`tests/test_world.py`).
- `config.LEGACY_V0_1` lists the settings under which this version reproduces v0.1.0 exactly
  (`kleiber_exponent = 0.75`, `light_saturation = 0`, `low_reynolds = false`, `engulf_ratio = 0`,
  `gut_capacity = 0`, `barcode_mutation_rate = 0`, `fair_birth_slots = false`). Snapshots saved by
  v0.1 load with them.

## 9. Parameters

*Evidence* describes the rule a parameter controls: **validated** (it reproduces a published pattern
in the project's validation study), **plausible** (it follows published biology but has not been
checked against data here) or **placeholder** (a modelling convenience). A blank means the parameter
is a setting of the experiment rather than a biological rule. To refresh the table after adding a
parameter, run `lifesynth params --write docs/odd.md`.

<!-- params:start -->
| Group | Parameter | Default | Unit | Range | Live | Evidence | Source | Meaning |
|---|---|---|---|---|---|---|---|---|
| world | `seed` | 7 |  |  |  |  |  | Random seed. The same seed and config give the same history. |
| world | `preset` | ecosystem |  |  |  |  |  | Starting community: 'ecosystem' (designed archetypes + the ancestral protist), 'primordial' (the unicellular ancestor only), 'predator_prey', or 'phagotrophy' (the ancestor plus a predator that swallows small cells whole). |
| world | `dish_radius` | 150.0 | cell radii | 60 to 400 |  |  |  | Radius of the virtual petri dish. |
| world | `grid_size` | 96 | cells per side | 32 to 256 |  |  |  | Resolution of the chemical/light fields. |
| world | `total_biomass` | 12000.0 | biomass units | 1000 to 50000 |  |  |  | Total matter in the closed dish: dissolved nutrients + food + organisms. |
| world | `initial_organisms` | 140 |  | 0 to 2000 |  |  |  | Organisms seeded at t=0. |
| world | `initial_algae` | 700 |  | 0 to 5000 |  |  |  | Algae particles seeded at t=0. |
| world | `max_organisms` | 1400 |  | 50 to 10000 |  |  |  | Hard population cap (performance guard). Births beyond it are refused and counted as births_blocked. |
| world | `fair_birth_slots` | True |  |  | yes | placeholder |  | At the population cap, budding parents and mated pairs compete for the free places at random. Off = budding parents go first, as in v0.1, so mating stops in a full dish. |
| world | `max_food` | 3500 |  | 100 to 20000 |  |  |  | Cap on algae + detritus particles. |
| world | `auto_reseed` | True |  |  | yes |  |  | When fewer than 5 organisms are left, re-seed a new lineage of the ancestral protist every 50 ticks ('abiogenesis'). Each re-seed is counted as reseeds in the statistics. |
| light | `light_intensity` | 1.0 | x noon sunlight | 0.0 to 2.0 | yes |  |  | Sunlight intensity. |
| light | `day_length` | 1800 | ticks | 200 to 20000 | yes |  |  | Ticks per day/night cycle. |
| light | `night_light` | 0.08 | x noon sunlight | 0.0 to 1.0 | yes |  |  | Light level at midnight relative to noon. |
| light | `light_pattern` | patches |  |  |  |  |  | Spatial light pattern: 'uniform', 'gradient' or 'patches'. |
| light | `light_patch_speed` | 1.0 |  | 0.0 to 5.0 | yes |  |  | Drift speed of bright patches. |
| light | `light_attenuation` | 2.0 |  | 0.0 to 10.0 | yes | plausible | Lambert-Beer law of light absorption | Self-shading coefficient k (Lambert-Beer): photosynthesisers in one patch share its light. |
| light | `light_saturation` | 0.6 | x noon sunlight | 0.0 to 2.0 | yes | plausible | Jassby & Platt 1976 | Light level I_k above which photosynthesis levels off (P-I curve). 0 = linear in light, as in v0.1. |
| light | `photoinhibition` | 0.15 | per unit light | 0.0 to 1.0 | yes | plausible | Platt, Gallegos & Harrison 1980 | Photoinhibition beta: how fast photosynthesis falls in very bright light. |
| chemistry | `nutrient_diffusion` | 0.18 | per tick | 0.0 to 0.24 | yes | plausible | Fick's law of diffusion | Diffusion coefficient of dissolved nutrients (Fick's law). |
| chemistry | `michaelis_k` | 0.35 | nutrient units | 0.01 to 5.0 | yes | plausible | Monod 1949 | Half-saturation constant K for nutrient uptake (Michaelis-Menten / Monod). |
| chemistry | `pheromone_diffusion` | 0.2 | per tick | 0.0 to 0.24 | yes | plausible | Fick's law of diffusion | Pheromone diffusion coefficient. |
| chemistry | `pheromone_decay` | 0.02 | per tick | 0.0 to 0.5 | yes | placeholder |  | Pheromone decay per tick. |
| ecology | `algae_growth` | 0.03 | per tick | 0.0 to 0.05 | yes | plausible | Verhulst logistic growth | Max relative growth rate of algae (logistic growth). |
| ecology | `algae_max_energy` | 2.0 | biomass units | 0.5 to 10.0 |  | placeholder |  | Carrying capacity of a single algae particle. |
| ecology | `algae_seed_rate` | 3.0 | seeds per tick | 0.0 to 20.0 | yes | placeholder |  | New algae seeds per tick at full light. |
| ecology | `algae_seed_energy` | 0.25 | biomass units | 0.05 to 2.0 |  | placeholder |  | Biomass of a new algae seed. |
| ecology | `algae_decay` | 0.0003 | per tick | 0.0 to 0.01 |  | placeholder |  | Natural decay of algae (returns nutrients). |
| ecology | `meat_decay` | 0.0015 | per tick | 0.0 to 0.05 | yes | plausible | first-order decomposition (Olson 1963) | Decomposition rate of detritus/corpses into nutrients. |
| physiology | `temperature` | 20.0 | C | 0.0 to 40.0 | yes |  |  | Temperature. Metabolism and digestion scale by Q10^((T-20)/10). |
| physiology | `q10` | 2.0 |  | 1.0 to 4.0 | yes | plausible | Q10 of about 2-3 for metabolic rates (Gillooly et al. 2001) | Q10 temperature coefficient of metabolism. |
| physiology | `basal_metabolism` | 0.0022 | biomass units per tick | 0.0 to 0.02 | yes | plausible | DeLong et al. 2010 | Maintenance coefficient k in basal cost = k * upkeep^b per tick. |
| physiology | `kleiber_exponent` | 1.0 |  | 0.5 to 1.0 |  | plausible | DeLong et al. 2010; Kleiber 1932 | Allometric exponent b of maintenance cost. 1 = every cell pays its own way, as in protists; 0.75 = Kleiber's law for animals (the v0.1 default). |
| physiology | `photosynthesis_rate` | 0.016 | biomass units per tick | 0.0 to 0.05 | yes | plausible | light response x Monod uptake | Biomass fixed per photocyte per tick at noon sunlight and saturating nutrients. |
| physiology | `cell_biomass` | 0.6 | biomass units | 0.2 to 5.0 |  | placeholder |  | Structural biomass of one unit-size cell. |
| physiology | `cell_storage` | 3.0 | biomass units | 0.5 to 10.0 |  | placeholder |  | Energy reserve capacity per cell. |
| physiology | `lipocyte_storage` | 5.0 | biomass units | 0.0 to 20.0 |  | placeholder |  | Extra reserve per lipocyte. |
| physiology | `growth_interval` | 40 | ticks | 1 to 500 |  | placeholder |  | Minimum ticks between two cell divisions during development. |
| physiology | `eat_rate` | 0.06 | biomass units per tick | 0.0 to 0.5 |  | plausible | Holling 1959 | Biomass a phagocyte can ingest per tick. |
| physiology | `attack_rate` | 0.04 | biomass units per tick | 0.0 to 0.5 |  | plausible | Holling 1959 | Biomass a phagocyte can bite from prey per tick. Biting only: engulfment is set by engulf_ratio, so a dish without predation needs both at 0. |
| physiology | `bite_damage` | 0.5 |  | 0.0 to 5.0 | yes | placeholder |  | Tissue damage per unit of biomass bitten (relative to body mass). |
| physiology | `size_refuge` | True |  |  | yes | plausible | Boraas et al. 1998 | Size refuge: prey over 4x the predator's mass cannot be bitten. |
| physiology | `engulf_ratio` | 1.0 | x predator cell mass | 0.0 to 3.0 | yes | plausible | Hansen, Bjornsen & Hansen 1994 | Gape limit: prey up to this multiple of the mass of one of the predator's cells, without spines, can be swallowed whole. 0 = biting only, as in v0.1. attack_rate does not affect engulfment. |
| physiology | `gut_capacity` | 0.3 | x body mass | 0.0 to 3.0 | yes | plausible | Holling 1959 | Food-vacuole capacity. An organism whose vacuoles hold more than this stops eating until it has digested (handling time, Holling type II). 0 = instant digestion, as in v0.1. |
| physiology | `digestion_rate` | 0.01 | x body mass per tick | 0.001 to 0.2 | yes | plausible | Holling 1959 | Food digested per tick (scaled by Q10), into free reserve space only. |
| physiology | `photodamage` | 0.002 |  | 0.0 to 0.05 | yes | plausible |  | Health lost per tick at full light per doubling of ROS (Gene Lab strains with weak ROS defence). |
| physiology | `spine_damage` | 0.6 |  | 0.0 to 5.0 |  | placeholder |  | Damage reflected to an attacker that bites a spinocyte. |
| physiology | `plant_efficiency` | 0.6 |  | 0.05 to 1.0 | yes | plausible |  | Max assimilation efficiency for algae (herbivores). |
| physiology | `meat_efficiency` | 0.85 |  | 0.05 to 1.0 | yes | plausible |  | Max assimilation efficiency for meat (carnivores). |
| physiology | `movement_cost` | 0.0015 | biomass units per tick | 0.0 to 0.02 |  | placeholder |  | Energy cost per unit of flagellar effort. |
| physiology | `min_repro_age` | 150 | ticks | 0 to 5000 |  | placeholder |  | Minimum age before reproduction. |
| physiology | `repro_cooldown` | 160 | ticks | 0 to 5000 |  | placeholder |  | Ticks between two reproductions. |
| evolution | `mutation_scale` | 1.0 |  | 0.0 to 5.0 | yes |  |  | Multiplier on every lineage's evolved mutation rate. |
| evolution | `speciation_threshold` | 0.09 |  | 0.02 to 1.0 | yes | placeholder |  | Genetic distance from the founder genome that defines a new species. |
| evolution | `sexual_reproduction` | True |  |  | yes |  |  | Allow mating and recombination between compatible organisms. |
| evolution | `mate_compatibility` | 0.12 |  | 0.0 to 1.0 | yes | placeholder |  | Max trait distance for two organisms to mate (reproductive isolation). |
| evolution | `barcode_mutation_rate` | 0.002 | per site per generation | 0.0 to 0.05 | yes | plausible | Kimura 1968; Jukes & Cantor 1969 | Substitution rate of the neutral DNA barcode (64 sites, inherited from one parent). |
| physics | `low_reynolds` | True |  |  | yes | plausible | Purcell 1977 | Overdamped swimming: velocity follows thrust at once and stops when thrust stops. Off = the v0.1 model with momentum. |
| physics | `thrust_force` | 0.25 |  | 0.0 to 2.0 | yes | placeholder |  | Force per unit of flagellar capacity. |
| physics | `turn_torque` | 0.25 |  | 0.0 to 2.0 | yes | placeholder |  | Torque per unit of flagellar capacity. |
| physics | `drag` | 0.4 |  | 0.01 to 5.0 | yes | plausible | Stokes' law | Viscous (Stokes) drag coefficient. |
| physics | `angular_drag` | 0.5 |  | 0.01 to 5.0 | yes | plausible | Stokes' law | Rotational drag coefficient. |
| world | `stats_interval` | 30 | ticks | 1 to 1000 |  |  |  | Ticks between two statistics samples. |
<!-- params:end -->

## References

- Boraas ME, Seale DB, Boxhorn JE (1998). Phagotrophy by a flagellate selects for colonial prey: a
  possible origin of multicellularity. *Evolutionary Ecology* 12:153–164.
- DeLong JP, Okie JG, Moses ME, Sibly RM, Brown JH (2010). Shifts in metabolic scaling, production,
  and efficiency across major evolutionary transitions of life. *PNAS* 107:12941–12945.
- Grimm V, et al. (2006). A standard protocol for describing individual-based and agent-based
  models. *Ecological Modelling* 198:115–126.
- Grimm V, et al. (2010). The ODD protocol: a review and first update. *Ecological Modelling*
  221:2760–2768.
- Grimm V, et al. (2020). The ODD protocol for describing agent-based and other simulation models:
  a second update to improve clarity, replication, and structural realism. *Journal of Artificial
  Societies and Social Simulation* 23(2):7.
- Hansen B, Bjørnsen PK, Hansen PJ (1994). The size ratio between planktonic predators and their
  prey. *Limnology and Oceanography* 39:395–403.
- Holling CS (1959). Some characteristics of simple types of predation and parasitism. *The
  Canadian Entomologist* 91:385–398.
- Jassby AD, Platt T (1976). Mathematical formulation of the relationship between photosynthesis and
  light for phytoplankton. *Limnology and Oceanography* 21:540–547.
- Kimura M (1968). Evolutionary rate at the molecular level. *Nature* 217:624–626.
- Lalejini A, et al. (2019). Data standards for artificial life software. *ALIFE 2019: Proceedings
  of the Artificial Life Conference*, 507–514.
- Platt T, Gallegos CL, Harrison WG (1980). Photoinhibition of photosynthesis in natural assemblages
  of marine phytoplankton. *Journal of Marine Research* 38:687–701.
- Purcell EM (1977). Life at low Reynolds number. *American Journal of Physics* 45:3–11.
- Rosenzweig ML (1971). Paradox of enrichment: destabilization of exploitation ecosystems in
  ecological time. *Science* 171:385–387.
- Scott M, Gunderson CW, Mateescu EM, Zhang Z, Hwa T (2010). Interdependence of cell growth and gene
  expression: origins and consequences. *Science* 330:1099–1102.
