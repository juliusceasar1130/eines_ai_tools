# E7_eines - Eines/DCK/ESPQI 视觉检测系统日志分析工具集

## 项目概述

E7_eines 是一个专为汽车制造领域的视觉检测系统设计的日志分析工具集，主要用于分析：
- **DCK (Dent Check)** - 车身表面缺陷检测
- **ESPQI (External Visual Quality Inspection)** - 外部视觉质量检测

该工具集能够诊断相机启动状态、分析检测周期性能、评估掩膜加载性能，并支持批量日志综合诊断。

---

## 核心功能

### 1. 批量日志诊断 Agent

使用 Task 并行技术，扫描日志目录并调用多个 Skill 进行综合诊断。

**主要特性：**
- 自动识别日志类型（检测日志、启动日志、关闭日志）
- 并行执行多个子 Agent，提高诊断效率
- 生成综合 Markdown 报告

**使用方式：**
```
"分析 Extracted_Logs/ 目录下所有日志并生成综合报告"
```

**详情参见：**[.claude/agents/batch_diagnose_agent.md](.claude/agents/batch_diagnose_agent.md)

---

### 2. 检测周期性能分析 (eines-cycle-analyzer)

用于分析单个检测周期的性能表现，识别瓶颈和异常。

**核心功能：**
- 提取采集时间、处理时间、帧率等 KPI
- 每相机独立分析
- 基于阈值的告警（P0/P1/P2）
- 生成性能报告

**KPI 指标：**

| 指标 | 阈值 | 告警级别 |
|:---|:---|:---:|
| 周期时间 | < 140000 ms | P0 |
| 采集耗时 | < 60000 ms | P1 |
| 队列堆积 | = 0 | P1 |
| 清除延迟 | < 500 ms | P2 |

**命令示例：**
```bash
# 提取周期指标
python .claude/skills/eines-cycle-analyzer/scripts/extract_cycle_metrics.py <logfile.txt>

# 生成性能报告
python .claude/skills/eines-cycle-analyzer/scripts/generate_cycle_report.py <logfile.txt> --format markdown

# 批量分析
python .claude/skills/eines-cycle-analyzer/scripts/batch_analyze.py <logdir/>
```

**详情参见：**[.claude/skills/eines-cycle-analyzer/SKILL.md](.claude/skills/eines-cycle-analyzer/SKILL.md)

---

### 3. 相机启动诊断 (eines-camera-diagnostics)

使用五层验证法诊断相机启动过程中的硬件和软件问题。

**五层验证：**

| 层级 | 检查内容 | 关键指标 |
|:---:|:---|:---|
| L1 | 硬件识别 | PylonEnumerateDevices = 10 |
| L2 | 连接初始化 | InternalOpen: Result True |
| L3 | 采集配置 | snap in 300-700ms, FBuffersHandle = 60 |
| L4 | 图像质量 | snap correct, Black = False |
| L5 | 资源分配 | 内存 > 1000MB/相机 |

**NUMA 绑定策略：**
| 相机 | NUMA 节点 | 十六进制掩码 |
|:---:|:---:|:---:|
| Cam 1,3,5,7,9 | 节点0 | $1,$2,$4,$8,$10 |
| Cam 2,4,6,8,10 | 节点1 | $1000,$2000,$4000,$8000,$10000 |

**命令示例：**
```bash
python .claude/skills/eines-camera-diagnostics/scripts/analyze_camera.py <startup_log.txt>
```

**详情参见：**[.claude/skills/eines-camera-diagnostics/SKILL.md](.claude/skills/eines-camera-diagnostics/SKILL.md)

---

### 4. 掩膜加载评估 (eins-mask-loading-evaluator)

评估掩膜数据文件 (.ebm) 的加载性能，识别性能瓶颈。

**核心指标：**

| 指标 | 正常范围 |
|:---|:---:|
| 加载时间 | < 200 ms |
| 内存增量 | 30-100 MB |
| 分辨率 | 1600×1200 |

**评价等级：**

