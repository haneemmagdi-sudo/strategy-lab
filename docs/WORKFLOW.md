# Workflow: from idea to production

```
Idea -> hypothesis TOML -> feasibility (counts only) -> (owner approves) lock -> Gate A-dev -> Gate A-holdout -> B Shadow -> C Demo -> D Small live
          ^ no edits after this point                one shot
```
| Stage | Where | Pass requirement | If it fails |
|---|---|---|---|
| A-dev | this lab | `PASS_DEV` (see METHODOLOGY) | log it, stop. Do not tune and re-run the same idea on the same data; register a *new* hypothesis with a stated reason |
| A-holdout | this lab | `PASS_HOLDOUT` | the idea is rejected for this dataset |
| B Shadow | Forex Trading System (shadow-only agent) | agreed number of weeks/trades; shadow expectancy not significantly below the lab's | back to the lab with the new evidence |
| C Demo | demo account | same, with real execution | stop and diagnose slippage/latency |
| D Small live | smallest size | pre-agreed drawdown stop | stop |

Rules
0. Run `lab feasibility` on every draft first. A hypothesis that cannot reach the sample criteria is dropped or redesigned before locking, never loosened afterwards.
1. The production repository receives **no strategy code** before `PASS_HOLDOUT` and the owner's explicit approval. Integration is an adapter that calls
   the lab's pure `signals(df, params)` function and runs in **shadow** first.
2. New data = new hypothesis version (the lock stores a data fingerprint). Extending history is encouraged: more data is the main source of power.
3. Regime-conditional strategies are registered with their regime definition **before** results are seen. Choosing a regime after looking at results is a new, family-counted hypothesis.
4. Keep the number of candidates bounded; every locked hypothesis raises the bar for the others in its family.
5. A failed hypothesis stays in `registry/` and `reports/`: negative results are part of the record.

## Folder and GitHub
The lab is a sibling folder of the project (`F:\config\strategy-lab` next to `F:\config\Forex Trading System`) and its own GitHub repository.
It reads data from a folder you point it at (`LAB_DATA_DIR`) and never writes into the project. Committed: code, tests, `hypotheses/`, `registry/`, `reports/`.
Not committed: market data, trade tables.
