# Handoff: deal-desk diagnostic graders, report and dashboard

Branch `hard-tasks-graders`, built on `hard-tasks` at `fd39269` (Krishiv's raw pivot results).

> **Status (merged into `main`):** the open items below were done on `deal-desk-final-graders`: cascade support in `TASK_RE`, tests that use whichever deal-desk tasks exist, and a dashboard split by task family. Reports are now per family (`reports/deal-desk-pivots.*`, `reports/deal-desk-cascade.*`; the old `reports/deal-desk.*` was identical to the pivots one). Rebuild everything with `sh hard_tasks/reproduce.sh`.

## What's on this branch

| Commit | What |
|---|---|
| `c475ab1` | `hard_tasks/analyze.py` (diagnostic graders on top of each task's own `grade.py`), `hard_tasks/metric_strict.py` (Harbor metric adding `perfect_rate` and `zero_rate`), `tests/test_hard_tasks_analyze.py`, and a "Grading and reports" section in `hard_tasks/README.md` |
| `000829c` | `reports/deal-desk.md` and `reports/deal-desk.json`: the run report for the pivot tasks (Opus, Sonnet and Haiku 5.5, 6 trials each) |
| `144f908` | `hard_tasks/dashboard.py`, `hard_tasks/dashboard_template.html` and the generated `reports/dashboard.html`: a local dashboard of tasks, runs and graders |

## How to run

```sh
python3 -m unittest tests.test_hard_tasks_analyze -v      # 4 tests
python3 hard_tasks/analyze.py --baselines                 # reference strategies only
R=hard_tasks/results/deal-desk-pivots
python3 hard_tasks/analyze.py --run opus=$R/q3-opus-k2 --run sonnet=$R/q3-sonnet-k2 --run haiku=$R/q3-haiku-k2 --out reports/deal-desk
python3 hard_tasks/dashboard.py                           # rebuilds reports/dashboard.html from hard_tasks/results
python3 -m http.server 8781 --directory reports           # then open http://localhost:8781/dashboard.html
```

The unit-test command fails with `No module named 'tests.test_hard_tasks_analyze'` under an Anaconda Python that has
its own `tests` package installed (conda and lightphe ship one). `tests/` has no `__init__.py`, so that package
wins. Run it with a different Python (for example `/usr/bin/python3`) or add an empty `tests/__init__.py`.

## What was verified (pivot tasks, this branch)

- All 4 unit tests pass.
- One-trial check: `analyze.py --task deal-desk-pivots-1` on `q3-opus-k2/deal-desk-pivots-1__4PjqQuM` gives
  reward 1.0, the same as its `verifier/reward.json`.
- Full report: Trials column is 6 / 6 / 6. Perfect is 5/6, 3/6 and 0/6, matching the `hard_tasks/README.md` table.
  All 18 recomputed rewards match `reward.json`, and every delivered count came from `details.json`
  (`delivered_source`), never the fail-closed fallback.
- `find_trials()` needed no change for Krishiv's layout (`<job>/<task>__<id>/output/actions.json`,
  `verifier/details.json`).
- Dashboard: every tab, and the detail view for all 21 trials (oracle included), render without errors.

## Open: the new `deal-desk-final` branch (cascade tasks)

`origin/deal-desk-final` (Krishiv, Dec 5) is based on `main`, not `hard-tasks`. Its `hard_tasks/` has the same
pivots 1-3 and the same 21 pivot trials, plus **`deal-desk-cascade-{1,2,3}`** with 30 trials (`results/deal-desk-cascade/c4-*`).
It drops the queue and MSA tasks. I tested this branch's code against a copy of it; nothing has been ported yet.

1. **`analyze.py` skips every cascade trial.** `TASK_RE` only matches `pivots|queue|queue-v2`, so each cascade job
   prints "no deal-desk trials found". The fix is one word:
   `TASK_RE = re.compile(r"(deal-desk-(?:pivots|cascade|queue(?:-v2)?)-\d)")`.
   With it, all 30 cascade rewards match `reward.json`, every delivered count comes from `details.json`, perfect is
   Opus 7/9, Sonnet 4/9, Haiku 1/9, and the per-email caught rates match Krishiv's table in
   `results/deal-desk-cascade/README.md` (a "partial" counts as not handled).
2. **The unit tests fail on that branch.** `test_keys_are_perfect_in_their_own_state` hard-codes the queue tasks,
   which `deal-desk-final` removed. Make the test lists use whichever `deal-desk-*` tasks exist (and add the
   cascades to the pivot-style checks). Run by hand, the cascades pass the same checks: every key scores 1.0 in its
   own state, and a queue one email behind scores 0 with revision lag 1.
3. **The dashboard Overview mixes task sets.** It builds and renders for that branch (6 tasks, 51 trials, no
   errors), but the model cards and the late-email table pool pivots and cascades (pivots' E1 and cascades' E1 are
   different emails), and the reference-strategies section always shows the pivot family. Group the Overview by
   task family.
4. **Error labels are pivot-shaped.** `slipped_quote` uses the pivots' `E2_slip`; cascades have no such key, so
   cascade mistakes land in `no_valid_approval` / `missed_discount`. Counts are right; a cascade-specific label
   (e.g. from `spec.json`'s `pivot_diffs` / `cascades`) would be clearer.

Suggested next step: new branch from `origin/deal-desk-final`, cherry-pick `c475ab1` and `144f908` (not `000829c`,
which was built from `hard-tasks`), apply 1-3, regenerate the report and dashboard, re-run the checks above.
`hard_tasks/README.md` differs between the branches, so the README hunk from `c475ab1` may conflict; keep both sides.
