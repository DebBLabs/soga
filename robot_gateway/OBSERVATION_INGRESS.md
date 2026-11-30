# Synthetic observation ingress

This additive draft connects bounded synthetic source envelopes to the accepted
OperatorRuntime lifecycle methods. It supplies no listener, network transport,
robot driver, live source verifier, AAuth issued-grant repository or live host
lock. Existing runtime, switching, public Flow A, Misty and mBot2 files remain
unchanged. Physical mode is refused before runtime or verifier callbacks.

The only lifecycle routes are startup_neutral, completed and neutral. Startup
maps to a RobotObservation with kind neutral and all three invocation fields
set to startup. Other observations must bind the exact active run, platform,
request, session and decision. Ingress cannot select a target, consume an allow,
dispatch an action, stop a robot, recover the owner or release a reservation.
The accepted owner independently verifies lifecycle observations and governs
phase transitions, health locks, deadlines and terminal CLOSED behavior.

## Fixture boundary

The synthetic factory constructs the exact accepted OperatorRuntime using only
internal zero-I/O dependencies. Arbitrary adapters, source callbacks, grants
stores, persistence callbacks and host-lock implementations are not accepted as
external execution hooks. Source verifier type checks require exact class
identity and reject subclasses. The source allowlist contains complete exact
envelopes; independently provided lifecycle fixtures are checked separately by
the owner. Neither an allowlist nor an in-process capability is cryptographic
source authentication or a boundary against arbitrary Python introspection.
No fixture class may be presented as live authorization.
The factory uses a deterministic internal RUNNING/heartbeat fixture seam; it
does not start the runtime worker or supervisor. That seam proves no live
watchdog health, host-lock enforcement or supervised transport behavior. The
physical_mode refusal is unchanged. Only one ingress may bind a fixture runtime.

## Envelope and refusal rules

Input is UTF-8 JSON bytes, at most 16384 bytes, with exactly schema, source_id,
source_boot_id, sequence, run_id, platform_id, request_id, session_id,
decision_reference, kind, proof and emitted_at. Unknown and duplicate keys,
wrong types and nonfinite numbers refuse. Strings are nonempty and at most256
characters. sequence is an integer, excluding bool, from0 through2^63-1.
schema is observation-ingress-v1. kind is startup_neutral, completed or neutral.
The registry is immutable, has at mosttwo sources and pins source identity,
platform and source boot epoch. At mostone invocation binding is active, derived from the current owner record
rather than a separately cached binding.

An exact synthetic fixture verifier must approve the complete envelope and its
binding. Receiver-owned UTC and monotonic samples check maximum age2seconds,
no future timestamp, nonregressing time and clock continuity. This is solely a
synthetic fixture clock contract. Live cross-host clock skew and authenticated
timestamps remain unresolved; do not inherit this rule as live provenance.
No foreign-process raw monotonic value is compared with receiver monotonic.

Accepted sequences strictly increase per pinned source epoch. Proof identifiers
are unique across all sources, platforms and kinds within the current run.
A lock and an explicit in-progress guard serialize ingestion and refuse nested
ingestion. Accepted sequence and proof are consumed before runtime invocation. A runtime exception closes ingress so a caller cannot
replay the same envelope to invoke the lifecycle twice. At4096 accepted
observations ingress is terminally closed, with no reset, eviction or recovery
within that run. A new run needs fresh registry/epochs and owner boot ID; old
run observations cannot carry over. Invalid observations never acquire robot
authority, even when their raw payload resembles a known protocol response.

## What this stage does not establish

The saved mBot2 frame f3051200280101000c007b22726574223a4e6f6e657d87f4
contains {"ret":None}. Its framing/checksum and offline python_none parsing
prove neither action completion nor neutral output state. The original physical
capture retains its unparseable label; no historical evidence is rewritten.
Misty POST /api/tts/stop acknowledgement likewise proves neither speech
completion nor physical neutrality, and does not stop wheels. Misty completion
and neutral require separately verified invocation-specific speech facts.
mBot2 neutral requires separately verified cleared display/LEDs and cancelled
pending output. Accepted unavailable mBot2 placeholder inference remains
explicitly labelled zero-I/O, separate from verified robot observations.

## Review and execution boundary

All five candidate files stay outside the repository. No import, compilation,
lint, test or execution is authorized by drafting or static-review PASS. The
controller, manifest, complete test suite, runtime inventory and any execution
wrapper must be prospectively reviewed; an exact bounded execution request and
separate PI approval are required before any run. Safety checks use explicit
conditions, not assert-only checks. Failures preserve evidence and never retry.
The manifest pins source dependencies, protected records and test count; the
controller pins the manifest and is excluded from its own sources to avoid a
hash cycle. Test counts are text counts until an authorized run establishes
results. Synthetic tests remain fake-I/O, not hardware proof.

The current Misty B physical candidate pins repository HEAD
a3a005447414c6b0229f7fc2740e94ea5d122463. Existing Misty cumulative guards do
not allow these five new paths. Do not commit ingress before that candidate
closes unless a separately reviewed coexistence amendment reconciles every
affected manifest, controller and physical request. A real gateway still needs
concrete AAuth grant consumption, host leases/persistence, authenticated robot
event sources, bounded adapters and separately reviewed physical-mode wiring.
Misty A with its Raspberry Pi backpack, household devices, care pets and
sensors remain future endpoints, outside this implementation.
