#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
報告生成模組
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any


class ReportGenerator:
    """報告生成類"""
    
    def __init__(self, results: Dict[str, Any], config=None, logger=None):
        self.results = results
        self.config = config or {}
        self.logger = logger or logging.getLogger(__name__)
        self.output_dir = Path(self.config.get("output", {}).get("directory", "./"))
        self.filename_prefix = self.config.get("output", {}).get("filename_prefix", "report")
    
    def to_json(self, filename=None) -> str:
        if filename is None:
            filename = f"{self.filename_prefix}.json"
        
        filepath = self.output_dir / filename
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.results, f, indent=2, ensure_ascii=False)
        
        return str(filepath)
    
    def to_html(self, filename=None) -> str:
        if filename is None:
            filename = f"{self.filename_prefix}.html"
        
        filepath = self.output_dir / filename
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        summary = self.results.get("summary", {})
        compliance_rate = 0
        if summary.get("total_checks", 0) > 0:
            compliance_rate = (summary.get("passed", 0) / summary.get("total_checks", 1)) * 100
        
        html = f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <title>GCB 檢測報告</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; border-bottom: 3px solid #667eea; padding-bottom: 10px; }}
        .info {{ background: #f9f9f9; padding: 15px; margin: 20px 0; border-left: 4px solid #667eea; }}
        .summary {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin: 20px 0; }}
        .summary-item {{ background: #f9f9f9; padding: 20px; text-align: center; border-radius: 8px; }}
        .summary-item .number {{ font-size: 2em; font-weight: bold; color: #667eea; }}
        .compliance {{ background: #e8f5e9; padding: 15px; margin: 20px 0; border-radius: 8px; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        table th {{ background: #667eea; color: white; padding: 12px; text-align: left; }}
        table td {{ padding: 10px; border-bottom: 1px solid #ddd; }}
        table tr:hover {{ background: #f5f5f5; }}
        .pass {{ color: green; font-weight: bold; }}
        .fail {{ color: red; font-weight: bold; }}
        .skip {{ color: orange; font-weight: bold; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>🔒 GCB 檢測報告</h1>
        <p>臺灣政府組態基準 (TWGCB) 安全合規檢測</p>
        
        <div class="info">
            <p><strong>電腦名稱:</strong> {self.results.get('tool_info', {}).get('hostname', 'N/A')}</p>
            <p><strong>操作系統:</strong> {self.results.get('tool_info', {}).get('os', 'N/A')}</p>
            <p><strong>檢測時間:</strong> {self.results.get('tool_info', {}).get('timestamp', 'N/A')}</p>
        </div>
        
        <div class="compliance">
            <h3>整體合規率: {compliance_rate:.1f}%</h3>
            <div style="background: #ddd; height: 30px; border-radius: 15px; overflow: hidden;">
                <div style="background: #4caf50; height: 100%; width: {compliance_rate}%; display: flex; align-items: center; color: white; font-weight: bold;">{"{:.1f}%".format(compliance_rate)}</div>
            </div>
        </div>
        
        <div class="summary">
            <div class="summary-item">
                <div class="label">✓ 合格</div>
                <div class="number">{summary.get('passed', 0)}</div>
            </div>
            <div class="summary-item">
                <div class="label">✗ 不合格</div>
                <div class="number">{summary.get('failed', 0)}</div>
            </div>
            <div class="summary-item">
                <div class="label">⊘ 跳過</div>
                <div class="number">{summary.get('skipped', 0)}</div>
            </div>
            <div class="summary-item">
                <div class="label">⚠ 警告</div>
                <div class="number">{summary.get('warnings', 0)}</div>
            </div>
        </div>
        
        <h2>檢測結果詳情</h2>
        {self._generate_table_html()}
    </div>
</body>
</html>
'''
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html)
        
        return str(filepath)
    
    def _generate_table_html(self) -> str:
        html = "<table><thead><tr><th>檢測項</th><th>狀態</th><th>詳情</th></tr></thead><tbody>"
        
        windows_checks = self.results.get("checks", {}).get("windows", {})
        for key in ["security_policy", "registry", "services"]:
            for check in windows_checks.get(key, []):
                status = check.get("status", "SKIP")
                status_class = status.lower()
                detail = f"當前: {check.get('current_value', 'N/A')} | 預期: {check.get('expected_value', 'N/A')}"
                html += f'<tr><td>{check.get("name", "N/A")}</td><td class="{status_class}">{status}</td><td>{detail}</td></tr>'
        
        html += "</tbody></table>"
        return html
    
    def to_txt(self, filename=None) -> str:
        if filename is None:
            filename = f"{self.filename_prefix}.txt"
        
        filepath = self.output_dir / filename
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        txt = "=" * 80 + "\n"
        txt += "GCB 檢測報告\n"
        txt += "臺灣政府組態基準 (TWGCB) 安全合規檢測\n"
        txt += "=" * 80 + "\n\n"
        
        summary = self.results.get("summary", {})
        txt += f"【檢測摘要】\n"
        txt += f"總檢測項: {summary.get('total_checks', 0)}\n"
        txt += f"✓ 合格:   {summary.get('passed', 0)}\n"
        txt += f"✗ 不合格: {summary.get('failed', 0)}\n"
        txt += f"⊘ 跳過:   {summary.get('skipped', 0)}\n"
        
        if summary.get('total_checks', 0) > 0:
            compliance = (summary.get('passed', 0) / summary.get('total_checks')) * 100
            txt += f"合規率: {compliance:.2f}%\n"
        
        txt += "\n【Windows 檢測詳情】\n"
        windows_checks = self.results.get("checks", {}).get("windows", {})
        for key in ["security_policy", "registry", "services"]:
            for check in windows_checks.get(key, []):
                status = check.get("status", "SKIP")
                txt += f"  [{status}] {check.get('name', 'N/A')}\n"
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(txt)
        
        return str(filepath)
