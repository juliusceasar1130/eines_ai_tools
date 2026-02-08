#!/usr/bin/env python3
"""
Eines 相机启动诊断脚本
分析相机启动日志,提取健康状态和故障诊断信息
"""

import re
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from enum import Enum


class HealthStatus(Enum):
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class CameraStatus:
    cam_id: int
    uid: str = ""
    hardware_ok: bool = False
    device_id: int = 0
    connected: bool = False
    numa_node: str = ""
    image_received: bool = False
    resolution: Tuple[int, int] = (0, 0)
    black_image: Optional[bool] = None
    snap_correct: bool = False
    memory_mb: int = 0
    snap_time_ms: int = 0
    buffer_count: int = 0
    errors: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []

    @property
    def is_healthy(self) -> bool:
        # 核心指标：图像采集正常 + 内存足够 + 无异常错误
        return all([
            self.image_received,
            self.black_image is False,
            self.snap_correct,
            self.memory_mb > 1000,
            self.snap_time_ms > 0 and self.snap_time_ms < 2000000,  # 排除异常值
            len(self.errors) == 0
        ])

    @property
    def status(self) -> HealthStatus:
        if self.is_healthy:
            return HealthStatus.HEALTHY
        error_count = len(self.errors)
        if error_count >= 3 or not self.image_received or self.black_image is True:
            return HealthStatus.CRITICAL
        return HealthStatus.WARNING

    def health_score(self) -> int:
        """健康评分 0-100"""
        score = 0
        if self.image_received: score += 25
        if self.black_image is False: score += 25
        if self.snap_correct: score += 25
        if self.memory_mb > 1000: score += 15
        if self.snap_time_ms > 0 and self.snap_time_ms < 2000000: score += 10
        return score


