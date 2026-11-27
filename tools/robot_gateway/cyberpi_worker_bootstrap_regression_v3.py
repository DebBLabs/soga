"""Offline-only real stdin bootstrap regression; never calls worker or SerialIO.

Loaded by the synthetic parent from manifest-verified bytes. Requires a separately
authorized exact offline request. No invocation on import.
"""
import hashlib
import json
import os
from pathlib import Path
import selectors
import subprocess
import tempfile
import time


CHILD = r'''
import time
worker_initial = (time.time(), time.monotonic())
# Preload trusted standard-library dependencies before the candidate fence.
import hashlib, json, math, os, selectors, signal, stat, subprocess, sys, tempfile, termios, types
from pathlib import Path
from enum import Enum
from functools import reduce
from operator import xor
payload = PAYLOAD_LITERAL
allowed = set(payload['read_paths'])
denied = []
read_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
process_events = {'subprocess.Popen', 'os.system', 'os.fork', 'os.forkpty',
                  'os.exec', 'os.posix_spawn', 'os.posix_spawnp', 'os.spawn', 'pty.spawn'}
mutation_events = {'os.remove', 'os.rename', 'os.rmdir', 'os.mkdir', 'os.link',
                   'os.symlink', 'os.chmod', 'os.chown', 'os.truncate', 'os.utime',
                   'os.chdir', 'os.fchdir', 'os.setxattr', 'os.removexattr'}
device_imports = {'serial', 'pyserial', 'makeblock', 'cyberpi', 'socket', '_socket',
                  'ctypes', '_ctypes'}

def refuse(label):
    denied.append(label)
    raise PermissionError(label)

def is_device(path):
    if not isinstance(path, (str, bytes, os.PathLike)):
        return False
    value = os.fsdecode(path)
    return value == '/dev' or value.startswith('/dev/')

def audit(event, args):
    if event.startswith('socket.') or event in process_events or event in mutation_events:
        refuse('fenced_event:' + event)
    if event == 'import' and args[0].split('.')[0] in device_imports:
        refuse('fenced_import:' + args[0])
    if event == 'open':
        path, mode, flags = args
        # fdopen emits a second event for the already-approved integer fd.
        if type(path) is int:
            if not isinstance(mode, str) or any(c in mode for c in 'wa+'):
                refuse('fenced_fd_mode')
        elif (not isinstance(path, str) or path not in allowed or is_device(path)
              or type(flags) is not int
              or flags not in (read_flags, read_flags | getattr(os, "O_CLOEXEC", 0))):
            refuse('fenced_open:' + str(path))

real_open = os.open
def guarded_open(path, flags, *args, **kwargs):
    if not isinstance(path, str) or path not in allowed or is_device(path) or flags != read_flags:
        refuse('fenced_os_open:' + str(path))
    return real_open(path, flags, *args, **kwargs)

def guard_metadata(function):
    def wrapped(path, *args, **kwargs):
        if is_device(path):
            refuse('fenced_device_metadata:' + str(path))
        return function(path, *args, **kwargs)
    return wrapped

def forbidden(*args, **kwargs):
    refuse('fenced_serial_or_termios')

os.open = guarded_open
for name in ('stat', 'lstat', 'listdir', 'scandir', 'readlink'):
    setattr(os, name, guard_metadata(getattr(os, name)))
termios.tcgetattr = forbidden
termios.tcsetattr = forbidden
sys.addaudithook(audit)
# The fence is active before any candidate compile, exec, or load_verified.
source = payload['controller_source'].encode()
if hashlib.sha256(source).hexdigest() != payload['controller_sha256']:
    raise RuntimeError('boundary_controller_hash_mismatch')
namespace = {'__name__': '_physical_worker', '__file__': payload['controller_file']}
exec(compile(source, payload['controller_file'], 'exec'), namespace)
namespace['device_metadata'] = forbidden
probe = namespace['load_verified']('none_probe', namespace['PROBE'], payload['probe_sha256'])
protocol = namespace['load_verified']('protocol', namespace['PROTOCOL'], payload['protocol_sha256'])
probe.SerialIO = forbidden
runtime = dict(payload['runtime'])
case = payload['case']
expected = None
if case == 'unlisted_real':
    target = str(Path(selectors.__file__).resolve())
    if target not in runtime:
        raise RuntimeError('negative_fixture_not_pinned')
    del runtime[target]
    expected = 'unlisted_loaded_runtime:' + target
elif case in ('spoofed_main', 'non_main_stdin'):
    module = types.ModuleType('__main__' if case == 'spoofed_main' else 'not_main')
    module.__file__ = '<stdin>'
    sys.modules['_boundary_spoof'] = module
    expected = 'pseudo_runtime_label:<stdin>'
elif case == 'alternate_pseudo':
    module = types.ModuleType('not_main')
    module.__file__ = '<string>'
    sys.modules['_boundary_spoof'] = module
    expected = 'pseudo_runtime_label:<string>'
elif case == 'non_stdin_mode':
    sys.modules['__main__'].__file__ = '<stdin>'
    expected = 'pseudo_runtime_label:<stdin>'
elif case == 'duplicate_stdin':
    # Same genuine object repeated under another key must not be exempted twice.
    sys.modules['_boundary_duplicate_main'] = sys.modules['__main__']
    expected = 'pseudo_runtime_label:<stdin>'
elif case != 'positive':
    raise RuntimeError('unknown_boundary_case')
failure = None
try:
    namespace['inventory_check'](runtime, probe)
except RuntimeError as exc:
    failure = str(exc)
if failure != expected:
    raise RuntimeError('boundary_verdict_mismatch:' + repr((expected, failure)))
if case == 'positive':
    probe.check_open({'observed_at': 100},
                     {'approved_at': 101, 'expiration_policy': 'until_single_attempt_or_operator_cancel'},
                     payload['parent_final_wall'], payload['open_wall_deadline'],
                     worker_initial, namespace['clock_sample']())
if denied:
    raise RuntimeError('forbidden_boundary_activity:' + repr(denied))
print(json.dumps({'case': case, 'passed': True, 'expected_refusal': failure,
                  'forbidden_activity': denied, 'worker_initial_sample': worker_initial,
                  'argv_mode': sys.argv, 'real_stdin_main':
                  getattr(sys.modules['__main__'], '__file__', None) == '<stdin>'}), flush=True)
'''


