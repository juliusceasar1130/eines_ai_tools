#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Eines Cycle Batch Analyzer
Analyze multiple log files and generate aggregated reports.

Usage:
    python batch_analyze.py <logdir/> [--threshold 140000] [--output report.csv]

Output:
    CSV summary with pass/fail for each cycle
"""

import sys
import csv
import json
import argparse
from pathlib import Path
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed

# Import from extract_cycle_metrics
sys.path.insert(0, str(Path(__file__).parent))
from extract_cycle_metrics import analyze_log_file, THRESHOLDS


def analyze_single_file(filepath: str) -> dict:
    """Analyze a single log file."""
    try:
        result = analyze_log_file(filepath)
        return result
    except Exception as e:
        return {
            "file": filepath,
            "error": str(e),
            "status": "ERROR",
        }


def generate_csv_summary(results: list, output_path: str = None) -> str:
    """Generate CSV summary from batch results."""
    fieldnames = [
        "filename",
        "vin",
        "partcode",
        "stationid",
        "total_time_ms",
        "status",
        "max_acquisition_ms",
        "max_fps",
        "max_queue_pending",
        "alerts_count",
        "slowest_camera",
    ]

    output = []
    for r in results:
        if r.get("error"):
            continue

        cycle = r.get("metrics", {}).get("cycle", {})
        acquisition = r.get("metrics", {}).get("acquisition", {})
        cameras = r.get("metrics", {}).get("cameras", {})
        alerts = r.get("alerts", [])

        # Find slowest camera
        cam_list = [(k, v) for k, v in cameras.items() if v.get("acquisition_duration", 0) > 0]
        slowest = max(cam_list, key=lambda x: x[1]["acquisition_duration"]) if cam_list else (None, {})

        row = {
            "filename": Path(r["file"]).stem,
            "vin": cycle.get("vin", ""),
            "partcode": cycle.get("partcode", ""),
            "stationid": cycle.get("stationid", ""),
            "total_time_ms": cycle.get("total_time_ms", 0),
            "status": r.get("status", ""),
            "max_acquisition_ms": acquisition.get("max_duration_ms", 0),
            "max_fps": acquisition.get("min_fps", 0),
            "max_queue_pending": r.get("metrics", {}).get("processing", {}).get("max_queue_pending", 0),
            "alerts_count": len(alerts),
            "slowest_camera": slowest[0] if slowest[0] else "",
        }
        output.append(row)

    # Write to CSV
    if output_path:
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(output)
        print(f"CSV report written to: {output_path}")

    # Also print summary
    print("\n" + "=" * 60)
    print("BATCH ANALYSIS SUMMARY")
    print("=" * 60)
    print(f"Total files analyzed: {len(output)}")
    print(f"Passed: {sum(1 for r in output if r['status'] == 'PASS')}")
    print(f"Warnings: {sum(1 for r in output if r['status'] == 'WARNING')}")
    print(f"Failed: {sum(1 for r in output if r['status'] == 'FAIL')}")
    print(f"Errors: {sum(1 for r in results if r.get('error'))}")
    print("-" * 60)

    # Time statistics
    times = [r["total_time_ms"] for r in output if r["total_time_ms"] > 0]
    if times:
        print(f"Avg Cycle Time: {sum(times)/len(times):.0f}ms")
        print(f"Min Cycle Time: {min(times):.0f}ms")
        print(f"Max Cycle Time: {max(times):.0f}ms")

    print("=" * 60)

    return output


def generate_markdown_summary(results: list) -> str:
    """Generate markdown summary."""
    lines = [
        "# Batch Analysis Summary",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "",
        "## Overview",
        f"- Total: {len(results)} files",
        f"- PASS: {sum(1 for r in results if r.get('status') == 'PASS')}",
        f"- WARN: {sum(1 for r in results if r.get('status') == 'WARNING')}",
        f"- FAIL: {sum(1 for r in results if r.get('status') == 'FAIL')}",
        f"- ERR: {sum(1 for r in results if r.get('error'))}",
        "",
        "## Failed Cycles",
        "| File | VIN | Cycle Time | Issue |",
        "|:-----|:----|:-----------|:------|",
    ]

    for r in results:
        if r.get("status") == "FAIL":
            vin = r.get("metrics", {}).get("cycle", {}).get("vin", "N/A")
            time = r.get("metrics", {}).get("cycle", {}).get("total_time_ms", 0)
            alerts = ", ".join(a.get("message", "") for a in r.get("alerts", []))
            filename = Path(r["file"]).name
            lines.append(f"| {filename} | {vin} | {time}ms | {alerts} |")

    return "\n".join(lines)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Batch analyze Eines cycle logs"
    )
    parser.add_argument(
        "directory",
        help="Directory containing log files"
    )
    parser.add_argument(
        "--threshold", "-t",
        type=int,
        default=THRESHOLDS["cycle_time_max"],
        help=f"Cycle time threshold in ms (default: {THRESHOLDS['cycle_time_max']})"
    )
    parser.add_argument(
        "--output", "-o",
        default="cycle_analysis.csv",
        help="Output CSV filename"
    )
    parser.add_argument(
        "--format", "-f",
        choices=["csv", "markdown"],
        default="csv",
        help="Output format"
    )
    parser.add_argument(
        "--workers", "-w",
        type=int,
        default=4,
        help="Number of parallel workers"
    )
    args = parser.parse_args()

    logdir = Path(args.directory)
    if not logdir.exists() or not logdir.is_dir():
        print(f"Error: Directory not found: {logdir}", file=sys.stderr)
        sys.exit(1)

    # Find all log files
    log_files = list(logdir.glob("*.txt"))
    if not log_files:
        print(f"Warning: No .txt files found in {logdir}", file=sys.stderr)

    print(f"Found {len(log_files)} log files in {logdir}")
    print(f"Analyzing with threshold: {args.threshold}ms")
    print()

    # Analyze files in parallel
    results = []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(analyze_single_file, str(f)): f
            for f in log_files
        }
        for i, future in enumerate(as_completed(futures), 1):
            filepath = futures[future]
            try:
                result = future.result()
                results.append(result)
            except Exception as e:
                results.append({
                    "file": str(filepath),
                    "error": str(e),
                    "status": "ERROR",
                })

    # Generate output
    if args.format == "csv":
        generate_csv_summary(results, args.output)
    else:
        print(generate_markdown_summary(results))


if __name__ == "__main__":
    main()
