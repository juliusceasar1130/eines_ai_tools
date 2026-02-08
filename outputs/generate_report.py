# -*- coding: utf-8 -*-
"""
Eines Visual Inspection Log Analysis Report Generator
生成视觉检测日志分析报告
"""

from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from datetime import datetime

def create_analysis_report():
    """生成分析报告"""

    doc = Document()

    # 标题
    title = doc.add_heading('Eines 视觉检测日志分析报告', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 基本信息
    doc.add_heading('基本信息', level=1)

    basic_info = [
        ('VIN', '78202680702859'),
        ('车型代码 (partcode)', '4 (Tiguan L)'),
        ('颜色代码', '7'),
        ('工位编号', 'stationid 2'),
        ('相机数量', '10 台'),
        ('日志周期', '06:38:48.121 ~ 06:39:31.409'),
        ('总耗时', '43,132 ms (43.1秒)'),
    ]

    table = doc.add_table(rows=len(basic_info), cols=2)
    table.style = 'Table Grid'

    for i, (label, value) in enumerate(basic_info):
        table.rows[i].cells[0].text = label
        table.rows[i].cells[1].text = value

    # 算法处理时间（核心分析）
    doc.add_heading('算法处理时间分析 (in_process)', level=1)

    doc.add_paragraph(
        '说明: 以下数据从日志 "end camera" 行提取，为真实算法处理时间 (in_process)。'
    )

    # 按 in_process 时间排序
    algo_data = [
        ('Cam 5', 2937, 47, 825, 1154, '⚠️ 高负载'),
        ('Cam 8', 2703, 58, 1056, 738, '⚠️ 高负载'),
        ('Cam 1', 2264, 259, 529, 823, '⚠️ 高负载'),
        ('Cam 7', 2177, 57, 1040, 522, '一般'),
        ('Cam 2', 2162, 39, 1381, 457, '一般'),
        ('Cam 3', 1909, 46, 1080, 414, '一般'),
        ('Cam 10', 1439, 90, 726, 883, '良好'),
        ('Cam 4', 1464, 34, 999, 917, '良好'),
        ('Cam 9', 1156, 15, 863, 546, '良好'),
        ('Cam 6', 714, 44, 896, 546, '✅ 最优'),
    ]

    algo_table = doc.add_table(rows=11, cols=7)
    algo_table.style = 'Table Grid'

    # 表头
    headers = ['排名', '相机', 'in_process (ms)', 'waiting (ms)', '处理帧数', '白斑外', '评估']
    for i, header in enumerate(headers):
        algo_table.rows[0].cells[i].text = header

    # 数据行
    for row_idx, (cam, in_proc, wait, frames, blobs, status) in enumerate(algo_data, 1):
        algo_table.rows[row_idx].cells[0].text = str(row_idx)
        algo_table.rows[row_idx].cells[1].text = cam
        algo_table.rows[row_idx].cells[2].text = str(in_proc)
        algo_table.rows[row_idx].cells[3].text = str(wait)
        algo_table.rows[row_idx].cells[4].text = str(frames)
        algo_table.rows[row_idx].cells[5].text = str(blobs)
        algo_table.rows[row_idx].cells[6].text = status

    # 统计汇总
    doc.add_heading('统计汇总', level=1)

    stats = [
        ('平均算法时间', '1,953 ms (~2秒)'),
        ('最短处理时间', '714 ms (Cam 6)'),
        ('最长处理时间', '2,937 ms (Cam 5)'),
        ('极差', '2,223 ms (3倍差距)'),
        ('平均 waiting 时间', '~69 ms'),
    ]

    for label, value in stats:
        p = doc.add_paragraph()
        p.add_run(f'{label}: ').bold = True
        p.add_run(value)

    # 性能评估
    doc.add_heading('性能评估', level=1)

    evaluations = [
        ('Cam 5', '⚠️ 高负载', '检查 Mask 配置，图像复杂度高'),
        ('Cam 8', '⚠️ 高负载', '白斑外较少但处理时间长，需检查算法参数'),
        ('Cam 6', '✅ 低负载', '性能最优，可作为基准参考'),
    ]

    for cam, status, suggestion in evaluations:
        p = doc.add_paragraph()
        p.add_run(f'{cam}: ').bold = True
        p.add_run(f'{status} - {suggestion}')

    # 车型对比
    doc.add_heading('车型对比', level=1)

    comparison = [
        ('06:19 周期', '19 (Tiguan NF)', '~1,500 ms', 'Cam 6 (949 ms)'),
        ('06:38 周期', '4 (Tiguan L)', '1,953 ms', 'Cam 5 (2,937 ms)'),
    ]

    comp_table = doc.add_table(rows=3, cols=4)
    comp_table.style = 'Table Grid'

    comp_headers = ['时间', '车型', '平均 in_process', '瓶颈相机']
    for i, header in enumerate(comp_headers):
        comp_table.rows[0].cells[i].text = header

    for row_idx, (time, model, avg, bottleneck) in enumerate(comparison, 1):
        comp_table.rows[row_idx].cells[0].text = time
        comp_table.rows[row_idx].cells[1].text = model
        comp_table.rows[row_idx].cells[2].text = avg
        comp_table.rows[row_idx].cells[3].text = bottleneck

    p = doc.add_paragraph()
    p.add_run('结论: ').bold = True
    p.add_run('Tiguan L (partcode 4) 的算法处理负载整体高于 Tiguan NF (partcode 19)，特别是 Cam 5 区域。')

    # 优化建议
    doc.add_heading('优化建议', level=1)

    suggestions = [
        ('🔴 P0', '立即检查 Cam 5 的 Mask 文件 (4_tiguan L\\cam5.ebm)'),
        ('🔴 P0', '验证 Cam 5 区域是否有复杂缺陷或干扰图案'),
        ('🟡 P1', '检查 Cam 8 的二值化/形态学参数配置'),
        ('🟡 P1', '监控 Cam 5/Cam 8 后续周期的处理时间趋势'),
        ('🟢 P2', '考虑优化高复杂度相机的 BlobClearOnline 参数'),
    ]

    for priority, suggestion in suggestions:
        p = doc.add_paragraph()
        p.add_run(f'{priority}: ').bold = True
        p.add_run(suggestion)

    # 页脚
    doc.add_paragraph()
    p = doc.add_paragraph()
    p.add_run(f'报告生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT

    return doc

if __name__ == '__main__':
    doc = create_analysis_report()
    output_path = r'c:\Users\julius\Desktop\E7_eines\outputs\06-38-48-121_4_analysis_report.docx'
    doc.save(output_path)
    print(f'报告已生成: {output_path}')
