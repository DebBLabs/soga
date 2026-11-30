from __future__ import annotations
"""Exact-request synthetic runner. Execution requires a separate PI decision."""
import ast
import collections.abc
import copy
import datetime
import _strptime
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import queue
import re
import selectors
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
import types
import unittest
import unittest.mock
import weakref
from dataclasses import dataclass, replace
from typing import Protocol, runtime_checkable

ROOT = Path("/Users/debb/dev/soga-clean")
HERE = Path(__file__).absolute()
MANIFEST = HERE.with_name("observation-ingress-runtime-manifest.json")
MANIFEST_SHA256 = "cad22b7c862a7460f5266536fa91c48c416a9344dde34ba6621670e2fdbdff3f"
EVIDENCE_ROOT = Path("/Users/debb/dev/research-evidence/soga/evidence")
EXCLUDED = ["?? knowledge/proposals/PI_ROUTINE_TOOL_APPROVAL_DELEGATION_PROPOSAL_2026-09-08.md"]
DENY_PROCESS = {"subprocess.Popen", "os.system", "os.fork", "os.forkpty", "os.exec",
                "os.posix_spawn", "os.posix_spawnp", "os.spawn", "pty.spawn"}
DENY_MUTATION = {"os.remove", "os.rename", "os.rmdir", "os.mkdir", "os.link", "os.symlink",
                 "os.chmod", "os.chown", "os.truncate", "os.utime", "os.chdir",
                 "os.fchdir", "os.setxattr", "os.removexattr"}
DENY_IMPORT = {"serial", "pyserial", "makeblock", "cyberpi", "socket", "_socket", "ctypes", "_ctypes"}
MODULES = [
    ["g27_tip_jar.adapter", "g27_tip_jar/adapter.py"],
    ["robot_gateway.strict_json_post", "robot_gateway/strict_json_post.py"],
    ["robot_gateway.misty_invitation", "robot_gateway/misty_invitation.py"],
    ["robot_gateway.gateway", "robot_gateway/gateway.py"],
    ["robot_gateway.unavailable_mbot2", "robot_gateway/unavailable_mbot2.py"],
    ["robot_gateway.owned_gateway", "robot_gateway/owned_gateway.py"],
    ["robot_gateway.switching", "robot_gateway/switching.py"],
    ["robot_gateway.operator_runtime", "robot_gateway/operator_runtime.py"],
    ["robot_gateway.observation_ingress", "robot_gateway/observation_ingress.py"],
]
TESTS = [["ingress_tests", "tests/test_robot_gateway_observation_ingress.py"]]
SOURCE_PATHS = {path for name, path in MODULES + TESTS} | {"robot_gateway/OBSERVATION_INGRESS.md"}
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "HOME": "/Users/debb"}
MAX_FILE = 64 * 1024 * 1024
MAX_JSON = 2 * 1024 * 1024
PARENT_SECONDS = 120
_launch_permit = None
_evidence_permit = None
_mkdir_permit = False
_parent_deadline = None


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest_string(value, length=64):
    return type(value) is str and len(value) == length and all(c in "0123456789abcdef" for c in value)


def valid_hash_map(value, *, relative=False):
    require(type(value) is dict and 0 < len(value) <= 4096, "hash_inventory_required")
    for path, expected in value.items():
        require(type(path) is str and 0 < len(path) <= 4096 and digest_string(expected), "hash_inventory_entry")
        parsed = Path(path)
        if relative:
            require(not parsed.is_absolute() and parsed.as_posix() == path and ".." not in parsed.parts, "relative_path_required")
        else:
            require(parsed.is_absolute() and str(parsed) == path, "absolute_path_required")


def no_constant(value):
    raise RuntimeError("non_finite_json")


def strict_json(data):
    require(type(data) is bytes and len(data) <= MAX_JSON, "json_size")
    return json.loads(data, object_pairs_hook=unique, parse_constant=no_constant)


