#!/usr/bin/env python3
"""Operator-approved isolated GPU measurement. No real data or checkpoint I/O.

Run FHC2 root only. Extensa is stopped temporarily and restarted in finally.
Synthetic workers use a new disposable model per lane and return numeric
allocator peaks. GPU-wide samples include CUDA context/driver overhead but
are sampled, not an exact continuous peak. No runtime configuration changes.
"""
from __future__ import annotations

import json
import os
import signal
import socket
import stat
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/v87_gpu_budget_probe.py"
MANIFEST = Path("/root/Mini-Kuzai/runs/v87-a-execution-qualification-001/INPUT-MANIFEST-001.json")
RUN = Path("/root/Mini-Kuzai/runs/v62-margin-001")
SERVICE = "kuz-tensa.service"
EXTENSA_CGROUP = "/system.slice/kuz-tensa.service"
EXTENSA_EXE = "/opt/KUZ-TENSA/extensa/build/extensa"
AGENTS = "kuzai-agents.service"
TIMERS = ("kuzai-monitor-export.timer", "kuzai-train-export.timer")
PINS = {
    "mini_kuzai/phase03_model.py": "4c4dac2f593af69011f7aa057203b152fdc8d7ca",
    "mini_kuzai/phase03_v60_model.py": "0b13d82e14e53d18fd25e42d75867f43c2c615ed",
    "mini_kuzai/phase03_v62_margin_loss.py": "ea93e82fcfeabff3378ff1c6ca2bf331fbc74bce",
    "reviews/smoltalk-v62-training-protocol/PROTOCOL-001.json": "0b83fb7009fe3699059308c000a05404277ceff7",
    "tools/v87_private_manifest.py": "6c9d44ced9318f983e228b5598ccb5dcd32333e5",
}
MIB = 1024 ** 2
PARAMETERS = 1184512
HEADROOM_MIB = 256  # Extra engineering reserve, not a measured runtime need.
MAX_CONTEXT = 2048
TRAIN_BATCH = 8
INFERENCE_BATCH = 24


class ProbeError(RuntimeError):
    pass


def require(ok, label):
    if not ok:
        raise ProbeError(label)


def cmd(*args, timeout=30):
    return subprocess.run(args, text=True, capture_output=True,
                          timeout=timeout, check=True).stdout.strip()


def git(*args):
    return cmd("git", "-C", str(ROOT), *args)


def host_check():
    require(socket.gethostname().split(".")[0] == "fhc2" and os.geteuid() == 0,
            "FHC2_ROOT_REQUIRED")


def parse_gpu(raw):
    rows = raw.splitlines()
    require(len(rows) == 1, "NOT_SINGLE_GPU")
    index, total, used, free, util = map(int, rows[0].split(","))
    require(index == 0 and 0 <= used <= total and 0 <= free <= total
            and 0 <= util <= 100, "INVALID_GPU_SAMPLE")
    return total, used, free, util


def gpu():
    return parse_gpu(cmd("nvidia-smi", "--query-gpu=index,memory.total,memory.used,memory.free,utilization.gpu",
                         "--format=csv,noheader,nounits", timeout=10))


def compute_pids():
    raw = cmd("nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader,nounits", timeout=10)
    if not raw:
        return set()
    return {int(line.strip()) for line in raw.splitlines()}


def active(name):
    return subprocess.run(["systemctl", "is-active", "--quiet", name],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          timeout=10).returncode == 0


def pid(name):
    return int(cmd("systemctl", "show", "-p", "MainPID", "--value", name))


def models():
    # Direct loopback, no network proxy or generated inference requests.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open("http://127.0.0.1:8087/health", timeout=4) as health:
        require(health.status == 200, "EXTENSA_HEALTH_NOT_200")
    with opener.open("http://127.0.0.1:8087/v1/models", timeout=4) as response:
        payload = json.loads(response.read(65536))
    ids = sorted(row["id"] for row in payload["data"])
    require(bool(ids) and all(type(x) is str and x for x in ids), "MODEL_ID_MISSING")
    return ids


