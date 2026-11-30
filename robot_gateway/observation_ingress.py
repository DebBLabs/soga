"""Bounded synthetic fixture ingress. No transport, live authentication or clock claim."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
import math
import re
from threading import RLock
from types import MappingProxyType
from weakref import WeakKeyDictionary

from g27_tip_jar.adapter import Invocation
from .misty_invitation import MISTY_B_PLATFORM_ID, MistyInvitationAdapter
from .operator_runtime import Binding, OperatorRuntime
from .switching import RobotObservation
from .unavailable_mbot2 import MBOT2_UNAVAILABLE_PLATFORM_ID, UnavailableMbot2Adapter

_KEYS = frozenset(('schema', 'source_id', 'source_boot_id', 'sequence', 'run_id',
                   'platform_id', 'request_id', 'session_id', 'decision_reference',
                   'kind', 'proof', 'emitted_at'))
_TIME = re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})\Z')
_FACTORIES = WeakKeyDictionary()
_HISTORY_LOCK = RLock()
_RUNS, _EPOCHS, _OLD_PROOFS = set(), set(), set()
_INGRESS_OWNERS = WeakKeyDictionary()


def _text(value):
    return type(value) is str and 0 < len(value) <= 256


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate_key')
        result[key] = value
    return result


def _constant(value):
    raise ValueError('nonfinite')


def _decode(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= 16384:
        raise ValueError('input_bounds')
    try:
        event = json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs, parse_constant=_constant)
    except (UnicodeError, RecursionError) as error:
        raise ValueError('invalid_json') from error
    if type(event) is not dict or set(event) != _KEYS:
        raise ValueError('envelope_keys')
    if any(not _text(value) for key, value in event.items() if key != 'sequence'):
        raise ValueError('field_bounds')
    if type(event['sequence']) is not int or not 0 <= event['sequence'] <= 2**63 - 1:
        raise ValueError('sequence')
    if event['schema'] != 'observation-ingress-v1' or event['kind'] not in ('startup_neutral', 'completed', 'neutral'):
        raise ValueError('schema_or_kind')
    if not _TIME.fullmatch(event['emitted_at']):
        raise ValueError('timestamp')
    try:
        stamp = datetime.fromisoformat(event['emitted_at'].replace('Z', '+00:00'))
    except ValueError as error:
        raise ValueError('timestamp') from error
    if stamp.utcoffset() is None:
        raise ValueError('timestamp')
    return event, stamp.astimezone(timezone.utc)


@dataclass(frozen=True)
class SourceBinding:
    source_id: str
    source_boot_id: str
    platform_id: str


def _registry(registry):
    if type(registry) is not tuple or not 1 <= len(registry) <= 2:
        raise ValueError('registry')
    if any(type(item) is not SourceBinding or not all(_text(v) for v in vars(item).values()) for item in registry):
        raise ValueError('registry')
    if len({item.source_id for item in registry}) != len(registry) or len({item.platform_id for item in registry}) != len(registry):
        raise ValueError('registry')
    if any(item.platform_id not in (MISTY_B_PLATFORM_ID, MBOT2_UNAVAILABLE_PLATFORM_ID) for item in registry):
        raise ValueError('fixture_platform')
    return registry


class FixtureClock:
    """Explicit local UTC and monotonic samples; no external clock callback."""
    def __init__(self, utc, monotonic=0.0):
        if type(utc) is not datetime or utc.utcoffset() is None or type(monotonic) not in (int, float) or not math.isfinite(monotonic) or monotonic < 0:
            raise ValueError('fixture_clock')
        self._utc, self._mono = utc.astimezone(timezone.utc), float(monotonic)

    def samples(self):
        return self._utc, self._mono

    def monotonic(self):
        return self._mono

    def advance(self, seconds):
        if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
            raise ValueError('fixture_clock')
        self._utc += timedelta(seconds=seconds)
        self._mono += seconds


class FixtureEnvelopeVerifier:
    """Immutable exact full-byte allowlist, not a proof-string or live verifier."""
    __slots__ = ('_envelopes',)

    def __init__(self, envelopes):
        if type(envelopes) is not tuple or not 1 <= len(envelopes) <= 4096:
            raise ValueError('fixture_allowlist')
        for raw in envelopes:
            _decode(raw)
        object.__setattr__(self, '_envelopes', frozenset(envelopes))

    def __setattr__(self, name, value):
        raise AttributeError('immutable_fixture_verifier')

    def verify(self, raw):
        return type(raw) is bytes and raw in self._envelopes


class _LifecycleVerifier:
    def __init__(self, observations):
        self._allowed = frozenset(observations)

    def __call__(self, observation, invocation):
        if type(observation) is not RobotObservation or observation not in self._allowed:
            return False
        if invocation is None:
            return (observation.request_id, observation.session_id, observation.decision_reference, observation.kind) == ('startup', 'startup', 'startup', 'neutral')
        return (observation.platform_id, observation.request_id, observation.session_id, observation.decision_reference) == (invocation.platform_id, invocation.request_id, invocation.session_id, invocation.decision_reference)


class _FixtureRepository:
    def __init__(self, grants, run_id):
        self.grants = {(g.session_id, g.decision_reference): g for g in grants}
        self.run_id = run_id

    def consume(self, platform_id, session_id, decision_reference, boot_id):
        key = (session_id, decision_reference)
        grant = self.grants.get(key)
        if grant is None or grant.platform_id != platform_id or boot_id != self.run_id:
            raise RuntimeError('fixture_grant')
        del self.grants[key]
        return grant

    def invalidate(self, session_id, reason):
        self.grants = {k: g for k, g in self.grants.items() if k[0] != session_id}

    def invalidate_selection(self, platform_id):
        self.grants = {k: g for k, g in self.grants.items() if g.platform_id != platform_id}


class _FixtureLease:
    def release(self):
        pass


class _FixtureLocks:
    def acquire(self, platform_id, endpoint):
        return _FixtureLease()


class _FixtureTransport:
    def __init__(self):
        self.calls = []

    def __call__(self, url, payload):
        self.calls.append((url, dict(payload)))
        return {'result': True}


@dataclass(frozen=True)
class _Provenance:
    registry: tuple
    verifier: object
    clock: object
    run_id: str
    repository: object
    lifecycle: object
    transport: object
    records: object


def build_fixture_runtime(*, run_id, registry, verifier, lifecycle_observations, clock, grants=(), physical_mode=False):
    """Construct exact reviewed runtime using ONLY internal zero-I/O dependencies."""
    if physical_mode is not False:
        raise ValueError('physical_mode_forbidden')
    registry = _registry(registry)
    if type(verifier) is not FixtureEnvelopeVerifier or type(clock) is not FixtureClock or not _text(run_id):
        raise ValueError('fixture_types')
    if type(lifecycle_observations) is not tuple or len(lifecycle_observations) > 4096 or any(type(o) is not RobotObservation or o.run_id != run_id or any(not _text(v) for v in vars(o).values()) for o in lifecycle_observations):
        raise ValueError('lifecycle_fixtures')
    if type(grants) is not tuple or len(grants) > 100 or any(type(g) is not Invocation for g in grants) or len({(g.session_id, g.decision_reference) for g in grants}) != len(grants):
        raise ValueError('grant_fixtures')
    sources = {b.source_id: b for b in registry}
    proofs = set()
    for raw in verifier._envelopes:
        event, stamp = _decode(raw)
        source = sources.get(event['source_id'])
        if source is None or (event['source_boot_id'], event['platform_id'], event['run_id']) != (source.source_boot_id, source.platform_id, run_id):
            raise ValueError('fixture_binding')
        proofs.add(event['proof'])
    epochs = {(b.source_id, b.source_boot_id) for b in registry}
    with _HISTORY_LOCK:
        if len(_RUNS) >= 32 or run_id in _RUNS or epochs & _EPOCHS or proofs & _OLD_PROOFS:
            raise ValueError('fresh_run_required')
        _RUNS.add(run_id)
        _EPOCHS.update(epochs)
        _OLD_PROOFS.update(proofs)
    lifecycle = _LifecycleVerifier(lifecycle_observations)
    repository = _FixtureRepository(grants, run_id)
    transport, records = _FixtureTransport(), []
    bindings = tuple(Binding(b.platform_id, 'fixture:' + b.platform_id,
                            MistyInvitationAdapter(transport) if b.platform_id == MISTY_B_PLATFORM_ID else UnavailableMbot2Adapter(), 0.1)
                     for b in registry)
    runtime = OperatorRuntime(bindings, repository=repository,
                              completion_verifiers={b.platform_id: lifecycle for b in registry},
                              neutral_verifiers={b.platform_id: lifecycle for b in registry},
                              host_locks=_FixtureLocks(), persist=records.append,
                              boot_id=run_id, monotonic=clock.monotonic, physical_mode=False)
    # Deterministic fixture seam only: no worker or supervisor is started.
    runtime._mode = 'RUNNING'
    runtime._heartbeat = clock.monotonic()
    _FACTORIES[runtime] = _Provenance(registry, verifier, clock, run_id, repository, lifecycle, transport, records)
    return runtime


class ObservationIngress:
    def __init__(self, runtime, *, registry, verifier, clock, physical_mode=False):
        if physical_mode is not False:
            raise ValueError('physical_mode_forbidden')
        if type(runtime) is not OperatorRuntime or type(verifier) is not FixtureEnvelopeVerifier or type(clock) is not FixtureClock:
            raise ValueError('fixture_types')
        origin = _FACTORIES.get(runtime)
        if origin is None or _registry(registry) != origin.registry or verifier is not origin.verifier or clock is not origin.clock:
            raise ValueError('fixture_provenance')
        with _HISTORY_LOCK:
            if runtime in _INGRESS_OWNERS:
                raise ValueError('ingress_already_bound')
            _INGRESS_OWNERS[runtime] = True
        self._origin, self._runtime = origin, runtime
        self._sources = MappingProxyType({b.source_id: b for b in registry})
        self._lock = RLock()
        self._sequence, self._proofs = {}, set()
        self._count, self._closed = 0, False
        self._last_utc, self._last_mono = clock.samples()
        self._in_progress = False

    @property
    def accepted_count(self):
        with self._lock:
            return self._count

    @property
    def closed(self):
        with self._lock:
            return self._closed

    def ingest(self, raw):
        with self._lock:
            # RLock serializes threads but permits same-thread reentry. Refuse
            # nesting before decoding or reserving another observation.
            if self._in_progress:
                raise RuntimeError('ingress_reentrant')
            self._in_progress = True
            try:
                return self._ingest_serialized(raw)
            finally:
                self._in_progress = False

    def _ingest_serialized(self, raw):
        if self._closed:
            raise RuntimeError('ingress_closed')
        event, stamp = _decode(raw)
        source = self._sources.get(event['source_id'])
        if source is None or (event['platform_id'], event['source_boot_id'], event['run_id']) != (source.platform_id, source.source_boot_id, self._origin.run_id):
            raise ValueError('source_binding')
        if not self._origin.verifier.verify(raw):
            raise ValueError('source_not_verified')
        utc, mono = self._origin.clock.samples()
        if utc < self._last_utc or mono < self._last_mono or abs((utc-self._last_utc).total_seconds()-(mono-self._last_mono)) > 0.001:
            self._closed = True
            raise RuntimeError('receiver_clock_changed')
        self._last_utc, self._last_mono = utc, mono
        if not 0 <= (utc-stamp).total_seconds() <= 2:
            raise ValueError('timestamp_window')
        if event['sequence'] <= self._sequence.get(source.source_id, -1) or event['proof'] in self._proofs:
            raise ValueError('replay')
        runtime = self._runtime
        if runtime._repository is not self._origin.repository or runtime._boot_id != self._origin.run_id or any(v is not self._origin.lifecycle for v in (*runtime._owner._completion.values(), *runtime._owner._neutral.values())):
            self._closed = True
            raise RuntimeError('runtime_changed')
        if runtime._mode == 'CLOSED':
            raise RuntimeError('runtime_closed')
        if runtime._mode != 'RUNNING':
            raise RuntimeError('runtime_locked')
        runtime._healthy()
        state = runtime._owner.state
        binding = (event['platform_id'], event['request_id'], event['session_id'], event['decision_reference'])
        if event['kind'] == 'startup_neutral':
            if binding[1:] != ('startup', 'startup', 'startup') or state['phase'] != 'IDLE':
                raise ValueError('startup_binding')
        else:
            record = state['record']
            active = tuple(record.get(k) for k in ('platform_id', 'request_id', 'session_id', 'decision_reference'))
            if binding != active or state['phase'] not in ('WAIT_COMPLETION', 'WAIT_NEUTRAL'):
                raise ValueError('active_binding')
        observation = RobotObservation(event['run_id'], event['platform_id'], event['request_id'], event['session_id'], event['decision_reference'], 'neutral' if event['kind'] == 'startup_neutral' else event['kind'], event['proof'])
        self._sequence[source.source_id] = event['sequence']
        self._proofs.add(event['proof'])
        self._count += 1
        if self._count >= 4096:
            self._closed = True
        try:
            if event['kind'] == 'startup_neutral':
                result = runtime.startup_neutral(observation)
            elif event['kind'] == 'completed':
                result = runtime.completed(observation)
            else:
                result = runtime.neutral(observation)
            return result
        except BaseException:
            self._closed = True
            raise
