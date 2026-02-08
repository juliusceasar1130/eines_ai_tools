"""
从test.txt检测日志中提取每辆车的独立检测记录、关闭日志和启动日志

命名格式:
- 车辆日志: <时间>_<partcode>_<VIN>.txt (如 12-50-35_27_78202660900312.txt)
- 关闭日志: <时间>_shutdown.txt
- 启动日志: <时间>_startup.txt

使用方法: python extract_logs.py
"""

import re
import os

# 配置
INPUT_FILE = r"c:\Users\julius\Desktop\E7_eines\Test.txt"
OUTPUT_DIR = r"c:\Users\julius\Desktop\E7_eines\Extracted_Logs"


def extract_time_from_line(line):
    """从行中提取时间，格式: HH:MM:SS.mmm -> HH-MM-SS-mmm"""
    time_match = re.search(r"^(\d{2}:\d{2}:\d{2}\.\d{3})", line)
    if time_match:
        raw_time = time_match.group(1)
        return raw_time.replace(":", "-").replace(".", "-")
    return None


def extract_vehicles():
    """使用状态机方式提取每辆车的检测日志"""

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print(f"读取日志文件: {INPUT_FILE}")
    with open(INPUT_FILE, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    print(f"总行数: {len(lines)}")

    vehicles = []
    current_vehicle_lines = []
    current_partcode = None
    current_vin = None
    current_time = None
    in_vehicle = False

    for idx, line in enumerate(lines):
        # 检测新车辆开始
        if "stationid 2 0 cameras ready" in line:
            # 保存上一个车辆
            if (
                current_vehicle_lines
                and current_partcode
                and current_vin
                and current_time
            ):
                vehicles.append(
                    {
                        "time": current_time,
                        "partcode": current_partcode,
                        "vin": current_vin,
                        "content": "".join(current_vehicle_lines),
                    }
                )

            # 开始新车辆
            current_vehicle_lines = [line]
            in_vehicle = True
            current_partcode = None
            current_vin = None
            current_time = None

            # 提取时间 (格式: HH:MM:SS.mmm)
            time_match = re.search(r"^(\d{2}:\d{2}:\d{2}\.\d{3})", line)
            if time_match:
                raw_time = time_match.group(1)
                # 转换为适合文件名的格式 HH-MM-SS-mmm
                current_time = raw_time.replace(":", "-").replace(".", "-")

            # 在接下来的行中查找PartCode和VIN
            search_end = min(idx + 50, len(lines))  # 只搜索前50行
            for j in range(idx + 1, search_end):
                if current_partcode is None:
                    match = re.search(r"DCK\.Station\.PartCode (\d+)", lines[j])
                    if match:
                        current_partcode = match.group(1)
                        current_vehicle_lines.append(lines[j])
                        continue

                match = re.search(r"stationid 2 VIN = (\d+)", lines[j])
                if match:
                    current_vin = match.group(1)
                    current_vehicle_lines.append(lines[j])
                    break

            continue

        # 如果在车辆记录中
        if in_vehicle:
            current_vehicle_lines.append(line)

            # 检测车辆结束 - 以 "Cycle finished" 行结尾
            if "Cycle finished" in line and "stationid" in line:
                in_vehicle = False

    # 保存最后一个车辆
    if current_vehicle_lines and current_partcode and current_vin and current_time:
        vehicles.append(
            {
                "time": current_time,
                "partcode": current_partcode,
                "vin": current_vin,
                "content": "".join(current_vehicle_lines),
            }
        )

    print(f"找到 {len(vehicles)} 辆车的记录")

    # 写入文件
    for i, vehicle in enumerate(vehicles):
        # 文件名格式: <时间>_<partcode>_<VIN>.txt
        filename = f"{vehicle['time']}_{vehicle['partcode']}_{vehicle['vin']}.txt"
        filepath = os.path.join(OUTPUT_DIR, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(vehicle["content"])

        if (i + 1) % 100 == 0:
            print(f"已保存 {i + 1}/{len(vehicles)} 个文件...")

    print(f"\n完成! 共提取 {len(vehicles)} 个文件")
    print(f"输出目录: {OUTPUT_DIR}")

    return vehicles


def extract_shutdown_logs():
    """提取关闭日志
    开始标记: Enabling reset protocol / Disabling process / Disabling cameras
    结束标记: Terminating pylon
    命名格式: <时间>_shutdown.txt
    """
    print("\n=== 提取关闭日志 ===")

    shutdown_logs = []
    current_log = []
    current_time = None
    in_shutdown = False

    # 开始标记模式
    start_patterns = [
        "Enabling reset protocol",
        "Disabling process",
        "Disabling cameras",
    ]
    # 结束标记
    end_marker = "Terminating pylon"

    with open(INPUT_FILE, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    for line in lines:
        # 检测关闭日志开始
        if not in_shutdown and any(p in line for p in start_patterns):
            # 保存上一个
            if current_log and current_time:
                shutdown_logs.append(
                    {"time": current_time, "content": "".join(current_log)}
                )
            # 开始新关闭日志
            current_log = [line]
            in_shutdown = True
            current_time = extract_time_from_line(line)
            continue

        # 如果在关闭日志中
        if in_shutdown:
            current_log.append(line)
            # 检测结束标记
            if end_marker in line:
                in_shutdown = False

    # 保存最后一个
    if current_log and current_time:
        shutdown_logs.append({"time": current_time, "content": "".join(current_log)})

    print(f"找到 {len(shutdown_logs)} 个关闭日志")

    # 写入文件
    for i, log in enumerate(shutdown_logs):
        filename = f"{log['time']}_shutdown.txt"
        filepath = os.path.join(OUTPUT_DIR, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(log["content"])
        print(f"  已保存: {filename}")

    return shutdown_logs


def extract_startup_logs():
    """提取启动日志
    开始标记: Executing batfile
    结束标记: cameras ready
    命名格式: <时间>_startup.txt
    """
    print("\n=== 提取启动日志 ===")

    startup_logs = []
    current_log = []
    current_time = None
    in_startup = False

    # 开始标记模式
    start_marker = "Executing batfile"
    # 结束标记
    end_marker = "cameras ready"

    with open(INPUT_FILE, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    for line in lines:
        # 检测启动日志开始
        if not in_startup and start_marker in line:
            # 保存上一个
            if current_log and current_time:
                startup_logs.append(
                    {"time": current_time, "content": "".join(current_log)}
                )
            # 开始新启动日志
            current_log = [line]
            in_startup = True
            current_time = extract_time_from_line(line)
            continue

        # 如果在启动日志中
        if in_startup:
            current_log.append(line)
            # 检测结束标记
            if end_marker in line:
                in_startup = False

    # 保存最后一个
    if current_log and current_time:
        startup_logs.append({"time": current_time, "content": "".join(current_log)})

    print(f"找到 {len(startup_logs)} 个启动日志")

    # 写入文件
    for i, log in enumerate(startup_logs):
        filename = f"{log['time']}_startup.txt"
        filepath = os.path.join(OUTPUT_DIR, filename)
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(log["content"])
        print(f"  已保存: {filename}")

    return startup_logs


def verify_extraction():
    """验证提取结果"""
    print("\n=== 验证提取结果 ===")

    extracted_files = os.listdir(OUTPUT_DIR)
    print(f"输出目录中的文件数: {len(extracted_files)}")

    # 检查前5个文件
    print("\n前5个文件示例:")
    for f in sorted(extracted_files)[:5]:
        filepath = os.path.join(OUTPUT_DIR, f)
        size = os.path.getsize(filepath)
        print(f"  {f} - {size} bytes")


if __name__ == "__main__":
    extract_vehicles()
    extract_shutdown_logs()
    extract_startup_logs()