def verify_repo():
    require(git("branch", "--show-current") == "main", "MAIN_REQUIRED")
    require(not git("status", "--porcelain", "--untracked-files=all"), "DIRTY_REPO")
    require(git("rev-parse", "HEAD") == git("rev-parse", "origin/main"), "UNSYNCED_REPO")
    for rel, expected in PINS.items():
        p = ROOT / rel
        require(p.is_file() and not p.is_symlink()
                and git("hash-object", "--no-filters", "--", str(p)) == expected
                and git("rev-parse", "HEAD:" + rel) == expected, "SOURCE_PIN_MISMATCH")


def inference_length(payload):
    require(payload.get("schema") == "v87-a-private-input-manifest-001"
            and payload.get("scientific_execution_authorized") is False,
            "PRIVATE_MANIFEST_SCOPE")
    recipe = payload["recipe"]
    lengths = payload["inputs"]["prompt_lengths"]
    require(recipe["maximum_new_tokens"] == 96
            and recipe["generations_per_checkpoint"] == INFERENCE_BATCH
            and recipe["context"] == MAX_CONTEXT
            and type(lengths) is list and len(lengths) == 6
            and all(type(n) is int and 0 < n < MAX_CONTEXT - 96 for n in lengths),
            "PRIVATE_MANIFEST_SHAPE")
    return max(lengths) + 96


def read_length():
    s = MANIFEST.stat(follow_symlinks=False)
    require(stat.S_ISREG(s.st_mode) and s.st_uid == 0 and stat.S_IMODE(s.st_mode) == 0o600
            and MANIFEST.parent.resolve() == MANIFEST.parent and 0 < s.st_size <= 262144,
            "PRIVATE_MANIFEST_PERMISSIONS")
    return inference_length(json.loads(MANIFEST.read_text(encoding="utf-8")))


def no_training():
    require(not os.path.lexists(RUN / ".training.lock"), "TRAINING_LOCK_PRESENT")
    require(not any("train_v62_margin.py" in row or "phase03_v62_trainer.py" in row
                    for row in cmd("ps", "-eo", "args=").splitlines()),
            "KNOWN_TRAINING_PROCESS_PRESENT")


def cgroup_member(raw, group):
    # This deployment uses unified cgroup v2. Reject ambiguous/missing
    # membership and similarly named sibling units (not path descendants).
    rows = [line[3:] for line in raw.splitlines() if line.startswith("0::")]
    return len(rows) == 1 and (rows[0] == group or rows[0].startswith(group + "/"))


def process_member(process_pid, group):
    require(type(process_pid) is int and process_pid > 0, "INVALID_PROCESS_PID")
    return cgroup_member(Path(f"/proc/{process_pid}/cgroup").read_text(encoding="utf-8"), group)


def process_exe(process_pid):
    return os.readlink(f"/proc/{process_pid}/exe")


def extensa_only(engine_pid):
    """Allow only the real Extensa binary inside the active service cgroup.

    MainPID can be the launcher, not the CUDA-using child. Never authorize
    a CUDA process solely by PID, executable basename or process name.
    """
    require(active(SERVICE) and pid(SERVICE) == engine_pid and engine_pid > 0,
            "EXTENSA_MAIN_PID_CHANGED")
    group = cmd("systemctl", "show", "-p", "ControlGroup", "--value", SERVICE)
    require(group == EXTENSA_CGROUP and process_member(engine_pid, group),
            "EXTENSA_CGROUP_MISMATCH")
    clients = compute_pids()
    require(bool(clients), "EXTENSA_CUDA_PROCESS_MISSING")
    for client in clients:
        require(process_member(client, group), "OTHER_CUDA_PROCESS_PRESENT")
        require(process_exe(client) == EXTENSA_EXE, "UNEXPECTED_CUDA_EXECUTABLE")
    require(compute_pids() == clients and pid(SERVICE) == engine_pid
            and active(SERVICE), "CUDA_PROCESS_SET_CHANGED")


def idle(engine_pid):
    # Refuse any established backend connection and any nonzero GPU busy sample.
    # This is a conservative observation, not an atomic admission lock.
    for _ in range(3):
        require(not cmd("ss", "-Htn", "state", "established", "( sport = :8087 )"),
                "EXTENSA_CONNECTION_PRESENT")
        require(gpu()[3] == 0, "GPU_BUSY")
        extensa_only(engine_pid)
        time.sleep(1)


