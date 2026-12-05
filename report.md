# Visual Task Factory: evaluation report

Dataset: 60 verified tasks (seed 42); 0 candidate renders rejected by the verifier (no reasons logged).

## Model: `oracle`

Overall: **100% (60/60; CI 94-100)**; unparseable responses: 0/60

| Task type | Chance | easy | medium | hard | All |
|---|---|---|---|---|---|
| bar_tallest | 21% | 100% (4/4; CI 51-100) | 100% (4/4; CI 51-100) | 100% (4/4; CI 51-100) | 100% (12/12; CI 76-100) |
| bar_compare | 50% | 100% (4/4; CI 51-100) | 100% (4/4; CI 51-100) | 100% (4/4; CI 51-100) | 100% (12/12; CI 76-100) |
| count_color | n/a | 100% (4/4; CI 51-100) | 100% (4/4; CI 51-100) | 100% (4/4; CI 51-100) | 100% (12/12; CI 76-100) |
| line_final_highest | 32% | 100% (4/4; CI 51-100) | 100% (4/4; CI 51-100) | 100% (4/4; CI 51-100) | 100% (12/12; CI 76-100) |
| spatial_extreme | 23% | 100% (4/4; CI 51-100) | 100% (4/4; CI 51-100) | 100% (4/4; CI 51-100) | 100% (12/12; CI 76-100) |

Counting: mean absolute error 0.00 objects over 12 answers.

## Model: `random`

Overall: **22% (13/60; CI 13-34)**; unparseable responses: 0/60

| Task type | Chance | easy | medium | hard | All |
|---|---|---|---|---|---|
| bar_tallest | 21% | 0% (0/4; CI 0-49) | 50% (2/4; CI 15-85) | 25% (1/4; CI 5-70) | 25% (3/12; CI 9-53) |
| bar_compare | 50% | 50% (2/4; CI 15-85) | 50% (2/4; CI 15-85) | 50% (2/4; CI 15-85) | 50% (6/12; CI 25-75) |
| count_color | n/a | 0% (0/4; CI 0-49) | 0% (0/4; CI 0-49) | 0% (0/4; CI 0-49) | 0% (0/12; CI 0-24) |
| line_final_highest | 32% | 50% (2/4; CI 15-85) | 0% (0/4; CI 0-49) | 50% (2/4; CI 15-85) | 33% (4/12; CI 14-61) |
| spatial_extreme | 23% | 0% (0/4; CI 0-49) | 0% (0/4; CI 0-49) | 0% (0/4; CI 0-49) | 0% (0/12; CI 0-24) |

Counting: mean absolute error 4.33 objects over 12 answers.

Sample failures (id: expected vs response):
- t0000 (bar_tallest/easy): expected `Papaya`, got `Mango`
- t0002 (count_color/easy): expected `2`, got `1`
- t0004 (spatial_extreme/easy): expected `teal`, got `brown`
- t0005 (bar_tallest/medium): expected `Apple`, got `Grape`
- t0006 (bar_compare/medium): expected `yes`, got `no`
- t0007 (count_color/medium): expected `1`, got `5`
- t0008 (line_final_highest/medium): expected `teal`, got `brown`
- t0009 (spatial_extreme/medium): expected `brown`, got `teal`