def capture_case(interpreter, payload, evidence, root):
    """One bounded child per case, finite output, no retries or device paths."""
    code = CHILD.replace('PAYLOAD_LITERAL', repr(payload)).encode()
    argv = [interpreter, '-I', '-B', '-S', '-']
    if payload['case'] == 'non_stdin_mode':
        # Keep the large payload on stdin; argv only changes the interpreter mode.
        argv = [interpreter, '-I', '-B', '-S', '-c',
                "exec(__import__('sys').stdin.buffer.read())"]
    output, error, process = bytearray(), None, None
    status = None
    started = time.monotonic()
    with tempfile.TemporaryFile(dir=evidence) as stream:
        stream.write(code)
        stream.seek(0)
        try:
            process = subprocess.Popen(argv, stdin=stream, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, cwd=root, close_fds=True,
                                       env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
            deadline = started + 5.0
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while selector.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise TimeoutError('boundary_child_deadline')
                    chunk = os.read(process.stdout.fileno(), min(4096, 32769 - len(output)))
                    if not chunk:
                        selector.unregister(process.stdout)
                        continue
                    output.extend(chunk)
                    if len(output) > 32768:
                        raise RuntimeError('boundary_output_limit')
            status = process.wait(timeout=max(0.001, deadline - time.monotonic()))
        except BaseException as exc:
            error = type(exc).__name__ + ':' + str(exc)
        finally:
            if process is not None:
                if process.poll() is None:
                    process.kill()
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        error = (error or '') + ';reap_unknown'
                process.stdout.close()
    return {'case': payload['case'], 'argv': argv, 'returncode': status,
            'error': error, 'output': bytes(output[:32768]).decode(errors='replace'),
            'bootstrap_sha256': hashlib.sha256(code).hexdigest(),
            'elapsed_seconds': time.monotonic() - started}


def verify_boundary(interpreter, controller_source, controller_sha256, manifest,
                    runtime, evidence, root):
    """Runs only under separately approved offline request; persists every result."""
    root, evidence = Path(root), Path(evidence)
    if hashlib.sha256(controller_source).hexdigest() != controller_sha256:
        raise RuntimeError('boundary_parent_controller_hash_mismatch')
    cases = ('positive', 'unlisted_real', 'spoofed_main', 'non_main_stdin',
             'alternate_pseudo', 'non_stdin_mode', 'duplicate_stdin')
    results = []
    verdict_path = evidence / 'bootstrap-regression.json'
    if verdict_path.exists():
        raise RuntimeError('boundary_evidence_already_exists')
    failed = False
    for case in cases:
        parent_wall = time.time()
        physical = str(root / 'tools/robot_gateway/run_cyberpi_none_physical_v3.py')
        probe = str(root / 'robot_gateway/cyberpi_none_observation_v3.py')
        protocol = str(root / 'robot_gateway/cyberpi_f3f4_protocol.py')
        payload = {'case': case, 'controller_source': controller_source.decode(),
                   'controller_sha256': controller_sha256, 'controller_file': physical,
                   'probe_sha256': manifest['sources']['robot_gateway/cyberpi_none_observation_v3.py'],
                   'protocol_sha256': manifest['sources']['robot_gateway/cyberpi_f3f4_protocol.py'],
                   'runtime': runtime, 'read_paths': [physical, probe, protocol],
                   'parent_final_wall': parent_wall, 'open_wall_deadline': parent_wall + 20.0}
        record = capture_case(interpreter, payload, evidence, root)
        results.append(record)
        try:
            report = json.loads(record['output'])
            valid = (record['returncode'] == 0 and record['error'] is None
                     and report.get('case') == case and report.get('passed') is True
                     and report.get('forbidden_activity') == [])
        except (ValueError, TypeError):
            valid = False
        if not valid:
            failed = True
            break
    verdict = {'expected_cases': len(cases), 'results': results,
               'passed': not failed and len(results) == len(cases),
               'real_stdin_boundary': True, 'serial_or_worker_called': False}
    with verdict_path.open('x') as stream:
        json.dump(verdict, stream, indent=2)
        stream.write('\n')
    if not verdict['passed']:
        raise RuntimeError('stdin_boundary_regression_failed_no_retry')
    return verdict
