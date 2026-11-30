"""Prospective synthetic-only regressions; never start runtime background workers."""
from dataclasses import replace
from datetime import datetime, timezone
from itertools import count
import json
from threading import Thread
import unittest

from g27_tip_jar.adapter import Invocation
from robot_gateway.misty_invitation import MISTY_B_PLATFORM_ID, ACTION, CATALOG_VERSION
from robot_gateway.unavailable_mbot2 import MBOT2_UNAVAILABLE_PLATFORM_ID
from robot_gateway.operator_runtime import OperatorRuntime
from robot_gateway.switching import RobotObservation
from robot_gateway.observation_ingress import (SourceBinding, FixtureClock, FixtureEnvelopeVerifier,
                                               ObservationIngress, build_fixture_runtime)

_IDS = count()
UTC = datetime(2026, 11, 27, 12, 0, 0, tzinfo=timezone.utc)


def encoded(event):
    return json.dumps(event, separators=(',', ':'), sort_keys=True).encode('utf-8')


class IngressTests(unittest.TestCase):
    def fixture(self, changes=(), *, lifecycle=True, second=False, size=3, shared_proof=False, repeat_kind_proof=False, second_invocation=False):
        tag = str(next(_IDS))
        run = 'ingress-test-' + tag
        registry = (SourceBinding('misty-' + tag, 'epoch-' + tag, MISTY_B_PLATFORM_ID),)
        if second:
            registry += (SourceBinding('mbot-' + tag, 'mbot-epoch-' + tag, MBOT2_UNAVAILABLE_PLATFORM_ID),)
        events = []
        for index in range(size):
            kind = ('startup_neutral', 'completed', 'neutral')[min(index, 2)] if size == 3 else 'startup_neutral'
            event = dict(schema='observation-ingress-v1', source_id=registry[0].source_id,
                         source_boot_id=registry[0].source_boot_id, sequence=index,
                         run_id=run, platform_id=MISTY_B_PLATFORM_ID, request_id='r',
                         session_id='s', decision_reference='d', kind=kind,
                         proof=tag + '-proof-' + str(index), emitted_at=UTC.isoformat())
            if kind == 'startup_neutral':
                event.update(request_id='startup', session_id='startup', decision_reference='startup')
            events.append(event)
        for index, update in changes:
            events[index].update(update)
        if repeat_kind_proof:
            events[1]['proof'] = events[0]['proof']
        if second:
            event = dict(events[0], source_id=registry[1].source_id, source_boot_id=registry[1].source_boot_id,
                         platform_id=MBOT2_UNAVAILABLE_PLATFORM_ID, proof=tag + '-mbot-proof', sequence=0)
            if shared_proof:
                event['proof'] = events[0]['proof']
            events.append(event)
        if second_invocation:
            events.append(dict(events[1], request_id='r2', session_id='s2', decision_reference='d2',
                               sequence=len(events), proof=tag + '-second-completion'))
        raw = tuple(encoded(e) for e in events)
        verifier = FixtureEnvelopeVerifier(raw)
        observations = tuple(RobotObservation(e['run_id'], e['platform_id'], e['request_id'], e['session_id'],
                                              e['decision_reference'], 'neutral' if e['kind'] == 'startup_neutral' else e['kind'], e['proof'])
                             for e in events) if lifecycle else ()
        clock = FixtureClock(UTC)
        grant = Invocation(request_id='r', session_id='s', decision_reference='d', platform_id=MISTY_B_PLATFORM_ID,
                           mission_s256='a' * 64, agent_id='fixture', action=ACTION, catalog_version=CATALOG_VERSION)
        grants = (grant, replace(grant, request_id='r2', session_id='s2', decision_reference='d2')) if second_invocation else (grant,)
        runtime = build_fixture_runtime(run_id=run, registry=registry, verifier=verifier,
                                        lifecycle_observations=observations, clock=clock, grants=grants)
        ingress = ObservationIngress(runtime, registry=registry, verifier=verifier, clock=clock)
        return runtime, ingress, events, raw, registry, verifier, clock

    def activate(self, runtime, ingress, raw):
        ingress.ingest(raw[0])
        runtime._mode = 'RUNNING'
        runtime.supervise_once()
        runtime.select(MISTY_B_PLATFORM_ID)
        runtime.allow_open(session_id='s', decision_reference='d')
        self.assertEqual(runtime._owner.state['phase'], 'WAIT_COMPLETION')

    def test_real_runtime_completion_then_neutral_releases_only_after_owner_stop(self):
        runtime, ingress, events, raw, registry, verifier, clock = self.fixture()
        self.assertIs(type(runtime), OperatorRuntime)
        self.activate(runtime, ingress, raw)
        ingress.ingest(raw[1])
        self.assertEqual(runtime._owner.state['phase'], 'RESPONSE_WINDOW')
        with self.assertRaises(Exception):
            runtime.select(MBOT2_UNAVAILABLE_PLATFORM_ID)
        runtime.lifecycle('FINISH', 's')
        self.assertEqual(runtime._owner.state['phase'], 'WAIT_NEUTRAL')
        ingress.ingest(raw[2])
        self.assertEqual(runtime._owner.state['phase'], 'IDLE')
        self.assertEqual(ingress.accepted_count, 3)

    def test_reentrant_ingest_refuses_before_second_callback_or_consumption(self):
        runtime, ingress, events, raw, *_ = self.fixture(size=4)
        original = runtime.startup_neutral
        callbacks = []
        def reentrant(observation):
            callbacks.append(observation.proof)
            with self.assertRaisesRegex(RuntimeError, 'ingress_reentrant'):
                ingress.ingest(raw[1])
            return original(observation)
        runtime.startup_neutral = reentrant
        try:
            ingress.ingest(raw[0])
        finally:
            runtime.startup_neutral = original
        self.assertEqual(callbacks, [events[0]['proof']])
        self.assertEqual(ingress.accepted_count, 1)
        self.assertEqual(ingress._sequence, {events[0]['source_id']: events[0]['sequence']})
        self.assertEqual(ingress._proofs, {events[0]['proof']})
        self.assertEqual(len(runtime._startup_records), 1)
        self.assertFalse(ingress.closed)
        # Successful outer return clears the in-progress guard without consuming
        # the refused nested observation; it can now be ingested normally.
        ingress.ingest(raw[1])
        self.assertEqual(ingress.accepted_count, 2)
        self.assertEqual(len(runtime._startup_records), 2)

    def test_external_owner_neutral_then_new_invocation_has_no_cached_binding(self):
        runtime, ingress, events, raw, *_ = self.fixture(second_invocation=True)
        self.activate(runtime, ingress, raw)
        ingress.ingest(raw[1])
        runtime.lifecycle('FINISH', 's')
        self.assertEqual(runtime._owner.state['phase'], 'WAIT_NEUTRAL')
        event = events[2]
        # Legitimate separately verified owner lifecycle, not fabricated phase.
        runtime.neutral(RobotObservation(event['run_id'], event['platform_id'], event['request_id'],
                                        event['session_id'], event['decision_reference'], 'neutral', event['proof']))
        self.assertEqual(runtime._owner.state['phase'], 'IDLE')
        runtime.allow_open(session_id='s2', decision_reference='d2')
        self.assertEqual(runtime._owner.state['phase'], 'WAIT_COMPLETION')
        ingress.ingest(raw[3])
        self.assertEqual(runtime._owner.state['phase'], 'RESPONSE_WINDOW')
        self.assertEqual(runtime._owner.state['record']['request_id'], 'r2')
        self.assertTrue(runtime._owner.state['record']['completion_verified'])
        self.assertEqual(ingress.accepted_count, 3)

    def test_source_allowlist_checks_entire_exact_envelope(self):
        runtime, ingress, events, raw, *_ = self.fixture()
        for key, value in (('proof', 'forged'), ('sequence', 9), ('request_id', 'other'),
                           ('source_id', 'unknown'), ('source_boot_id', 'old'), ('run_id', 'old'),
                           ('platform_id', MBOT2_UNAVAILABLE_PLATFORM_ID)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                ingress.ingest(encoded(dict(events[0], **{key: value})))
        self.assertEqual(runtime._owner.state['phase'], 'IDLE')
        self.assertEqual(ingress.accepted_count, 0)
        self.assertEqual(runtime._repository.grants[('s', 'd')].request_id, 'r')

    def test_stale_and_future_timestamp_refused(self):
        runtime, ingress, events, raw, *_ = self.fixture(changes=((0, {'emitted_at': '2026-11-27T11:59:57+00:00'}),
                                                              (1, {'emitted_at': '2026-11-27T12:00:01+00:00'})))
        for sample in raw[:2]:
            with self.assertRaisesRegex(ValueError, 'timestamp_window'):
                ingress.ingest(sample)
        self.assertEqual(ingress.accepted_count, 0)

    def test_duplicate_and_out_of_order_refused(self):
        runtime, ingress, events, raw, *_ = self.fixture(size=4, changes=((1, {'sequence': 0}),))
        ingress.ingest(raw[0])
        for sample in (raw[0], raw[1]):
            with self.assertRaisesRegex(ValueError, 'replay'):
                ingress.ingest(sample)
        self.assertEqual(ingress.accepted_count, 1)

    def test_global_proof_reuse_across_sources_refused(self):
        runtime, ingress, events, raw, *_ = self.fixture(second=True, shared_proof=True)
        # Full independently approved envelope fixtures may still share a proof;
        # the run-global replay guard must reject the second source before routing.
        first = raw[0]
        ingress.ingest(first)
        with self.assertRaisesRegex(ValueError, 'replay'):
            ingress.ingest(raw[-1])
        self.assertEqual(ingress.accepted_count, 1)

    def test_proof_reuse_across_kinds_is_globally_refused(self):
        runtime, ingress, events, raw, *_ = self.fixture(repeat_kind_proof=True)
        self.activate(runtime, ingress, raw)
        with self.assertRaisesRegex(ValueError, 'replay'):
            ingress.ingest(raw[1])
        self.assertEqual(runtime._owner.state['phase'], 'WAIT_COMPLETION')
        self.assertEqual(ingress.accepted_count, 1)

    def test_independent_lifecycle_rejection_consumes_and_latches(self):
        runtime, ingress, events, raw, *_ = self.fixture(lifecycle=False)
        with self.assertRaises(Exception):
            ingress.ingest(raw[0])
        self.assertTrue(ingress.closed)
        self.assertEqual(ingress.accepted_count, 1)
        with self.assertRaisesRegex(RuntimeError, 'ingress_closed'):
            ingress.ingest(raw[0])
        self.assertEqual(runtime._owner.state['phase'], 'IDLE')

    def test_wrong_active_binding_does_not_route(self):
        runtime, ingress, events, raw, *_ = self.fixture(changes=((1, {'session_id': 'old'}),))
        self.activate(runtime, ingress, raw)
        with self.assertRaisesRegex(ValueError, 'active_binding'):
            ingress.ingest(raw[1])
        self.assertEqual(runtime._owner.state['phase'], 'WAIT_COMPLETION')
        self.assertEqual(ingress.accepted_count, 1)

    def test_concurrent_duplicate_invokes_lifecycle_once(self):
        runtime, ingress, events, raw, *_ = self.fixture()
        errors = []
        def ingest():
            try:
                ingress.ingest(raw[0])
            except ValueError as error:
                errors.append(str(error))
        threads = [Thread(target=ingest) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(1)
            self.assertFalse(thread.is_alive())
        self.assertEqual(ingress.accepted_count, 1)
        self.assertEqual(len(runtime._startup_records), 1)
        self.assertEqual(errors, ['replay'])

    def test_exhaustion_is_terminal_without_eviction(self):
        runtime, ingress, events, raw, *_ = self.fixture(size=4096)
        for sample in raw:
            ingress.ingest(sample)
        self.assertEqual(ingress.accepted_count, 4096)
        self.assertTrue(ingress.closed)
        with self.assertRaisesRegex(RuntimeError, 'ingress_closed'):
            ingress.ingest(raw[0])

    def test_closed_and_health_locked_owner_preserved(self):
        runtime, ingress, events, raw, *_ = self.fixture()
        runtime.shutdown()
        with self.assertRaisesRegex(RuntimeError, 'runtime_closed'):
            ingress.ingest(raw[0])
        self.assertEqual(runtime._mode, 'CLOSED')

    def test_health_lock_is_not_cleared_by_ingress(self):
        runtime, ingress, events, raw, *_ = self.fixture()
        runtime._mode = 'HEALTH_LOCKED'
        runtime._health_stop_scheduled = True
        with self.assertRaisesRegex(RuntimeError, 'runtime_locked'):
            ingress.ingest(raw[0])
        self.assertEqual(runtime._mode, 'HEALTH_LOCKED')
        self.assertEqual(ingress.accepted_count, 0)

    def test_nonfactory_exact_runtime_is_refused(self):
        runtime, ingress, events, raw, registry, verifier, clock = self.fixture()
        unrelated = object.__new__(OperatorRuntime)
        with self.assertRaisesRegex(ValueError, 'fixture_provenance'):
            ObservationIngress(unrelated, registry=registry, verifier=verifier, clock=clock)

    def test_receiver_clock_discontinuity_latches(self):
        runtime, ingress, events, raw, registry, verifier, clock = self.fixture()
        clock._mono = -1
        with self.assertRaisesRegex(RuntimeError, 'receiver_clock_changed'):
            ingress.ingest(raw[0])
        self.assertTrue(ingress.closed)
        self.assertEqual(ingress.accepted_count, 0)

    def test_raw_none_and_http_ack_are_not_observations(self):
        runtime, ingress, events, raw, *_ = self.fixture()
        for sample in (bytes.fromhex('f3051200280101000c007b22726574223a4e6f6e657d87f4'), b'{"result":true}', b'{"ret":null}'):
            with self.assertRaises(ValueError):
                ingress.ingest(sample)
        self.assertEqual(ingress.accepted_count, 0)

    def test_json_bounds_duplicates_and_types(self):
        runtime, ingress, events, raw, *_ = self.fixture()
        for sample in (b'x' * 16385, b'', bytearray(raw[0]), b'{"schema":"x","schema":"x"}',
                       encoded(dict(events[0], sequence=True)), encoded(dict(events[0], sequence=-1)),
                       encoded(dict(events[0], sequence=2**63)), encoded(dict(events[0], proof='x'*257)),
                       encoded(dict(events[0], kind='ACK')), encoded(dict(events[0], extra='x')),
                       encoded(dict(events[0], emitted_at='2026-11-27T12:00:00')), b'{"sequence":NaN}'):
            with self.subTest(sample=repr(sample)[:50]), self.assertRaises(ValueError):
                ingress.ingest(sample)
        self.assertEqual(ingress.accepted_count, 0)

    def test_physical_mode_and_nonfactory_runtime_refused_before_callbacks(self):
        for bad in (object(), None, lambda: True):
            with self.assertRaisesRegex(ValueError, 'physical_mode_forbidden'):
                ObservationIngress(bad, registry=(), verifier=bad, clock=bad, physical_mode=True)
        with self.assertRaisesRegex(ValueError, 'fixture_types'):
            ObservationIngress(object(), registry=(), verifier=lambda raw: True, clock=object())
        with self.assertRaisesRegex(ValueError, 'physical_mode_forbidden'):
            build_fixture_runtime(run_id='x', registry=(), verifier=None, lifecycle_observations=(), clock=None, physical_mode=True)

    def test_fixture_verifier_subclass_and_mutation_refused(self):
        runtime, ingress, events, raw, registry, verifier, clock = self.fixture()
        class SubVerifier(FixtureEnvelopeVerifier):
            pass
        with self.assertRaisesRegex(ValueError, 'fixture_types'):
            ObservationIngress(runtime, registry=registry, verifier=SubVerifier(raw), clock=clock)
        with self.assertRaises(AttributeError):
            verifier._envelopes = frozenset()
        with self.assertRaisesRegex(ValueError, 'ingress_already_bound'):
            ObservationIngress(runtime, registry=registry, verifier=verifier, clock=clock)

    def test_registry_bounds_and_no_injected_adapter_callback(self):
        runtime, ingress, events, raw, registry, verifier, clock = self.fixture()
        options = dict(run_id='invalid-registry', verifier=verifier, lifecycle_observations=(), clock=clock)
        for invalid in ((), list(registry), registry * 2, registry * 3):
            with self.assertRaisesRegex(ValueError, 'registry'):
                build_fixture_runtime(registry=invalid, **options)
        with self.assertRaises(TypeError):
            build_fixture_runtime(registry=registry, adapter=lambda: None, **options)
        with self.assertRaises(TypeError):
            build_fixture_runtime(registry=registry, persist=lambda record: None, **options)

    def test_new_run_requires_fresh_owner_epoch_and_proofs(self):
        runtime, ingress, events, raw, registry, verifier, clock = self.fixture()
        with self.assertRaises(ValueError):
            build_fixture_runtime(run_id=events[0]['run_id'], registry=registry, verifier=verifier,
                                  lifecycle_observations=(), clock=clock)
        old = encoded(dict(events[0], run_id='new-run'))
        with self.assertRaisesRegex(ValueError, 'fresh_run_required'):
            build_fixture_runtime(run_id='new-run', registry=registry, verifier=FixtureEnvelopeVerifier((old,)),
                                  lifecycle_observations=(), clock=clock)

    def test_placeholder_remains_zero_io_inference(self):
        runtime, ingress, events, raw, *_ = self.fixture(second=True)
        ingress.ingest(raw[-1])
        self.assertEqual(runtime._startup_records[-1]['kind'], 'zero_io_inference')
        self.assertEqual(runtime._owner.state['phase'], 'IDLE')
        self.assertEqual(ingress.accepted_count, 1)
