# V3 Phase A Audit: Public Data Feasibility

This note records the first V3 data audit on the `v3-sipp-household-fertility` branch.

## Verified public sources

### Primary candidate: SIPP

The Census Bureau's 2024 SIPP release provides:

- the main public-use microdata file
- a data dictionary
- replicate weights
- longitudinal weights for the 4-year cohort

The official SIPP content page also confirms that SIPP collects:

- fertility
- family and household information
- housing expenditures
- income and employment information

Practical implication:

- SIPP is the strongest public-data candidate for a household-level fertility and housing design.
- The first V3 panel should start here.

### Secondary candidate: ACS PUMS

The ACS PUMS page confirms that ACS PUMS files are public and available in 1-year and 5-year versions.

The 2024 ACS PUMS variable dictionary confirms useful housing and fertility variables, including:

- `FER`: gave birth to child within the past 12 months
- `BDSP`: number of bedrooms
- `RMSP`: number of rooms
- `GRNTP`: gross rent
- `GRPIP`: gross rent as a percentage of household income
- `HINCP`: household income

Practical implication:

- ACS PUMS is a good robustness and consistency check.
- It is not a true longitudinal panel, so it should not be treated as the main causal design.

### Optional future extension: AHS

The American Housing Survey page confirms that:

- AHS is the most comprehensive national housing survey in the United States
- 2023 National Public Use File and 2023 Metropolitan Public Use File are publicly available

Practical implication:

- AHS is a strong housing-side supplement if V3 later needs sharper housing measurement.
- It is optional for the first build.

## Preliminary recommendation

The first V3 build should use:

1. SIPP as the primary panel source.
2. ACS PUMS as the cross-sectional robustness source.
3. AHS only if the housing measurement needs a stronger supplementary layer.

## Open questions for Phase B

1. What is the cleanest public SIPP panel unit?
2. Which fertility outcome is most stable and interpretable?
3. Which housing stress measure is most usable in the public file?
4. Is the first pass better as person-month, person-year, or household-year?

