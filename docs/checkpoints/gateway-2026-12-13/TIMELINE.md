# Gateway delivery timeline — December 13, 2026

This is a working delivery plan, not evidence that future work is already complete. Estimates are active engineering hours, excluding unattended reviewer/host-permission waiting. They assume reviewer availability, existing key/app access and timely resolution of the named source inputs. Current authorization covers this checkpoint; the future build/run task still needs its bundled authorization. Physical actions remain a separate explicit gate.

## Targets

- First bounded robot protocol/identity checks: **8–12 active engineering hours after resume**, followed by **60–90 minutes of attended setup/checks**. At 2–3 engineering hours per day, plan on **3–6 focused work sessions**. If resuming December 13 and working daily, the provisional date range is **December 15–18**, subject to the blockers below.
- One governed local gateway alternating between Misty B and mBot2, with saved completion/neutral evidence: **another 6–10 engineering hours after successful individual checks**. Allow **16–24 engineering hours total**, including integration/closeout contingency, plus approximately **1.5–2.5 hours of operator participation across the physical stages**. At 2–3 hours per day the planning range is **6–12 sessions**; a December 13 daily start gives a provisional **December 18–24** range.
- These are scheduling targets with low-to-medium confidence, not a guarantee. An unresolved source/firmware gap, failed physical check or different signing/network condition can change them. The two-hour diagnostic tripwire below prevents silent, indefinite process churn.

## Ordered stages and deliverables

| Stage | Engineering budget | What will be completed | Deb's involvement | Exit criterion |
|---|---:|---|---|---|
| 0. Off-device checkpoint | Current task | Public-safe status/guardrail/timeline/index; private Git source/review archive; verified remote commits | Destination approved | Remote hashes and private visibility verified; exclusions explicit |
| 1. Shared launch/verification blocker | 2 hours, timeboxed | One bundled task with a fixed human job deadline and approved attempt budget; dispatch-time authorization fix; justified startup control and correctly formatted capped logs; evidence-based decision on verifier path | One bounded-task approval; any genuinely new design choice | A verifier/control can start reliably under the reviewed policy, or a specific blocker and alternative decision are delivered |
| 2. Both endpoint release packages | 4–6 hours | Misty identity/private writer/existing-key path assembled; signer project identity/key-retention requirements reconciled; mBot source/API/version gap resolved or explicitly blocked; exact non-motion requests, stop limits and expected evidence for both robots | Confirm current facts; iPad/app access if a refresh is required | Complete packages and source provenance pass independent review; no claim that robots were reached |
| 3. Offline integration/release evidence | 2–4 hours | Relevant existing suites and adapter fixtures run within a bundled reviewed budget; source hashes and restore/install instructions pinned; one-command/checklist release for each endpoint | Approval already covers listed offline steps; physical release decision remains separate | Reviewed offline evidence; no unreviewed stub is represented as a live adapter; exact physical check ready |
| 4. First robot checks | 60–90 minutes attended, engineering counted separately | Misty identity/response observation and mBot bounded protocol/identity observation; save actual results and operator stop facts | Present with stable robots/network/cable; explicit physical approval | Each endpoint has current, independently reviewed real response evidence, or an exact failure record |
| 5. Live completion/neutral switching | 6–10 hours, conditional on stage 4 | Real endpoint completion and neutral observations connected to switching; stop/withdrawal behavior verified in permitted scope; local alternating demonstration and evidence report | One or two short attended sessions | Both routes traverse the same gateway; evidence distinguishes dispatched, completed, stopped and neutral; unsafe/unknown state prevents switching |

The first-check budget is stages 1–3 (8–12 hours). Stage 5 is not silently included in a claim that the first identity check means the gateway is finished.

## Before we get to the robots

The deliverable is executable, reviewed endpoint packages and offline evidence—not another design-only milestone. Specifically: the launch-time approval defect must be addressed; the signature/authority path must be demonstrated for the selected package; the current signing key must be usable without unintended re-enrollment; the mBot inputs must be pinned; private evidence recording must work; and the permitted physical sequence and cutoffs must be clear. Live network/physical facts are refreshed just before release, rather than repeatedly throughout offline drafting.

The 18-control Misty identity parser and 24-control writer already exist and passed; they are reused, not rebuilt. mBot already has a reviewed historical USB request/response sample. That sample is not full action/completion/neutral integration.

## Blockers that can move the targets

1. Both `/usr/bin/true` and OpenSSL aborted under the matched restricted launch conditions. The exact cause remains unproven. No guessed permission widening is adopted.
2. Runtime approvals were prepared before delayed host dispatch. One later collector refusal explicitly proved expiry; the earlier opaque refusal remains unproven. The next request must use the human-selected job deadline without a short human countdown, while retaining process timeouts and attempt accounting.
3. mBot's required primary API/body/version inputs remain incomplete. This budget assumes they can be resolved from authorized local primary material. If not, the missing input is reported, not hidden behind more wrappers.
4. Misty signing/app key continuity and local API exposure conditions require the appropriate reviewed release conditions and human decision.
5. A first physical response does not prove action completion, neutral state, autonomous operation or full AAuth conformance.

## Time and approval guardrail

After **two active engineering hours** on the shared startup blocker, provide a short decision report: observation, remaining hypotheses, next discriminating experiment and scope/budget needed. Do not spend another day in administrative micro-rounds. Carry non-blocking notes. One approval should cover the specified steps, tests, review-gated corrections and permitted reruns within a total budget. Stop only for an exhausted budget, a material scope/risk decision or the human deadline. Do not bypass existing guards before their reviewed replacement is authorized.

## What this timeline does not promise

Production deployment, independently authenticated external MCP/LLM admission, current AAuth draft conformance, AIIM integration/conformance, music missions, wallets/WAS, Misty A/RPi, care-pet sensors, Google/Amazon devices and public-venue deployment are not claimed complete by the local two-robot milestone. They remain separately scoped. Public-venue authorization expectations require investigation before a public demonstration; no policy coverage is asserted here.
