# V3 Phase B: Panel Design and Sample Rules

This document freezes the first operational V3 panel design.

## Design Summary

Primary unit:

- `person-month`

Primary source:

- `SIPP` public-use longitudinal files

Secondary robustness source:

- `ACS PUMS`

Optional housing extension:

- `AHS`

## Why `person-month`

`person-month` is the best starting unit because:

- the SIPP content pages explicitly include fertility, family and household, housing expenditures, and employment information
- SIPP also exposes household-structure and monthly/person-month style recodes in the public content documentation
- monthly timing is the cleanest way to test whether housing changes come before fertility changes
- it keeps the design closer to the actual hypothesis than annual aggregation

If the 2024 public file proves too messy for a clean monthly event structure, the fallback is:

- `person-year`

The last-resort fallback is:

- `household-year`

## Analytic Sample

Main analysis sample:

- women aged `18-44`
- valid SIPP person-month record
- valid fertility-related record
- valid housing and household-structure fields
- at least one usable lag observation

Why this sample:

- it keeps the fertility question focused on the relevant childbearing window
- it reduces noise from very young or much older respondents
- it is large enough to support fixed-effects estimation

Secondary samples:

- first-birth subsample
- already-mothers subsample
- renter subsample
- mover subsample

## Outcome Definition

Primary outcome:

- birth in the next observed period

Operational backup:

- birth within the next 12 months if monthly timing is coarse or partially missing

Potential outcome splits:

- first birth
- higher-order birth

Why this ordering:

- it is more useful to start with a simple binary fertility outcome
- the split by parity can come later once the panel construction is stable

## Housing Change Definition

Primary treatment candidates:

- increase in rent burden
- increase in mortgage burden
- increase in crowding
- move into smaller housing
- move coinciding with worse affordability

Event time definition:

- `t = 0` is the first month where the household crosses the chosen housing-stress threshold

Recommended event window:

- `-12` to `+12` months for the main monthly design

If the fallback annual design is needed:

- `-2` to `+2` years

## Treatment and Control Logic

Treatment group:

- households or persons that experience a clear housing-stress transition

Control group:

- households or persons with stable housing conditions during the same window

Mover handling:

- movers are not dropped by default
- movers are classified separately because the move itself can be the housing shock
- if a move causes a clear reduction in housing quality, it is treated as a candidate event

Stable-household handling:

- stable households are the main control group for the first event-study attempt

## Exclusion Rules

Drop or flag observations with:

- missing key person identifiers
- missing housing fields required for the treatment definition
- no usable lag or pre-period information
- ambiguous household linkage that prevents stable person-month tracking
- age outside the main fertility window for the primary model

Do not automatically drop:

- movers
- married respondents
- proxy responses, unless the required fertility or housing fields are unusable

## Controls and Fixed Effects

Baseline model structure:

- person fixed effects
- time fixed effects
- housing stress variables
- core socioeconomic controls

Core controls:

- age
- age squared
- marital status
- partner presence
- employment status
- income
- education
- number of existing children
- race and ethnicity

## Role of ACS PUMS

ACS PUMS is used for:

- cross-sectional robustness
- direction checks on rooms, bedrooms, rent, burden, and fertility

ACS PUMS is not used for:

- the main causal panel
- fixed-effects identification

## Phase B Deliverable

Phase B is complete when we have:

1. a frozen panel unit
2. a frozen analytic sample
3. a frozen outcome definition
4. a frozen housing-change definition
5. a clear rule for movers and stable households

## Open Questions for Phase C

1. Does the 2024 public SIPP file expose all required monthly keys cleanly?
2. Which housing-stress threshold is easiest to encode reproducibly?
3. Are the lag and event windows better at monthly or annual resolution?
4. Which variables should become the first cleaned columns in the panel builder?

