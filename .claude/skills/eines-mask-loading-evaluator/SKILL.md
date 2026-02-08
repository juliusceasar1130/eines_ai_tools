---
name: eines-mask-loading-evaluator
description: Analyze Eines/DCK/ESPQI system mask data file (.ebm) loading performance. Diagnose loading time, memory usage, and resolution issues. Use for restart logs, startup diagnostics, and mask loading performance optimization.
---

# Eines 掩膜加载评价技能

## 快速使用

运行分析脚本诊断掩膜加载性能:
```bash
python scripts/analyze_mask.py <log_file>
```

示例:
```bash
python scripts/analyze_mask.py restart.txt
python scripts/analyze_mask.py restart.txt --format markdown
python scripts/analyze_mask.py restart.txt --verbose
```

## 核心评价指标

| 指标 | 正常范围 | 获取方式 | 评价意义 |
|:---|:---:|:---|:---|
| **加载时间** | <200ms | 日志时间戳差 | 文件解析效率 |
| **内存增量** | 30-100MB | 日志MB变化 | 文件大小/复杂度 |
| **分辨率** | 1600×1200 | 日志或推断 | 是否大图像车型 |

## 关键日志模式

### 掩膜加载开始
```
12:54:38.000 [Info] Loading c:\eines\dent check\data\mask\4_tiguan l\cam1.ebm 28129 MB
```

### 掩膜缓存创建（大图像）
```
12:54:41.765 [Info] TByteMapManager.GetNumaIdeal: Creating TByteMapManagerMask(18222x1200) affinity FFFFFFFFFFFFFFFF 29267 MB
```

### 标准分辨率掩膜
```
12:54:22.534 [Info] TByteMapManager.GetNumaIdeal: Creating TByteMapManagerMask(1600x1200) affinity 00000FFF 461 MB
```

## 快速评价流程

### Step 1：提取关键日志

```bash
# 加载开始
grep "Loading.*\.ebm" log.txt

# 加载结束
grep "Load end.*\.ebm" log.txt

# 大图像缓存（如有）
grep "TByteMapManagerMask" log.txt
```

### Step 2：计算单文件指标

```
加载时间 = Load结束时间 - Loading开始时间
内存增量 = Load结束内存 - Loading开始内存
分辨率 = 从TByteMapManagerMask提取（如有）
```

### Step 3：评价定级

| 等级 | 条件 | 行动 |
|:---|:---|:---|
| ✅ 正常 | 时间<200ms 且 内存<100MB | 无 |
| ⚠️ 警告 | 时间200-500ms 或 内存100-200MB | 监控观察 |
| ❌ 异常 | 时间>500ms 或 内存>200MB 或 分辨率>20000 | 优化处理 |

## 异常模式识别

| 模式 | 特征 | 根因 | 解决 |
|:---|:---|:---|:---|
| **大图像型** | 时间>500ms，内存>300MB，宽>20000 | 车身宽，需超宽拼接 | 延迟创建缓存/降分辨率 |
| **延迟启动型** | 开始时间比前序晚>1s | 阻塞/IO等待 | 并行加载/预加载 |
| **空文件型** | 时间≈0，内存≈0 | 文件损坏/缺失 | 恢复备份/检查磁盘 |

## 车型级汇总评价

```
评价公式：
车型健康分 = 100 - (异常文件数×20) - (总耗时-2.5s)×10

等级：
≥80分：优（绿色）
60-80分：良（黄色）
<60分：差（红色，需优化）
```

## 车型与相机映射

| 车型文件夹 | 相机文件 | 特点 |
|:---|:---|:---|
| `4_tiguan l` | cam1-cam10 | 标准分辨率 |
| `5_lounge` | cam1-cam10 | 可能包含大图像 |
| `2_aplussuve` | cam1-cam10 | 标准分辨率 |

## 输出报告示例

### 控制台输出
```
============================================================
EINES 掩膜加载评价报告
============================================================
车型: 4_tiguan l
----------------------------------------
文件                                        时间     内存      分辨率    状态
cam1.ebm                                    515ms   84MB     1600x1200  ⚠️
cam2_master.ebm                             47ms    82MB     1600x1200  ✅
cam3.ebm                                    47ms    82MB     1600x1200  ✅
cam4.ebm                                    47ms    82MB     1600x1200  ✅
cam6.ebm                                    47ms    82MB     1600x1200  ✅
cam7.ebm                                    47ms    82MB     1600x1200  ✅
cam8.ebm                                    47ms    82MB     1600x1200  ✅
cam5.ebm                                    47ms    82MB     1600x1200  ✅
cam9.ebm                                    47ms    82MB     1600x1200  ✅
cam10.ebm                                   47ms    82MB     1600x1200  ✅

============================================================
车型评价: 4_tiguan l
  文件数: 10
  异常数: 1（cam1）
  总耗时: 4.9s
  健康分: 76
  等级: ⚠️ 良
============================================================
```

### JSON 输出格式
```json
{
  "car_model": "4_tiguan l",
  "files": [
    {
      "name": "cam1.ebm",
      "path": "c:\\eines\\dent check\\data\\mask\\4_tiguan l\\cam1.ebm",
      "loading_time_ms": 515,
      "memory_before_mb": 28129,
      "memory_after_mb": 28213,
      "memory_delta_mb": 84,
      "resolution": "1600x1200",
      "status": "warning",
      "threshold_exceeded": {
        "time": true,
        "memory": false
      }
    }
  ],
  "summary": {
    "total_files": 10,
    "normal": 9,
    "warning": 1,
    "error": 0,
    "total_time_ms": 4937,
    "health_score": 76,
    "grade": "良"
  }
}
```

## 复用检查清单

```
□ 单文件检查
  □ 时间 < 200ms？
  □ 内存 < 100MB？
  □ 分辨率正常？

□ 车型检查
  □ 文件数 = 10（或已知缺失）？
  □ 无异常文件？
  □ 总耗时 < 3s？

□ 异常处理
  □ 大图像 → 延迟创建缓存
  □ 延迟启动 → 并行加载
  □ 空文件 → 恢复备份
```

## 一句话总结

> **掩膜评价 = 时间+内存+分辨率三指标，<200ms/<100MB/1600×1200为正常，超阈值则按大图像/延迟/空文件三模式处理。**
