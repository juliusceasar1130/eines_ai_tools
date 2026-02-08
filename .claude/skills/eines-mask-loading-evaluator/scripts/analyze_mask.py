#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Eines 掩膜加载分析脚本
分析 .ebm 掩膜文件加载性能
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


class MaskLoadingAnalyzer:
    """掩膜加载性能分析器"""

    # 评价阈值
    THRESHOLDS = {
        'time_ms': {'normal': 200, 'warning': 500},
        'memory_mb': {'normal': 100, 'warning': 200},
        'resolution_width': {'normal': 20000}
    }

    # 健康评分参数
    HEALTH_PARAMS = {
        'penalty_per_error': 20,
        'time_penalty_factor': 10,
        'time_baseline_ms': 2500
    }

    def __init__(self, verbose: bool = False):
        self.verbose = verbose
        self.files = []
        self.car_models = {}

    def parse_log(self, log_path: str) -> list:
        """解析日志文件，提取掩膜加载信息"""
        files = []
        car_model_pattern = re.compile(r'data\\mask\\([^\\]+)\\(.+\.ebm)')
        # 日志格式: 12:54:38.000 [Info] 78140: Loading c:\...\cam1.ebm 28129 MB
        loading_pattern = re.compile(
            r'(\d{2}:\d{2}:\d{2}\.\d{3})\s+\[Info\]\s+\d+:\s+Loading\s+(.+?)\s+(\d+)\s+MB'
        )

        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                match = loading_pattern.search(line)
                if match:
                    timestamp_str, file_path, memory_str = match.groups()
                    file_info = {
                        'timestamp': timestamp_str,
                        'path': file_path,
                        'memory_mb': int(memory_str),
                        'time_ms': None,
                        'memory_delta': None,
                        'resolution': None
                    }

                    # 提取车型和相机信息
                    car_match = car_model_pattern.search(file_path)
                    if car_match:
                        file_info['car_model'] = car_match.group(1)
                        file_info['camera'] = car_match.group(2).replace('.ebm', '')
                    else:
                        file_info['car_model'] = 'unknown'
                        file_info['camera'] = 'unknown'

                    files.append(file_info)

        return files

    def calculate_times(self, files: list) -> list:
        """计算每个文件的加载时间"""
        if not files:
            return files

        for i in range(len(files)):
            if i > 0 and files[i]['car_model'] == files[i-1]['car_model']:
                # 计算与前一个文件的时间差
                prev_time = self._parse_timestamp(files[i-1]['timestamp'])
                curr_time = self._parse_timestamp(files[i]['timestamp'])
                if prev_time and curr_time:
                    files[i]['time_ms'] = (curr_time - prev_time).total_seconds() * 1000
                    files[i]['memory_delta'] = files[i]['memory_mb'] - files[i-1]['memory_mb']
            else:
                # 第一个文件，估算时间
                files[i]['time_ms'] = 0
                files[i]['memory_delta'] = 0

        return files

    def _parse_timestamp(self, ts_str: str) -> Optional[datetime]:
        """解析时间戳"""
        # 格式: HH:MM:SS.mmm
        try:
            return datetime.strptime(ts_str, '%H:%M:%S.%f')
        except ValueError:
            return None

    def extract_resolutions(self, files: list, log_path: str) -> list:
        """从日志中提取分辨率信息"""
        # 格式: 12:54:41.765 [Info] 70756: TByteMapManager.GetNumaIdeal: Creating TByteMapManagerMask(18222x1200)
        resolution_pattern = re.compile(
            r'Creating\s+TByteMapManagerMask\((\d+)x(\d+)\)'
        )

        # 默认分辨率
        default_res = '1600x1200'
        resolutions = {str(width): f"{width}x{height}" for width, height in [(1600, 1200), (18222, 1200)]}

        # 提取所有分辨率
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                match = resolution_pattern.search(line)
                if match:
                    width, height = match.groups()
                    resolutions[width] = f"{width}x{height}"

        # 为每个文件设置分辨率 - 如果有超过20000的大分辨率就用那个
        for f in files:
            has_large = False
            for width, res in resolutions.items():
                if int(width) > 10000:
                    f['resolution'] = res
                    has_large = True
                    break
            if not has_large:
                f['resolution'] = default_res

        return files

    def evaluate_file(self, file_info: dict) -> dict:
        """评价单个文件"""
        time_ms = file_info.get('time_ms', 0) or 0
        memory_delta = abs(file_info.get('memory_delta', 0) or 0)

        # 状态判断
        status = 'normal'
        exceeded = {'time': False, 'memory': False}

        if time_ms > self.THRESHOLDS['time_ms']['warning'] or \
           memory_delta > self.THRESHOLDS['memory_mb']['warning'] or \
           (file_info.get('resolution') and 'x' in file_info['resolution'] and
            int(file_info['resolution'].split('x')[0]) > self.THRESHOLDS['resolution_width']['normal']):
            status = 'error'
            if time_ms > self.THRESHOLDS['time_ms']['warning']:
                exceeded['time'] = True
            if memory_delta > self.THRESHOLDS['memory_mb']['warning']:
                exceeded['memory'] = True
        elif time_ms > self.THRESHOLDS['time_ms']['normal'] or \
             memory_delta > self.THRESHOLDS['memory_mb']['normal']:
            status = 'warning'
            if time_ms > self.THRESHOLDS['time_ms']['normal']:
                exceeded['time'] = True
            if memory_delta > self.THRESHOLDS['memory_mb']['normal']:
                exceeded['memory'] = True

        file_info['status'] = status
        file_info['threshold_exceeded'] = exceeded
        return file_info

    def group_by_car_model(self, files: list) -> dict:
        """按车型分组"""
        grouped = {}
        for f in files:
            car = f.get('car_model', 'unknown')
            if car not in grouped:
                grouped[car] = []
            grouped[car].append(f)
        return grouped

    def calculate_health_score(self, files: list) -> dict:
        """计算车型健康评分"""
        if not files:
            return {'score': 0, 'grade': 'N/A', 'total_time': 0, 'error_count': 0}

        errors = sum(1 for f in files if f.get('status') == 'error')
        warnings = sum(1 for f in files if f.get('status') == 'warning')

        total_time = sum(f.get('time_ms', 0) or 0 for f in files)

        # 计算健康分
        score = 100
        score -= errors * self.HEALTH_PARAMS['penalty_per_error']
        time_excess = total_time - self.HEALTH_PARAMS['time_baseline_ms']
        if time_excess > 0:
            score -= time_excess / 100 * self.HEALTH_PARAMS['time_penalty_factor']
        score = max(0, min(100, score))

        # 评级
        if score >= 80:
            grade = '优'
        elif score >= 60:
            grade = '良'
        else:
            grade = '差'

        return {
            'score': round(score, 1),
            'grade': grade,
            'total_time': round(total_time, 1),
            'error_count': errors,
            'warning_count': warnings,
            'total_files': len(files)
        }

    def analyze(self, log_path: str) -> dict:
        """完整分析流程"""
        # 解析日志
        files = self.parse_log(log_path)

        if not files:
            print("[WARN] 未找到掩膜加载日志")
            return {'error': 'No mask loading data found'}

        # 计算时间
        files = self.calculate_times(files)

        # 提取分辨率
        files = self.extract_resolutions(files, log_path)

        # 评价每个文件
        for f in files:
            self.evaluate_file(f)

        # 按车型分组
        self.car_models = self.group_by_car_model(files)

        result = {
            'car_models': {},
            'summary': {
                'total_files': len(files),
                'normal': sum(1 for f in files if f.get('status') == 'normal'),
                'warning': sum(1 for f in files if f.get('status') == 'warning'),
                'error': sum(1 for f in files if f.get('status') == 'error')
            }
        }

        for car, car_files in self.car_models.items():
            health = self.calculate_health_score(car_files)
            result['car_models'][car] = {
                'files': car_files,
                'health': health
            }

        return result