def validate_manifest(manifest):
    require(type(manifest) is dict and set(manifest) == {
        "schema", "repository_basis", "sources", "protected", "modules", "tests",
        "test_count", "timeout_seconds", "max_output"}, "manifest_schema")
    require(manifest["schema"] == "observation-ingress-synthetic-v1", "manifest_schema_version")
    require(digest_string(manifest["repository_basis"], 40), "repository_basis")
    valid_hash_map(manifest["sources"], relative=True)
    valid_hash_map(manifest["protected"])
    require(set(manifest["sources"]) == SOURCE_PATHS and manifest["modules"] == MODULES and manifest["tests"] == TESTS, "exact_source_layout")
    require(type(manifest["test_count"]) is int and 1 <= manifest["test_count"] <= 512, "test_count_bound")
    require(type(manifest["timeout_seconds"]) is int and manifest["timeout_seconds"] == 30, "timeout_bound")
    require(type(manifest["max_output"]) is int and manifest["max_output"] == 65536, "output_bound")
    require(str(HERE) not in manifest["protected"] and str(MANIFEST) not in manifest["protected"], "hash_cycle_forbidden")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path):
    if _parent_deadline is not None:
        require(time.monotonic() < _parent_deadline, "parent_deadline")
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path or not stat.S_ISREG(path.lstat().st_mode):
        raise RuntimeError("canonical_regular_file_required")
    fd = os.open(str(path), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise RuntimeError("regular_file_required")
        data = stream.read(MAX_FILE + 1)
        require(len(data) <= MAX_FILE, "file_size_bound")
        if _parent_deadline is not None:
            require(time.monotonic() < _parent_deadline, "parent_deadline")
        return data


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise RuntimeError("duplicate_key")
        result[key] = value
    return result


def git(*args):
    allowed = {
        ("rev-parse", "HEAD"),
        ("status", "--porcelain=v1", "--untracked-files=all"),
    }
    is_ancestor = len(args) == 4 and args[:2] == ("merge-base", "--is-ancestor") and digest_string(args[2], 40) and args[3] == "HEAD"
    require(args in allowed or is_ancestor, "read_only_git_only")
    command = ["/usr/bin/git", "--no-optional-locks", "-C", str(ROOT), *args]
    output, code, error = capture(command, 5, 65536)
    require(code == 0 and error is None, "git_observation_failed")
    return output.decode("utf-8", "strict").splitlines()


def parent_audit(event, args):
    global _launch_permit, _mkdir_permit
    if event.startswith("socket."):
        raise PermissionError("parent_network_denied")
    if event == "subprocess.Popen":
        executable, argv, cwd, env = args
        if _launch_permit is None or tuple(argv) != _launch_permit or executable != argv[0] or cwd != str(ROOT) or env != ENV:
            raise PermissionError("parent_unapproved_process")
        _launch_permit = None
        return
    if event in DENY_PROCESS:
        raise PermissionError(event)
    if event == "os.mkdir":
        if not _mkdir_permit or _evidence_permit is None or str(args[0]) != str(_evidence_permit) or args[1] != 0o700 or args[2] != -1:
            raise PermissionError("parent_directory_mutation_denied")
        _mkdir_permit = False
        return
    if event in DENY_MUTATION:
        raise PermissionError(event)
    if event == "open":
        path, mode, flags = args
        write = flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
        if write:
            if type(path) is int and _launch_permit is not None:
                return  # subprocess creates only its reviewed pipe wrappers here.
            permitted = () if _evidence_permit is None else (str(_evidence_permit / "child.log"), str(_evidence_permit / "result.json"))
            if str(path) not in permitted or not flags & os.O_EXCL or not flags & os.O_CREAT:
                raise PermissionError("parent_file_mutation_denied")
    if event == "import":
        raise PermissionError("parent_late_import_denied")


def audit(event, args):
    if event.startswith("socket.") or event in DENY_PROCESS or event in DENY_MUTATION:
        raise PermissionError(event)
    if event == "open":
        raise PermissionError("all_open_denied")
    if event == "import":
        raise PermissionError("late_import_denied")


def child(sources, manifest):
    # All standard-library test dependencies are imported before installing audit.
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise RuntimeError("child_flags_required")
    validate_manifest(manifest)
    require(type(sources) is dict and set(sources) == SOURCE_PATHS, "child_source_layout")
    sys.addaudithook(audit)
    samples = [(event, ()) for event in sorted(DENY_PROCESS | DENY_MUTATION)]
    samples += [("socket.connect", ()), ("open", ("/dev/cu.synthetic", "r", 0)),
                ("open", ("/dev/tty.synthetic", "r", 0)), ("open", ("synthetic", "w", os.O_WRONLY))]
    samples += [("import", (name,)) for name in sorted(DENY_IMPORT)]
    for event, args in samples:
        try:
            sys.audit(event, *args)
        except PermissionError:
            continue
        raise RuntimeError("audit_denial_missing")
    for relative, data in sources.items():
        if sha(data) != manifest["sources"][relative]:
            raise RuntimeError("child_source_pin_mismatch")
    for package in ("g27_tip_jar", "robot_gateway"):
        module = types.ModuleType(package)
        module.__path__ = []
        sys.modules[package] = module
    loaded = {}
    for name, relative in manifest["modules"]:
        module = types.ModuleType(name)
        module.__file__ = str(ROOT / relative)
        module.__package__ = name.rpartition(".")[0]
        sys.modules[name] = module
        exec(compile(sources[relative], str(ROOT / relative), "exec"), module.__dict__)
        loaded[name] = module
        setattr(sys.modules[name.rpartition(".")[0]], name.rpartition(".")[2], module)
    suite = unittest.TestSuite()
    for name, relative in manifest["tests"]:
        module = types.ModuleType(name)
        module.__file__ = str(ROOT / relative)
        module.__package__ = ""
        sys.modules[name] = module
        exec(compile(sources[relative], str(ROOT / relative), "exec"), module.__dict__)
        suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(module))
    if suite.countTestCases() != manifest["test_count"]:
        raise RuntimeError("test_count_mismatch")
    print(json.dumps({"audit_denials": len(samples), "expected_tests": manifest["test_count"]}), flush=True)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() and not result.skipped and result.testsRun == manifest["test_count"] else 1


