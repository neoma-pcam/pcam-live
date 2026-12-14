"""
NEOMA P-CAM live hardware benchmark: NASA Ames PCoE Li-ion battery, cell B0005
==============================================================================
Sends every discharge cycle of the unmodified NASA B0005 data set to the live
P-CAM gateway (v7 response schema) and writes one CSV row per cycle.

Method:
  1. Load the unmodified NASA Ames PCoE `B0005.mat` (downloaded from the official
     archive, or supplied with `--mat`) and record its SHA-256 digest.
  2. Walk all 168 discharge cycles in order (no selection).
  3. From the last 3 measured samples before the 2.7 V cutoff, compute four
     boundary scalars with plain SI finite differences.
  4. POST them to `/v1/battery/predict` and log the measured hardware response.

What this benchmark shows: connectivity, authentication, routing and latency of
live hardware measurements. The endpoint does not return SOH or RUL predictions,
so no prediction accuracy is implied by this script or its output.

Authentication (never hard-code keys):
  PCAM_API_KEY       direct key, sent as `x-api-key` to https://api.neoma-pcam.com
  PCAM_RAPIDAPI_KEY  RapidAPI subscription key (used only if PCAM_API_KEY is unset)

Example:
  export PCAM_API_KEY=...            # PowerShell: $env:PCAM_API_KEY = "..."
  python benchmarks/nasa_b0005_live_benchmark.py --out benchmarks/my_run.csv
  python benchmarks/nasa_b0005_live_benchmark.py --limit 3 --out my_test.csv
"""

import argparse
import csv
import hashlib
import io
import os
import statistics
import sys
import time
import urllib.request
import zipfile

import numpy as np
import requests
from scipy.io import loadmat

OFFICIAL_NASA_ZIP_URL = "https://phm-datasets.s3.amazonaws.com/NASA/5.+Battery+Data+Set.zip"
DIRECT_BASE_URL = "https://api.neoma-pcam.com"
RAPIDAPI_HOST = "neoma-p-cam-hyper-physical-control1.p.rapidapi.com"
ENDPOINT_PATH = "/v1/battery/predict"
USER_AGENT = "NEOMA-PCAM-NASA-B0005-Benchmark/7.0"

# Accepted `status` values: v7 gateway (5-slot HIL bus label) and the legacy value.
ACCEPTED_STATUS = ("hardware_measured_5node_hil", "hardware_active")
# Board UID of the current main board; override with --expected-uid ("" disables the check).
DEFAULT_EXPECTED_UID = "450034001751333332343933"

RATED_CAPACITY_AH = 2.0
NOMINAL_OCV_V = 4.2


