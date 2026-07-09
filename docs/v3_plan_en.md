# V3 Plan: Household-Panel Upgrade with SIPP

## Progress Tracking

Current branch:

- `v3-sipp-household-fertility`

Current status summary:

- Phase A: completed
- Phase B: completed
- Phase C: completed
- Phase D: completed
- Phase E: completed
- Phase F: completed

## 1. Goal

V3 should move the project from area-level associations to a household-level design that can speak more directly to the housing-and-fertility hypothesis.

The target outcome for V3 is:

- use a longitudinal household-level source as the primary dataset
- measure housing stress more directly than the current area-level proxies
- estimate whether changes in housing conditions within the same family are followed by changes in birth probability
- keep the work public-data-only and realistic for a portfolio project

## 2. Guiding Principle

V3 should aim for a stronger causal story, but it should not overpromise.

The practical objective is:

- build a clean household panel
- focus on within-family change rather than cross-sectional differences alone
- make fixed effects the default baseline
- add an event-study layer only if the timing around housing changes is plausible
- treat ACS PUMS and similar sources as robustness checks, not as the main identification strategy

## 3. Preferred Data Stack

### Primary source

- `SIPP` public-use longitudinal files

Why:

- it is a federal longitudinal household survey
- it includes fertility, family, household, housing expenditure, and income information
- it is better suited than area-level panels for a within-household fertility question

### Secondary source

- `ACS PUMS`

Why:

- useful for cross-sectional robustness
- includes housing-size and housing-burden micro variables
- can help verify whether the SIPP patterns are directionally consistent

### Optional extension

- `PSID`

Why:

- potentially stronger on family dynamics and housing transitions
- useful if a cleaner long panel is needed later
- not required for the first V3 deliverable

## 4. Working Research Question

Stronger version of the question:

> Do worsening housing conditions within the same household reduce the probability of a birth in the next period?

Operational version:

> Among women of childbearing age, are increases in housing burden, crowding, or housing instability followed by lower birth probability after controlling for household and time fixed effects?

## 5. Core Variables

### Outcome

- birth in next month / next year, depending on the panel structure
- first birth versus higher-order birth, if the data support that split

### Main housing variables

- rent burden or mortgage burden
- monthly housing cost
- rooms
- bedrooms
- crowding or persons-per-room proxy
- move indicator
- tenure: renter versus owner
- housing instability if available in the public file

### Main controls

- age
- age squared
- marital status
- partner presence
- employment status
- income
- education
- number of existing children
- race and ethnicity
- survey wave or calendar time fixed effects

## 6. Execution Phases

## Phase A: Data Audit and Variable Map

Status:

- completed

Working notes:

- SIPP is confirmed as the primary public household-panel source
- ACS PUMS is confirmed as the main public robustness source
- AHS remains optional as a later housing-depth extension
- the provisional first panel unit is `person-month`

Completed how:

- audited the official SIPP 2024 release page and content page
- confirmed the ACS PUMS 1-year and 5-year microdata pages
- confirmed the AHS 2023 National and Metropolitan PUF availability as an optional housing extension
- created the V3 data map in `docs/v3_data_map.md`
- created the V3 source manifest in `data/reference/v3_data_sources_manifest.csv`

Tasks:

1. Inspect the public SIPP documentation and data dictionary.
2. Identify the exact files that are usable without restricted access.
3. Build a variable map for:
   - fertility outcome
   - housing stress variables
   - household composition
   - income and labor controls
4. Decide whether the first V3 panel should be:
   - person-month
   - person-year
   - household-year

Success criterion:

- one documented data map and one clear panel unit choice

## Phase B: Panel Design

Status:

- completed

Completed how:

- frozen the panel unit as `person-month`
- selected women age `18-44` as the primary analytic sample
- defined the primary outcome as birth in the next observed period
- defined the main housing-treatment family as rent burden, mortgage burden, crowding, and move-related housing change
- set `SIPP` as the main identification source and `ACS PUMS` as robustness only
- documented mover handling, exclusion rules, and fallback annual/household units in `docs/v3_phase_b_design.md`

Tasks:

