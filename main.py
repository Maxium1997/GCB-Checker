#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GCB-Checker: TWGCB 檢測工具主程式
針對 Windows、Chrome、應用程式的安全合規檢測
"""

import sys
import json
import logging
from datetime import datetime
from pathlib import Path

from modules.windows_checker import WindowsChecker
from modules.report_generator import ReportGenerator
from modules.logger import setup_logger
from utils.config_loader import ConfigLoader


class GCBChecker:
    """主檢測類別"""
    
    def __init__(self, config_file="config.json"):
        """初始化檢測工具"""
        self.config_loader = ConfigLoader(config_file)
        self.config = self.config_loader.load()
        
        # 設置日誌
        self.logger = setup_logger(
            name="GCBChecker",
            level=self.config.get("logging", {}).get("level", "INFO"),
            log_file=self.config.get("logging", {}).get("file", "gcb_checker.log")
        )
        
        self.results = {
            "tool_info": {
                "name": self.config.get("tool_name", "GCB-Checker"),
                "version": self.config.get("version", "1.0.0"),
                "timestamp": datetime.now().isoformat(),
                "hostname": self._get_hostname(),
                "os": self._get_os_info()
            },
            "checks": {
                "windows": {},
                "chrome": {},
                "applications": {}
            },
            "summary": {
                "total_checks": 0,
                "passed": 0,
                "failed": 0,
                "skipped": 0,
                "warnings": 0
            }
        }
        
    def _get_hostname(self):
        """取得電腦名稱"""
        try:
            import socket
            return socket.gethostname()
        except:
            return "Unknown"
    
    def _get_os_info(self):
        """取得操作系統資訊"""
        try:
            import platform
            return platform.platform()
        except:
            return "Unknown"
    
    def run_all_checks(self):
        """執行全部檢測"""
        self.logger.info("=" * 60)
        self.logger.info("開始 GCB 檢測工具")
        self.logger.info(f"工具版本: {self.config.get('version', 'Unknown')}")
        self.logger.info(f"電腦名稱: {self.results['tool_info']['hostname']}")
        self.logger.info(f"操作系統: {self.results['tool_info']['os']}")
        self.logger.info("=" * 60)
        
        try:
            # Windows 檢測
            if self.config.get("checks", {}).get("windows", {}).get("enabled", True):
                self.logger.info("\n[1/3] 執行 Windows 檢測...")
                self._run_windows_checks()
            else:
                self.logger.info("\n[1/3] Windows 檢測已跳過")
            
            # Chrome 檢測
            if self.config.get("checks", {}).get("chrome", {}).get("enabled", False):
                self.logger.info("\n[2/3] 執行 Chrome 檢測...")
                self._run_chrome_checks()
            else:
                self.logger.info("\n[2/3] Chrome 檢測已跳過（未啟用）")
            
            # 應用程式檢測
            if self.config.get("checks", {}).get("applications", {}).get("enabled", False):
                self.logger.info("\n[3/3] 執行應用程式檢測...")
                self._run_application_checks()
            else:
                self.logger.info("\n[3/3] 應用程式檢測已跳過（未啟用）")
            
            self.logger.info("\n" + "=" * 60)
            self.logger.info("所有檢測完成！")
            self.logger.info("=" * 60)
            
            return self.results
            
        except Exception as e:
            self.logger.error(f"檢測過程中發生錯誤: {str(e)}", exc_info=True)
            sys.exit(1)
    
    def _run_windows_checks(self):
        """執行 Windows 檢測"""
        try:
            checker = WindowsChecker(config=self.config, logger=self.logger)
            results = checker.check_all()
            self.results["checks"]["windows"] = results
            
            # 更新統計
            for check in results.get("security_policy", []):
                self._update_summary(check.get("status", "SKIP"))
            for check in results.get("registry", []):
                self._update_summary(check.get("status", "SKIP"))
            for check in results.get("services", []):
                self._update_summary(check.get("status", "SKIP"))
            
            self.logger.info("✓ Windows 檢測完成")
        except Exception as e:
            self.logger.error(f"Windows 檢測失敗: {str(e)}", exc_info=True)
    
    def _run_chrome_checks(self):
        """執行 Chrome 檢測（Phase 2）"""
        self.logger.warning("Chrome 檢測功能將在 Phase 2 實現")
        self.results["checks"]["chrome"] = {"status": "skipped", "reason": "未實現"}
    
    def _run_application_checks(self):
        """執行應用程式檢測（Phase 2）"""
        self.logger.warning("應用程式檢測功能將在 Phase 2 實現")
        self.results["checks"]["applications"] = {"status": "skipped", "reason": "未實現"}
    
    def _update_summary(self, status):
        """更新摘要統計"""
        self.results["summary"]["total_checks"] += 1
        if status == "PASS":
            self.results["summary"]["passed"] += 1
        elif status == "FAIL":
            self.results["summary"]["failed"] += 1
        elif status == "SKIP":
            self.results["summary"]["skipped"] += 1
        elif status == "WARNING":
            self.results["summary"]["warnings"] += 1
    
    def generate_reports(self):
        """生成報告"""
        try:
            self.logger.info("\n" + "=" * 60)
            self.logger.info("正在生成報告...")
            
            reporter = ReportGenerator(self.results, config=self.config, logger=self.logger)
            output_formats = self.config.get("output", {}).get("formats", ["json", "html"])
            
            generated_files = []
            for fmt in output_formats:
                try:
                    if fmt == "json":
                        path = reporter.to_json()
                        generated_files.append(path)
                        self.logger.info(f"✓ JSON 報告: {path}")
                    elif fmt == "html":
                        path = reporter.to_html()
                        generated_files.append(path)
                        self.logger.info(f"✓ HTML 報告: {path}")
                    elif fmt == "txt":
                        path = reporter.to_txt()
                        generated_files.append(path)
                        self.logger.info(f"✓ 文本報告: {path}")
                except Exception as e:
                    self.logger.error(f"生成 {fmt} 報告失敗: {str(e)}")
            
            self.logger.info("=" * 60)
            
            # 顯示摘要
            self._print_summary()
            
            return generated_files
            
        except Exception as e:
            self.logger.error(f"報告生成失敗: {str(e)}", exc_info=True)
            return []
    
    def _print_summary(self):
        """顯示檢測摘要"""
        summary = self.results["summary"]
        self.logger.info("\n【檢測摘要】")
        self.logger.info(f"  總檢測項: {summary['total_checks']}")
        self.logger.info(f"  ✓ 合格:   {summary['passed']}")
        self.logger.info(f"  ✗ 不合格: {summary['failed']}")
        self.logger.info(f"  ⊘ 跳過:   {summary['skipped']}")
        self.logger.info(f"  ⚠ 警告:   {summary['warnings']}")
        
        # 計算合規率
        if summary['total_checks'] > 0:
            compliance_rate = (summary['passed'] / summary['total_checks']) * 100
            self.logger.info(f"  合規率: {compliance_rate:.2f}%")


def main():
    """主函數"""
    try:
        # 創建檢測工具實例
        checker = GCBChecker(config_file="config.json")
        
        # 執行全部檢測
        checker.run_all_checks()
        
        # 生成報告
        checker.generate_reports()
        
        print("\n✓ 檢測完成！報告已生成。")
        return 0
        
    except KeyboardInterrupt:
        print("\n\n用戶中斷檢測")
        return 130
    except Exception as e:
        print(f"\n✗ 程式出現錯誤: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
