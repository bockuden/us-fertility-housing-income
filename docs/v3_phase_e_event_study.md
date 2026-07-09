# V3 Phase E Event-Study / Transition Layer

This note records the first exploratory event-study pass on the SIPP panel.

## Design choice

- selected candidate: `mover_transition`
- event definition: `first observation where tmover != 1`
- estimation: two-way fixed effects with person and month-year demeaning
- standard errors: clustered by person
- outcome: `birth_next_period`

## Candidate screen

- `mover_transition`: treated_people=765, control_people=5,981, rows=127,492, pre_abs_mean=0.0046, post_abs_mean=0.0056, R2=0.0060
- `burden_jump`: treated_people=10, control_people=6,736, rows=131,813, pre_abs_mean=0.0015, but the treated sample is too small to headline

## Interpretation

The mover-based layer is useful as an exploratory transition analysis, but it is not yet a clean causal design.
The pre-trend is not flat enough to call this a final identification strategy, so the right framing is still a stronger timing check rather than a proof.
