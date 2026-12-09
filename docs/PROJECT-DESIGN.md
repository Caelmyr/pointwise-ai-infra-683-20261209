# Step Bench engineering design

## 功能模块

| ID | Module | Responsibility | Source | Tests |
| --- | --- | --- | --- | --- |
| M1 | Traces | Validate raw clock, excitation and sample records and present diagnostic slices | `stepbench/traces` | `tests/test_traces.py` |
| M2 | Dispatch | Compare actual physical slots, issue one edition and maintain its recorded bytes | `stepbench/dispatch` | `tests/test_dispatch.py` |
| M3 | Inspection | Read the late witness and archive its decisions with the original edition | `stepbench/inspection` | `tests/test_inspection.py` |

The publisher owns loading profiles and report orders. The receiver owns later physical observations and keeps a separate receipt for each inspection. Their only shared instrument artifact is the printed edition. The local JSONL transport checks frame size, decodes commands and dispatches them to one role.

## 边界用例

| Case | Boundary | Runtime | Tests |
| --- | --- | --- | --- |
| TRAP-15 | A malformed sample or duplicate clock leaves the roster unchanged | `stepbench/traces/schema.py` | `tests/test_traces.py` |
| TRAP-22 | Exact closed report limits, including a zero-width interval | `stepbench/dispatch/coverage.py` | `tests/test_dispatch.py` |
| TRAP-39 | Reopen a press with the original edition and no loading profiles | `stepbench/dispatch/books.py` | `tests/test_dispatch.py` |
| TRAP-48 | A repeated witness ID can read its frozen observations only | `stepbench/inspection/ledger.py` | `tests/test_inspection.py` |
| TRAP-54 | The latest publisher clock is still too early for a later witness | `stepbench/inspection/witness.py` | `tests/test_inspection.py` |
| TRAP-59 | Restore rejects an inconsistent receipt before installing any archive state | `stepbench/inspection/ledger.py` | `tests/test_inspection.py` |