def ceil_mib(n):
    return (n + MIB - 1) // MIB


def worker(lane, length):
    host_check()
    require(not active(SERVICE) and not compute_pids(), "GPU_NOT_EXCLUSIVE")
    require((lane == "INFER" and 96 < length < MAX_CONTEXT)
            or (lane == "TRAIN" and length == MAX_CONTEXT), "WORKER_SHAPE")
    # Imports/allocations only after Extensa is inactive.
    import torch
    sys.path.insert(0, str(ROOT))
    from mini_kuzai.phase03_v60_model import MiniKuzaiPhase03V60, Phase03Config, count_parameters
    from mini_kuzai.phase03_v62_margin_loss import boundary_margin_loss
    require(torch.cuda.is_available() and torch.cuda.is_bf16_supported(), "CUDA_BF16_REQUIRED")
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)
    torch.cuda.reset_peak_memory_stats()
    model = MiniKuzaiPhase03V60(Phase03Config()).to("cuda")
    require(count_parameters(model) == PARAMETERS, "MODEL_PARAMETER_MISMATCH")
    torch.cuda.synchronize()
    init_alloc = ceil_mib(torch.cuda.max_memory_allocated())
    if lane == "INFER":
        model.eval()
        with torch.inference_mode():
            for _ in range(2):
                inputs = torch.randint(3, 1024, (INFERENCE_BATCH, length), device="cuda")
                with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                    last = model(inputs)[:, -1, :].float()
                scores, ids = torch.topk(last / .8, k=40, dim=-1)
                initial = torch.softmax(scores, dim=-1)
                keep = (initial.cumsum(dim=-1) - initial) < .9
                keep[:, 0] = True
                probs = torch.softmax(scores.masked_fill(~keep, -torch.inf), dim=-1)
                draw = torch.multinomial(probs, num_samples=1)
                _ = ids.gather(1, draw)
                torch.cuda.synchronize()
                del inputs, last, scores, ids, initial, keep, probs, draw, _
        steps = 0
    else:
        model.train()
        optimizer = torch.optim.AdamW(model.parameters(), lr=.0003, betas=(.9, .95),
                                      eps=1e-8, weight_decay=.1)
        # Two disposable optimizer steps: the second measures allocated AdamW
        # states together with another forward/backward pass. No checkpoints.
        for _ in range(2):
            optimizer.zero_grad(set_to_none=True)
            tokens = torch.randint(3, 1024, (TRAIN_BATCH, length), device="cuda")
            tokens[:, 0] = 1
            tokens[:, -1] = 2
            targets = tokens[:, 1:]
            terminal = torch.zeros_like(targets, dtype=torch.bool)
            intermediate = torch.zeros_like(targets, dtype=torch.bool)
            terminal[:, -1] = True
            intermediate[:, length // 2] = True
            with torch.autocast(device_type="cuda", dtype=torch.bfloat16):
                logits = model(tokens)
                result = boundary_margin_loss(
                    logits[:, :-1, :], targets, terminal_mask=terminal,
                    intermediate_mask=intermediate, eos_id=2, pad_id=0,
                    margin=.25, terminal_weight=8.0,
                    intermediate_weight=17.358490566037737)
            require(bool(torch.isfinite(result.total).item()), "NONFINITE_SYNTHETIC_LOSS")
            result.total.backward()
            norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            require(bool(torch.isfinite(norm).item()), "NONFINITE_SYNTHETIC_GRADIENT")
            optimizer.step()
            torch.cuda.synchronize()
            del tokens, targets, terminal, intermediate, logits, result, norm
        steps = 2
    torch.cuda.synchronize()
    print(json.dumps({"init_alloc_mib": init_alloc,
                      "peak_alloc_mib": ceil_mib(torch.cuda.max_memory_allocated()),
                      "peak_reserved_mib": ceil_mib(torch.cuda.max_memory_reserved()),
                      "synthetic_optimizer_steps": steps}, sort_keys=True))


def validate_worker(raw, lane):
    result = json.loads(raw)
    keys = {"init_alloc_mib", "peak_alloc_mib", "peak_reserved_mib", "synthetic_optimizer_steps"}
    require(type(result) is dict and set(result) == keys
            and all(type(v) is int and v >= 0 for v in result.values()), "WORKER_RESULT_SCHEMA")
    require(0 < result["init_alloc_mib"] <= result["peak_alloc_mib"] <= result["peak_reserved_mib"]
            and result["synthetic_optimizer_steps"] == (2 if lane == "TRAIN" else 0),
            "WORKER_RESULT_INCONSISTENT")
    return result


def wait_gpu_release():
    for _ in range(30):
        if not compute_pids():
            return
        time.sleep(1)
    raise ProbeError("CUDA_PROCESS_NOT_RELEASED")


def lane_probe(lane, length):
    require(not active(SERVICE), "EXTENSA_RESTARTED_UNEXPECTEDLY")
    wait_gpu_release()
    baseline = gpu()[1]
    require(gpu()[2] >= 2048, "INSUFFICIENT_EXCLUSIVE_VRAM")
    peak = baseline
    proc = subprocess.Popen([sys.executable, "-B", str(SCRIPT), "--worker", lane, str(length)],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                            start_new_session=True)
    deadline = time.monotonic() + 180
    try:
        while proc.poll() is None:
            require(time.monotonic() < deadline, "PROBE_TIMEOUT")
            peak = max(peak, gpu()[1])
            require(not active(SERVICE), "EXTENSA_RESTARTED_UNEXPECTEDLY")
            require(compute_pids() <= {proc.pid}, "OTHER_CUDA_PROCESS_PRESENT")
            time.sleep(.15)
        raw, _ = proc.communicate(timeout=5)
        if proc.returncode != 0:
            # Worker failure message is a fixed label only, never raw traceback.
            label = raw.strip()
            safe = {"CUDA_OOM", "CUDA_BF16_REQUIRED", "NONFINITE_SYNTHETIC_LOSS",
                    "NONFINITE_SYNTHETIC_GRADIENT", "GPU_NOT_EXCLUSIVE", "MODEL_PARAMETER_MISMATCH"}
            raise ProbeError(f"{lane}_{label}" if label in safe else f"{lane}_WORKER_FAILED")
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=10)
    wait_gpu_release()
    result = validate_worker(raw, lane)
    result["sampled_gpu_delta_mib"] = max(0, peak - baseline)
    return result


