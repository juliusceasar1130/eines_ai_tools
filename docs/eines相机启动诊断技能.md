我将根据日志中相机启动和工作机制，总结一套完整的相机运行正常诊断技能，便于后续复用。

---

## 一、诊断技能总览

```
┌─────────────────────────────────────────────────────────────┐
│              相机运行正常诊断技能手册                          │
├─────────────────────────────────────────────────────────────┤
│  技能1: 五层验证法（硬件→连接→采集→质量→资源）                 │
│  技能2: 关键日志定位术                                         │
│  技能3: 时间窗口分析法                                         │
│  技能4: 内存增长验证法                                         │
│  技能5: 批量健康检查脚本                                        │
└─────────────────────────────────────────────────────────────┘
```

---

## 二、技能1：五层验证法

### Layer 1 - 硬件识别层（Pylon设备层）

| 检查项 | 正常标志 | 异常标志 | 诊断动作 |
|:---|:---|:---|:---|
| 设备枚举 | `PylonEnumerateDevices 10` | 数字<10或0 | 检查网线/电源/交换机 |
| 设备信息获取 | `PylonGetDeviceInfo [序列号]` | 无此日志 | 检查相机固件 |
| 设备句柄创建 | `device 0 newdevice [正整数]` | `newdevice 0` | 检查IP冲突/驱动 |

**关键正则**：
```regex
PylonEnumerateDevices\s+(\d+)
device\s+0\s+newdevice\s+(\d+)
```

---

### Layer 2 - 连接初始化层（软件对象层）

| 检查项 | 正常标志 | 异常标志 | 诊断动作 |
|:---|:---|:---|:---|
| 内部打开结果 | `TCamera.InternalOpen: Result True` | `Result False` | 检查配置XML |
| NUMA亲和绑定 | `affined to \$[0-9a-fA-F]+` | 无绑定或绑定失败 | 检查CPU拓扑 |
| 数据集加载 | `dataset loaded` | 加载超时 | 检查磁盘/权限 |

**NUMA绑定验证**：
```
Cam 1,3,5,7,9  →  affined to $1,$2,$4,$8,$10      (节点0)
Cam 2,4,6,8,10 →  affined to $1000,$2000,$4000,$8000,$10000 (节点1)
```

---

### Layer 3 - 采集功能层（数据流层）

| 检查项 | 正常标志 | 异常标志 | 诊断动作 |
|:---|:---|:---|:---|
| 缓冲区创建 | `FBuffersHandle length = 60` | `length = 0` | 检查内存不足 |
| 采集启动 | `AcquisitionStart` 无错误 | 报错/超时 | 检查采集卡/驱动 |
| 采集耗时 | `snap in [300-700] ms` | `snap in 0 ms`或>2000ms | 检查曝光/传输 |
| 线程状态 | `FStopped = True` 正常结束 | 线程卡死 | 检查死锁/阻塞 |

**采集耗时分级**：
| 耗时范围 | 状态 | 说明 |
|:---|:---:|:---|
| <300ms | ⚠️ 偏快 | 可能曝光不足或缓存命中 |
| 300-700ms | ✅ 正常 | 标准测试采集时间 |
| 700-1500ms | ⚠️ 偏慢 | 网络拥堵或CPU负载高 |
| >1500ms | ❌ 异常 | 严重性能问题或硬件故障 |

---

### Layer 4 - 图像质量层（内容验证层）

| 检查项 | 正常标志 | 异常标志 | 诊断动作 |
|:---|:---|:---|:---|
| 分辨率验证 | `snap received(1600x1200)` | `(0x0)`或分辨率不符 | 检查相机配置 |
| 黑图检测 | `Black = False` | `Black = True` | 检查镜头盖/光源 |
| 质量确认 | `snap correct` | `snap failed`或缺失 | 检查传感器/传输 |
| 内存占用 | 显示具体MB数 | 内存为0或异常小 | 检查内存分配 |

**图像质量分级**：
```
✅ 优秀: Black = False + snap correct + 内存>1000MB
⚠️ 警告: Black = False + 无snap correct（可能验证跳过）
❌ 故障: Black = True（全黑图）或分辨率异常
```

---

### Layer 5 - 资源管理层（系统层）

