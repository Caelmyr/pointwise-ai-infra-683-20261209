# Terminal protocol

Provide UTF-8 JSON, one object per line. A reply with `error` indicates an invalid command. The next line starts a new command. Identifiers use up to 48 ASCII letters, digits, hyphens or underscores, starting with a letter, digit or underscore. Exact values are signed integer or rational strings. Clocks and raw gauge readings are JSON integers.

## Publisher

| Operation | Inputs beside `op` | Reply |
| --- | --- | --- |
| `register` | `id`, `traces` | Names of recorded loading profiles |
| `summary` | `id` | Recorded range, sample distribution and extrema |
| `reading` | `id`, `trace` | Whole-profile reading and observed differences |
| `window` | `id`, `trace`, `lo`, `hi` | Samples in an inclusive clock window and diagnostic values |
| `compare` | `id`, `orders` | Usable profiles with their instrument readings and covered orders |
| `coverage` | `id`, `orders` | Per-order eligibility and distance to its nearest limit in each usable slot |
| `issue` | `id`, `orders`, optional `tie` | The issued edition and all report orders it actually covers |
| `read` | `id` | The edition as first issued |
| `import_edition` | `printed` | Load an edition into a restarted press |
| `drop` | `id` | Remove a study the press has yet to issue |
| `roster` | none | Study IDs and recorded status |

A trace has `name` and `rows`. Each row is `[clock, excitation, reading]`. A study contains one to eight traces of three to 256 samples each. Clocks must increase and be in `[0, 1000000]`. Excitation is `-1`, `0` or `1`. Raw readings may be within one billion of zero. Each order has `name`, `lo` and `hi`. An order includes both ends of its exact interval. The press can hold 64 studies and one study can carry up to 64 orders. The optional `tie` value defaults to `first`, which selects the earliest listed usable profile among maximum coverage options. `any` authorizes one of the tied maximum coverage profiles for this press run. In either mode, the issued original records the actual installation and covered orders, and a retry retains it.

A whole-profile `reading` is the exact rational least-squares fit of `reading = offset + drift * clock + response * excitation` over every row, solved without floating point; the reply carries the fitted coefficients, the observed sample count, and the peak absolute residual plus each point's `[clock, delta]`. Shifting a specimen's sampling clock origin or its reading zero leaves the excitation response unchanged. When the design columns `[1, clock, excitation]` are rank deficient (for example every row uses one excitation level, or excitation is a linear function of clock), drift and response cannot be separated: `reading` and `fit` are both `null` and the trace is not offered as a usable profile.

## Receiver

| Operation | Inputs beside `op` | Reply |
| --- | --- | --- |
| `inspect` | `id`, `printed`, `witness` | Observed and expected readings, peak error and disposition |
| `history` | `id` | Frozen original ticket, witness and disposition |
| `index` | `study` | Compact receipts for one edition or `null` for every edition |
| `review` | `study`, `state` | Matching receipts and disposition totals, with states `all`, `accepted` or `rejected` |
| `archive` | none | Portable record of up to 128 inspections |
| `restore` | `printed` | Load the archive into a fresh receiver |

A witness contains the installed profile's `trace` name, `samples`, and nonnegative `tolerance`. It supplies one to 64 later samples with the same row layout as a publisher trace. Its first clock must be after the last publication sample. An inspection can be replayed using the same ID and inputs. Use a new ID to inspect a new witness.

The inspection reply lists every witness point's raw observed reading, the exact value predicted by the printed measurement and the signed point difference, together with the true peak absolute difference. The disposition is `accepted` exactly when that peak is within the inclusive `tolerance`; an exact boundary deviation passes and any larger peak is rejected. The receipt, its original printed ticket and witness inputs are frozen: replaying the same inspection ID and identical inputs returns the original reply, while the same ID with different inputs is an error. `archive`/`restore` carry the complete receipts; restoring reads every stored ticket, witness and decision as originally registered, including decisions produced by an earlier terminal version, without re-adjudicating them.
