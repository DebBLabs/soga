# mBot2 untimed cold approval — draft, not execution authorization

Cold preparation, fact/digest review, iPad signing, direct Finder transfer and cryptographic receipt verification have no countdown. Authority uses approved_at for chronology and expiration_policy="until_single_attempt_or_operator_cancel" instead of expires_at. Existing short-lived authorities are a different schema and must fail closed. A new policy string, request digest, launcher spec and unique attempt/evidence paths are mandatory. Old R4 files remain historical; do not run the old staged command.

The signed preflight is an immutable statement of the setup reviewed at signing. It is not automatically refreshed and cannot prove present physical conditions after a delay. Before first Return, Deb must freshly confirm every cold-state fact and stop capability still holds: same assembled unit, unchanged cable/hub port, OFF, USB/charger absent, connected motors, wheels fully clear, stable freely resting support, accessible OFF and independent Mac-end unplug, both Mistys off/excluded, no competing owner, same Mac/network posture and unchanged identity basis. First Return expressly re-attests those facts; no silent current-state assumption. If anything changes or supervision is interrupted, cancel and keep the robot OFF. Cancelled or reserved attempts must not be reused. Preserve the cancelled package and evidence; a replacement needs explicit user authorization. This is procedural cancellation, not remote cryptographic revocation.

All approval and receipt work finishes cold before launcher invocation. Verify signature once with the pinned verifier and exact canonical authority bytes; save verification evidence. No receipt age cutoff. Do not use Notes/cloud/mail for authority or signature transfer. Existing enrolled key, Team, bundle identifier and Keychain service/account/access controls remain unchanged. No enrollment.

Launcher reserves the single attempt before GATED_READY. While cold it may wait indefinitely for first Return. File and exact-host bindings are rechecked at ARM and release. ARM immediately precedes one USB insertion with shield OFF, then prompt ON; timer begins at physical insertion. One further Return releases only when the allowed startup settles to blank/dark before ARM+12 seconds. Dispatch remains bounded by ARM+15, with existing stricter release-deadline checks retained. Any accessory permission prompt or uncertainty means no release and physical stop. No chat or focus changes while powered.

The inner controller reserves its own evidence once and retains its source/runtime/manifest/identity/signature/node/open-fd checks. Its serial-open deadline becomes a local monotonic budget of 20 seconds from controller entry; it is not an approval expiry. Wall/monotonic discontinuity checks remain. The worker still allows one open, 12 seconds passive boot, final 1 second quiet, one 16-byte literal-None write, 2 seconds response, 18-second worker and existing capture/output/byte bounds. No ONLINE, brightness, motion, display or fallback commands.

Physical stop remains shield OFF FIRST, then Mac-end USB unplug SECOND, both complete within 65 seconds from insertion and earlier on uncertainty. This is an operator-enforced limit, not an automatic hardware shutdown. Free wheel rotation is allowed only with full clearance and stationary support/chassis. Never catch a moving robot. No process exit proves shutdown.

No retries, second signature, second open or partial-write completion. Save partial evidence and operator postflight separately. Silence is inconclusive; response is not gateway/mission/neutral/completion proof.

DRAFT LIMITATIONS: no source has been imported, compiled, linted, tested or executed. No new review queue is opened. Previous offline evidence applies to its original bytes only. The manifest pins the revised 40-case synthetic suite. These are prepared tests, not passing evidence; no test has run. The four added cases cover long cold waiting, legacy authority rejection, a non-sliding local open deadline and invalid chronology/policy. Release requires coherent repository/protected pins, a new exact request/spec, signer build and in-place installation, continuity check of existing key, and separate execution approval. Draft placeholders deliberately prevent use as an execution package.

## Worker startup repair draft — November 27

The runtime boundary exempts only the genuine sys.modules main object with exact
stdin label and argv mode, once. All other pseudo labels refuse before resolution;
real file pins and the strict inventory checker remain mandatory.

The parent exports a conservative wall deadline no later than parent entry+20s,
using the larger local wall/monotonic elapsed time. No parent monotonic origin is
sent to the worker. Worker-local entry and open samples enforce continuity and
both a wall deadline and a local monotonic budget. Spawn/startup delay consumes
the budget. Existing protocol/capture bounds and operator65s stop are unchanged.

The synthetic parent adds seven separately fenced real-interpreter boundary cases
(stdin positive, unknown real runtime, spoofed main, non-main stdin, alternate
pseudo, non-stdin mode, duplicate main) before its unchanged audit-hooked pure
suite. No worker or SerialIO is called by those boundary cases; device metadata,
opens, termios, network, mutations and descendant processes are fenced. The
separate physical_controller_sha256 request pin avoids a manifest/controller hash
cycle. Evidence includes boundary reports and exact bootstrap hashes. Drafts have
not been imported, compiled, linted, tested, committed or executed.
