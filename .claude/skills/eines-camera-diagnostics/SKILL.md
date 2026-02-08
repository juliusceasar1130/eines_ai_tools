---
name: eines-camera-diagnostics
description: Analyze Eines/DCK/ESPQI visual inspection system camera startup logs to diagnose health status, extract performance metrics, and generate diagnostic reports. Use when working with (1) Vehicle visual inspection log files (VIN-based logs), (2) Camera/grabber system diagnostics (Cam 1-10), (3) Image processing pipeline analysis (Mantizer, BlobClearOnline), (4) Production line station performance evaluation, (5) Timeout/error root cause analysis.
---

# Eines 相机启动诊断技能

## 快速使用

运行诊断脚本分析日志:

```bash
python scripts/analyze_camera.py <log_file>
```

示例:

```bash
python scripts/analyze_camera.py restart.txt
```

## 关键日志模式

| 层级 | 关键词                         | 含义         | 正常值       |
| :--- | :----------------------------- | :----------- | :----------- |
| L1   | `PylonEnumerateDevices 10`     | 发现相机数量 | =10          |
| L1   | `newdevice [数字]`             | 设备句柄     | >0           |
| L2   | `InternalOpen: Result True`    | 软件打开成功 | True         |
| L2   | `affined to $xxx`              | NUMA绑定     | 符合分配策略 |
| L3   | `FBuffersHandle length = 60`   | 缓冲区数量   | =60          |
| L3   | `AcquisitionStart`             | 开始采集     | 存在         |
| L3   | `snap in [数字] ms`            | 采集耗时     | 300-700ms    |
| L4   | `snap received(1600x1200)`     | 图像分辨率   | 1600x1200    |
| L4   | `Black = False`                | 非黑图       | False        |
| L4   | `snap correct`                 | 图像验证     | 存在         |
| L5   | `loaded camera Cam X [内存]MB` | 最终内存     | >1000MB      |

## NUMA绑定策略

| 相机           | NUMA节点 | 十六进制                       |
| :------------- | :------- | :----------------------------- |
| Cam 1,3,5,7,9  | 节点0    | $1,$2,$4,$8,$10                |
| Cam 2,4,6,8,10 | 节点1    | $1000,$2000,$4000,$8000,$10000 |

## 采集耗时分级

| 耗时       | 状态 | 说明                         |
| :--------- | :--- | :--------------------------- |
| <300ms     | 警告 | 可能曝光不足或缓存命中假数据 |
| 300-700ms  | 正常 | 标准测试采集时间             |
| 700-1500ms | 警告 | 网络拥堵或CPU负载高          |
| >1500ms    | 异常 | 严重性能问题或硬件故障       |

## 内存增长模型

单相机标准内存增长 (~1.5-2.5GB):

```
基础: ~420 MB (Pylon初始化)
  ↓ +15 MB (NUMA亲和)
  ↓ +40 MB (旋转/AOI/数据集)
  ↓ +65 MB (曝光参数)
  ↓ +1546 MB (测试采集缓冲)
  ↓ +269 MB (最终结构)
总计: ~2347 MB/相机
```

## 常见故障诊断

| 症状                        | 可能原因            | 检查项               |
| :-------------------------- | :------------------ | :------------------- |
| `Black = True`              | 镜头盖未摘/光源故障 | 检查镜头盖和照明     |
| `snap in 0ms`               | 采集失败或假数据    | 检查网络/采集卡      |
| `newdevice 0`               | IP冲突或相机无响应  | 检查IP配置           |
| `内存<1000MB`               | 测试采集未执行      | 检查采集流程         |
| `FStopped = False`          | 线程死锁            | 检查资源泄漏         |
| `PylonEnumerateDevices <10` | 相机离线            | 检查网线/电源/交换机 |

## 输出报告示例

```
============================================================
EINES 相机启动诊断报告
============================================================
系统版本: 1.6.61.357

✅ Cam 1 (健康度: 100/100)
   硬件识别: ✓ (设备ID: 1)
   连接初始化: ✓
   NUMA节点: $1 (节点0)
   图像接收: ✓ (1600x1200)
   图像质量: 正常
   验证通过: ✓
   内存分配: 2347 MB ✓
   采集耗时: 410 ms
   缓冲区: 60帧

============================================================
总结: 10/10 健康, 0/10 警告, 0/10 故障
系统状态: 正常
============================================================
```

## 故障排查流程

1. **Step 1**: 搜索 `PylonEnumerateDevices`
   - 数字=10? → 继续
   - 数字<10 → 检查网线/电源/交换机

2. **Step 2**: 搜索 `newdevice` + 相机UID
   - 数字>0? → 继续
   - 数字=0 → 检查IP冲突/驱动

3. **Step 3**: 搜索 `snap received(1600x1200)`
   - 存在? → 继续
   - 不存在 → 检查采集卡/网络

4. **Step 4**: 搜索 `Black = False`
   - 存在? → 继续
   - `Black = True` → 检查镜头盖/光源

5. **Step 5**: 搜索 `snap correct`
   - 存在? → 继续
   - 不存在 → 检查图像质量

6. **Step 6**: 搜索 `loaded camera Cam X`
   - 内存>1000MB? → 正常
   - 内存<1000MB → 检查内存分配
