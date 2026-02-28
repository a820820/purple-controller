#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PURPLE Controller - 主控制器模块

该模块是 PURPLE Controller 的主入口，提供命令行交互界面，
整合所有功能模块，支持账号管理、自动登录等操作。

Author: PURPLE Controller Team
Date: 2026-03-01
"""

import os
import sys
import getpass
from pathlib import Path
from typing import Optional, List

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 导入核心模块
from core.config import ConfigManager, get_config_manager
from core.crypto import CryptoManager, generate_secure_password
from core.account_manager import AccountManager, Account, AccountAlreadyExistsError
from core.purple_api import PurpleAPI, PurpleStatus
from core.auto_login import AutoLogin, CoordinateTester, LoginCoordinates


class PurpleController:
    """
    PURPLE Controller 主控制器类
    
    整合所有功能模块，提供统一的命令行交互界面。
    
    Attributes:
        config: 配置管理器
        crypto: 加密管理器
        account_manager: 账号管理器
        purple_api: PURPLE 平台 API
        auto_login: 自动登录器
    """
    
    def __init__(self):
        """初始化控制器"""
        self.config: Optional[ConfigManager] = None
        self.crypto: Optional[CryptoManager] = None
        self.account_manager: Optional[AccountManager] = None
        self.purple_api: Optional[PurpleAPI] = None
        self.auto_login: Optional[AutoLogin] = None
        
        self._initialized = False
    
    def initialize(self, master_password: Optional[str] = None) -> bool:
        """
        初始化所有模块
        
        Args:
            master_password: 主密码，如果为 None 则尝试从会话获取
            
        Returns:
            初始化成功返回 True
        """
        try:
            # 1. 初始化配置管理器
            print("[初始化] 加载配置...")
            self.config = get_config_manager()
            
            # 2. 初始化加密管理器
            print("[初始化] 初始化加密模块...")
            if master_password is None:
                # 尝试从环境变量获取
                master_password = os.environ.get('PURPLE_MASTER_PASSWORD')
                if not master_password:
                    print("[警告] 未提供主密码，加密功能将受限")
                    # 创建一个临时加密管理器（仅用于演示）
                    master_password = "temp_password_please_change"
            
            self.crypto = CryptoManager(master_password)
            
            # 3. 初始化账号管理器
            print("[初始化] 加载账号数据...")
            self.account_manager = AccountManager(
                config_manager=self.config,
                crypto_manager=self.crypto
            )
            
            # 4. 初始化 PURPLE API
            print("[初始化] 初始化 PURPLE API...")
            self.purple_api = PurpleAPI(config_manager=self.config)
            
            # 5. 初始化自动登录器
            print("[初始化] 初始化自动登录模块...")
            self.auto_login = AutoLogin(config_manager=self.config)
            
            self._initialized = True
            print("[初始化] 完成！")
            return True
            
        except Exception as e:
            print(f"[错误] 初始化失败: {e}")
            return False
    
    def show_banner(self) -> None:
        """显示程序横幅"""
        banner = """