def snapshot(request, manifest):
    git("merge-base", "--is-ancestor", manifest["repository_basis"], "HEAD")
    if git("rev-parse", "HEAD") != [request["head"]] or git("status", "--porcelain=v1", "--untracked-files=all") != EXCLUDED:
        raise RuntimeError("repository_mismatch")
    if request["status"] != EXCLUDED:
        raise RuntimeError("request_status_mismatch")
    hashes, sources = {}, {}
    for relative, expected in manifest["sources"].items():
        path = ROOT / relative
        if not path.is_relative_to(ROOT) or path.resolve() != path:
            raise RuntimeError("source_path_mismatch")
        data = read_regular(path)
        if sha(data) != expected:
            raise RuntimeError("source_hash_mismatch:" + relative)
        sources[relative] = data
        hashes[str(path)] = sha(data)
    for absolute, expected in manifest["protected"].items():
        data = read_regular(absolute)
        if sha(data) != expected:
            raise RuntimeError("protected_hash_mismatch")
        hashes[absolute] = expected
    for absolute, expected in request["runtime"].items():
        require(manifest["protected"].get(absolute) == expected, "runtime_not_manifest_pinned")
        require(hashes.get(absolute) == expected, "runtime_hash_mismatch")
    interpreter = str(Path(sys.executable).resolve())
    if interpreter not in request["runtime"]:
        raise RuntimeError("interpreter_not_pinned")
    if sha(read_regular(HERE)) != request["controller_sha256"]:
        raise RuntimeError("controller_hash_mismatch")
    if sha(read_regular(MANIFEST)) != MANIFEST_SHA256:
        raise RuntimeError("manifest_hash_mismatch")
    for module in tuple(sys.modules.values()):
        filename = getattr(module, "__file__", None)
        if type(filename) is str and filename != str(HERE):
            origin = str(Path(filename).resolve())
            require(origin in request["runtime"], "loaded_runtime_file_not_pinned:" + origin)
    return {"head": request["head"], "status": EXCLUDED, "hashes": hashes}, sources


