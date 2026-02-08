#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Eines Detection Cycle Metrics Extractor
Extract performance metrics from Eines/DCK/ESPQI visual inspection logs.

Usage:
    python extract_cycle_metrics.py <logfile.txt>

Output:
    JSON object containing all cycle metrics
"""

import re
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any


# Threshold constants
THRESHOLDS = {
    "cycle_time_max": 140000,       # 140 seconds - hard limit
    "acquisition_max": 60000,        # 60 seconds
    "queue_pending_max": 0,          # Must be 0 for real-time
    "clear_delay_max": 500,          # 500 ms
    "fps_min": 35.0,                # Minimum expected FPS
}


# Log patterns
PATTERNS = {
    "cycle_start": re.compile(
        r"(\d{2}:\d{2}:\d{2}\.\d{3}).*?PartInPosition\.Up:.*?stationid (\d+).*?VIN = (\d+)"
    ),
    "cycle_end": re.compile(
        r"(\d{2}:\d{2}:\d{2}\.\d{3}).*?Cycle finished in (\d+) ms"
    ),
    "partcode": re.compile(
        r"PartCode (\d+)|partcode (\d+)"
    ),
    "acquisition": re.compile(
        r"acquisition duration (\d+) ms.*?FrameCount=(\d+).*?\[([\d,]+) FPS\]"
    ),
    "acquisition_cam": re.compile(
        r"camera Cam (\d+).*?acquisition duration (\d+) ms.*?FrameCount=(\d+).*?\[([\d,]+) FPS\]"
    ),
    "mantizer_end": re.compile(
        r"Mantizer: end camera Cam (\d+).*?\((\d+) images added\).*?\((\d+),?\d* in process\)"
    ),
    "mantizer_waiting": re.compile(
        r"Mantizer: end camera Cam (\d+).*?\((\d+) ms waiting\)"
    ),
    "finished_after": re.compile(
        r"mantizer finished after (\d+) ms"
    ),
    "queue_pending": re.compile(
        r"\[queue (\d+) pending\]"
    ),
    "timeout": re.compile(
        r"TIMEOUT!\((\d+) ms\)"
    ),
}


def parse_timestamp(ts_str: str) -> datetime:
    """Parse timestamp string to datetime."""
    return datetime.strptime(ts_str, "%H:%M:%S.%f")


def extract_timestamp(line: str) -> Optional[str]:
    """Extract timestamp from log line."""
    match = re.match(r"(\d{2}:\d{2}:\d{2}\.\d{3})", line)
    return match.group(1) if match else None


def analyze_log_file(filepath: str) -> Dict[str, Any]:
    """
    Analyze a single log file and extract all cycle metrics.

    Args:
        filepath: Path to the log file

    Returns:
        Dictionary containing all extracted metrics
    """
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()

    result = {
        "file": filepath,
        "metrics": {
            "cycle": {},
            "acquisition": {},
            "processing": {},
            "cameras": {},
        },
        "alerts": [],
        "status": "UNKNOWN",
    }

    # Initialize per-camera data
    for cam_id in range(1, 11):
        result["metrics"]["cameras"][f"Cam {cam_id}"] = {
            "frames": 0,
            "acquisition_duration": 0,
            "fps": 0.0,
            "in_process": 0,
            "waiting": 0,
            "finished_after": 0,
        }

    # Parse all lines
    for line in lines:
        # Cycle start
        match = PATTERNS["cycle_start"].search(line)
        if match:
            ts_str = match.group(1)
            result["metrics"]["cycle"]["start_time"] = ts_str
            result["metrics"]["cycle"]["stationid"] = int(match.group(2))
            result["metrics"]["cycle"]["vin"] = match.group(3)

        # Partcode
        match = PATTERNS["partcode"].search(line)
        if match:
            result["metrics"]["cycle"]["partcode"] = int(match.group(1) or match.group(2))

        # Cycle end
        match = PATTERNS["cycle_end"].search(line)
        if match:
            ts_str = match.group(1)
            cycle_time = int(match.group(2))
            result["metrics"]["cycle"]["end_time"] = ts_str
            result["metrics"]["cycle"]["total_time_ms"] = cycle_time

        # Acquisition with camera
        match = PATTERNS["acquisition_cam"].search(line)
        if match:
            cam_id = int(match.group(1))
            duration = int(match.group(2))
            frames = int(match.group(3))
            fps = float(match.group(4).replace(',', '.'))

            cam_key = f"Cam {cam_id}"
            if cam_key in result["metrics"]["cameras"]:
                result["metrics"]["cameras"][cam_key]["frames"] = frames
                result["metrics"]["cameras"][cam_key]["acquisition_duration"] = duration
                result["metrics"]["cameras"][cam_key]["fps"] = fps

        # Mantizer end
        match = PATTERNS["mantizer_end"].search(line)
        if match:
            cam_id = int(match.group(1))
            images = int(match.group(2))
            in_process = int(match.group(3))

            cam_key = f"Cam {cam_id}"
            if cam_key in result["metrics"]["cameras"]:
                result["metrics"]["cameras"][cam_key]["images_added"] = images
                result["metrics"]["cameras"][cam_key]["in_process"] = in_process

        # Mantizer waiting
        match = PATTERNS["mantizer_waiting"].search(line)
        if match:
            cam_id = int(match.group(1))
            waiting = int(match.group(2))
            cam_key = f"Cam {cam_id}"
            if cam_key in result["metrics"]["cameras"]:
                result["metrics"]["cameras"][cam_key]["waiting"] = waiting

        # Finished after
        match = PATTERNS["finished_after"].search(line)
        if match:
            delay = int(match.group(1))
            # Find which camera this belongs to by looking backwards
            # For simplicity, track max delay
            result["metrics"]["processing"]["max_finished_after"] = max(
                result["metrics"]["processing"].get("max_finished_after", 0),
                delay
            )

        # Queue pending
        match = PATTERNS["queue_pending"].search(line)
        if match:
            pending = int(match.group(1))
            result["metrics"]["processing"]["max_queue_pending"] = max(
                result["metrics"]["processing"].get("max_queue_pending", 0),
                pending
            )

        # Timeout
        match = PATTERNS["timeout"].search(line)
        if match:
            timeout_ms = int(match.group(1))
            result["alerts"].append({
                "level": "P0",
                "type": "TIMEOUT",
                "message": f"Cycle timeout: {timeout_ms} ms",
            })

    # Calculate aggregate metrics
    cameras = result["metrics"]["cameras"]

    # Find max acquisition duration
    durations = [c["acquisition_duration"] for c in cameras.values() if c["acquisition_duration"] > 0]
    if durations:
        result["metrics"]["acquisition"]["max_duration_ms"] = max(durations)
        result["metrics"]["acquisition"]["min_fps"] = min(
            c["fps"] for c in cameras.values() if c["fps"] > 0
        )

    # Calculate in-process per frame
    for cam_id, data in cameras.items():
        if data["frames"] > 0 and data["in_process"] > 0:
            data["in_process_per_frame"] = round(data["in_process"] / data["frames"], 3)

    # Determine status
    cycle_time = result["metrics"]["cycle"].get("total_time_ms", 0)
    alerts = result.get("alerts", [])

    # If no cycle end found but has timeout alert, mark as FAIL
    if cycle_time == 0:
        if any(a["level"] == "P0" for a in alerts):
            result["status"] = "FAIL"
        elif alerts:
            result["status"] = "WARNING"
        else:
            result["status"] = "UNKNOWN"
    else:
        if cycle_time > THRESHOLDS["cycle_time_max"]:
            result["status"] = "FAIL"
        elif any(a["level"] == "P0" for a in alerts):
            result["status"] = "FAIL"
        elif any(a["level"] == "P1" for a in alerts):
            result["status"] = "WARNING"
        else:
            result["status"] = "PASS"

    return result


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: python extract_cycle_metrics.py <logfile.txt>", file=sys.stderr)
        sys.exit(1)

    filepath = sys.argv[1]
    if not Path(filepath).exists():
        print(f"Error: File not found: {filepath}", file=sys.stderr)
        sys.exit(1)

    result = analyze_log_file(filepath)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
