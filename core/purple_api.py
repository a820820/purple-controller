#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PURPLE Controller - PURPLE 平台交互模块

该模块提供与 PURPLE 游戏平台的交互功能，包括：
- 检测 PURPLE 是否已安装
- 检测 PURPLE 是否在运行
- 启动和关闭 PURPLE 客户端
- 支持 Windows 路径（如 E:\\aion2\\Purple）
- 使用 psutil 进行进程检测和管理

Author: PURPLE Controller Team
Date: 2026-03-01
"""

import os
import platform
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Any
from dataclasses import dataclass
from enum import Enum

import psutil

# 处理相对导入
try:
    from .config import ConfigManager
except ImportError:
    # 直接运行时的备用导入
    sys.path.insert(0, str(Path(__file__).parent))
    from config import ConfigManager


class PurpleError(Exception):
    """PURPLE 平台交互相关的自定义异常基类"""
    pass


class PurpleNotInstalledError(PurpleError):
    """PURPLE 未安装时抛出的异常"""
    pass


class PurpleLaunchError(PurpleError):
    """PURPLE 启动失败时抛出的异常"""
    pass


class PurpleProcessError(PurpleError):
    """PURPLE 进程操作失败时抛出的异常"""
    pass


class PurpleStatus(Enum):
    """PURPLE 客户端状态枚举"""
    NOT_INSTALLED = "not_installed"      # 未安装
    NOT_RUNNING = "not_running"          # 已安装但未运行
    RUNNING = "running"                  # 正在运行
    LAUNCHING = "launching"              # 正在启动中
    ERROR = "error"                      # 发生错误


@dataclass
class PurpleProcessInfo:
    """PURPLE 进程信息数据类"""
    pid: int                    # 进程ID
    name: str                   # 进程名称
    status: str                 # 进程状态
    create_time: float          # 创建时间（时间戳）
    memory_mb: float           # 内存使用（MB）
    cpu_percent: float         # CPU使用率
    exe_path: Optional[str]    # 可执行文件路径


class PurpleAPI:
    """
    PURPLE 平台 API 类
    
    提供与 PURPLE 游戏平台的完整交互功能。
    支持 Windows 和 Linux 平台（Windows 为主）。
    
    Attributes:
        install_path (Path): PURPLE 安装路径
        launcher_name (str): 启动器文件名
        launcher_path (Path): 启动器完整路径
        process_names (List[str]): 要检测的 PURPLE 相关进程名列表
        _launched_process (Optional[subprocess.Popen]): 启动的进程对象
    """
    
    # 默认安装路径（Windows）
    DEFAULT_INSTALL_PATHS = [
        r"E:\aion2\Purple",           # 默认安装路径
        r"C:\Program Files\Purple",   # 程序文件目录
        r"C:\Program Files (x86)\Purple",
        r"D:\Purple",
        r"D:\Games\Purple",
    ]
    
    # PURPLE 相关进程名（用于检测是否在运行）
    PURPLE_PROCESS_NAMES = [
        "purple.exe",
        "purplelauncher.exe",
        "purplelauncher",
        "purple",
        "plaync.exe",
        "plaync",
    ]
    
    def __init__(self, 
                 install_path: Optional[str] = None,
                 launcher_name: str = "PurpleLauncher.exe",
                 config_manager: Optional[ConfigManager] = None):
        """
        初始化 PURPLE API
        
        Args:
            install_path: PURPLE 安装路径，如果为 None 则尝试自动检测
            launcher_name: 启动器文件名
            config_manager: 配置管理器实例（用于从配置读取路径）
            
        Note:
            如果提供了 config_manager，会优先从中读取 purple.executable_path
        """
        self._config = config_manager
        self.launcher_name = launcher_name
        self._launched_process: Optional[subprocess.Popen] = None
        
        # 确定安装路径
        if install_path:
            self.install_path = Path(install_path)
        elif config_manager:
            # 从配置读取
            config_path = config_manager.get("purple.executable_path")
            if config_path and config_path != "/usr/bin/purple":
                # 配置中的路径是启动器路径，取其父目录
                self.install_path = Path(config_path).parent
            else:
                self.install_path = self._detect_install_path()
        else:
            self.install_path = self._detect_install_path()
        
        # 设置启动器路径
        self.launcher_path = self.install_path / self.launcher_name
        
        # 如果默认启动器不存在，尝试其他可能的启动器名称
        if not self.launcher_path.exists():
            alternative_names = [
                "Purple.exe",
                "launcher.exe",
                "start.exe",
                "PlayNC.exe"
            ]
            for alt_name in alternative_names:
                alt_path = self.install_path / alt_name
                if alt_path.exists():
                    self.launcher_name = alt_name
                    self.launcher_path = alt_path
                    break
    
    def _detect_install_path(self) -> Path:
        """
        自动检测 PURPLE 安装路径
        
        遍历默认路径列表，查找存在的安装目录。
        
        Returns:
            检测到的安装路径，如果未找到则返回第一个默认路径
        """
        for path_str in self.DEFAULT_INSTALL_PATHS:
            path = Path(path_str)
            if path.exists() and path.is_dir():
                # 检查目录中是否有启动器或主要可执行文件
                for proc_name in self.PURPLE_PROCESS_NAMES:
                    exe_path = path / proc_name
                    if exe_path.exists():
                        return path
        
        # 如果都没找到，返回第一个默认路径
        return Path(self.DEFAULT_INSTALL_PATHS[0])
    
    def is_installed(self) -> bool:
        """
        检查 PURPLE 是否已安装
        
        检查安装目录和启动器文件是否存在。
        
        Returns:
            已安装返回 True，否则返回 False
        """
        # 检查安装目录是否存在
        if not self.install_path.exists():
            return False
        
        # 检查启动器是否存在
        if self.launcher_path.exists():
            return True
        
        # 检查是否有其他 PURPLE 相关文件
        for proc_name in self.PURPLE_PROCESS_NAMES:
            if (self.install_path / proc_name).exists():
                return True
        
        return False
    
    def get_install_path(self) -> Optional[Path]:
        """
        获取 PURPLE 安装路径
        
        Returns:
            安装路径，如果未安装返回 None
        """
        if self.is_installed():
            return self.install_path
        return None
    
    def is_running(self) -> bool:
        """
        检查 PURPLE 是否在运行
        
        使用 psutil 遍历系统进程，检查是否有 PURPLE 相关进程在运行。
        
        Returns:
            正在运行返回 True，否则返回 False
        """
        return len(self.get_running_processes()) > 0
    
    def get_running_processes(self) -> List[PurpleProcessInfo]:
        """
        获取所有运行的 PURPLE 相关进程信息
        
        Returns:
            PurpleProcessInfo 对象列表
        """
        processes = []
        
        for proc in psutil.process_iter(['pid', 'name', 'status', 'create_time']):
            try:
                proc_info = proc.info
                proc_name = proc_info['name'].lower() if proc_info['name'] else ""
                
                # 检查是否是 PURPLE 相关进程
                is_purple = any(
                    purple_name.lower() in proc_name 
                    for purple_name in self.PURPLE_PROCESS_NAMES
                )
                
                if is_purple:
                    # 获取更详细的信息
                    try:
                        p = psutil.Process(proc_info['pid'])
                        memory_info = p.memory_info()
                        exe_path = p.exe() if hasattr(p, 'exe') else None
                        
                        processes.append(PurpleProcessInfo(
                            pid=proc_info['pid'],
                            name=proc_info['name'],
                            status=proc_info['status'],
                            create_time=proc_info['create_time'],
                            memory_mb=memory_info.rss / (1024 * 1024),
                            cpu_percent=p.cpu_percent(interval=0.1),
                            exe_path=exe_path
                        ))
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        # 进程可能已结束或无权限访问
                        processes.append(PurpleProcessInfo(
                            pid=proc_info['pid'],
                            name=proc_info['name'],
                            status=proc_info['status'],
                            create_time=proc_info['create_time'],
                            memory_mb=0.0,
                            cpu_percent=0.0,
                            exe_path=None
                        ))
                        
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                # 进程已结束或无权限访问
                continue
        
        return processes
    
    def get_status(self) -> PurpleStatus:
        """
        获取 PURPLE 客户端状态
        
        Returns:
            PurpleStatus 枚举值
        """
        if not self.is_installed():
            return PurpleStatus.NOT_INSTALLED
        
        if self.is_running():
            return PurpleStatus.RUNNING
        
        return PurpleStatus.NOT_RUNNING
    
    def launch(self, 
               timeout: int = 30,
               wait_for_window: bool = False) -> Tuple[bool, str]:
        """
        启动 PURPLE 客户端
        
        Args:
            timeout: 启动超时时间（秒）
            wait_for_window: 是否等待窗口出现（需要额外的库支持）
            
        Returns:
            (是否成功, 消息) 元组
            
        Raises:
            PurpleNotInstalledError: PURPLE 未安装时
            PurpleLaunchError: 启动失败时
        """
        # 检查是否已安装
        if not self.is_installed():
            error_msg = f"PURPLE 未安装，路径: {self.install_path}"
            raise PurpleNotInstalledError(error_msg)
        
        # 检查是否已经在运行
        if self.is_running():
            return True, "PURPLE 已经在运行"
        
        # 检查启动器是否存在
        if not self.launcher_path.exists():
            # 尝试查找其他可执行文件
            found_launcher = False
            for proc_name in self.PURPLE_PROCESS_NAMES:
                alt_path = self.install_path / proc_name
                if alt_path.exists():
                    self.launcher_path = alt_path
                    found_launcher = True
                    break
            
            if not found_launcher:
                error_msg = f"找不到 PURPLE 启动器: {self.launcher_path}"
                raise PurpleLaunchError(error_msg)
        
        try:
            # 启动 PURPLE
            # 使用 Popen 以便非阻塞启动
            self._launched_process = subprocess.Popen(
                str(self.launcher_path),
                cwd=str(self.install_path),
                shell=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if platform.system() == "Windows" else 0
            )
            
            # 等待进程启动
            start_time = time.time()
            while time.time() - start_time < timeout:
                if self.is_running():
                    return True, "PURPLE 启动成功"
                
                # 检查启动的进程是否已退出
                if self._launched_process.poll() is not None:
                    exit_code = self._launched_process.returncode
                    raise PurpleLaunchError(f"PURPLE 进程异常退出，退出码: {exit_code}")
                
                time.sleep(0.5)
            
            # 超时
            raise PurpleLaunchError(f"PURPLE 启动超时（{timeout}秒）")
            
        except PurpleLaunchError:
            raise
        except Exception as e:
            raise PurpleLaunchError(f"启动 PURPLE 失败: {str(e)}") from e
    
    def launch_async(self) -> Tuple[bool, str]:
        """
        异步启动 PURPLE（不等待启动完成）
        
        Returns:
            (是否成功启动进程, 消息) 元组
        """
        if not self.is_installed():
            return False, f"PURPLE 未安装: {self.install_path}"
        
        if self.is_running():
            return True, "PURPLE 已经在运行"
        
        try:
            self._launched_process = subprocess.Popen(
                str(self.launcher_path),
                cwd=str(self.install_path),
                shell=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if platform.system() == "Windows" else 0
            )
            
            return True, "PURPLE 启动命令已发送"
            
        except Exception as e:
            return False, f"启动失败: {str(e)}"
    
    def kill(self, force: bool = True) -> Tuple[bool, int]:
        """
        关闭 PURPLE 客户端
        
        Args:
            force: 是否强制终止（True 使用 kill，False 尝试优雅终止）
            
        Returns:
            (是否成功, 终止的进程数) 元组
        """
        processes = self.get_running_processes()
        killed_count = 0
        
        for proc_info in processes:
            try:
                proc = psutil.Process(proc_info.pid)
                
                if force:
                    proc.kill()
                else:
                    proc.terminate()
                    # 等待进程结束
                    proc.wait(timeout=5)
                
                killed_count += 1
                
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            except psutil.TimeoutExpired:
                # 优雅终止超时，强制终止
                try:
                    proc.kill()
                    killed_count += 1
                except:
                    pass
        
        success = killed_count > 0 or not self.is_running()
        return success, killed_count
    
    def kill_async(self) -> Tuple[bool, List[int]]:
        """
        异步关闭 PURPLE（发送终止信号后不等待）
        
        Returns:
            (是否发送成功, 发送信号的进程ID列表) 元组
        """
        processes = self.get_running_processes()
        pids = []
        
        for proc_info in processes:
            try:
                proc = psutil.Process(proc_info.pid)
                proc.terminate()
                pids.append(proc_info.pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        
        return len(pids) > 0, pids
    
    def restart(self, timeout: int = 30) -> Tuple[bool, str]:
        """
        重启 PURPLE 客户端
        
        Args:
            timeout: 启动超时时间（秒）
            
        Returns:
            (是否成功, 消息) 元组
        """
        # 先关闭
        if self.is_running():
            success, count = self.kill(force=True)
            if success:
                # 等待进程完全结束
                time.sleep(2)
        
        # 再启动
        return self.launch(timeout=timeout)
    
    def get_process_info(self) -> Optional[Dict[str, Any]]:
        """
        获取 PURPLE 进程的详细信息
        
        Returns:
            进程信息字典，如果没有运行返回 None
        """
        processes = self.get_running_processes()
        if not processes:
            return None
        
        # 返回主进程的信息（内存使用最大的）
        main_proc = max(processes, key=lambda p: p.memory_mb)
        
        return {
            "pid": main_proc.pid,
            "name": main_proc.name,
            "status": main_proc.status,
            "memory_mb": round(main_proc.memory_mb, 2),
            "cpu_percent": round(main_proc.cpu_percent, 2),
            "exe_path": main_proc.exe_path,
            "uptime_seconds": int(time.time() - main_proc.create_time) if main_proc.create_time else 0
        }
    
    def set_install_path(self, path: str) -> bool:
        """
        设置 PURPLE 安装路径
        
        Args:
            path: 新的安装路径
            
        Returns:
            设置成功返回 True
        """
        new_path = Path(path)
        if not new_path.exists():
            return False
        
        self.install_path = new_path
        self.launcher_path = self.install_path / self.launcher_name
        
        # 更新配置
        if self._config:
            self._config.set("purple.executable_path", str(self.launcher_path))
            self._config.save()
        
        return True
    
    def __repr__(self) -> str:
        """返回对象的字符串表示"""
        status = self.get_status()
        return f"PurpleAPI(path={self.install_path}, status={status.value})"


# 便捷函数

def create_purple_api(config_manager: Optional[ConfigManager] = None,
                      install_path: Optional[str] = None) -> PurpleAPI:
    """
    创建 PurpleAPI 实例的便捷函数
    
    Args:
        config_manager: 配置管理器实例
        install_path: 安装路径（可选）
        
    Returns:
        PurpleAPI 实例
    """
    return PurpleAPI(config_manager=config_manager, install_path=install_path)


def quick_launch(install_path: Optional[str] = None) -> Tuple[bool, str]:
    """
    快速启动 PURPLE 的便捷函数
    
    Args:
        install_path: 安装路径（可选）
        
    Returns:
        (是否成功, 消息) 元组
    """
    api = PurpleAPI(install_path=install_path)
    return api.launch()


def quick_kill() -> Tuple[bool, int]:
    """
    快速关闭 PURPLE 的便捷函数
    
    Returns:
        (是否成功, 终止的进程数) 元组
    """
    api = PurpleAPI()
    return api.kill(force=True)


if __name__ == "__main__":
    # 模块测试代码
    print("=" * 60)
    print("PURPLE Controller - PURPLE 平台交互模块测试")
    print("=" * 60)
    
    # 创建 API 实例
    print("\n[测试 1] 初始化 PurpleAPI...")
    api = PurpleAPI()
    print(f"✓ 安装路径: {api.install_path}")
    print(f"✓ 启动器路径: {api.launcher_path}")
    
    # 测试安装检测
    print("\n[测试 2] 检测安装状态...")
    is_installed = api.is_installed()
    print(f"✓ PURPLE 安装状态: {'已安装' if is_installed else '未安装'}")
    
    if is_installed:
        print(f"✓ 实际安装路径: {api.get_install_path()}")
    else:
        print("[信息] PURPLE 未安装，跳过运行相关测试")
    
    # 测试运行状态检测
    print("\n[测试 3] 检测运行状态...")
    status = api.get_status()
    print(f"✓ PURPLE 状态: {status.value}")
    print(f"✓ 是否运行: {api.is_running()}")
    
    # 获取进程信息
    if api.is_running():
        print("\n[测试 4] 获取进程信息...")
        processes = api.get_running_processes()
        print(f"✓ 发现的 PURPLE 进程数: {len(processes)}")
        
        for proc in processes:
            print(f"  - PID {proc.pid}: {proc.name} (内存: {proc.memory_mb:.1f} MB)")
        
        # 获取详细信息
        info = api.get_process_info()
        if info:
            print(f"✓ 主进程信息:")
            print(f"    PID: {info['pid']}")
            print(f"    状态: {info['status']}")
            print(f"    内存: {info['memory_mb']} MB")
            print(f"    CPU: {info['cpu_percent']}%")
            print(f"    运行时间: {info['uptime_seconds']} 秒")
    
    # 测试路径设置
    print("\n[测试 5] 路径设置测试...")
    custom_path = r"E:\aion2\Purple"
    api2 = PurpleAPI(install_path=custom_path)
    print(f"✓ 自定义路径: {api2.install_path}")
    print(f"✓ 路径存在: {api2.install_path.exists()}")
    
    # 测试配置管理器集成
    print("\n[测试 6] 配置管理器集成测试...")
    # 使用已导入的 ConfigManager
    test_config = ConfigManager("/tmp/purple-controller-test-config.json")
    test_config.set("purple.executable_path", r"E:\aion2\Purple\PurpleLauncher.exe")
    test_config.save()
    
    api3 = PurpleAPI(config_manager=test_config)
    print(f"✓ 从配置读取的路径: {api3.install_path}")
    
    # 清理测试文件
    if os.path.exists("/tmp/purple-controller-test-config.json"):
        os.remove("/tmp/purple-controller-test-config.json")
    
    print("\n" + "=" * 60)
    print("所有测试完成!")
    print("=" * 60)
    print("\n注意: 实际的启动/关闭测试需要在安装 PURPLE 的 Windows 系统上运行")
