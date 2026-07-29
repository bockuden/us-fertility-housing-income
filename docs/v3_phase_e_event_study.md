# V3 Phase E Event-Study / Transition Layer

This note records the event-study feasibility check on the SIPP panel.

## Design choice

- result: not estimable with the public SIPP birth-timing fields
- outcome: `birth_next_period`

## Candidate screen

- `not_estimable`: treated_people=0, pre_abs_mean=na, rows=135864

## Interpretation

The public file releases child birth year rather than month. The derived monthly outcome is constant within each person, so a person fixed-effects event study has no identifying variation.