| 检查项 | 正常标志 | 异常标志 | 诊断动作 |
|:---|:---|:---|:---|
| 线程停止顺序 | `After Stop` → `After nil` | 顺序错乱或缺失 | 检查资源泄漏 |
| 硬件释放 | `SetGrabHardware Value -1` | 未释放或报错 | 检查句柄泄漏 |
| 最终加载 | `loaded camera Cam X [内存]MB` | 无此日志或内存<500MB | 检查初始化失败 |
| 内存连续性 | 内存持续增长无回落 | 内存骤降或波动 | 检查内存管理器 |

---

## 三、技能2：关键日志定位术

### 快速定位模板

```bash
# 1. 提取相机全流程（以Cam 1为例）
grep -E "(Cam 1|uid:2_CAM1)" log.txt | grep -E "(newdevice|InternalOpen|AcquisitionStart|snap received|Black|snap correct|loaded camera)"

# 2. 提取所有相机关键节点
grep -E "(PylonEnumerateDevices|newdevice|snap correct|loaded camera)" log.txt

# 3. 提取异常信号
grep -E "(False|failed|error|Black = True|timeout|0x0)" log.txt
```

### 关键日志速查表

| 优先级 | 日志关键词 | 含义 | 正常值 |
|:---|:---|:---|:---|
| P0 | `PylonEnumerateDevices` | 发现相机数量 | =10 |
| P0 | `newdevice [数字]` | 设备句柄 | >0 |
| P0 | `snap correct` | 图像验证通过 | 存在 |
| P1 | `Black = False` | 非黑图 | 存在 |
| P1 | `loaded camera` | 加载完成 | 内存>1000MB |
| P2 | `affined to` | NUMA绑定 | 符合分配策略 |
| P2 | `snap in [数字]` | 采集耗时 | 300-700ms |

---

## 四、技能3：时间窗口分析法

### 单相机时间窗口（正常范围）

```
时间轴（Cam 1正常示例）：
0ms      Connecting Camera
  ↓ ~265ms
265ms    PylonEnumerateDevices → PylonGetDeviceInfo
  ↓ ~109ms
374ms    device 0 newdevice 1 (硬件就绪)
  ↓ ~47ms
421ms    InternalOpen: Result True (软件就绪)
  ↓ ~31ms
452ms    affined to $1 (NUMA绑定)
  ↓ ~31ms
483ms    dataset loaded (数据就绪)
  ↓ ~344ms
827ms    AcquisitionStart (开始采集)
  ↓ ~410ms
1237ms   snap received + snap correct (采集完成)
  ↓ ~63ms
1300ms   loaded camera Cam 1 (加载完成)

总耗时: ~1.3秒/相机
```

### 时间异常诊断

| 阶段 | 正常耗时 | 异常耗时 | 可能原因 |
|:---|:---|:---|:---|
| 硬件枚举 | <300ms | >1000ms | 网络延迟/设备响应慢 |
| 设备打开 | <200ms | >500ms | IP冲突/固件问题 |
| NUMA绑定 | <50ms | >200ms | CPU拓扑复杂/内存不足 |
| 数据集加载 | <500ms | >2000ms | 磁盘IO瓶颈/文件损坏 |
| 采集测试 | 300-700ms | <100ms | 缓存假数据/曝光失败 |
| 采集测试 | 300-700ms | >2000ms | 网络丢包/相机响应慢 |
| 资源释放 | <100ms | >500ms | 句柄泄漏/线程死锁 |

---

## 五、技能4：内存增长验证法

### 单相机内存增长模型

```
Cam 1 内存增长分析：
起始: 420 MB
  ↓ +~15 MB (基础对象)
435 MB  (affined to $1)
  ↓ +~26 MB (旋转/AOI设置)
461 MB  (AoiEnabled)
  ↓ +~6 MB (数据集结构)
467 MB  (dataset loaded affined)
  ↓ +~65 MB (曝光参数/缓存)
532 MB  (snap in准备)
  ↓ +~1546 MB (测试采集+大缓存)
2078 MB (snap correct)
  ↓ +~269 MB (最终结构)
2347 MB (loaded camera)

关键增量:
- 测试采集缓冲: ~550 MB (60帧×1600×1200×4字节)
- 处理缓存预留: ~1000 MB (预分配)
- 总计: ~1927 MB/相机
```

### 内存异常诊断

