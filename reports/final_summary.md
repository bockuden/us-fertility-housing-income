# Final Summary

## Project Arc

This repository now reads as a two-stage research build rather than a single pet-model notebook.

- `V1 / MVP` establishes the reproducible state-year baseline.
- `V2` upgrades the project to a metro-year panel with richer housing measures, explicit coverage diagnostics, `two-way fixed effects`, clustered standard errors, and a documented exploratory event-study screen.

That progression is the main portfolio value of the project.

## V1 Summary

The MVP builds a U.S. `state-year` panel and asks whether fertility is associated with housing costs, income, labour-market conditions, and demographic composition.

Current MVP facts:

- panel: `918` rows
- geography: `50 states + DC`
- raw natality span: `2007-2024`
- current model-ready window: effectively `2010-2019`

Best current predictive model on the held-out `2018-2019` slice:

- model: `lasso_cv`
- `MAE = 0.834`
- `RMSE = 1.091`
- `R2 = 0.962`

Interpretation:

- `fertility_rate_lag1` dominates predictive performance
- the current housing block is more useful for interpretation than for predictive lift
- housing and income variables share overlapping signal, so coefficient movement across specifications is expected

## V2 Summary

V2 is the serious methodological upgrade.

What changes in V2:

- geography moves to `CBSA-year`
- the panel adds `FHFA HPI`, `HUD FMR`, `Census BPS`, and `BLS QCEW`
- the feature layer expands to a richer affordability and housing-supply block
- the econometric baseline moves to `pooled OLS + two-way fixed effects + clustered SE`

Current V2 facts:

- merged metro-year panel: `4661` rows
- geography: `315` CBSAs
- years: `2010-2024`
- feature table: `145` columns

Current V2 modeling slices:

- `model_ready_v2_core = 4142`
- `model_ready_v2_no_acs_fallback = 3849`
- `model_ready_v2_full_county_coverage = 1857`
- `model_ready_v2_strict = 1722`

## V2 Econometric Takeaway

The current headline result is the FE layer, not the event-study layer.

Current FE signal:

- `permit_rate_per_1000_population` is positive and statistically significant in the current FE specifications
- `home_value_to_income_ratio` is negative and becomes significant in the lagged FE specifications
- `rent_to_income_ratio` stays positive in the current FE specifications, but is more specification-sensitive than the permit and home-value burden terms

This means the current V2 results do not support a one-line story such as "housing is simply more important than income."

The more honest reading is:

- housing cost pressure and housing supply are not behaving like one interchangeable block
- finer geography plus fixed effects reveals more structure than the state-year MVP
- the V2 design is clearly stronger than V1, but it is still not a final causal design

## Event-Study Takeaway

The repository now includes a real shock-screen and provisional event-study layer.

Best current screened candidate:

- `rent_burden_surge`

But the current event-study should not be used as the headline claim:

- pre-period coefficients are not statistically alarming, but they are too similar in scale to the post-period coefficients
- post-period coefficients are also weak and not statistically significant in the current common-event setup

So the correct interpretation is:

- the event-study layer is implemented and useful as a design probe
- the project should still be anchored on the fixed-effects baseline, not on a causal-shock claim

## Portfolio Framing

What makes the project portfolio-grade now is not a magical final coefficient.

It is the full arc:

- real public-data ingestion with manual and API source coordination
- documented raw contracts and acquisition manifests
- cleaned intermediate layers and merge diagnostics
- a metro-year feature build with explicit sample flags
- FE estimation with clustered standard errors
- an event-study screen that is honest enough to say "not yet convincing"

That reads much more like a serious research-engineering project than a one-off ML pet project.

## Remaining Limits

- the current V2 outcome layer still inherits partial county coverage for part of the metro panel
- `ACS 1-year` has the standard `2020` gap, so some rows use explicit `ACS 5-year` fallback
- the current event-study layer is exploratory, not a clean causal design
- a stronger causal jump would likely require a more explicit external shock or a different public-policy treatment design
