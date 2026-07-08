# Phase A: Feasibility and Geography Selection

## Status

Completed.

## Objective

Phase A tested whether V2 should be built as a `metro-year` or `county-year` panel using public U.S. data sources that can plausibly support a stronger econometric design than the current state-year MVP.

## Sources Reviewed

- CDC WONDER natality request page: <https://wonder.cdc.gov/natality-current.html>
- NCHS Vital Statistics Online data portal: <https://www.cdc.gov/nchs/data_access/vitalstatsonline.htm>
- 2024 NCHS natality public-use file user guide: <https://ftp.cdc.gov/pub/Health_Statistics/NCHS/Dataset_Documentation/DVS/natality/UserGuide2024.pdf>
- ACS 1-year API page: <https://www.census.gov/data/developers/data-sets/acs-1year.html>
- ACS 5-year API page: <https://www.census.gov/data/developers/data-sets/acs-5year.html>
- FHFA HPI datasets page: <https://www.fhfa.gov/data/hpi/datasets>
- HUD FMR datasets page: <https://www.huduser.gov/portal/datasets/fmr.html>
- Census Building Permits Survey page: <https://www.census.gov/construction/bps/index.html>
- BLS LAUS page: <https://www.bls.gov/lau/>
- BLS QCEW page: <https://www.bls.gov/cew/>

## What We Learned

### 1. Natality is the key bottleneck

The NCHS public-use natality files are excellent for national microdata research, but they are not enough by themselves for a county- or metro-level outcome panel.

The decisive limitation from the 2024 user guide is explicit:

- the natality micro-data file does not include geographic detail such as state or county of birth

That means V2 cannot simply switch from the current state-year panel to a county-year panel by downloading the public-use birth files alone.

At the same time, CDC WONDER confirms that counts can be obtained by:

- state
- county
- urbanization

This makes county-level outcome construction technically feasible through WONDER exports, but still operationally heavier and less elegant than a clean downloadable API-native panel.

### 2. ACS strongly favors metro-year over county-year for annual controls

ACS 1-year estimates are available for:

- all metropolitan statistical areas
- counties and places with populations of 65,000 or more

This matters a lot.

For metro-year, ACS 1-year supports a true annual panel for income, demographics, and housing controls across all metros.

For county-year, ACS 1-year coverage drops out for many smaller counties, which would either:

- reduce coverage substantially, or
- force a fallback to ACS 5-year rolling windows

ACS 5-year remains available for both geographies, but rolling 5-year estimates are a weaker fit for an annual panel design that aims to interpret within-area year-to-year change.

### 3. Housing price data are cleaner at the metro level

FHFA provides well-supported HPI series for metropolitan statistical areas and divisions.

FHFA also provides county-level annual developmental indexes, which means county-year is not impossible. But the county layer is clearly more experimental than the metro layer:

- metro/division HPI is a core FHFA product
- county HPI is available only as annual developmental indexes

That makes metro-year the more stable default for the first V2 build.

### 4. Rent data naturally align with metro geography

HUD states that annual FMRs are estimated for:

- OMB-defined metropolitan areas
- some HUD-defined subdivisions of metropolitan areas
- each nonmetropolitan county

This is a strong signal in favor of metro-year.

County-year rent measurement is not fully symmetric:

- nonmetropolitan counties are directly covered
- metropolitan counties are not the natural primary unit in the HUD FMR system

So if rent affordability is a core V2 feature, metro-year is the more natural geometry.

### 5. Housing supply works for both

The Census Building Permits Survey publishes annual estimates for:

- states
- core-based statistical areas
- counties

This source does not force the geometry choice by itself. It supports either design.

### 6. Labor-market controls are simpler at metro-year

BLS LAUS explicitly supports metropolitan area employment and unemployment estimates.

BLS QCEW supports both county and MSA employment/wage data.

So labor-market data are feasible for both designs, but the cleanest unemployment path is easier to document for metro-year than for county-year from the main official portals reviewed in Phase A.

## Decision

### Primary V2 geography: `metro-year`

This is the Phase A decision.

### Why metro-year wins

- ACS 1-year gives full annual metro coverage, while county coverage is population-limited.
- FHFA metro HPI is a core maintained product, while county HPI is developmental.
- HUD FMR is naturally organized around metropolitan areas and nonmetropolitan counties.
- BLS metro unemployment is easier to source cleanly than county unemployment.
- CDC WONDER county counts can still be aggregated upward into metro-level outcomes through a county-to-CBSA crosswalk.

### Why county-year is not the first build

County-year is still analytically attractive, but Phase A shows that it introduces multiple avoidable frictions all at once:

- weaker annual ACS coverage
- less natural rent alignment
- heavier outcome construction burden
- more geography maintenance
- more dependence on developmental or uneven source layers

That makes county-year a strong future extension, not the best first implementation target for V2.

## Practical Interpretation

The Phase A conclusion is not that county-year is impossible.

The conclusion is that if the goal is to build a stronger portfolio-quality V2 with a realistic implementation path, `metro-year` is the best first upgrade from the current state-year MVP.

County-year can remain valuable for:

- robustness checks
- selected sub-analyses
- a later V2.1/V3 branch if the metro design proves too coarse

## Next Step

Phase B should now formalize the `metro-year` raw contract:

1. define the V2 raw files
2. define the county-to-CBSA crosswalk layer
3. document years, identifiers, and units
4. specify which sources are primary versus fallback
