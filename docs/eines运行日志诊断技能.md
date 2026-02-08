## 视觉检测日志分析技能手册

### 一、日志结构识别

| 关键字段                               | 含义    | 示例                            |
| :--------------------------------- | :---- | :---------------------------- |
| `[Debug]/[Info]/[Warning]/[Error]` | 日志级别  | `[Error] 16032: Disabling...` |
| `16032` 等数字                        | 线程ID  | 用于追踪多线程执行流程                   |
| `Cam 1` ~ `Cam 10`                 | 相机标识  | `camera Cam 7`                |
| `stationid 2`                      | 工位编号  | 多工位系统区分                       |
| `VIN`                              | 车辆识别码 | `78202660900312`              |
| `Color Code`                       | 颜色代码  | `107` / `7T7T`                |
| `partcode` / `Model`               | 车型代码  | `27`                          |

---

### 二、核心流程时间锚点

```
【工件到位】    DCK.Station.PartInPosition.Up
   ↓
【初始化】      TCameraGrab.Initialize / TCameraGrab.SetState: Idle → Initializing
   ↓
【开始采集】    TCameraGrab.SetState: Initialized → Capturing (全部Cam进入True)
   ↓
【帧采集】      TCamera.DoSnapped: frame X (每100帧记录)
   ↓
【采集结束】    TStation.SetEndCaptureTime / DCK.Camera.DoSnapped: acquisition duration
   ↓
【图像处理】    TCameraGrabMantoThread.Mantizer (BlobClearOnline)
   ↓
【处理完成】    DCK.Camera.CameraGrabManto.Build: manto ready / saved
   ↓
【超时警报】    tmRestartTimer: TIMEOUT! (140000 ms)
```

---

### 三、关键性能指标提取

#### 1. 采集阶段指标

| 指标 | 提取关键词 | 计算方式 |
|:---|:---|:---|
| 采集开始时间 | `All cameras grabbing := True` | 最后一个Cam的Capturing时间 |
| 采集结束时间 | `TStation.SetEndCaptureTime` | 各相机分别记录 |
| 采集帧数 | `FrameCount=XXXX` | 日志直接读取 |
| 帧率 | `[40,77 FPS]` | 日志直接读取 |
| 采集时长 | `acquisition duration XXXXX ms` | 日志直接读取 |

#### 2. 处理阶段指标

| 指标 | 提取关键词 | 计算方式 |
|:---|:---|:---|
| 处理开始时间 | `Mantizer: begin camera Cam X` | 匹配线程ID |
| 处理结束时间 | `mantizer finished after XXXXX ms` 或 `manto ready X` | 日志直接读取 |
| 处理帧数 | `Mantizer: break frame XXXX` | 中断时读取 |
| 处理速度 | 总帧数 ÷ 处理时长 | 需计算 |
| 队列堆积 | `[queue XXX pending][binarization XXX pending]` | 日志直接读取 |

---

### 四、问题诊断决策树

```
日志分析
  │
  ├─► 是否存在 [Error] 或 [Warning]？
  │     ├─► TIMEOUT 错误 → 采集/处理时间超标
  │     ├─► break frame → 处理被中断，帧丢失
  │     ├─► canceling → 任务被取消
  │     └─► 记录具体错误内容
  │
  ├─► 采集时间 > 60秒？
  │     ├─► 是 → 检查相机初始化延迟/帧率异常
  │     └─► 否 → 采集正常
  │
  ├─► 处理时间 > 采集时间 × 2？
  │     ├─► 是 → 严重瓶颈，需优化算法
  │     └─► 否 → 处理性能可接受
  │
  ├─► 队列 pending 持续增长？
  │     ├─► 是 → 处理速度 < 采集速度，会溢出
  │     └─► 否 → 实时处理正常
  │
  └─► 各相机完成时间差异 > 5秒？
        ├─► 是 → 负载不均或个别相机异常
        └─► 否 → 同步性良好
```

---

### 五、快速计算模板

```python
# 采集时长计算
采集时长 = 采集结束时间戳 - 采集开始时间戳

# 处理时长计算
处理时长 = Mantizer完成时间戳 - 采集结束时间戳

# 处理帧率
处理FPS = 实际处理帧数 / 处理时长

# 帧丢失率
丢失率 = (应处理帧数 - 实际处理帧数) / 应处理帧数 × 100%

# 全流程周期
总周期 = 处理完成时间戳 - 工件到位时间戳
```

---

### 六、常见异常模式库

| 异常模式 | 日志特征 | 根因 | 优先级 |
|:---|:---|:---|:---:|
| **超时重启** | `TIMEOUT!(140000 ms)` + `RestartDentcheck.bat` | 处理阶段阻塞 | 🔴 P0 |
| **帧处理中断** | `mantizer break frame X` | 强制重启导致 | 🔴 P0 |
| **队列溢出** | `queue XXXX pending` 持续增长 | 处理速度不足 | 🟡 P1 |
| **处理速度衰减** | 前后500帧耗时差异 > 5倍 | 内存泄漏/算法退化 | 🟡 P1 |
| **相机初始化失败** | `Grab = false` 重复出现 | 硬件连接异常 | 🔴 P0 |
| **曝光频繁调整** | `exposure changed` 多次 | 光照不稳定 | 🟢 P2 |
| **自动快门禁用** | `autoshutter...not activated` | 颜色配置缺失 | 🟢 P2 |

---

### 七、分析报告模板

```markdown
## 检测周期分析报告

### 基本信息
- VIN: [提取]
- 颜色代码: [提取]
- 车型: [提取]
- 分析时段: [起始] ~ [结束]

### 时间分解
| 阶段 | 耗时 | 占比 | 评估 |
|:---|:---:|:---:|:---|
| 初始化 | X秒 | X% | [正常/偏慢] |
| 采集 | X秒 | X% | [正常/偏慢] |
| 处理 | X秒 | X% | **[瓶颈/正常]** |
| 总计 | X秒 | 100% | [达标/超时] |

### 关键问题
1. [问题描述] - [证据日志] - [建议措施]

### 相机状态汇总
| 相机 | 采集帧数 | 处理帧数 | 丢失率 | 状态 |
|:---|:---:|:---:|:---:|:---|
| Cam 1 | X | X | X% | ✓/✗ |

### 优化建议
- [优先级1]: [具体措施]
- [优先级2]: [具体措施]
```

---

### 八、工具化建议

**正则表达式提取关键时间：**
```
采集开始: All cameras grabbing := True.*?(\d{2}:\d{2}:\d{2}\.\d{3})
采集结束: TStation.SetEndCaptureTime.*?stationid (\d+).*?(\d{2}:\d{2}:\d{2}\.\d{3})
处理完成: mantizer finished after (\d+) ms|manto ready (\d+)
超时警报: TIMEOUT!\((\d+) ms\)
```

将此技能应用于同类DCK/ESPQI视觉检测系统日志，可快速定位性能瓶颈。