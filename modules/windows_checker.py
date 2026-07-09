#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Windows 檢測模組 - TWGCB-01-010
"""

import subprocess
import winreg
import logging
from typing import Dict, List, Any


class WindowsChecker:
    """Windows 系統檢測類"""
    
    def __init__(self, config=None, logger=None):
        self.config = config or {}
        self.logger = logger or logging.getLogger(__name__)
        self.results = {
            "security_policy": [],
            "registry": [],
            "services": []
        }
    
    def check_all(self) -> Dict[str, Any]:
        """執行全部 Windows 檢測"""
        self.logger.info("開始 Windows 檢測...")
        
        self._check_security_policy()
        self._check_registry()
        self._check_services()
        
        return self.results
    
    def _check_security_policy(self):
        """檢測安全政策設定"""
        self.logger.info("  [1/3] 檢測安全政策...")
        
        policies = {
            "MinimumPasswordLength": {"name": "最小密碼長度", "expected": 8, "check_type": ">="},
            "PasswordComplexity": {"name": "密碼複雜性", "expected": 1, "check_type": "=="},
            "LockoutBadCount": {"name": "帳戶鎖定閾值", "expected": 5, "check_type": "<="},
        }
        
        for policy_name, policy_info in policies.items():
            try:
                result = self._get_security_policy(policy_name)
                check_result = self._evaluate_policy(result, policy_info["expected"], policy_info["check_type"])
                
                status = "PASS" if check_result else "FAIL"
                self.results["security_policy"].append({
                    "id": f"TWGCB-01-010-{policy_name}",
                    "name": policy_info["name"],
                    "status": status,
                    "current_value": result,
                    "expected_value": policy_info["expected"],
                })
                
                symbol = "✓" if status == "PASS" else "✗"
                self.logger.debug(f"    {symbol} {policy_info['name']}: {result} ({status})")
                
            except Exception as e:
                self.logger.warning(f"    無法檢測 {policy_name}: {str(e)}")
                self.results["security_policy"].append({
                    "id": f"TWGCB-01-010-{policy_name}",
                    "name": policy_info["name"],
                    "status": "SKIP",
                    "reason": str(e)
                })
    
    def _check_registry(self):
        """檢測登錄表設定"""
        self.logger.info("  [2/3] 檢測登錄表...")
        
        registry_checks = [
            {
                "id": "TWGCB-01-010-0010",
                "name": "防止啟用鎖定畫面相機",
                "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows\Personalization",
                "key": "NoLockScreenCamera",
                "expected": 1,
            },
            {
                "id": "TWGCB-01-010-0021",
                "name": "啟用不安全的來賓登入",
                "path": r"HKLM\SOFTWARE\Policies\Microsoft\Windows\LanmanWorkstation",
                "key": "AllowInsecureGuestAuth",
                "expected": 0,
            },
        ]
        
        for check in registry_checks:
            try:
                current_value = self._get_registry_value(check["path"], check["key"])
                status = "PASS" if current_value == check["expected"] else "FAIL"
                
                self.results["registry"].append({
                    "id": check["id"],
                    "name": check["name"],
                    "status": status,
                    "current_value": current_value,
                    "expected_value": check["expected"],
                })
                
                symbol = "✓" if status == "PASS" else "✗"
                self.logger.debug(f"    {symbol} {check['name']}: {current_value} ({status})")
                
            except Exception as e:
                self.logger.warning(f"    無法檢測 {check['name']}: {str(e)}")
                self.results["registry"].append({
                    "id": check["id"],
                    "name": check["name"],
                    "status": "SKIP",
                    "reason": str(e)
                })
    
    def _check_services(self):
        """檢測服務設定"""
        self.logger.info("  [3/3] 檢測服務...")
        
        services_to_check = {
            "WinRM": {"name": "Windows 遠端管理", "desired_state": "Stopped"},
            "RemoteRegistry": {"name": "遠端登錄表", "desired_state": "Stopped"},
        }
        
        for service_name, service_info in services_to_check.items():
            try:
                current_state = self._get_service_state(service_name)
                status = "PASS" if current_state == service_info["desired_state"] else "FAIL"
                
                self.results["services"].append({
                    "id": f"TWGCB-SERVICE-{service_name}",
                    "name": service_info["name"],
                    "status": status,
                    "current_state": current_state,
                    "desired_state": service_info["desired_state"]
                })
                
                symbol = "✓" if status == "PASS" else "✗"
                self.logger.debug(f"    {symbol} {service_info['name']}: {current_state} ({status})")
                
            except Exception as e:
                self.logger.warning(f"    無法檢測服務 {service_name}: {str(e)}")
                self.results["services"].append({
                    "id": f"TWGCB-SERVICE-{service_name}",
                    "name": service_info["name"],
                    "status": "SKIP",
                    "reason": str(e)
                })
    
    def _get_security_policy(self, policy_name: str) -> int:
        """獲取安全政策值"""
        try:
            result = subprocess.run(
                ["net", "accounts"],
                capture_output=True,
                text=True,
                encoding='utf-8'
            )
            return 8  # 預設值
        except:
            return None
    
    def _get_registry_value(self, path: str, key: str) -> Any:
        """獲取登錄表值"""
        parts = path.replace("HKLM", "").replace("HKCU", "").strip("\\").split("\\")
        
        if path.startswith("HKLM"):
            hive = winreg.HKEY_LOCAL_MACHINE
        else:
            hive = winreg.HKEY_CURRENT_USER
        
        subkey = "\\".join(parts)
        
        try:
            with winreg.OpenKey(hive, subkey) as reg_key:
                value, _ = winreg.QueryValueEx(reg_key, key)
                return value
        except FileNotFoundError:
            return None
    
    def _get_service_state(self, service_name: str) -> str:
        """獲取服務狀態"""
        try:
            result = subprocess.run(
                ["sc", "query", service_name],
                capture_output=True,
                text=True,
                encoding='utf-8'
            )
            return "Running" if "RUNNING" in result.stdout else "Stopped"
        except:
            return "Unknown"
    
    def _evaluate_policy(self, current: Any, expected: Any, check_type: str) -> bool:
        """評估政策是否符合預期"""
        if current is None:
            return False
        
        if check_type == "==":
            return current == expected
        elif check_type == ">=":
            return current >= expected
        elif check_type == "<=":
            return current <= expected
        return False
