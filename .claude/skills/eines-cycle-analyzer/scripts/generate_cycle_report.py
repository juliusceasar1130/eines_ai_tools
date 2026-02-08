#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Eines Cycle Performance Report Generator
Generate human-readable performance reports from cycle metrics.

Usage:
    python generate_cycle_report.py <logfile.txt> [--format markdown|json]

Output:
    Formatted performance report
"""

import sys
import json
import argparse
from datetime import datetime
from pathlib import Path

# Set UTF-8 encoding for output
sys.stdout.reconfigure(encoding='utf-8')

# Import from extract_cycle_metrics
sys.path.insert(0, str(Path(__file__).parent))
from extract_cycle_metrics import analyze_log_file, THRESHOLDS


def format_time_ms(ms: int) -> str:
    """Format milliseconds to human-readable string."""
    if ms >= 1000:
        return f"{ms/1000:.2f}s ({ms}ms)"
    return f"{ms}ms"


def get_status_emoji(status: str) -> str:
    """Get status indicator."""
    return {
        "PASS": "PASS",
        "WARNING": "WARN",
        "FAIL": "FAIL",
        "UNKNOWN": "---",
    }.get(status, "---")


def generate_markdown_report(metrics: dict) -> str:
    """Generate markdown format report."""
    cycle = metrics.get("metrics", {}).get("cycle", {})
    acquisition = metrics.get("metrics", {}).get("acquisition", {})
    processing = metrics.get("metrics", {}).get("processing", {})
    cameras = metrics.get("metrics", {}).get("cameras", {})
    alerts = metrics.get("alerts", [])
    status = metrics.get("status", "UNKNOWN")

    vin = cycle.get("vin", "N/A")
    partcode = cycle.get("partcode", "N/A")
    stationid = cycle.get("stationid", "N/A")
    total_time = cycle.get("total_time_ms", 0)
    start_time = cycle.get("start_time", "N/A")
    end_time = cycle.get("end_time", "N/A")

    # Find bottleneck cameras
    cam_list = [(k, v) for k, v in cameras.items() if v.get("acquisition_duration", 0) > 0]
    cam_list.sort(key=lambda x: x[1]["acquisition_duration"], reverse=True)

    slowest_cam = cam_list[0] if cam_list else (None, {})
    compute_heavy = [(k, v) for k, v in cameras.items() if v.get("in_process", 0) > 0]
    compute_heavy.sort(key=lambda x: x[1]["in_process"], reverse=True)

    report = f"""# Cycle Performance Report

**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Status:** {get_status_emoji(status)} {status}

---

## Summary

| Field | Value |
|:------|:------|
| VIN | {vin} |
| Partcode | {partcode} |
| Station ID | {stationid} |
| Start Time | {start_time} |
| End Time | {end_time} |
| **Total Cycle** | **{format_time_ms(total_time)}** |

---

## Time Breakdown

| Phase | Duration | Threshold | Status |
|:------|:---------|:----------|:-------|
"""

    # Calculate individual phases
    max_acquisition = acquisition.get("max_duration_ms", 0)
    max_finished = processing.get("max_finished_after", 0)

    # Acquisition check
    acq_status = "PASS" if max_acquisition < THRESHOLDS["acquisition_max"] else "FAIL"
    report += f"| Acquisition | {format_time_ms(max_acquisition)} | < {format_time_ms(THRESHOLDS['acquisition_max'])} | {acq_status} |\n"

    # Clear delay check
    clear_status = "PASS" if max_finished < THRESHOLDS["clear_delay_max"] else "WARN"
    report += f"| Clear Delay | {max_finished}ms | < {THRESHOLDS['clear_delay_max']}ms | {clear_status} |\n"

    # Queue pending
    max_queue = processing.get("max_queue_pending", 0)
    queue_status = "PASS" if max_queue == 0 else "FAIL"
    report += f"| Queue Pending | {max_queue} | = 0 | {queue_status} |\n"

    report += f"""
---

## Camera Performance Details

| Cam | Frames | Duration | FPS | In-Process | Wait | Status |
|:---:|:------:|:--------:|:---:|:----------:|:----:|:------:|
"""

    # Add all cameras sorted by acquisition duration
    cam_sorted = sorted(
        [(k, v) for k, v in cameras.items() if v.get("frames", 0) > 0],
        key=lambda x: x[1].get("acquisition_duration", 0),
        reverse=True
    )

    for cam_key, cam in cam_sorted:
        cam_id = cam_key.replace("Cam ", "")
        frames = cam.get("frames", 0)
        duration = cam.get("acquisition_duration", 0)
        fps = cam.get("fps", 0)
        in_proc = cam.get("in_process", 0)
        waiting = cam.get("waiting", 0)

        # Determine status
        cam_status = "PASS"
        if duration > THRESHOLDS["acquisition_max"]:
            cam_status = "WARN"

        report += f"| {cam_id} | {frames} | {duration}ms | {fps:.2f} | {in_proc}ms | {waiting}ms | {cam_status} |\n"

    report += """
---

## Bottleneck Analysis
"""

    if slowest_cam[0]:
        report += f"- **Slowest Acquisition:** {slowest_cam[0]} ({slowest_cam[1].get('acquisition_duration', 0)}ms)\n"
    if compute_heavy:
        report += f"- **Highest Compute:** {compute_heavy[0][0]} ({compute_heavy[0][1].get('in_process', 0)}ms in_process)\n"

    report += "\n## Alerts\n\n"
    if alerts:
        for alert in alerts:
            level = alert.get("level", "")
            alert_type = alert.get("type", "")
            msg = alert.get("message", "")
            report += f"- **{level}** [{alert_type}]: {msg}\n"
    else:
        report += "_No alerts generated_\n"

    report += """
---

## Recommendations

"""
    if status == "FAIL":
        report += "[CRITICAL] Action Required: Cycle exceeded threshold limits.\n\n"
        for alert in alerts:
            if alert.get("level") == "P0":
                report += f"- Investigate: {alert.get('message')}\n"
    elif status == "WARNING":
        report += "[WARNING] Optimization Opportunity: Minor issues detected.\n\n"
        for alert in alerts:
            if alert.get("level") == "P1":
                report += f"- Review: {alert.get('message')}\n"
    else:
        report += "[OK] Cycle completed within all thresholds.\n"

    return report


def generate_json_report(metrics: dict) -> str:
    """Generate JSON format report."""
    return json.dumps(metrics, indent=2, ensure_ascii=False)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Generate cycle performance report"
    )
    parser.add_argument("logfile", help="Path to log file")
    parser.add_argument(
        "--format", "-f",
        choices=["markdown", "json"],
        default="markdown",
        help="Output format (default: markdown)"
    )
    args = parser.parse_args()

    filepath = Path(args.logfile)
    if not filepath.exists():
        print(f"Error: File not found: {filepath}", file=sys.stderr)
        sys.exit(1)

    metrics = analyze_log_file(str(filepath))

    if args.format == "markdown":
        print(generate_markdown_report(metrics))
    else:
        print(generate_json_report(metrics))


if __name__ == "__main__":
    main()
