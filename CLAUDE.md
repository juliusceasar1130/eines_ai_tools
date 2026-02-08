# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

这是 Eines/DCK/ESPQI 视觉检测系统的日志分析工具集，用于分析汽车制造领域的视觉检测日志（车身表面缺陷检测 DCK、视觉质量检测 ESPQI）。

## Environment

- **Python 环境**: `py3.11eines` (Conda 环境)
- **激活方式**: `conda activate py3.11eines`

## Common Commands

```bash
# 从大日志中提取每辆车的独立检测记录 (需修改 extract_logs.py 中的 INPUT_FILE 路径)
python extract_logs.py

# 周期性能分析 (位于 .claude/skills/eines-cycle-analyzer/scripts/)
PYTHONIOENCODING=utf-8 python .claude/skills/eines-cycle-analyzer/scripts/extract_cycle_metrics.py <logfile.txt>
PYTHONIOENCODING=utf-8 python .claude/skills/eines-cycle-analyzer/scripts/generate_cycle_report.py <logfile.txt> [--format markdown|json]

# 相机启动诊断 (位于 .claude/skills/eines-camera-diagnostics/scripts/)
PYTHONIOENCODING=utf-8 python .claude/skills/eines-camera-diagnostics/scripts/analyze_camera.py <startup_log.txt>

# 掩膜加载评估 (位于 .claude/skills/eines-mask-loading-evaluator/scripts/)
PYTHONIOENCODING=utf-8 python .claude/skills/eines-mask-loading-evaluator/scripts/analyze_mask.py <restart_log.txt>
```

## 批量日志诊断 (Task并行)

扫描 `Extracted_Logs/` 目录，识别日志类型，调用子 Agent 并行诊断，生成综合报告。

```bash
# 只需对 Claude Code 说：
"分析 Extracted_Logs/ 目录下所有日志并生成综合报告"
```

**识别规则**:
- 检测日志: `HH-MM-SS-XXX_S_VIN.txt`
- 启动日志: `*_startup.txt`
- 关闭日志: `*_shutdown.txt`

**输出**: `Extracted_Logs/BATCH_DIAGNOSIS_REPORT.md`

详细流程: 参见 `.claude/agents/batch_diagnose_agent.md`

## Architecture

### 核心日志分析流程
```
原始日志 → extract_logs.py (按VIN提取车辆记录) → Skill/脚本分析 → 生成报告
                                              ↓
                    ┌─────────────────────────┼─────────────────────────┐
                    ↓                         ↓                         ↓
           eins-cycle-analyzer    eins-camera-diagnostics    eins-mask-loading-evaluator
           (检测周期性能)           (相机启动诊断)               (掩膜加载评估)
```

### Claude Skills

| Skill | 功能 | 输入日志 |
|:---|:---|:---|
| `eines-cycle-analyzer` | 周期性能分析、瓶颈识别、阈值告警 | 检测日志 (VIN-based) |
| `eines-camera-diagnostics` | 相机健康度诊断、五层验证法 | 启动日志 (startup) |
| `eines-mask-loading-evaluator` | 掩膜加载时间、内存评估 | 重启/启动日志 |

### Claude Agents (核心批量诊断)

`.claude/agents/` 目录包含 Task 并行化 Agent，实现大规模日志批量分析：

| Agent | 功能 |
|:---|:---|
| `batch_diagnose_agent.md` | **核心功能** - 扫描 Extracted_Logs/，使用 Task 并行启动子 Agent（eines-cycle-analyzer、eines-camera-diagnostics、eines-mask-loading-evaluator），生成综合诊断报告 |

### 关键日志标识符
| 标识 | 含义 | 示例 |
|:---|:---|:---|
| `Cam X` | 相机编号 (1-10) | `Cam 7` |
| `stationid X` | 工位编号 | `stationid 2` |
| `VIN` | 车辆识别码 | `78202660900312` |
| `partcode` | 车型代码 | `27` |

### 日志级别
```
[Debug]    - 详细调试信息
[Info]     - 常规运行信息
[Warning]  - 异常警告
[Error]    - 错误（需立即处理）
```

### 核心流程锚点
```
工件到位 → 相机初始化 → 开始采集 → 帧采集 → 采集结束 → 图像处理 → 处理完成
   ↓           ↓            ↓          ↓          ↓           ↓          ↓
DCK.Station   TCameraGrab    All cameras   Frame X   TStation    Mantizer   manto ready
.PartInPos    Initialize    grabbing=True            SetEndCaptureTime
```

### 异常模式优先级
| 优先级 | 模式 | 根因 |
|:---:|:---|:---|
| 🔴 P0 | 超时重启 `TIMEOUT!(140000 ms)` | 处理阻塞 |
| 🔴 P0 | 帧中断 `mantizer break frame X` | 强制重启 |
| 🔴 P0 | 相机初始化失败 `Grab = false` | 硬件异常 |
| 🟡 P1 | 队列溢出 `queue XXXX pending` ↑ | 处理速度不足 |
| 🟡 P1 | 速度衰减（前后500帧耗时差 >5倍） | 内存泄漏 |

## Diagnostic Reference Files

- `docs/eines相机启动诊断技能.md` - 相机启动诊断手册（五层验证法）
- `docs/eines运行日志诊断技能.md` - 运行日志分析手册（决策树、异常模式库）
- `.claude/skills/eines-cycle-analyzer/references/patterns.md` - 周期分析正则模式库
- `.claude/skills/eines-camera-diagnostics/references/log_patterns.md` - 相机诊断日志模式

## Key Python Scripts

| 文件 | 功能 |
|:---|:---|
| `extract_logs.py` | 从大日志中按 VIN 提取独立车辆记录（修改 INPUT_FILE 指向源日志）|
| `.claude/skills/eines-cycle-analyzer/scripts/extract_cycle_metrics.py` | 提取采集时间、帧率、错误等 KPI |
| `.claude/skills/eines-cycle-analyzer/scripts/generate_cycle_report.py` | 生成周期性能 Markdown/JSON 报告 |
| `.claude/skills/eines-cycle-analyzer/scripts/batch_analyze.py` | 批量分析多个日志文件 |
| `.claude/skills/eines-camera-diagnostics/scripts/analyze_camera.py` | 相机启动诊断分析 |
| `.claude/skills/eines-mask-loading-evaluator/scripts/analyze_mask.py` | 掩膜加载性能分析 |

## System Specifications

- **相机**: 最多 10 台 (Cam 1-10)
- **工位**: 支持多工位系统 (stationid 1-10)
- **日志格式**: 时间戳 `HH:MM:SS.mmm`，含线程 ID 和日志级别
- **超时阈值**: 140000ms
