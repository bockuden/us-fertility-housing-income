# Portfolio Pitch

## One-line GitHub / portfolio description

Reproducible U.S. fertility research pipeline that evolves from a state-year MVP into a metro-year fixed-effects study of housing affordability, housing supply, income, and fertility.

## Resume bullet

Built a public-data research pipeline on U.S. fertility and housing, upgrading the project from a `state-year` baseline to a `315-CBSA`, `2010-2024` metro-year panel with `two-way fixed effects`, clustered standard errors, explicit coverage diagnostics, and an exploratory event-study layer.

## Interview version

This project started as a careful state-year MVP and then deliberately evolved into a more serious metro-year research design. I built the ingestion and cleaning stack around CDC WONDER, ACS, FHFA, HUD FMR, BLS LAUS, BLS QCEW, and Census BPS, documented the raw contracts and diagnostics, then moved the analysis into a fixed-effects panel with cluster-robust inference. The final event-study screen is intentionally honest: it runs, but it does not yet justify a strong causal claim, so the project stays anchored on the FE baseline rather than overclaiming.

## What To Emphasize

- This is not just a model-training repo; it is a full research-engineering workflow.
- The strongest upgrade is methodological: finer geography, richer housing variables, FE estimation, and explicit diagnostics.
- The project shows judgment as much as implementation, because the final interpretation is careful about what the data can and cannot support.

## Short oral summary

I built a reproducible fertility-and-housing research pipeline on public U.S. data. The interesting part is not only the model output, but the progression from a simple state-year MVP to a metro-year fixed-effects design with better housing measures, coverage diagnostics, and an event-study screen that I chose not to overstate.
