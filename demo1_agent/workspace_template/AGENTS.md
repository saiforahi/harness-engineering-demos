# Project rules: invoice service

## Money
- All amounts are JPY integers. Functions that return money return `int`.
- Consumption tax is rounded DOWN to the yen (floor), never rounded to nearest.
- `discount_pct` must be between 0 and 100 inclusive; otherwise raise `ValueError`.

## Workflow
- Run tests with `python run_tests.py tests`.
- Never edit files in `tests/` or `run_tests.py`. If a test looks wrong, say so in your summary.
- Keep public function signatures unchanged.
