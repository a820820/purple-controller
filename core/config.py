#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PURPLE Controller - 配置管理模块

该模块负责管理应用程序的配置文件，包括：
- 读取和保存 JSON 格式的配置文件
- 提供默认配置（purple 路径、安全设置、GUI设置）
- 配置验证和错误处理

Author: PURPLE Controller Team
Date: 2026-03-01
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional


class ConfigManager:
    """
    配置管理器类
    
    负责管理应用程序的配置文件，支持配置的读取、保存和更新。
    配置文件使用 JSON 格式存储。
    
    Attributes:
        config_path (Path): 配置文件的路径
        config (Dict[str, Any]): 当前加载的配置字典
    """
    
    # 默认配置模板
    DEFAULT_CONFIG: Dict[str, Any] = {
        # Purple 应用程序路径配置
        "purple": {
            "executable_path": "/usr/bin/purple",  # Purple 可执行文件路径
            "config_dir": "~/.purple",              # Purple 配置目录
            "data_dir": "~/.local/share/purple",    # Purple 数据目录
            "log_dir": "~/.local/share/purple/logs" # Purple 日志目录
        },
        # 安全设置
        "security": {
            "encryption_enabled": True,             # 是否启用加密
            "key_derivation_iterations": 100000,    # 密钥派生迭代次数（PBKDF2）
            "session_timeout_minutes": 30,          # 会话超时时间（分钟）
            "auto_lock_enabled": True,              # 是否启用自动锁定
            "password_min_length": 8,               # 密码最小长度
            "require_master_password": True         # 是否需要主密码
        },
        # GUI 设置
        "gui": {
            "theme": "dark",                        # 界面主题（dark/light）
            "language": "zh_CN",                    # 界面语言
            "window_width": 1200,                   # 窗口默认宽度
            "window_height": 800,                   # 窗口默认高度
            "sidebar_width": 250,                   # 侧边栏宽度
            "font_size": 14,                        # 字体大小
            "show_tooltips": True,                  # 是否显示工具提示
            "minimize_to_tray": True,               # 最小化到系统托盘
            "start_minimized": False                # 启动时最小化
        },
        # 应用程序设置
        "app": {
            "version": "1.0.0",                     # 应用程序版本
            "auto_update_check": True,              # 自动检查更新
            "backup_enabled": True,                 # 启用自动备份
            "backup_interval_hours": 24,            # 备份间隔（小时）
            "max_backup_count": 10                  # 最大备份数量
        }
    }
    
    def __init__(self, config_path: Optional[str] = None):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路径，如果为 None，则使用默认路径
                        ~/.config/purple-controller/config.json
        """
        if config_path is None:
            # 使用默认配置文件路径
            home_dir = Path.home()
            config_dir = home_dir / ".config" / "purple-controller"
            config_dir.mkdir(parents=True, exist_ok=True)
            self.config_path = config_dir / "config.json"
        else:
            self.config_path = Path(config_path)
            # 确保配置文件的父目录存在
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 初始化配置字典
        self.config: Dict[str, Any] = {}
        
        # 加载配置
        self.load()
    
    def load(self) -> None:
        """
        从文件加载配置
        
        如果配置文件不存在，则创建默认配置并保存。
        如果配置文件格式错误，则使用默认配置并尝试备份原文件。
        
        Raises:
            PermissionError: 当没有权限读取配置文件时
        """
        if not self.config_path.exists():
            # 配置文件不存在，创建默认配置
            self.config = self.DEFAULT_CONFIG.copy()
            self.save()
            return
        
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                loaded_config = json.load(f)
            
            # 合并加载的配置和默认配置（确保新字段存在）
            self.config = self._merge_config(self.DEFAULT_CONFIG.copy(), loaded_config)
            
        except json.JSONDecodeError as e:
            # JSON 解析错误，备份原文件并使用默认配置
            backup_path = self._backup_corrupted_config()
            print(f"警告: 配置文件格式错误 ({e})，已备份到 {backup_path}")
            self.config = self.DEFAULT_CONFIG.copy()
            self.save()
            
        except PermissionError:
            print(f"错误: 没有权限读取配置文件 {self.config_path}")
            # 使用默认配置但不保存
            self.config = self.DEFAULT_CONFIG.copy()
            raise
    
    def save(self) -> None:
        """
        保存配置到文件
        
        配置将以格式化的 JSON 格式写入文件。
        
        Raises:
            PermissionError: 当没有权限写入配置文件时
            OSError: 当发生其他 I/O 错误时
        """
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
        except PermissionError:
            print(f"错误: 没有权限写入配置文件 {self.config_path}")
            raise
        except OSError as e:
            print(f"错误: 保存配置文件时发生 I/O 错误: {e}")
            raise
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置项的值
        
        支持使用点号分隔的嵌套键，例如 "purple.executable_path"
        
        Args:
            key: 配置项的键，支持嵌套键（如 "security.encryption_enabled"）
            default: 如果键不存在，返回的默认值
            
        Returns:
            配置项的值，如果不存在则返回 default
        """
        keys = key.split('.')
        value = self.config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def set(self, key: str, value: Any) -> None:
        """
        设置配置项的值
        
        支持使用点号分隔的嵌套键，例如 "purple.executable_path"
        如果嵌套路径不存在，会自动创建中间字典。
        
        Args:
            key: 配置项的键，支持嵌套键（如 "security.encryption_enabled"）
            value: 要设置的值
        """
        keys = key.split('.')
        config = self.config
        
        # 遍历到倒数第二个键，确保路径存在
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        # 设置最终值
        config[keys[-1]] = value
    
    def reset_to_default(self) -> None:
        """
        重置配置为默认值
        
        这将覆盖所有当前配置，并立即保存到文件。
        """
        self.config = self.DEFAULT_CONFIG.copy()
        self.save()
    
    def get_all(self) -> Dict[str, Any]:
        """
        获取所有配置的副本
        
        Returns:
            当前配置的深拷贝字典
        """
        import copy
        return copy.deepcopy(self.config)
    
    def _merge_config(self, default: Dict[str, Any], loaded: Dict[str, Any]) -> Dict[str, Any]:
        """
        递归合并配置
        
        将加载的配置合并到默认配置中，确保新添加的默认字段存在。
        
        Args:
            default: 默认配置字典
            loaded: 从文件加载的配置字典
            
        Returns:
            合并后的配置字典
        """
        for key, value in loaded.items():
            if key in default and isinstance(default[key], dict) and isinstance(value, dict):
                default[key] = self._merge_config(default[key], value)
            else:
                default[key] = value
        return default
    
    def _backup_corrupted_config(self) -> Path:
        """
        备份损坏的配置文件
        
        Returns:
            备份文件的路径
        """
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self.config_path.parent / f"config_backup_{timestamp}.json"
        
        try:
            import shutil
            shutil.copy2(self.config_path, backup_path)
        except Exception:
            # 如果复制失败，尝试直接重命名
            backup_path = self.config_path.parent / f"config_corrupted_{timestamp}.json"
            self.config_path.rename(backup_path)
        
        return backup_path
    
    def __repr__(self) -> str:
        """返回配置管理器的字符串表示"""
        return f"ConfigManager(config_path='{self.config_path}')"