| 内存特征 | 状态 | 诊断 |
|:---|:---:|:---|
| 增长<500MB | ❌ 异常 | 测试采集未执行或缓冲不足 |
| 增长500-1500MB | ⚠️ 警告 | 可能缓存配置偏小 |
| 增长1500-2500MB | ✅ 正常 | 标准配置 |
| 增长>3000MB | ⚠️ 警告 | 可能存在内存泄漏或重复分配 |
| 内存波动大 | ❌ 异常 | 垃圾回收或分配器问题 |

---

## 六、技能5：批量健康检查脚本

### Python诊断脚本模板

```python
#!/usr/bin/env python3
"""
相机健康检查脚本 - 基于EINES日志分析
"""

import re
import sys
from dataclasses import dataclass
from typing import List, Dict, Optional

@dataclass
class CameraStatus:
    cam_id: int
    hardware_ok: bool = False
    connected: bool = False
    image_received: bool = False
    black_image: Optional[bool] = None  # True=黑图, False=正常, None=未知
    snap_correct: bool = False
    memory_mb: int = 0
    snap_time_ms: int = 0
    errors: List[str] = None
    
    def __post_init__(self):
        if self.errors is None:
            self.errors = []
    
    @property
    def is_healthy(self) -> bool:
        return all([
            self.hardware_ok,
            self.connected,
            self.image_received,
            self.black_image is False,
            self.snap_correct,
            self.memory_mb > 1000,
            len(self.errors) == 0
        ])
    
    def health_score(self) -> int:
        """健康评分 0-100"""
        score = 0
        if self.hardware_ok: score += 20
        if self.connected: score += 20
        if self.image_received: score += 20
        if self.black_image is False: score += 20
        if self.snap_correct: score += 20
        return score


class CameraLogAnalyzer:
    def __init__(self, log_content: str):
        self.log = log_content
        self.cameras: Dict[int, CameraStatus] = {}
        
    def analyze(self) -> Dict[int, CameraStatus]:
        """分析所有相机状态"""
        for cam_id in range(1, 11):
            self.cameras[cam_id] = self._analyze_camera(cam_id)
        return self.cameras
    
    def _analyze_camera(self, cam_id: int) -> CameraStatus:
        """分析单个相机"""
        status = CameraStatus(cam_id=cam_id)
        uid = f"uid:2_CAM{cam_id}_"
        
        # 1. 硬件识别层
        if re.search(f"{uid}.*newdevice\\s+(\\d+)", self.log):
            match = re.search(f"{uid}.*newdevice\\s+(\\d+)", self.log)
            device_id = int(match.group(1))
            status.hardware_ok = device_id > 0
        
        # 2. 连接初始化层
        pattern = f"TCamera\\.InternalOpen:.*{uid}.*Result\\s+(\\w+)"
        if re.search(pattern, self.log):
            match = re.search(pattern, self.log)
            status.connected = match.group(1) == "True"
        
        # 3. 采集功能层
        pattern = f"camera Cam {cam_id}.*snap received\\((\\d+)x(\\d+)\\)"
        if re.search(pattern, self.log):
            status.image_received = True
        
        # 4. 图像质量层
        pattern = f"camera Cam {cam_id}.*Black\\s+=\\s+(\\w+)"
        if re.search(pattern, self.log):
            match = re.search(pattern, self.log)
            status.black_image = match.group(1) == "True"
        
        pattern = f"camera Cam {cam_id}.*snap correct"
        status.snap_correct = bool(re.search(pattern, self.log))
        
        # 5. 资源管理层
        pattern = f"loaded camera Cam {cam_id}\\s+(\\d+)\\s*MB"
        if re.search(pattern, self.log):
            match = re.search(pattern, self.log)
            status.memory_mb = int(match.group(1))
        
        # 采集耗时
        pattern = f"camera Cam {cam_id}.*snap in (\\d+) ms"
        if re.search(pattern, self.log):
            match = re.search(pattern, self.log)
            status.snap_time_ms = int(match.group(1))
            # 耗时异常检测
            if status.snap_time_ms < 200:
                status.errors.append(f"采集过快:{status.snap_time_ms}ms")
            elif status.snap_time_ms > 1500:
                status.errors.append(f"采集过慢:{status.snap_time_ms}ms")
        
        # 内存异常检测
        if status.memory_mb > 0 and status.memory_mb < 1000:
            status.errors.append(f"内存不足:{status.memory_mb}MB")
        
        return status
    
    def generate_report(self) -> str:
        """生成诊断报告"""
        lines = ["=" * 60, "相机健康检查报告", "=" * 60]
        
        healthy_count = 0
        for cam_id in range(1, 11):
            cam = self.cameras[cam_id]
            status_icon = "✅" if cam.is_healthy else "❌"
            if not cam.is_healthy and cam.health_score() >= 60:
                status_icon = "⚠️"
            
            lines.append(f"\n{status_icon} Cam {cam_id} (健康度:{cam.health_score()}/100)")
            lines.append(f"   硬件识别: {'✓' if cam.hardware_ok else '✗'}")
            lines.append(f"   连接初始化: {'✓' if cam.connected else '✗'}")
            lines.append(f"   图像接收: {'✓' if cam.image_received else '✗'}")
            lines.append(f"   图像质量: {'✓正常' if cam.black_image is False else '✗黑图' if cam.black_image else '?未知'}")
            lines.append(f"   验证通过: {'✓' if cam.snap_correct else '✗'}")
            lines.append(f"   内存分配: {cam.memory_mb}MB {'✓' if cam.memory_mb > 1000 else '✗'}")
            lines.append(f"   采集耗时: {cam.snap_time_ms}ms")
            
            if cam.errors:
                lines.append(f"   ⚠️ 警告: {', '.join(cam.errors)}")
            
            if cam.is_healthy:
                healthy_count += 1
        
        lines.append(f"\n{'=' * 60}")
        lines.append(f"总结: {healthy_count}/10 相机完全正常")
        lines.append(f"{'=' * 60}")
        
        return "\n".join(lines)


# 使用示例
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python camera_diagnosis.py <log_file>")
        sys.exit(1)
    
    with open(sys.argv[1], 'r', encoding='utf-8') as f:
        log_content = f.read()
    
    analyzer = CameraLogAnalyzer(log_content)
    analyzer.analyze()
    print(analyzer.generate_report())
```