class EinesLogAnalyzer:
    """Eines相机日志分析器"""

    # 关键日志模式 - 适配实际日志格式
    PATTERNS = {
        'device_count': r'PylonEnumerateDevices\s+(\d+)',
        'uid_connect': r'uid:(2_CAM\d+_[0-9A-Za-z]+)',
        'snap_time': r'snap in\s+(\d+)\s*ms',
        'memory': r'loaded camera Cam\s+(\d+)\s+(\d+)\s*MB',
        'resolution': r'snap received\((\d+)x(\d+)\)',
        'black_image': r'Black\s+=\s+(True|False)',
        'snap_correct': r'snap correct',
        'buffer_length': r'FBuffersHandle\s+length\s+=\s+(\d+)',
        'blob_error': r'PROBLEM:\s+List index out of bounds',
        'timeout_error': r'TIMEOUT',
    }

    def __init__(self, log_content: str):
        self.log = log_content
        self.cameras: Dict[int, CameraStatus] = {}
        self.system_info = self._parse_system_info()

    def _parse_system_info(self) -> Dict:
        """解析系统信息"""
        info = {}

        # 版本信息
        match = re.search(r'EINES.*?Scanner\s+([0-9.]+)', self.log)
        if match:
            info['version'] = match.group(1)

        # 进程内存
        match = re.search(r'DCK\.Process\.Load.*?(\d+)\s*MB', self.log)
        if match:
            info['process_memory_mb'] = int(match.group(1))

        return info

    def analyze(self) -> Dict[int, CameraStatus]:
        """分析所有相机状态"""
        # 解析设备总数
        device_count = self._parse_device_count()

        # 解析每台相机
        for cam_id in range(1, 11):
            self.cameras[cam_id] = self._analyze_camera(cam_id)

        return self.cameras

    def _parse_device_count(self) -> int:
        """解析发现的设备数量"""
        match = re.search(self.PATTERNS['device_count'], self.log)
        return int(match.group(1)) if match else 0

    def _analyze_camera(self, cam_id: int) -> CameraStatus:
        """分析单个相机状态"""
        status = CameraStatus(cam_id=cam_id)

        # 提取该相机的日志片段
        cam_log = self._extract_camera_log(cam_id)
        if not cam_log:
            status.errors.append("未找到相机日志")
            return status

        # 1. UID连接
        self._parse_uid_connection(cam_log, status)

        # 2. 采集功能层
        self._parse_acquisition_layer(cam_log, status)

        # 3. 图像质量层
        self._parse_quality_layer(cam_log, status)

        # 4. 资源管理层
        self._parse_resource_layer(cam_log, status)

        return status

    def _extract_camera_log(self, cam_id: int) -> str:
        """提取特定相机的日志片段"""
        lines = self.log.split('\n')
        cam_lines = []
        in_cam_section = False
        uid_pattern = f"uid:2_CAM{cam_id}_"

        for line in lines:
            if uid_pattern in line:
                in_cam_section = True
            elif in_cam_section:
                # 遇到下一相机UID时结束
                if re.search(r'uid:2_CAM\d+_', line):
                    break
                cam_lines.append(line)

        return '\n'.join(cam_lines)

    def _parse_uid_connection(self, cam_log: str, status: CameraStatus):
        """解析UID连接"""
        match = re.search(self.PATTERNS['uid_connect'], cam_log)
        if match:
            status.uid = match.group(1)
            status.hardware_ok = True
            status.device_id = status.cam_id

    def _parse_acquisition_layer(self, cam_log: str, status: CameraStatus):
        """解析采集功能层"""
        # 缓冲区长度
        match = re.search(self.PATTERNS['buffer_length'], cam_log)
        if match:
            status.buffer_count = int(match.group(1))
            if status.buffer_count != 60:
                status.errors.append(f"缓冲区异常: {status.buffer_count}, 期望60")

        # 采集耗时 - 取最后一次有效的采集时间
        matches = re.findall(self.PATTERNS['snap_time'], cam_log)
        if matches:
            # 取最后一个有效值（排除异常大的值）
            valid_times = [int(t) for t in matches if int(t) < 2000000]
            if valid_times:
                status.snap_time_ms = valid_times[-1]
            elif matches:
                # 如果有值但都是异常的，记录警告
                status.errors.append(f"采集时间异常: {matches[-1]}ms")

    def _parse_quality_layer(self, cam_log: str, status: CameraStatus):
        """解析图像质量层"""
        # 分辨率
        match = re.search(self.PATTERNS['resolution'], cam_log)
        if match:
            status.image_received = True
            status.resolution = (int(match.group(1)), int(match.group(2)))
            if status.resolution != (1600, 1200):
                status.errors.append(f"分辨率异常: {status.resolution[0]}x{status.resolution[1]}")

        # 黑图检测
        match = re.search(self.PATTERNS['black_image'], cam_log)
        if match:
            status.black_image = match.group(1) == "True"
            if status.black_image:
                status.errors.append("黑图检测失败: 镜头盖未摘或光源故障")

        # 验证通过
        if re.search(self.PATTERNS['snap_correct'], cam_log):
            status.snap_correct = True

    def _parse_resource_layer(self, cam_log: str, status: CameraStatus):
        """解析资源管理层"""
        # 内存占用
        match = re.search(self.PATTERNS['memory'], cam_log)
        if match:
            cam_num = int(match.group(1))
            if cam_num == status.cam_id:
                status.memory_mb = int(match.group(2))
                if status.memory_mb > 0 and status.memory_mb < 1000:
                    status.errors.append(f"内存不足: {status.memory_mb}MB (期望>1000MB)")

    def generate_report(self) -> str:
        """生成诊断报告"""
        lines = [
            "=" * 60,
            "EINES Camera Startup Diagnostic Report",
            "=" * 60,
            f"System Version: {self.system_info.get('version', 'Unknown')}",
            f"Analysis Time: {self._get_timestamp()}",
            "",
        ]

        healthy_count = 0
        warning_count = 0
        critical_count = 0

        for cam_id in range(1, 11):
            cam = self.cameras.get(cam_id, CameraStatus(cam_id=cam_id))

            if cam.status == HealthStatus.HEALTHY:
                status_icon = "[OK]"
                healthy_count += 1
            elif cam.status == HealthStatus.WARNING:
                status_icon = "[WARN]"
                warning_count += 1
            else:
                status_icon = "[FAIL]"
                critical_count += 1

            resolution = f"{cam.resolution[0]}x{cam.resolution[1]}" if cam.resolution != (0, 0) else "N/A"
            black_status = "OK" if cam.black_image is False else "BLACK" if cam.black_image else "N/A"

            lines.extend([
                f"",
                f"{status_icon} Cam {cam_id} (Health: {cam.health_score()}/100)",
                f"   Hardware: {'OK' if cam.hardware_ok else 'FAIL'} (UID: {cam.uid})",
                f"   Image: {'OK' if cam.image_received else 'FAIL'} ({resolution})",
                f"   Quality: {black_status}",
                f"   Validation: {'OK' if cam.snap_correct else 'FAIL'}",
                f"   Memory: {cam.memory_mb}MB {'OK' if cam.memory_mb > 1000 else 'LOW'}",
                f"   Snap Time: {cam.snap_time_ms}ms",
                f"   Buffers: {cam.buffer_count} frames" if cam.buffer_count > 0 else "",
            ])

            if cam.errors:
                lines.append(f"   Errors: {'; '.join(cam.errors)}")

        lines.extend([
            "",
            "=" * 60,
            f"Summary: {healthy_count}/10 Healthy, {warning_count}/10 Warning, {critical_count}/10 Critical",
            f"System Status: {'NORMAL' if critical_count == 0 else 'ATTENTION NEEDED'}",
            "=" * 60,
        ])

        # 添加异常汇总
        blob_errors = re.findall(self.PATTERNS['blob_error'], self.log)
        timeout_errors = re.findall(self.PATTERNS['timeout_error'], self.log)

        if blob_errors or timeout_errors:
            lines.extend([
                "",
                "Abnormalities:",
                f"  BlobClearOnline errors: {len(blob_errors)}",
                f"  TIMEOUT errors: {len(timeout_errors)}",
            ])

        return "\n".join(lines)

    def _get_timestamp(self) -> str:
        """获取日志时间戳"""
        match = re.search(r'(\d{2}:\d{2}:\d{2}\.\d{3})', self.log)
        return match.group(1) if match else "Unknown"


def main():
    if len(sys.argv) < 2:
        print("Usage: python analyze_camera.py <log_file>")
        print("Example: python analyze_camera.py restart.txt")
        sys.exit(1)

    log_file = sys.argv[1]

    try:
        with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
            log_content = f.read()
    except FileNotFoundError:
        print(f"Error: File not found {log_file}")
        sys.exit(1)
    except Exception as e:
        print(f"Error: Failed to read file {e}")
        sys.exit(1)

    analyzer = EinesLogAnalyzer(log_content)
    analyzer.analyze()
    print(analyzer.generate_report())


if __name__ == "__main__":
    main()