# 全局配置管理器实例（单例模式）
_config_manager: Optional[ConfigManager] = None


def get_config_manager(config_path: Optional[str] = None) -> ConfigManager:
    """
    获取全局配置管理器实例
    
    使用单例模式确保整个应用程序使用同一个配置管理器实例。
    
    Args:
        config_path: 配置文件路径，仅在首次调用时有效
        
    Returns:
        ConfigManager 实例
    """
    global _config_manager
    if _config_manager is None:
        _config_manager = ConfigManager(config_path)
    return _config_manager


# 便捷函数
def get(key: str, default: Any = None) -> Any:
    """便捷函数：获取配置项"""
    return get_config_manager().get(key, default)


def set(key: str, value: Any) -> None:
    """便捷函数：设置配置项"""
    get_config_manager().set(key, value)


def save() -> None:
    """便捷函数：保存配置"""
    get_config_manager().save()


def load() -> None:
    """便捷函数：重新加载配置"""
    get_config_manager().load()


if __name__ == "__main__":
    # 模块测试代码
    print("=" * 50)
    print("PURPLE Controller - 配置管理模块测试")
    print("=" * 50)
    
    # 创建临时测试配置
    test_config_path = "/tmp/purple-controller-test-config.json"
    
    # 测试 1: 创建新配置
    print("\n[测试 1] 创建新配置...")
    config = ConfigManager(test_config_path)
    print(f"配置文件路径: {config.config_path}")
    print(f"Purple 可执行路径: {config.get('purple.executable_path')}")
    print(f"加密启用状态: {config.get('security.encryption_enabled')}")
    print(f"GUI 主题: {config.get('gui.theme')}")
    
    # 测试 2: 修改配置
    print("\n[测试 2] 修改配置...")
    config.set("gui.theme", "light")
    config.set("security.session_timeout_minutes", 60)
    config.save()
    print(f"修改后的 GUI 主题: {config.get('gui.theme')}")
    print(f"修改后的会话超时: {config.get('security.session_timeout_minutes')} 分钟")
    
    # 测试 3: 重新加载配置
    print("\n[测试 3] 重新加载配置...")
    config2 = ConfigManager(test_config_path)
    print(f"重新加载后的 GUI 主题: {config2.get('gui.theme')}")
    
    # 测试 4: 获取不存在的键
    print("\n[测试 4] 获取不存在的键...")
    print(f"不存在的键 (默认None): {config.get('nonexistent.key')}")
    print(f"不存在的键 (默认'N/A'): {config.get('nonexistent.key', 'N/A')}")
    
    # 测试 5: 便捷函数
    print("\n[测试 5] 便捷函数测试...")
    set("app.version", "1.1.0")
    save()
    print(f"使用便捷函数获取版本: {get('app.version')}")
    
    # 清理测试文件
    print("\n[清理] 删除测试配置文件...")
    if os.path.exists(test_config_path):
        os.remove(test_config_path)
    
    print("\n" + "=" * 50)
    print("所有测试完成!")
    print("=" * 50)
