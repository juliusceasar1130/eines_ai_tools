---
name: eines-cycle-analyzer
description: Analyze Eines/DCK/ESPQI visual inspection system detection cycle performance. Extract acquisition/processing metrics, compare against thresholds, identify bottlenecks, and generate performance reports. Use for cycle time optimization, per-camera analysis, and threshold-based alerting.
---

# Eines Detection Cycle Performance Analyzer

## Quick Reference

### Core Flow Anchors

| Phase | Log Pattern | Key Metrics |
|:------|:------------|:------------|
| **Trigger** | `PartInPosition.Up: stationid X VIN = Y` | Start timestamp, VIN, partcode |
| **Ready** | `All cameras grabbing := True` | Hardware sync latency |
| **Acquisition** | `acquisition duration XXXX ms. FrameCount=XXXX` | Duration, frames, FPS |
| **Processing** | `Mantizer: end camera Cam X ... (XXXX,XX in process)` | Algorithm time, waiting time |
| **Complete** | `Cycle finished in XXXX ms` | Total cycle time |

### Key Performance Indicators

| Metric | Threshold | Alert Level |
|:-------|:----------|:------------|
| Cycle Time | < 140000 ms | P0 if exceeded |
| Acquisition Duration | < 60000 ms | P1 if exceeded |
| Queue Pending | = 0 | P1 if > 0 |
| Mantizer In-Process | Varies by camera | P2 if > avg × 1.5 |
| Clear Delay | < 500 ms | P2 if > 500 ms |

---

## Usage Patterns

**Extract cycle metrics:**
```bash
python scripts/extract_cycle_metrics.py <logfile.txt>
```

**Generate performance report:**
```bash
python scripts/generate_cycle_report.py <logfile.txt> [--format markdown|json]
```

**Batch analyze multiple logs:**
```bash
python scripts/batch_analyze.py <logdir/> --threshold 140000
```

---

## Per-Camera Analysis

Extract per-camera metrics from acquisition/processing end lines:

```
Cam 4: duration=30338ms, frames=1237, FPS=40.77, in_process=1398ms, finished_after=284ms
Cam 1: duration=31260ms, frames=1275, FPS=40.79, in_process=2078ms, finished_after=37ms
```

**Performance comparison:**
- Identify slowest camera by acquisition duration
- Identify most compute-intensive camera by `in_process` time
- Flag cameras with abnormal `finished_after` delay

---

## Threshold-Based Alerts

### P0 - Critical
- `TIMEOUT!(140000 ms)` - Cycle exceeded limit
- `Grab = false` on all cameras - Hardware failure

### P1 - Warning
- `queue XXX pending` > 0 - Processing backlog
- Acquisition duration > 60000ms - Slow capture
- Frame rate < 35 FPS - Potential hardware issue

### P2 - Optimization
- `finished after` > 500ms - Slow clear
- Per-camera duration variance > 10% - Load imbalance
- `in_process` per frame > 2ms - Heavy computation

---

## Report Structure

```markdown
## Cycle Performance Report

### Summary
- **VIN**: XXXXX
- **Partcode**: X
- **Total Cycle**: XXXXX ms (PASS/FAIL)
- **Status**: PASSED all thresholds

### Time Breakdown
| Phase | Duration | Threshold | Status |
|:------|:---------|:----------|:-------|
| Hardware Sync | XX ms | < 5000 ms | PASS |
| Acquisition | XXXXX ms | < 60000 ms | PASS |
| Processing | XXXXX ms | < XXXXX ms | PASS |
| Clear Delay | XX ms | < 500 ms | PASS |

### Per-Camera Performance
| Cam | Frames | Duration | FPS | In-Process | Status |
|:---:|:------:|:--------:|:---:|:----------:|:------:|
| 1   | XXXX   | XXXXX ms | XX.X| XXXX ms    | PASS   |
| ... |        |          |     |            |        |

### Bottleneck Analysis
- Slowest acquisition: **Cam X** (XXXXX ms)
- Highest compute: **Cam Y** (XXXX ms in_process)
- Clear delay peak: **Cam Z** (XXXX ms)
```

---

## Log Pattern Reference

```
Cycle Start:     PartInPosition.Up.*VIN = (\d+)
Cycle End:       Cycle finished in (\d+) ms
Acquisition:    acquisition duration (\d+) ms.*FrameCount=(\d+).*\[([\d,]+) FPS\]
Mantizer End:   Mantizer: end camera Cam (\d+).*\((\d+) images added\).*\((\d+),?\d* in process\)
Queue Status:    \[queue (\d+) pending\]
Finished After: mantizer finished after (\d+) ms
```

---

## Scripts

### extract_cycle_metrics.py
Extract all cycle metrics from a single log file.
- Input: Log file path
- Output: JSON with metrics for all phases and cameras

### generate_cycle_report.py
Generate human-readable performance report.
- Input: Log file path
- Options: `--format markdown|json`
- Output: Formatted report with pass/fail status

### batch_analyze.py
Analyze multiple logs and aggregate results.
- Input: Directory containing log files
- Options: `--threshold`, `--output`
- Output: CSV summary with pass/fail for each cycle

---

## Example Log Sample

```
00:45:49.906 [Debug] DCK.Station.PartInPosition.Up: stationid 2 VIN = 78202680702866
...
00:45:52.437 [Debug] DCK.Camera.DoSnapped: camera Cam 9 acquisition begin
...
00:46:22.775 [Debug] DCK.Camera.DoSnapped: camera Cam 4 acquisition duration 30338 ms. FrameCount=1237 [40,77 FPS]
00:46:23.056 [Debug] TCameraGrabMantoThread.Mantizer: end camera Cam 4 ... (1398,00 in process)
00:46:23.056 [Debug] DCK.Camera.DoSnapped: camera Cam 4 mantizer finished after 284 ms
...
00:46:32.789 [Info] stationid 2 Cycle finished in 42883 ms
```
