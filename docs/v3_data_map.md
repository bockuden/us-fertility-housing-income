# V3 Data Map: SIPP First, ACS PUMS as Robustness

## Phase A Decision

The first V3 pass will use `SIPP` as the primary data source and `ACS PUMS` as the main public robustness source.

Provisional panel unit:

- `person-month`

Why this is the best starting point:

- SIPP is a longitudinal household survey, so it is better suited to within-family change than the current area-level V2 stack.
- SIPP explicitly covers fertility, family and household structure, housing expenditures, income, and employment.
- ACS PUMS provides a public cross-sectional check on the direction of the housing-fertility pattern.
- AHS can be added later if the housing measurement needs to become sharper.

## Public Source Inventory

### Primary source: SIPP

Planned local targets:

- `data/raw/sipp_2024_primary_puf.zip`
- `data/raw/sipp_2024_replicate_weights.zip`
- `data/raw/sipp_2024_data_dictionary.pdf`
- `data/raw/sipp_2024_longitudinal_weights.zip`

What each item is for:

- primary PUF: person and household records for the main panel
- replicate weights: variance estimation and survey support
- data dictionary: exact variable names and record structure
- longitudinal weights: panel estimation support

### Secondary source: ACS PUMS

Planned local targets:

- `data/raw/acs_2024_pums_person.csv.gz`
- `data/raw/acs_2024_pums_housing.csv.gz`
- `data/raw/acs_2020_2024_pums_person.csv.gz`
- `data/raw/acs_2020_2024_pums_housing.csv.gz`

What each item is for:

- person files: fertility and household composition checks
- housing files: rooms, bedrooms, rent, burden, tenure checks
- 1-year files: sharper annual robustness
- 5-year files: wider coverage and smoother cross-checks

### Optional extension: AHS

Planned local targets:

- `data/raw/ahs_2023_national_puf.zip`
- `data/raw/ahs_2023_metropolitan_puf.zip`

What each item is for:

- national PUF: detailed housing-side validation
- metropolitan PUF: geography-aware housing robustness

## Variable Map

### Outcome block

Primary outcome candidate:

- birth in the next period

Possible outcome variants:

- first birth
- higher-order birth
- birth within 12 months

### Housing stress block

Candidate variables:

- housing cost burden
- monthly rent
- monthly mortgage cost
- rooms
- bedrooms
- crowding proxy
- tenure
- move or residential change

Interpretation:

- this block is the direct test of the housing-pressure hypothesis
- tighter housing or higher cost burden should be the first variables checked against fertility timing

### Household structure block

Candidate variables:

- number of people in household
- number of own children
- family type
- marital status
- parent pointers
- presence of partner

Interpretation:

- this block helps separate housing pressure from family composition changes

### Socioeconomic control block

Candidate variables:

- age
- age squared
- income
- employment status
- education
- race and ethnicity
- survey wave or calendar time

Interpretation:

- this block reduces the chance that the housing coefficient is just a proxy for a broad SES shift

## Recommended First Modeling Unit

The first V3 model should use `person-month` if the SIPP record structure supports clean monthly timing.

Why:

- housing changes and fertility timing can be misaligned at annual resolution
- monthly timing makes it easier to test pre/post patterns
- person-level timing is closer to the actual hypothesis than household-year averaging

Fallback if monthly structure is too messy:

- `person-year`

Last-resort fallback:

- `household-year`

## Phase A Deliverable

Phase A is complete when we have:

1. a documented source inventory
2. a clear first panel unit
3. a first-pass variable map
4. one explicit recommendation for the first V3 cleaning pipeline

## Open Questions for Phase B

1. Which SIPP record keys should be treated as canonical?
2. Which fertility outcome is the cleanest in the public file?
3. Can move timing be aligned tightly enough for event-study work?
4. Should ACS PUMS remain robustness-only, or should it also supply auxiliary controls?