def restoration(expected_models):
    # Called even if the stop or GPU worker fails. No new signal interruption
    # during this bounded cleanup. Uncatchable SIGKILL/power loss is not covered.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    try:
        cmd("systemctl", "start", SERVICE, timeout=90)
    except Exception:
        return False
    for _ in range(60):
        try:
            if active(SERVICE) and pid(SERVICE) > 0 and models() == expected_models:
                return True
        except Exception:
            pass
        time.sleep(2)
    return False


def interrupt(signum, frame):
    raise ProbeError("OPERATOR_INTERRUPT")


def main():
    signal.signal(signal.SIGINT, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    metrics = {"STEP_ID": "V87-A-GPU-BUDGET-SYNTHETIC-001",
               "STEP_STATUS": "FAIL", "REAL_TRAINING_STARTED": 0, "TRAINING_STARTED": 0,
               "CHECKPOINT_LOADS": 0, "BLIND_ACCESS": 0, "SYNTHETIC_DATA_ONLY": 1,
               "EXTENSA_STOP_ATTEMPTED": 0, "EXTENSA_RESTORED": 0,
               "GPU_COEXISTENCE_QUALIFIED": 0}
    expected = None
    failure = None
    try:
        host_check()
        verify_repo()
        length = read_length()
        no_training()
        require(active(SERVICE) and active(AGENTS) and all(active(t) for t in TIMERS),
                "REQUIRED_SERVICE_NOT_ACTIVE")
        engine_pid, agent_pid = pid(SERVICE), pid(AGENTS)
        require(min(engine_pid, agent_pid) > 0, "SERVICE_PID_MISSING")
        expected = models()
        idle(engine_pid)
        metrics["EXTENSA_CUDA_CGROUP_CHECK_PASS"] = 1
        metrics["GPU_FREE_BEFORE_MIB"] = gpu()[2]
        metrics["GPU_TOTAL_MIB"] = gpu()[0]
        metrics["INFER_SYNTHETIC_BATCH"] = INFERENCE_BATCH
        metrics["INFER_SYNTHETIC_SEQUENCE_LENGTH"] = length
        metrics["TRAIN_SYNTHETIC_BATCH"] = TRAIN_BATCH
        metrics["TRAIN_SYNTHETIC_SEQUENCE_LENGTH"] = MAX_CONTEXT
        # The operator explicitly authorized one bounded interruption.
        metrics["EXTENSA_STOP_ATTEMPTED"] = 1
        cmd("systemctl", "stop", SERVICE, timeout=60)
        require(not active(SERVICE) and pid(SERVICE) == 0, "EXTENSA_STOP_NOT_CONFIRMED")
        wait_gpu_release()
        for lane, size in (("INFER", length), ("TRAIN", MAX_CONTEXT)):
            result = lane_probe(lane, size)
            for key, value in result.items():
                metrics[f"{lane}_{key.upper()}"] = value
        need = max(metrics["INFER_PEAK_RESERVED_MIB"], metrics["TRAIN_PEAK_RESERVED_MIB"],
                   metrics["INFER_SAMPLED_GPU_DELTA_MIB"], metrics["TRAIN_SAMPLED_GPU_DELTA_MIB"])
        metrics["MEASURED_BUDGET_PLUS_GUARD_MIB"] = need + HEADROOM_MIB
        metrics["EXTRA_GUARD_MIB"] = HEADROOM_MIB
        metrics["CURRENT_FREE_BUDGET_PASS"] = int(metrics["GPU_FREE_BEFORE_MIB"] >= need + HEADROOM_MIB)
        no_training()
        verify_repo()
        metrics["SYNTHETIC_PROBES_PASS"] = 1
    except Exception as exc:
        failure = str(exc) if isinstance(exc, ProbeError) else "UNCLASSIFIED_LOCAL_ERROR"
    finally:
        if metrics["EXTENSA_STOP_ATTEMPTED"]:
            try:
                metrics["EXTENSA_RESTORED"] = int(restoration(expected))
                metrics["AGENTS_PID_UNCHANGED"] = int(active(AGENTS) and pid(AGENTS) == agent_pid)
                metrics["MONITOR_TIMERS_ACTIVE"] = int(all(active(t) for t in TIMERS))
                if not all(metrics[k] for k in ("EXTENSA_RESTORED", "AGENTS_PID_UNCHANGED", "MONITOR_TIMERS_ACTIVE")):
                    failure = "RESTORATION_OR_AGENT_CHECK_FAILED"
            except Exception:
                failure = "RESTORATION_CHECK_EXCEPTION"
    if failure is None and metrics.get("SYNTHETIC_PROBES_PASS") == 1:
        metrics["STEP_STATUS"] = "PASS"
        metrics["NEXT_ACTION"] = "REVIEW_MEASURED_GPU_BUDGET"
    else:
        metrics["FAILED_CHECK"] = failure or "PROBE_NOT_COMPLETED"
        metrics["NEXT_ACTION"] = "REVIEW_GPU_PROBE_FAILURE"
    print("\n\n##### SECTION RESULTS FOR ASSISTANT ######")
    for key, value in metrics.items():
        print(f"{key}={value}")
    return 0 if metrics["STEP_STATUS"] == "PASS" else 1


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--worker":
        try:
            worker(sys.argv[2], int(sys.argv[3]))
        except BaseException as exc:
            if type(exc).__name__ == "OutOfMemoryError":
                print("CUDA_OOM")
            elif isinstance(exc, ProbeError):
                print(str(exc))
            else:
                print("SYNTHETIC_WORKER_ERROR")
            sys.exit(1)
    elif sys.argv[1:] == ["--authorized-isolated-probe"]:
        sys.exit(main())
    else:
        sys.exit("Explicit isolated probe authorization required")