def capture(command, timeout, limit, input_data=b""):
    global _launch_permit
    output = bytearray()
    deadline = time.monotonic() + timeout
    if _parent_deadline is not None:
        deadline = min(deadline, _parent_deadline - 2)
        require(time.monotonic() < deadline, "parent_deadline")
    require(_launch_permit is None, "overlapping_launch")
    _launch_permit = tuple(command)
    try:
        process = subprocess.Popen(command, cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, env=ENV)
    except BaseException as failure:
        return b"", None, type(failure).__name__ + ":" + str(failure)
    finally:
        _launch_permit = None
    code, error = None, None
    sent = 0
    try:
        os.set_blocking(process.stdin.fileno(), False)
        os.set_blocking(process.stdout.fileno(), False)
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            if input_data:
                selector.register(process.stdin, selectors.EVENT_WRITE)
            else:
                process.stdin.close()
            eof = False
            while not eof:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("child_deadline")
                events = selector.select(remaining)
                if not events:
                    raise TimeoutError("child_deadline")
                for key, mask in events:
                    try:
                        if key.fileobj is process.stdin:
                            sent += os.write(process.stdin.fileno(), input_data[sent:sent + 4096])
                            if sent == len(input_data):
                                selector.unregister(process.stdin)
                                process.stdin.close()
                        else:
                            chunk = os.read(process.stdout.fileno(), min(4096, limit + 1 - len(output)))
                            if not chunk:
                                eof = True
                                break
                            output.extend(chunk)
                            if len(output) > limit:
                                raise RuntimeError("output_limit")
                    except BlockingIOError:
                        continue
        require(sent == len(input_data), "child_input_incomplete")
        code = process.wait(timeout=max(0, deadline - time.monotonic()))
    except BaseException as failure:
        error = type(failure).__name__ + ":" + str(failure)
    finally:
        if process.poll() is None:
            process.kill()
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                error = (error or "") + ";reap_unknown"
        process.stdout.close()
        if not process.stdin.closed:
            process.stdin.close()
    return bytes(output[:limit]), code, error


