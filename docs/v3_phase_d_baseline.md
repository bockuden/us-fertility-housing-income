# V3 Phase D Baseline Econometrics

This note records the first baseline econometric pass on the cleaned SIPP panel.

## Baseline setup

- outcome: `birth_next_period`
- analytic sample: female respondents age 18-44 when available in the panel
- pooled model: OLS with time fixed effects
- planned FE model: two-way within transformation over person and month-year
- standard errors: clustered by person

## Housing proxies

- `housing_pressure = log1p(tdebt_rent) - log1p(thinc_rent)`
- `housing_equity = log1p(teq_rent) - log1p(thval_rent)`

## Best current fits

- best pooled spec: `pooled_ols_full` with R2 = 0.042
- FE specification: not estimable because the public SIPP outcome has no within-person variation in this sample

## Interpretation guardrail

The published pooled estimates are associational only. The public SIPP file releases child birth year, not month, so the derived monthly outcome cannot identify person fixed effects here.
