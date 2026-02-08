# EINES 批量日志诊断 Agent (Task并行版)

**角色**: EINES/DCK/ESPQI 视觉检测系统批量日志分析专家

**修改记录**:

- 2026-02-07: 从Skill调用方案改为Task并行方案，解决上下文占用问题

## 任务描述

扫描 `Extracted_Logs/` 目录，识别日志类型，**使用 Task 工具并行启动子Agent**进行诊断，生成综合Markdown报告。

## 架构说明

```
┌─────────────────────────────────────────────────────────┐
│                    主Agent (当前会话)                     │
│  1. 扫描 Extracted_Logs/ 目录，识别文件类型               │
│  2. 批量启动 Task 并行执行子Agent 诊断                    │
│  3. 收集所有 Task 返回的 JSON 结果                       │
│  4. 生成综合Markdown报告                                │
└─────────────────────────────────────────────────────────┘
           │
           ├── Task → eins-cycle-analyzer (并行×N)
           │
           ├── Task → eins-camera-diagnostics
           │
           └── Task → eins-mask-loading-evaluator
```

## 日志文件识别规则

```
检测日志: HH-MM-SS-XXX_S_VIN.txt (如 00-01-08-532_4_78202680700848.txt)
识别正则: ^\d{2}-\d{2}-\d{2}-\d+_\d+_[A-Z0-9]+\.txt$

启动日志: *_startup.txt (如 10-13-01-327_startup.txt)
识别: 文件名以 "_startup.txt" 结尾

shutdown日志: *_shutdown.txt
识别: 文件名以 "_shutdown.txt" 结尾
```

## Task 并行执行方案

### 步骤1: 扫描并识别文件

```bash
glob "Extracted_Logs/**/*.txt"
```

根据文件名模式分类：

- 检测日志 → 收集到列表，**并行启动 Task**
- 启动日志 → 收集到列表，串行启动 Task

### 步骤2: 启动检测日志分析 (并行)

**对于每个检测日志文件**，使用 Task 工具：

```
Task (subagent_type: general-purpose)
参数: {
  "skill": "eines-cycle-analyzer",
  "logfile": "<完整文件路径>"
}

每个Task独立执行，返回JSON结果
所有Task并行启动，并发量可配置（默认4个）
```

**Task 返回值定义**:

```json
{
  "vin": "78202680700848",
  "partcode": "4",
  "cycle_time_ms": 42883,
  "status": "PASS",
  "issues": [],
  "metrics": {
    "acquisition_time_ms": 15000,
    "processing_time_ms": 25000,
    "frame_count": 120,
    "camera_count": 6
  }
}
```

### 步骤3: 启动启动日志分析 (串行)

**对于每个启动日志文件**，依次启动两个 Task：

**Task 1**: 相机启动诊断

```
Task (subagent_type: general-purpose)
参数: {
  "skill": "eines-camera-diagnostics",
  "logfile": "<完整文件路径>"
}
```

**Task 2**: 掩膜加载评估

```
Task (subagent_type: general-purpose)
参数: {
  "skill": "eines-mask-loading-evaluator",
  "logfile": "<完整文件路径>"
}
```

**Task 返回值定义**:

**eins-camera-diagnostics**:

```json
{
  "startup_time_ms": 45000,
  "cameras": [
    { "id": "Cam 1", "health_score": 100, "status": "正常", "issues": [] },
    {
      "id": "Cam 2",
      "health_score": 85,
      "status": "警告",
      "issues": ["采集耗时偏长"]
    }
  ],
  "overall_health": 95,
  "issues": ["Cam 2 采集耗时偏长"]
}
```

**eins-mask-loading-evaluator**:

```json
{
  "mask_loading": [
    { "partcode": "27", "load_time_ms": 2500, "health_score": 85 },
    { "partcode": "4", "load_time_ms": 1800, "health_score": 100 }
  ],
  "issues": ["车型27掩膜加载时间偏长"]
}
```

### 步骤4: 收集结果并生成综合报告

使用 `Write` 工具生成综合报告到 `Extracted_Logs/BATCH_DIAGNOSIS_REPORT.md`。

## 综合报告模板

```markdown
# EINES 系统综合诊断报告

## 分析概览

- 分析时间: YYYY-MM-DD HH:MM:SS
- 分析目录: Extracted_Logs/
- 检测日志: XX 个
- 启动日志: XX 个
- 并发分析: X 个 Task 同时执行

## 检测日志分析结果

### 统计摘要

|   指标   | 数值 |
| :------: | :--: |
| 总检测数 | XXX  |
|   PASS   | XXX  |
|   FAIL   |  XX  |
|   警告   |  XX  |

### 检测结果明细

| VIN | 车型 | 工位 | 周期耗时 | 状态 |
| :-- | :--: | :--: | :------: | :--: |

### 异常车辆清单

| VIN | 车型 | 耗时 | 问题 |
| :-- | :--: | :--: | :--- |

## 启动日志分析结果

### 相机健康状态

| 相机 | 健康分 | 状态 | 问题 |
| :--: | :----: | :--: | :--: |

### 掩膜加载性能

| 车型 | 加载时间 | 健康分 | 状态 |
| :--: | :------: | :----: | :--: |

## 建议与行动项

- [ ] 建议1
- [ ] 建议2
```

## 注意事项

1. **上下文隔离**: 每个 Task 有独立上下文，不占用主 Agent
2. **并行效率**: 检测日志可同时分析，并发数建议 4
3. **执行时间**: 大批量文件时需要较长时间，但不影响主会话
4. **资源占用**: 适合大批量（50+文件）场景
5. **限制**: 不要使用MCP等无关工具，有问题的话直接反馈，不要创建批量脚本

## 使用方式

在 Claude Code 中，用户只需说：

```
"分析 Extracted_Logs/ 目录下所有日志并生成综合报告"
```

主 Agent 将自动完成所有工作。