def main():
    global _evidence_permit, _mkdir_permit, _parent_deadline
    started = time.monotonic()
    _parent_deadline = started + PARENT_SECONDS
    if not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode) or len(sys.argv) != 2:
        raise RuntimeError("exact_invocation_required")
    if HERE != ROOT / "tools/robot_gateway/run_observation_ingress_synthetic.py" or HERE.resolve() != HERE:
        raise RuntimeError("committed_location_required")
    manifest_bytes = read_regular(MANIFEST)
    if sha(manifest_bytes) != MANIFEST_SHA256:
        raise RuntimeError("manifest_hash_mismatch")
    manifest = strict_json(manifest_bytes)
    validate_manifest(manifest)
    request_path = Path(sys.argv[1])
    require(request_path.is_absolute() and str(request_path) == sys.argv[1] and request_path.resolve() == request_path and not request_path.is_relative_to(ROOT), "external_canonical_request_required")
    request_bytes = read_regular(request_path)
    request = strict_json(request_bytes)
    if type(request) is not dict or set(request) != {"head", "status", "controller_sha256", "manifest_sha256", "runtime", "command", "evidence"}:
        raise RuntimeError("request_schema")
    interpreter = str(Path(sys.executable).resolve())
    require(digest_string(request["head"], 40) and digest_string(request["controller_sha256"]), "request_digest_type")
    if request["command"] != [interpreter, "-I", "-B", "-S", str(HERE), str(request_path)] or request["manifest_sha256"] != MANIFEST_SHA256:
        raise RuntimeError("request_pin_mismatch")
    valid_hash_map(request["runtime"])
    require(type(request["evidence"]) is str and 0 < len(request["evidence"]) <= 4096, "evidence_path_type")
    evidence = Path(request["evidence"])
    if evidence.parent != EVIDENCE_ROOT or str(evidence) != request["evidence"] or evidence.resolve() != evidence or os.path.lexists(evidence):
        raise RuntimeError("new_evidence_required")
    require(EVIDENCE_ROOT.resolve() == EVIDENCE_ROOT and EVIDENCE_ROOT.is_dir(), "canonical_evidence_root_required")
    _evidence_permit = evidence
    sys.addaudithook(parent_audit)
    before, sources = snapshot(request, manifest)
    source = read_regular(HERE)
    require(sha(source) == request["controller_sha256"], "controller_changed")
    payload = json.dumps({"sources": {path: data.decode("utf-8", "strict") for path, data in sources.items()}, "manifest": manifest}, ensure_ascii=True).encode("utf-8")
    require(len(payload) <= MAX_JSON, "child_payload_bound")
    bootstrap = ("import sys\nnamespace={'__name__':'_synthetic_child','__file__':" + repr(str(HERE)) + "}\n"
                 "exec(compile(" + repr(source) + "," + repr(str(HERE)) + ",'exec'),namespace)\n"
                 "payload=namespace['strict_json'](sys.stdin.buffer.read(2097153))\n"
                 "if type(payload) is not dict or set(payload)!={'sources','manifest'}: raise RuntimeError('child_payload_schema')\n"
                 "if type(payload['sources']) is not dict or any(type(v) is not str for v in payload['sources'].values()): raise RuntimeError('child_source_types')\n"
                 "raise SystemExit(namespace['child']({k:v.encode('utf-8') for k,v in payload['sources'].items()},payload['manifest']))\n")
    require(len(bootstrap.encode()) <= 65536, "bootstrap_argument_bound")
    require(time.monotonic() - started < PARENT_SECONDS - 45, "parent_preflight_deadline")
    _mkdir_permit = True
    evidence.mkdir(mode=0o700)
    output, code, error = capture([interpreter, "-I", "-B", "-S", "-c", bootstrap],
                                  manifest["timeout_seconds"], manifest["max_output"], payload)
    after = None
    try:
        after, _ = snapshot(request, manifest)
        if sha(read_regular(request_path)) != sha(request_bytes):
            raise RuntimeError("request_changed")
        require(time.monotonic() - started <= PARENT_SECONDS, "parent_deadline")
    except BaseException as failure:
        error = (error or "") + ":" + str(failure)
    with (evidence / "child.log").open("xb") as stream:
        stream.write(output)
    with (evidence / "result.json").open("x", encoding="utf-8") as stream:
        json.dump({"before": before, "after": after, "code": code, "error": error,
                   "command": request["command"], "request_sha256": sha(request_bytes),
                   "bootstrap_sha256": sha(bootstrap.encode()),
                   "child_payload_sha256": sha(payload),
                   "controller_sha256": request["controller_sha256"],
                   "manifest_sha256": MANIFEST_SHA256,
                   "child_log_sha256": sha(output),
                   "timeout_seconds": manifest["timeout_seconds"],
                   "max_output": manifest["max_output"],
                   "parent_elapsed_seconds": time.monotonic() - started,
                   "physical_mode": False, "hardware_contact": False}, stream, indent=2)
    return 0 if code == 0 and error is None and before == after else 1


if __name__ == "__main__":
    raise SystemExit(main())