---

## 七、诊断速查卡（打印版）

```
┌─────────────────────────────────────────────────────────────┐
│              相机诊断速查卡（5秒判断法）                      │
├─────────────────────────────────────────────────────────────┤
│  Step 1: 搜 "PylonEnumerateDevices 10"                      │
│          └─ 数字=10? ✅ 继续 : ❌ 检查网线电源               │
│                                                             │
│  Step 2: 搜 "newdevice" + 相机UID                           │
│          └─ 数字>0? ✅ 继续 : ❌ 检查IP/驱动                 │
│                                                             │
│  Step 3: 搜 "snap received(1600x1200)" + 相机名              │
│          └─ 存在? ✅ 继续 : ❌ 检查采集卡                    │
│                                                             │
│  Step 4: 搜 "Black = False" + 相机名                        │
│          └─ 存在? ✅ 继续 : ❌ 检查镜头盖/光源               │
│                                                             │
│  Step 5: 搜 "snap correct" + 相机名                         │
│          └─ 存在? ✅ 继续 : ❌ 检查图像质量                  │
│                                                             │
│  Step 6: 搜 "loaded camera Cam X"                           │
│          └─ 内存>1000MB? ✅ 正常 : ❌ 检查内存分配           │
├─────────────────────────────────────────────────────────────┤
│  异常代码速查:                                               │
│  Black = True → 镜头盖未摘或光源故障                          │
│  snap in 0ms → 采集失败或假数据                              │
│  newdevice 0 → IP冲突或相机未响应                             │
│  内存<500MB → 测试采集未执行                                  │
│  FStopped = False → 线程死锁                                  │
└─────────────────────────────────────────────────────────────┘
```

---

## 八、总结：诊断技能复用要点

| 场景   | 使用技能     | 关键指标           |
| :--- | :------- | :------------- |
| 快速巡检 | 五层验证法    | 5个✓=正常         |
| 故障定位 | 关键日志定位术  | 6个关键词          |
| 性能分析 | 时间窗口分析法  | 7个阶段耗时         |
| 资源评估 | 内存增长验证法  | 1500-2500MB/相机 |
| 批量检查 | Python脚本 | 健康评分>80        |