# Verified status — December 13, 2026

## Actual hardware evidence

One historical mBot USB sample recorded one 16-byte write and one 24-byte response with matching frame checksums/lengths/index. Reviews419/420 accepted it. No claim of authenticated robot identity, firmware version, motion, stop, completion, neutral or full live gateway follows from it. The current fixture route being marked UNAVAILABLE does not erase this transport result.

## Offline evidence

| Component | Passed controls | Evidence review pair |
|---|---:|---|
| Gateway facade/coordinator | 43 | 525/526 |
| Durable ledger bridge | 32 | 545/546 |
| Outcome journal/recovery | 35 | 563/564 |
| Outcome fixture integration | 45 | 581/582 |
| Stored-record consistency | 29 | 599/600 |
| Checked local admission/consume | 46 | 613/614 |
| Observer | 26 | 665/666 |
| Observer/gateway fixture integration | 16 | 677/678 |
| Request boundary | 24 | 703/704 |
| Misty identity | 18 | 713/714 |
| Private evidence writer | 24 | 747/748 |
| Pure authority adapter | 12 | 753/754 |

These suites overlap. Their sum is not a count of independent features or live robot tests. Fixture database and synthetic transport results do not establish a live authenticated remote ingress, production durability/scaling or real robot terminal/neutral behavior.

## Recent source and diagnostic results

The Misty-aware signer source passed759/760 static review; it was not built/installed in this work and current key retention remains unproven. The strict external verifier remains gated.

The R3 startup diagnostic ran two no-key probes: both platform `/usr/bin/true` and Homebrew OpenSSL `version` aborted with SIGABRT. Both were reaped, postchecks passed, and the log query failed on fractional-second timestamp syntax.781/782 accepted the accurate evidence, not a root cause.

The corrected log-only collector passed783/784, but its single invocation refused at `approval_window` before querying logs because its runtime approval had expired.785/786 accepted that refusal evidence and recommended a dispatch-time authorization mechanism. That mechanism is proposed, not implemented or authorized. No automatic retry is available.

## What remains unproved

No new complete live Misty/mBot gateway traversal, real completion/neutral switch, current remote issuer verification, production LLM/MCP admission or current AAuth/AIIM conformance is claimed. Both endpoints remain first; implementation candidates are largely outside the robot branch and archived as such.

## Storage, SQLite and recovery

The fixture ledger has meta/boot/platform/session/grant/event/authority records. The outcome journal has metadata, boot ownership, invocation bindings and scoped hash-linked events. Separate stores do not provide proven cross-database atomicity, whole-store tamper resistance or distributed scaling. No database was opened for this checkpoint.

All current56 temporary queue-mirror files were copied and SHA256-verified against a durable local backup. Final queue check confirmed773–786 all complete. One timestamp-metadata difference was retained as two versions. The private Git source/review snapshot is an additional off-device checkpoint, not a backup of excluded raw runtime material.

## Candor about cost

Recent work spent disproportionate effort on bounded launch/review machinery. Static review caught real defects; preparation-time approval expiry also consumed attention without answering the robot question. The first opaque refusal’s exact cause is unproven; the later log collector’s expiry refusal is explicit. The bundled-task guardrail now requires consolidating routine steps and avoiding administrative micro-rounds.