| 等级 | 条件 |
|:---:|:---|
| ✅ 正常 | 时间 < 200ms 且 内存 < 100MB |
| ⚠️ 警告 | 时间 200-500ms 或 内存 100-200MB |
| ❌ 异常 | 时间 > 500ms 或 内存 > 200MB |

**命令示例：**
```bash
python .claude/skills/eines-mask-loading-evaluator/scripts/analyze_mask.py <restart_log.txt>
python .claude/skills/eines-mask-loading-evaluator/scripts/analyze_mask.py <restart_log.txt> --format markdown
```

**详情参见：**[.claude/skills/eines-mask-loading-evaluator/SKILL.md](.claude/skills/eines-mask-loading-evaluator/SKILL.md)

---

## 快速开始

### 环境要求

- **Python 环境**: `py3.11eines` (Conda 环境)
- **激活方式**: `conda activate py3.11eines`
- Python 3.8+
- Windows/Cygwin 环境

### 目录结构

```
E7_eines/
├── .claude/
│   ├── agents/
│   │   └── batch_diagnose_agent.md    # 批量诊断 Agent
│   ├── skills/
│   │   ├── eins-cycle-analyzer/      # 周期性能分析
│   │   ├── eins-camera-diagnostics/  # 相机启动诊断
│   │   └── eins-mask-loading-evaluator/ # 掩膜加载评估
│   └── settings.local.json
├── docs/                              # 文档
├── Extracted_Logs/                    # 提取的日志文件
├── extract_logs.py                    # 日志提取脚本
└── README.md                          # 本文件
```

### 日志文件识别规则

| 类型 | 格式 | 示例 |
|:---|:---|:---|
| 检测日志 | `HH-MM-SS-XXX_S_VIN.txt` | `00-01-08-532_4_78202680700848.txt` |
| 启动日志 | `*_startup.txt` | `10-13-01-327_startup.txt` |
| 关闭日志 | `*_shutdown.txt` | `10-15-00-123_shutdown.txt` |

---

## 常见工作流

### 工作流 1：单日志快速诊断

```bash
# 从大日志中提取单个车辆记录
# 修改 extract_logs.py 中的 INPUT_FILE 路径
python extract_logs.py

# 分析检测周期性能
python .claude/skills/eines-cycle-analyzer/scripts/generate_cycle_report.py <logfile.txt> --format markdown
```

### 工作流 2：系统启动诊断

```bash
# 分析相机启动状态
python .claude/skills/eines-camera-diagnostics/scripts/analyze_camera.py <startup_log.txt>

# 评估掩膜加载性能
python .claude/skills/eines-mask-loading-evaluator/scripts/analyze_mask.py <startup_log.txt> --format markdown
```

### 工作流 3：批量日志综合诊断

在 Claude Code 中直接输入：

```
分析 Extracted_Logs/ 目录下所有日志并生成综合报告
```

系统将自动完成：
1. 扫描并识别日志类型
2. 并行启动多个 Agent 进行诊断
3. 生成综合报告到 `Extracted_Logs/BATCH_DIAGNOSIS_REPORT.md`

---

## 系统规格

| 参数 | 值 |
|:---|:---|
| 最大相机数量 | 10 台 (Cam 1-10) |
| 工位编号 | stationid 1-10 |
| 日志时间戳格式 | `HH:MM:SS.mmm` |
| 超时阈值 | 140000 ms |
| 标准分辨率 | 1600×1200 |

---

## 相关文档

- [CLAUDE.md](CLAUDE.md) - 详细的项目说明和命令参考
- [docs/eines运行日志诊断技能.md](docs/eines运行日志诊断技能.md) - 运行日志分析手册
- [docs/eines相机启动诊断技能.md](docs/eines相机启动诊断技能.md) - 相机诊断手册
- [docs/掩膜加载评价方案技能.md](docs/掩膜加载评价方案技能.md) - 掩膜评价方案
- [docs/Eines 视觉检测日志分析指南.md](docs/Eines%20视觉检测日志分析指南%20(v1.2).md) - 综合指南

---

## 技术支持

如有问题或建议，请联系项目维护者或提交 Issue。