def print_console_report(result: dict):
    """控制台输出报告"""
    if 'error' in result:
        print(f"[ERROR] {result['error']}")
        return

    print("=" * 60)
    print("EINES 掩膜加载评价报告")
    print("=" * 60)

    for car_model, data in result['car_models'].items():
        files = data['files']
        health = data['health']

        print(f"\n车型: {car_model}")
        print("-" * 60)
        print(f"{'文件':<35} {'时间':>8} {'内存':>8} {'分辨率':>12} {'状态':>6}")
        print("-" * 60)

        for f in files:
            name = f['path'].split('\\')[-1][:30] + '...' if len(f['path'].split('\\')[-1]) > 30 else f['path'].split('\\')[-1]
            time_str = f"{f['time_ms']:.0f}ms" if f['time_ms'] else "N/A"
            mem_str = f"{f.get('memory_delta', 0):.0f}MB" if f.get('memory_delta') else "N/A"
            res_str = f.get('resolution', 'N/A') or 'N/A'

            status_icon = {'normal': '✅', 'warning': '⚠️', 'error': '❌'}.get(f.get('status'), '?')

            print(f"{name:<35} {time_str:>8} {mem_str:>8} {res_str:>12} {status_icon}{f.get('status', '?'):<5}")

        print("-" * 60)
        print(f"\n车型评价: {car_model}")
        print(f"  文件数: {health['total_files']}")
        print(f"  异常数: {health['error_count']}（错误） + {health['warning_count']}（警告）")
        print(f"  总耗时: {health['total_time']}ms")
        print(f"  健康分: {health['score']}")
        print(f"  等级: {'✅' if health['grade'] == '优' else '⚠️' if health['grade'] == '良' else '❌'} {health['grade']}")

    summary = result['summary']
    print("\n" + "=" * 60)
    print("总评:")
    print(f"  总文件数: {summary['total_files']}")
    print(f"  正常: {summary['normal']} ✅")
    print(f"  警告: {summary['warning']} ⚠️")
    print(f"  错误: {summary['error']} ❌")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description='Eines 掩膜加载性能分析')
    parser.add_argument('log_file', help='日志文件路径')
    parser.add_argument('--format', choices=['console', 'json'], default='console', help='输出格式')
    parser.add_argument('--verbose', '-v', action='store_true', help='详细输出')

    args = parser.parse_args()

    analyzer = MaskLoadingAnalyzer(verbose=args.verbose)
    result = analyzer.analyze(args.log_file)

    if args.format == 'json':
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print_console_report(result)


if __name__ == '__main__':
    main()
