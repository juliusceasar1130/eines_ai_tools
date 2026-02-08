# Eines 日志模式参考

## 系统启动日志结构

```
12:53:35.595 [Info] 16032: Executing batfile C:\Eines\RestartDentcheck.bat
12:53:46.551 [Info] 5808: TEnvironment.Load: SaveImagesWithDefectsBigSize = 0
12:54:14.301 [Info] 78140: Starting EINES® esφi Scanner 1.6.61.357 (64 bits)
12:54:22.081 [Info] 78140: TCameraList.LoadFromXML: Connecting Camera uid:2_CAM1_1LL
```

## 相机初始化流程

### Layer 1: Pylon硬件枚举
```
TCameraAPIPylon.DoOpen: uid:2_CAM1_1LL PylonEnumerateDevices 10
TCameraAPIPylon.DoOpen: uid:2_CAM1_1LL PylonGetDeviceInfo 24071165
TCameraAPIPylon.DoOpen: uid:2_CAM1_1LL device 0. Closing False
TCameraAPIPylon.DoOpen: uid:2_CAM1_1LL device 0 newdevice 1
```

### Layer 2: 软件初始化
```
TCamera.SetDevice: Camera uid:2_CAM1_1LL device 0 -> 1
TCameraAPIPylon.SetGrabHardware: Camera uid:2_CAM1_1LL Value -1
TCamera.InternalOpen: Camera uid:2_CAM1_1LL. Result True
Camera uid:2_CAM1_1LL affined to $1 435 MB
```

### Layer 3: 采集配置
```
Camera uid:2_CAM1_1LL rotate angle 0,00 461 MB
Camera uid:2_CAM1_1LL AoiEnabled True Region[L=0,T=0,R=1600,B=1200]
TCameraList.LoadFromXML: Camera uid:2_CAM1_1LL loading dataset
TCameraList.LoadFromXML: Camera uid:2_CAM1_1LL dataset loaded affined to 0x1
```

### Layer 4: 测试采集
```
TCameraList.LoadFromXML: Camera Cam 1 setting grab to true for testing image
TCameraGrabThread.Execute: PylonStreamGrabberRegisterBuffer camera uid:2_CAM1_1LL CallbackHandle 0
TCameraGrabThread.Execute: camera uid:2_CAM1_1LL FBuffersHandle length = 60
TCameraGrabThread.Execute: AcquisitionStart camera uid:2_CAM1_1LL
TCameraList.LoadFromXML: camera Cam 1 snap received(1600x1200) Black = False
TCameraList.LoadFromXML: camera Cam 1 snap correct 2078 MB
```

### Layer 5: 资源释放
```
TCamera.SetGrab [Camera=uid:2_CAM1_1LL] Stopping FGrabThread
TCameraGrabThread.Execute: AcquisitionStop camera uid:2_CAM1_1LL
TCamera.SetGrab [Camera=uid:2_CAM1_1LL] After Stop
TCamera.SetGrab [Camera=uid:2_CAM1_1LL] After nil
TCameraAPIPylon.SetGrabHardware: Camera uid:2_CAM1_1LL Value -1
TCameraList.LoadFromXMl: loaded camera Cam 1 2347 MB
```

## 错误日志关键词

| 关键词 | 含义 | 严重程度 |
|:---|:---|:---|
| `Error` | 系统错误 | P0 |
| `False` | 操作失败 | P0 |
| `failed` | 执行失败 | P0 |
| `timeout` | 超时 | P1 |
| `Black = True` | 黑图 | P1 |
| `0x0` | 空指针/分辨率 | P1 |
| `warning` | 警告 | P2 |

## 相机UID命名规则

```
uid:2_CAM{相机号}_{位置}{侧}
```

示例:
- `uid:2_CAM1_1LL` → Cam 1, 位置1, 左Left
- `uid:2_CAM2_2LL` → Cam 2, 位置2, 左Left
- `uid:2_CAM6_2LR` → Cam 6, 位置2, 右Right

## 时间窗口分析

单相机启动正常时间轴:
```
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
1300ms   loaded camera (加载完成)

总耗时: ~1.3秒/相机
```
