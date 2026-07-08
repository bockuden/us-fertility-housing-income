# Final Summary

## Scope

This MVP builds a reproducible U.S. state-year panel to study whether fertility rates are associated with housing costs, income, labour-market conditions, and demographic composition.

The pipeline currently runs on real local raw inputs from:

- CDC WONDER natality export
- Census ACS API
- BEA SAINC.zip
- BLS public API

## Current Coverage

- Full panel file: `data/processed/us_state_year_panel.csv`
- Rows: 918
- Geography: 50 states + DC
- Raw natality span: 2007-2024
- Current model-ready span: 2010-2019

The model-ready window is narrower because the current BLS pull stops at 2019 after public-API rate limiting, and the current CDC export has missing `fertility_rate` values for 2021-2024.

## Modeling Result

The current holdout evaluation uses train years `2010-2017` and test years `2018-2019`.

Best current predictive model:

- Model: `lasso_cv`
- MAE: `0.834`
- RMSE: `1.091`
- R2: `0.962`

This outperforms the simple baselines on the current holdout slice.

## Interpretation Result

The strongest feature by permutation importance is `fertility_rate_lag1`. In the current setup, it contributes much more than any single housing or income variable.

Housing ablation results are currently conservative:

- Best model with housing variables: `lasso_cv`, `RMSE = 1.091`
- Best model without housing variables: `ridge_cv`, `RMSE = 1.039`

So the current housing block does not yet improve out-of-sample predictive accuracy in this specification.

At the same time, adding housing-affordability variables materially changes the `median_household_income` coefficient in linear models. That suggests the income and housing blocks are sharing overlapping signal, which is useful for interpretation but not evidence of causality.

## Practical Takeaway

At this stage, the project supports a careful statement like this:

Fertility differences across U.S. states are highly persistent over time, and the current housing and income variables appear more useful for contextual interpretation than for adding predictive lift beyond lagged fertility and fixed state structure.

## Limitations

- This is an associational MVP, not a causal identification strategy.
- The current modeling horizon is limited by source coverage.
- Housing and income measures are correlated, so coefficient movement across specifications should be expected.
- CDC WONDER still requires a manual export step for the natality CSV.