1. Define the analytic sample.
2. Define treatment timing.
3. Define the event window around housing change.
4. Decide how to handle movers, married respondents, and respondents with missing fertility timing.
5. Decide whether ACS PUMS is only for robustness or also for auxiliary features.

Success criterion:

- a frozen panel design that can be implemented without ambiguity

## Phase C: Cleaning and Panel Construction

Status:

- completed

Working notes:

- added the V3 source-status checker in `src/v3_download_data.py`
- added the flexible SIPP cleaner in `src/v3_clean_data.py`
- added the first V3 panel builder in `src/v3_panel.py`
- added a SIPP column-map template in `docs/v3_sipp_column_map_template.csv`
- smoke-tested the pipeline on a synthetic zipped SIPP-like file
- connected the scripts to the real public SIPP raw file and confirmed a workable column map
- switched the SIPP cleaner to selective ZIP column loading so the real file fits in memory on Windows

Completed how:

- built a reusable raw-source status report path for V3
- built a flexible alias-based cleaner that can survive raw column-name drift
- built a panel constructor that adds lagged variables and a first-pass `birth_next_period` label
- verified the new pipeline end-to-end on synthetic SIPP-style input
- verified the new pipeline on the real 2024 SIPP ZIP and produced the local cleaned and processed panel files

Tasks:

1. Download the selected public files.
2. Build repeatable cleaning scripts.
3. Normalize identifiers and time keys.
4. Construct the household/person panel.
5. Write unit tests for the main loaders and cleaners.

Success criterion:

- a reproducible V3 panel table exists locally

## Phase D: Baseline Econometric Layer

Status:

- completed

Completed how:

- fit pooled OLS baselines with time fixed effects
- fit two-way fixed-effects models via within transformation over person and month-year
- clustered standard errors by person
- wrote model summaries, coefficient tables, and a baseline note in `docs/v3_phase_d_baseline.md`
- ran the model on the current cleaned SIPP panel with the female 18-44 core sample when available

Tasks:

1. Fit pooled baseline models.
2. Fit fixed-effects models at the household or person level.
3. Add time fixed effects.
4. Add clustered standard errors where appropriate.
5. Check whether the housing coefficient survives basic controls.

Success criterion:

- a baseline model stronger than the current area-level V2 story

## Phase E: Event Study or Transition Analysis

Status:

- completed

Completed how:

- identified the first mover-coded housing transition as the primary event-study candidate
- kept a housing-pressure jump candidate as a sanity-check comparison, but it was too sparse to headline
- estimated a two-way fixed-effects transition layer with person and month-year demeaning
- clustered standard errors by person
- wrote the selected note in `docs/v3_phase_e_event_study.md`
- wrote candidate screen, coefficient, and sample tables under `reports/tables/`

Tasks:

1. Identify a plausible housing transition.
2. Test pre-trends.
3. Estimate event-time coefficients around the housing change.
4. Compare movers versus non-movers or burden-shock versus stable households.

Success criterion:

- either a usable event-study layer or a documented decision to stay with FE only

## Phase F: Reporting and README Update

Status:

- completed

Tasks:

1. Write the V3 narrative in the README.
2. Explain how V3 differs from V1 and V2.
3. State clearly what is association and what is closer to causal evidence.
4. Summarize the public-data limitations.

Success criterion:

- V3 reads like a serious research upgrade, not just another script pass

## 7. What Counts as Success

Minimum success:

- a clean household panel is built
- housing variables are measured more directly than in V2
- a fixed-effects model is estimated

Good success:

- the housing coefficient is stable across several specifications
- the result is robust on the primary panel and on a public cross-check source

Great success:

- a credible event-study or transition design produces interpretable pre/post patterns

## 8. What Not to Do First

- do not start with a complex IV design
- do not add too many new data sources at once
- do not try to keep every possible fertility subtype in the first pass
- do not treat ACS PUMS as a causal panel if it is only a repeated cross-section

## 9. Practical Starting Point

The next operational step is:

1. complete the SIPP data audit
2. choose the first panel unit and outcome definition
3. build the cleaning pipeline
4. only after that move into model estimation
