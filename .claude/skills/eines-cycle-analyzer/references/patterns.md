# Eines Cycle Analysis - Log Patterns Reference

## Core Patterns

### Cycle Start (Trigger)
```regex
(\d{2}:\d{2}:\d{2}\.\d{3}).*?PartInPosition\.Up:.*?stationid (\d+).*?VIN = (\d+)
```

**Groups:**
1. Timestamp
2. Station ID
3. VIN

**Example:**
```
00:45:49.906 [Debug] DCK.Station.PartInPosition.Up: stationid 2 VIN = 78202680702866
```

### Cycle End
```regex
(\d{2}:\d{2}:\d{2}\.\d{3}).*?Cycle finished in (\d+) ms
```

**Groups:**
1. Timestamp
2. Total cycle time (ms)

**Example:**
```
00:46:32.789 [Info] stationid 2 Cycle finished in 42883 ms
```

---

## Acquisition Patterns

### Acquisition with Camera
```regex
camera Cam (\d+).*?acquisition duration (\d+) ms.*?FrameCount=(\d+).*?\[([\d,]+) FPS\]
```

**Groups:**
1. Camera number
2. Duration (ms)
3. Frame count
4. FPS (with comma decimal)

**Example:**
```
00:46:22.775 [Debug] DCK.Camera.DoSnapped: camera Cam 4 acquisition duration 30338 ms. FrameCount=1237 [40,77 FPS]
```

### Frame Rate Range
```regex
\[([\d,]+) FPS\]
```

---

## Processing Patterns

### Mantizer End
```regex
TCameraGrabMantoThread\.Mantizer: end camera Cam (\d+).*?\((\d+) images added\).*?\((\d+),?\d* in process\)
```

**Groups:**
1. Camera number
2. Images processed
3. In-process time (ms)

**Example:**
```
00:46:23.056 [Debug] TCameraGrabMantoThread.Mantizer: end camera Cam 4 mantizer thread 102432(999 images added)(68 ms waiting) (1398,00 in process)(891 whiteblobsoutside)
```

### Waiting Time
```regex
Mantizer: end camera Cam (\d+).*?\((\d+) ms waiting\)
```

### Finished After (Clear Delay)
```regex
mantizer finished after (\d+) ms
```

**Example:**
```
00:46:23.056 [Debug] DCK.Camera.DoSnapped: camera Cam 4 mantizer finished after 284 ms
```

---

## Queue and Status Patterns

### Queue Pending
```regex
\[queue (\d+) pending\]
```

### Binarization Pending
```regex
\[binarization (\d+) pending\]
```

### Complete Status Line
```regex
acquisition duration (\d+) ms.*FrameCount=(\d+) \[([\d,]+) FPS\].*\[queue (\d+) pending\]\[binarization (\d+) pending\]
```

---

## Alert Patterns

### Timeout
```regex
TIMEOUT!\((\d+) ms\)
```

**Example:**
```
12:52:57.649 [Error] TfdentcheckMain.tmRestartTimer: Station LEFT SIDE SCANNING TIMEOUT!(140000 ms) serial 78202660900312
```

### Grab Failure
```regex
Grab = false
```

### Initialization Begin
```regex
Cam (\d+) begin initialization
```

---

## Log Format Specification

### Standard Log Line Format
```
HH:MM:SS.mmm [Level] TID: Message
```

| Field | Format | Example |
|:------|:-------|:--------|
| Timestamp | `HH:MM:SS.mmm` | `00:45:49.750` |
| Level | `[Debug]`, `[Info]`, `[Warning]`, `[Error]` | `[Debug]` |
| TID | Thread ID number | `66424` |
| Message | Log content | `DCK.Station.PartInPosition...` |

### Decimal Format
- European format uses **comma** for decimals: `40,77 FPS`, `1398,00 in process`
- Must handle both comma and dot for parsing

---

## Sample Extraction Results

### Normal Cycle (PASS)
| Metric | Value | Threshold | Status |
|:-------|:------|:----------|:-------|
| Cycle Time | 42883 ms | < 140000 ms | PASS |
| Acquisition (max) | 36899 ms | < 60000 ms | PASS |
| FPS (min) | 40.77 | > 35 | PASS |
| Queue Pending | 0 | = 0 | PASS |
| Clear Delay (max) | 284 ms | < 500 ms | PASS |

### Timeout Cycle (FAIL)
| Metric | Value | Threshold | Status |
|:-------|:------|:----------|:-------|
| Cycle Time | 140000+ ms | < 140000 ms | FAIL |
| Alerts | TIMEOUT | - | P0 |

---

## Quick Reference Tables

### Threshold Summary
| Metric | Threshold | Level |
|:-------|:----------|:------|
| Cycle Time | 140000 ms | P0 |
| Acquisition Duration | 60000 ms | P1 |
| Queue Pending | 0 | P1 |
| Clear Delay | 500 ms | P2 |
| Min FPS | 35.0 | P2 |

### Camera Metrics to Extract
| Metric | Source Pattern | Unit |
|:-------|:--------------|:-----|
| Frames | `FrameCount=XXXX` | count |
| Duration | `acquisition duration XXXX ms` | ms |
| FPS | `[XX,XX FPS]` | frames/s |
| In-Process | `(XXXX,XX in process)` | ms |
| Clear Delay | `finished after XXXX ms` | ms |
