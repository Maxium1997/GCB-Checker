#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日誌設置模組
"""

import logging
import sys
from pathlib import Path
from datetime import datetime


def setup_logger(name="GCBChecker", level="INFO", log_file=None):
    """
    設置日誌記錄器
    
    Args:
        name: 記錄器名稱
        level: 日誌級別 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: 日誌文件路徑
    
    Returns:
        配置好的 logger 實例
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    
    # 清除已有的處理器
    logger.handlers.clear()
    
    # 日誌格式
    formatter = logging.Formatter(
        fmt='[%(asctime)s] %(levelname)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # 控制台處理器（始終打印）
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, level.upper(), logging.INFO))
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # 文件處理器（如果指定了日誌文件）
    if log_file:
        try:
            log_path = Path(log_file)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(getattr(logging, level.upper(), logging.DEBUG))
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except Exception as e:
            logger.warning(f"無法創建日誌文件 {log_file}: {str(e)}")
    
    return logger
