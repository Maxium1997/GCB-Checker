#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置載入器
"""

import json
from pathlib import Path
from typing import Dict, Any


class ConfigLoader:
    """配置載入類"""
    
    def __init__(self, config_file: str):
        self.config_file = Path(config_file)
    
    def load(self) -> Dict[str, Any]:
        """載入配置"""
        if not self.config_file.exists():
            return self._get_default_config()
        
        try:
            with open(self.config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"無法載入配置文件: {str(e)}")
            return self._get_default_config()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """取得預設配置"""
        return {
            "tool_name": "GCB-Checker",
            "version": "1.0.0",
            "checks": {
                "windows": {"enabled": True},
                "chrome": {"enabled": False},
                "applications": {"enabled": False}
            },
            "output": {
                "formats": ["json", "html", "txt"],
                "directory": "./"
            },
            "logging": {
                "level": "INFO",
                "file": "gcb_checker.log"
            }
        }