╔══════════════════════════════════════════════════════════════╗
║                                                              ║
║              PURPLE Controller - 游戏账号管理器               ║
║                                                              ║
║                  支持自动登录 PURPLE 平台                     ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
        """
        print(banner)
    
    def show_menu(self) -> None:
        """显示主菜单"""
        print("\n" + "=" * 50)
        print("主菜单")
        print("=" * 50)
        print("1. 账号管理")
        print("2. PURPLE 平台控制")
        print("3. 自动登录")
        print("4. 坐标配置")
        print("5. 系统设置")
        print("0. 退出程序")
        print("-" * 50)
    
    def show_account_menu(self) -> None:
        """显示账号管理子菜单"""
        print("\n" + "-" * 50)
        print("账号管理")
        print("-" * 50)
        print("1. 查看所有账号")
        print("2. 添加新账号")
        print("3. 删除账号")
        print("4. 修改账号")
        print("5. 搜索账号")
        print("0. 返回主菜单")
        print("-" * 50)
    
    def show_purple_menu(self) -> None:
        """显示 PURPLE 平台控制子菜单"""
        print("\n" + "-" * 50)
        print("PURPLE 平台控制")
        print("-" * 50)
        print("1. 检查安装状态")
        print("2. 检查运行状态")
        print("3. 启动 PURPLE")
        print("4. 关闭 PURPLE")
        print("5. 重启 PURPLE")
        print("0. 返回主菜单")
        print("-" * 50)
    
    def show_autologin_menu(self) -> None:
        """显示自动登录子菜单"""
        print("\n" + "-" * 50)
        print("自动登录")
        print("-" * 50)
        print("1. 执行自动登录")
        print("2. 测试坐标")
        print("3. 校准坐标")
        print("4. 查看当前坐标")
        print("0. 返回主菜单")
        print("-" * 50)
    
    def list_accounts(self) -> None:
        """列出所有账号"""
        if not self.account_manager:
            print("[错误] 账号管理器未初始化")
            return
        
        accounts = self.account_manager.get_all_accounts()
        
        if not accounts:
            print("\n[信息] 暂无账号，请先添加账号")
            return
        
        print("\n" + "=" * 80)
        print(f"{'序号':<6}{'昵称':<20}{'用户名':<20}{'游戏':<15}{'服务器':<15}")
        print("-" * 80)
        
        for i, acc in enumerate(accounts, 1):
            nickname = acc.nickname[:18] + ".." if len(acc.nickname) > 20 else acc.nickname
            username = acc.username[:18] + ".." if len(acc.username) > 20 else acc.username
            game = acc.game[:13] + ".." if len(acc.game) > 15 else acc.game
            server = acc.server[:13] + ".." if len(acc.server) > 15 else acc.server
            print(f"{i:<6}{nickname:<20}{username:<20}{game:<15}{server:<15}")
        
        print("=" * 80)
        print(f"共 {len(accounts)} 个账号")
    
    def add_account(self) -> None:
        """添加新账号"""
        print("\n[添加账号]")
        print("-" * 40)
        
        try:
            username = input("用户名: ").strip()
            if not username:
                print("[错误] 用户名不能为空")
                return
            
            # 检查是否已存在
            if self.account_manager.account_exists(username):
                print(f"[错误] 账号 '{username}' 已存在")
                return
            
            password = getpass.getpass("密码: ").strip()
            if not password:
                print("[错误] 密码不能为空")
                return
            
            nickname = input("昵称 (可选，默认使用用户名): ").strip()
            game = input("游戏名称 (可选): ").strip()
            server = input("服务器名称 (可选): ").strip()
            
            account = self.account_manager.add_account(
                username=username,
                password=password,
                nickname=nickname or username,
                game=game,
                server=server
            )
            
            print(f"\n[成功] 账号添加成功: {account.nickname}")
            
        except AccountAlreadyExistsError as e:
            print(f"[错误] {e}")
        except Exception as e:
            print(f"[错误] 添加账号失败: {e}")
    
    def delete_account(self) -> None:
        """删除账号"""
        self.list_accounts()
        
        accounts = self.account_manager.get_all_accounts()
        if not accounts:
            return
        
        try:
            choice = input("\n输入要删除的账号序号 (0 取消): ").strip()
            if choice == "0":
                return
            
            idx = int(choice) - 1
            if idx < 0 or idx >= len(accounts):
                print("[错误] 无效的序号")
                return
            
            account = accounts[idx]
            confirm = input(f"确认删除账号 '{account.nickname}'? (y/n): ").lower()
            
            if confirm == 'y':
                if self.account_manager.remove_account(account.id):
                    print(f"[成功] 账号 '{account.nickname}' 已删除")
                else:
                    print("[错误] 删除失败")
            else:
                print("已取消")
                
        except ValueError:
            print("[错误] 请输入有效的数字")
        except Exception as e:
            print(f"[错误] {e}")
    
    def check_purple_status(self) -> None:
        """检查 PURPLE 状态"""
        if not self.purple_api:
            print("[错误] PURPLE API 未初始化")
            return
        
        print("\n[PURPLE 状态检查]")
        print("-" * 40)
        
        # 检查安装
        if self.purple_api.is_installed():
            print(f"✓ 已安装")
            print(f"  安装路径: {self.purple_api.install_path}")
        else:
            print(f"✗ 未安装")
            print(f"  预期路径: {self.purple_api.install_path}")
            return
        
        # 检查运行状态
        status = self.purple_api.get_status()
        print(f"  运行状态: {status.value}")
        
        if self.purple_api.is_running():
            info = self.purple_api.get_process_info()
            if info:
                print(f"  进程 PID: {info['pid']}")
                print(f"  内存使用: {info['memory_mb']} MB")
                print(f"  运行时间: {info['uptime_seconds']} 秒")
    
    def launch_purple(self) -> None:
        """启动 PURPLE"""
        if not self.purple_api:
            print("[错误] PURPLE API 未初始化")
            return
        
        print("\n[启动 PURPLE]")
        print("-" * 40)
        
        try:
            success, message = self.purple_api.launch(timeout=30)
            if success:
                print(f"✓ {message}")
            else:
                print(f"✗ {message}")
        except Exception as e:
            print(f"[错误] 启动失败: {e}")
    
    def kill_purple(self) -> None:
        """关闭 PURPLE"""
        if not self.purple_api:
            print("[错误] PURPLE API 未初始化")
            return
        
        print("\n[关闭 PURPLE]")
        print("-" * 40)
        
        if not self.purple_api.is_running():
            print("[信息] PURPLE 未在运行")
            return
        
        confirm = input("确认关闭 PURPLE? (y/n): ").lower()
        if confirm != 'y':
            print("已取消")
            return
        
        success, count = self.purple_api.kill(force=True)
        if success:
            print(f"✓ 已关闭 {count} 个进程")
        else:
            print("✗ 关闭失败")
    
    def perform_auto_login(self) -> None:
        """执行自动登录"""
        if not self.account_manager or not self.auto_login:
            print("[错误] 模块未初始化")
            return
        
        # 列出账号供选择
        self.list_accounts()
        accounts = self.account_manager.get_all_accounts()
        
        if not accounts:
            return
        
        try:
            choice = input("\n选择要登录的账号序号 (0 取消): ").strip()
            if choice == "0":
                return
            
            idx = int(choice) - 1
            if idx < 0 or idx >= len(accounts):
                print("[错误] 无效的序号")
                return
            
            account = accounts[idx]
            
            # 确认登录
            print(f"\n准备登录账号: {account.nickname}")
            print(f"用户名: {account.username}")
            
            # 检查 PURPLE 是否运行
            if not self.purple_api.is_running():
                print("\nPURPLE 未运行，是否先启动?")
                start = input("输入 y 启动 (y/n): ").lower()
                if start == 'y':
                    self.launch_purple()
                    print("等待 PURPLE 启动...")
                    import time
                    time.sleep(5)
            
            # 确认坐标已配置
            print("\n[警告] 请确保已正确配置登录界面坐标！")
            print("当前坐标:")
            coords = self.auto_login.coordinates
            print(f"  用户名框: ({coords.username_x}, {coords.username_y})")
            print(f"  密码框: ({coords.password_x}, {coords.password_y})")
            print(f"  登录按钮: ({coords.login_button_x}, {coords.login_button_y})")
            
            confirm = input("\n坐标是否正确? (y/n): ").lower()
            if confirm != 'y':
                print("请先校准坐标（主菜单 -> 4. 坐标配置）")
                return
            
            # 执行登录
            print("\n[执行自动登录]")
            print("3 秒后开始...")
            import time
            time.sleep(3)
            
            success, message = self.auto_login.login(
                username=account.username,
                password=account.password
            )
            
            if success:
                print(f"✓ {message}")
                # 更新最后登录时间
                self.account_manager.update_last_login(account.id)
            else:
                print(f"✗ {message}")
                
        except ValueError:
            print("[错误] 请输入有效的数字")
        except Exception as e:
            print(f"[错误] {e}")
    
    def configure_coordinates(self) -> None:
        """配置登录坐标"""
        print("\n[坐标配置]")
        print("-" * 40)
        
        tester = CoordinateTester()
        
        print("1. 交互式校准坐标（绝对坐标）")
        print("2. 窗口绑定校准（推荐 - 自动查找窗口）")
        print("3. 手动输入坐标")
        print("4. 测试当前坐标")
        print("5. 查看当前坐标")
        print("6. 切换窗口绑定模式")
        print("0. 返回")
        
        choice = input("\n选择操作: ").strip()
        
        if choice == "1":
            coords = tester.interactive_calibration()
            self.auto_login.coordinates = coords
            self.auto_login.save_coordinates()
            print("\n✓ 坐标已保存")
            
        elif choice == "2":
            print("\n[窗口绑定校准]")
            print("此模式将自动查找 PURPLE 窗口并使用相对坐标。")
            print("确保 PURPLE 登录界面已经打开。\n")
            
            try:
                coords = tester.interactive_window_calibration()
                self.auto_login.coordinates = coords
                self.auto_login.save_coordinates()
                print("\n✓ 窗口绑定坐标已保存")
                print("提示: 使用相对坐标后，即使移动窗口也能正常登录！")
            except Exception as e:
                print(f"[错误] 窗口绑定校准失败: {e}")
            
        elif choice == "3":
            print("\n请输入坐标值:")
            try:
                coords = LoginCoordinates()
                coords.username_x = int(input("用户名框 X: "))
                coords.username_y = int(input("用户名框 Y: "))
                coords.password_x = int(input("密码框 X: "))
                coords.password_y = int(input("密码框 Y: "))
                coords.login_button_x = int(input("登录按钮 X: "))
                coords.login_button_y = int(input("登录按钮 Y: "))
                
                self.auto_login.coordinates = coords
                self.auto_login.save_coordinates()
                print("\n✓ 坐标已保存")
            except ValueError:
                print("[错误] 请输入有效的数字")
                
        elif choice == "4":
            tester.test_coordinates(self.auto_login.coordinates)
            
        elif choice == "5":
            coords = self.auto_login.coordinates
            print("\n当前坐标配置:")
            print(f"  窗口绑定模式: {'开启' if coords.use_relative else '关闭'}")
            if coords.use_relative:
                print(f"  窗口标题: {coords.window_title}")
            print(f"  用户名框: ({coords.username_x}, {coords.username_y})")
            print(f"  密码框: ({coords.password_x}, {coords.password_y})")
            print(f"  登录按钮: ({coords.login_button_x}, {coords.login_button_y})")
            
        elif choice == "6":
            coords = self.auto_login.coordinates
            current = coords.use_relative
            coords.use_relative = not current
            self.auto_login.save_coordinates()
            status = "开启" if coords.use_relative else "关闭"
            print(f"\n✓ 窗口绑定模式已{status}")
            if coords.use_relative:
                print("提示: 确保 PURPLE 窗口标题包含 'PURPLE'")
        
        else:
            return
    
    def handle_account_menu(self) -> bool:
        """处理账号管理菜单"""
        while True:
            self.show_account_menu()
            choice = input("请选择操作: ").strip()
            
            if choice == "1":
                self.list_accounts()
            elif choice == "2":
                self.add_account()
            elif choice == "3":
                self.delete_account()
            elif choice == "4":
                print("[提示] 修改功能暂未实现，请删除后重新添加")
            elif choice == "5":
                print("[提示] 搜索功能暂未实现")
            elif choice == "0":
                return True
            else:
                print("[错误] 无效的选择")
        
        return True
    
    def handle_purple_menu(self) -> bool:
        """处理 PURPLE 平台控制菜单"""
        while True:
            self.show_purple_menu()
            choice = input("请选择操作: ").strip()
            
            if choice == "1":
                self.check_purple_status()
            elif choice == "2":
                self.check_purple_status()
            elif choice == "3":
                self.launch_purple()
            elif choice == "4":
                self.kill_purple()
            elif choice == "5":
                print("[提示] 重启功能暂未实现")
            elif choice == "0":
                return True
            else:
                print("[错误] 无效的选择")
        
        return True
    
    def handle_autologin_menu(self) -> bool:
        """处理自动登录菜单"""
        while True:
            self.show_autologin_menu()
            choice = input("请选择操作: ").strip()
            
            if choice == "1":
                self.perform_auto_login()
            elif choice == "2":
                tester = CoordinateTester()
                tester.test_coordinates(self.auto_login.coordinates)
            elif choice == "3":
                self.configure_coordinates()
            elif choice == "4":
                coords = self.auto_login.coordinates
                print("\n当前坐标配置:")
                print(f"  用户名框: ({coords.username_x}, {coords.username_y})")
                print(f"  密码框: ({coords.password_x}, {coords.password_y})")
                print(f"  登录按钮: ({coords.login_button_x}, {coords.login_button_y})")
            elif choice == "0":
                return True
            else:
                print("[错误] 无效的选择")
        
        return True
    
    def run(self) -> None:
        """运行主程序循环"""
        self.show_banner()
        
        # 请求主密码
        print("请输入主密码以解锁加密功能")
        print("（首次使用可直接按 Enter 使用默认密码）")
        master_password = getpass.getpass("主密码: ").strip()
        
        # 初始化
        if not self.initialize(master_password or None):
            print("\n[错误] 初始化失败，程序退出")
            return
        
        # 主循环
        while True:
            self.show_menu()
            choice = input("请选择操作: ").strip()
            
            if choice == "1":
                if not self.handle_account_menu():
                    break
            elif choice == "2":
                if not self.handle_purple_menu():
                    break
            elif choice == "3":
                if not self.handle_autologin_menu():
                    break
            elif choice == "4":
                self.configure_coordinates()
            elif choice == "5":
                print("[提示] 系统设置功能暂未实现")
            elif choice == "0":
                print("\n感谢使用 PURPLE Controller，再见！")
                break
            else:
                print("[错误] 无效的选择，请重新输入")


def main():
    """程序入口"""
    try:
        controller = PurpleController()
        controller.run()
    except KeyboardInterrupt:
        print("\n\n程序被用户中断")
    except Exception as e:
        print(f"\n[致命错误] {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("\n程序已退出")


if __name__ == "__main__":
    main()