def find_b0005_in_zip_bytes(raw_bytes: bytes) -> bytes:
    """Search the outer and nested NASA zip archives for the unmodified B0005.mat."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        for name in zf.namelist():
            if name.endswith("B0005.mat"):
                return zf.read(name)
        for name in zf.namelist():
            if name.lower().endswith(".zip"):
                try:
                    return find_b0005_in_zip_bytes(zf.read(name))
                except (zipfile.BadZipFile, FileNotFoundError):
                    continue
    raise FileNotFoundError("B0005.mat not found inside the NASA archive.")


def resolve_nasa_b0005_mat(mat_path: str | None, cache_dir: str) -> tuple[str, str]:
    """Return the local path of B0005.mat and its SHA-256 digest (downloads once if needed)."""
    os.makedirs(cache_dir, exist_ok=True)
    target_path = mat_path or os.path.join(cache_dir, "B0005.mat")

    if not os.path.exists(target_path):
        print("[*] Downloading the official NASA PCoE battery data set archive...")
        print(f"    Source: {OFFICIAL_NASA_ZIP_URL}")
        req = urllib.request.Request(OFFICIAL_NASA_ZIP_URL, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=120) as resp:
            archive_bytes = resp.read()
        with open(target_path, "wb") as f:
            f.write(find_b0005_in_zip_bytes(archive_bytes))

    with open(target_path, "rb") as f:
        sha256_hex = hashlib.sha256(f.read()).hexdigest()
    return target_path, sha256_hex


def extract_all_discharge_cycles(mat_path: str) -> list[dict]:
    """Extract the boundary scalars of every discharge cycle in B0005.mat."""
    mat = loadmat(mat_path, squeeze_me=True, struct_as_record=False)
    cycles = np.atleast_1d(mat["B0005"].cycle)

    records = []
    discharge_idx = 0
    for c in cycles:
        if str(getattr(c, "type", "")).strip().lower() != "discharge":
            continue
        discharge_idx += 1
        d = c.data

        v_arr = np.atleast_1d(np.asarray(d.Voltage_measured, dtype=np.float64))
        i_arr = np.atleast_1d(np.asarray(d.Current_measured, dtype=np.float64))
        t_temp = np.atleast_1d(np.asarray(d.Temperature_measured, dtype=np.float64))
        t_sec = np.atleast_1d(np.asarray(d.Time, dtype=np.float64))
        cap_ah = float(np.asarray(d.Capacity).item())

        # Last 3 measured samples before the 2.7 V cutoff
        v0, v1, v2 = float(v_arr[-3]), float(v_arr[-2]), float(v_arr[-1])
        t0, t1, t2 = float(t_sec[-3]), float(t_sec[-2]), float(t_sec[-1])
        i2 = float(i_arr[-1])
        temp2 = float(t_temp[-1])

        dt1 = max(t1 - t0, 1e-6)
        dt2 = max(t2 - t1, 1e-6)
        dt_mid = max(0.5 * (dt1 + dt2), 1e-6)

        # Plain SI finite differences (no scaling constants)
        dv_dt_1 = (v1 - v0) / dt1
        dv_dt_2 = (v2 - v1) / dt2
        d2v_dt2 = (dv_dt_2 - dv_dt_1) / dt_mid

        records.append({
            "discharge_cycle": discharge_idx,
            "nasa_capacity_ah": round(cap_ah, 6),
            "nasa_soh_pct": round((cap_ah / RATED_CAPACITY_AH) * 100.0, 4),
            "nasa_cutoff_v": round(v2, 6),
            "nasa_cutoff_current_a": round(i2, 6),
            "nasa_peak_temp_c": round(temp2, 4),
            "flux_potential_v": round(max(0.0, NOMINAL_OCV_V - v2), 6),
            "gradient_velocity": round(abs(dv_dt_2) * 1000.0, 6),        # mV/s
            "gradient_acceleration": round(abs(d2v_dt2) * 1000.0, 6),    # mV/s^2
            "active_strain": round(abs(i2) / RATED_CAPACITY_AH, 6),      # C-rate
        })
    return records


def select_endpoint() -> tuple[str, dict]:
    """Build the endpoint URL and headers from environment variables."""
    api_key = os.getenv("PCAM_API_KEY", "").strip()
    rapidapi_key = os.getenv("PCAM_RAPIDAPI_KEY", "").strip()
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}

    if api_key:
        headers["x-api-key"] = api_key
        return DIRECT_BASE_URL + ENDPOINT_PATH, headers
    if rapidapi_key:
        headers["x-rapidapi-host"] = RAPIDAPI_HOST
        headers["x-rapidapi-key"] = rapidapi_key
        return f"https://{RAPIDAPI_HOST}{ENDPOINT_PATH}", headers
    sys.exit("[!] Set PCAM_API_KEY (direct) or PCAM_RAPIDAPI_KEY (RapidAPI) before running.")


def parse_response(body: dict, expected_uid: str) -> tuple[dict, list[str]]:
    """Flatten a v7 gateway response into CSV fields and list any check failures."""
    telem = body.get("telemetry") or {}
    node0 = (body.get("nodes") or [{}])[0]
    diag = body.get("diagnosis") or {}
    uid = str(telem.get("hardware_uid", ""))

    row = {
        "status": body.get("status", ""),
        "cluster_alive_mask": body.get("cluster_alive_mask", ""),
        "ok_mask": body.get("ok_mask", ""),
        "routed_node": body.get("routed_node", node0.get("bus_slot", "")),
        "target_channel": body.get("target_channel", ""),
        "failover_skipped_nodes": ";".join(map(str, body.get("failover_skipped_nodes") or [])),
        "hardware_uid": uid,
        "uid_ok": (uid == expected_uid) if expected_uid else "",
        "zeta": body.get("zeta", ""),
        "control_intensity": body.get("control_intensity", ""),
        "damping_regime": body.get("damping_regime", ""),
        "measured_us": body.get("measured_us", node0.get("measured_us", "")),
        "hardware_reflex_ms": body.get("hardware_reflex_ms", ""),
        "v_out_measured_v": body.get("v_out_measured_v", telem.get("v_out_measured_v", "")),
        "adc_raw_16bit": node0.get("adc_raw_16bit", ""),
        "target_excitation_v": node0.get("target_excitation_v", ""),
        "entropy_ent": body.get("entropy_ent", telem.get("entropy_ent", "")),
        "uart_rtt_ms": body.get("uart_rtt_ms", telem.get("uart_rtt_ms", "")),
        "diagnosis_state": diag.get("state", ""),
        "seal": body.get("hardware_seal_id", ""),
    }

    problems = []
    if row["status"] not in ACCEPTED_STATUS:
        problems.append(f"unexpected status {row['status']!r}")
    if expected_uid and uid != expected_uid:
        problems.append(f"UID mismatch {uid!r}")
    for key in ("measured_us", "v_out_measured_v", "zeta"):
        if row[key] == "":
            problems.append(f"missing field {key}")
    return row, problems


def _summary(values: list[float]) -> str:
    if not values:
        return "n/a"
    s = sorted(values)
    p95 = s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]
    return f"median {statistics.median(s):.2f}, mean {statistics.fmean(s):.2f}, p95 {p95:.2f}, max {s[-1]:.2f}"


def run_benchmark(mat_path: str | None, out_csv: str, cache_dir: str, limit: int | None,
                  expected_uid: str, timeout_s: float):
    resolved_mat, mat_sha256 = resolve_nasa_b0005_mat(mat_path, cache_dir)
    records = extract_all_discharge_cycles(resolved_mat)
    if limit:
        records = records[:limit]
    url, headers = select_endpoint()

    print("=" * 100)
    print("[*] NEOMA P-CAM live hardware benchmark - NASA Ames PCoE cell B0005")
    print(f"[*] Source file   : {resolved_mat}")
    print(f"[*] Source SHA256 : {mat_sha256}")
    print(f"[*] Cycles        : {len(records)}")
    print(f"[*] Endpoint      : {url}")
    print("=" * 100)
    print(f"{'Cycle':<6} | {'HTTP':<4} | {'SOH (%)':<8} | {'Node':<10} | {'Mask':<5} | "
          f"{'Settle(us)':<10} | {'V_OUT(mV)':<9} | {'Zeta':<8} | {'RTT(ms)':<8}")
    print("-" * 100)

    session = requests.Session()
    rows, failures = [], 0
    started = time.perf_counter()

    for rec in records:
        payload = {k: rec[k] for k in
                   ("flux_potential_v", "gradient_velocity", "gradient_acceleration", "active_strain")}
        t0 = time.perf_counter()
        try:
            resp = session.post(url, json=payload, headers=headers, timeout=timeout_s)
            http = resp.status_code
            body = resp.json() if http == 200 else {}
        except (requests.RequestException, ValueError) as exc:
            http, body = f"ERR:{type(exc).__name__}", {}
        rtt_ms = (time.perf_counter() - t0) * 1000.0

        if http == 401:
            sys.exit("[!] HTTP 401: the API key was rejected. Check PCAM_API_KEY / PCAM_RAPIDAPI_KEY.")

        if http == 200:
            fields, problems = parse_response(body, expected_uid)
        else:
            fields, problems = {}, [f"HTTP {http}"]
        if problems:
            failures += 1
            print(f"[!] Cycle {rec['discharge_cycle']}: " + "; ".join(problems))

        row = {"nasa_source_sha256": mat_sha256, **rec, "http": http,
               "client_rtt_ms": round(rtt_ms, 2), **fields}
        rows.append(row)

        c = rec["discharge_cycle"]
        if http == 200 and (c <= 3 or c % 24 == 0 or c == len(records)):
            v_mv = float(fields["v_out_measured_v"] or 0) * 1000.0
            print(f"{c:<6d} | {http:<4} | {rec['nasa_soh_pct']:<8.2f} | {fields['routed_node']:<10} | "
                  f"{fields['ok_mask']:<5} | {float(fields['measured_us'] or 0):<10.1f} | "
                  f"{v_mv:<9.2f} | {float(fields['zeta'] or 0):<8.5f} | {rtt_ms:<8.1f}")

    total_s = time.perf_counter() - started

    # Union of keys keeps failed rows (which lack response fields) writable.
    fieldnames = list(dict.fromkeys(k for r in rows for k in r))
    out_dir = os.path.dirname(out_csv)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, restval="")
        writer.writeheader()
        writer.writerows(rows)

    ok_rows = [r for r in rows if r["http"] == 200]
    print("-" * 100)
    print(f"[+] HTTP 200          : {len(ok_rows)} / {len(rows)} ({total_s:.1f} s total)")
    print(f"[+] Check failures    : {failures}")
    if ok_rows:
        nodes = {}
        for r in ok_rows:
            nodes[r["routed_node"]] = nodes.get(r["routed_node"], 0) + 1
        print(f"[+] Routing           : " + ", ".join(f"{k} {v}" for k, v in sorted(nodes.items())))
        print(f"[+] Client RTT (ms)   : {_summary([r['client_rtt_ms'] for r in ok_rows])}")
        print(f"[+] UART RTT (ms)     : {_summary([float(r['uart_rtt_ms']) for r in ok_rows if r['uart_rtt_ms'] != ''])}")
        print(f"[+] measured_us       : {_summary([float(r['measured_us']) for r in ok_rows if r['measured_us'] != ''])}")
    print(f"[+] CSV written       : {out_csv}")
    print("[i] This run measures connectivity and latency only; it does not predict SOH or RUL.")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NASA B0005 live hardware benchmark (P-CAM v7 gateway)")
    parser.add_argument("--mat", default=None, help="Path to an unmodified NASA B0005.mat (downloaded if omitted)")
    parser.add_argument("--cache", default="benchmarks/.cache", help="Cache directory for the NASA archive")
    parser.add_argument("--out", default="benchmarks/nasa_b0005_live_run.csv", help="Output CSV path")
    parser.add_argument("--limit", type=int, default=None, help="Run only the first N discharge cycles")
    parser.add_argument("--expected-uid", default=DEFAULT_EXPECTED_UID,
                        help='Board UID to check in every response ("" disables the check)')
    parser.add_argument("--timeout", type=float, default=15.0, help="Per-request timeout in seconds")
    args = parser.parse_args()
    sys.exit(run_benchmark(args.mat, args.out, args.cache, args.limit, args.expected_uid, args.timeout))
