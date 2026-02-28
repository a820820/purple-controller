#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PURPLE Controller - 账号管理模块

该模块负责管理游戏账号的增删改查操作，支持密码的加密存储。
使用 CryptoManager 进行加密解密操作，确保账号密码安全。

Author: PURPLE Controller Team
Date: 2026-03-01
"""

import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Union

# 处理相对导入
try:
    from .crypto import CryptoManager, CryptoError, EncryptionError, DecryptionError
    from .config import ConfigManager
except ImportError:
    # 直接运行时的备用导入
    sys.path.insert(0, str(Path(__file__).parent))
    from crypto import CryptoManager, CryptoError, EncryptionError, DecryptionError
    from config import ConfigManager


class AccountError(Exception):
    """账号操作相关的自定义异常基类"""
    pass


class AccountNotFoundError(AccountError):
    """账号不存在时抛出的异常"""
    pass


class AccountAlreadyExistsError(AccountError):
    """账号已存在时抛出的异常"""
    pass


class AccountValidationError(AccountError):
    """账号数据验证失败时抛出的异常"""
    pass


class Account:
    """
    账号数据类
    
    表示一个游戏账号，包含所有相关属性。
    支持序列化为字典和从字典反序列化。
    
    Attributes:
        id (str): 账号唯一标识符（UUID）
        username (str): 用户名（明文）
        password (str): 密码（明文，仅在内存中）
        nickname (str): 账号昵称/显示名称
        game (str): 游戏名称
        server (str): 服务器名称
        created_at (str): 创建时间（ISO 8601 格式）
        last_login (Optional[str]): 最后登录时间（ISO 8601 格式）
    """
    
    def __init__(self, 
                 id: str = None,
                 username: str = "",
                 password: str = "",
                 nickname: str = "",
                 game: str = "",
                 server: str = "",
                 created_at: str = None,
                 last_login: Optional[str] = None):
        """
        初始化账号对象
        
        Args:
            id: 账号唯一ID，如果为 None 则自动生成 UUID
            username: 用户名
            password: 密码（明文）
            nickname: 昵称，如果为空则使用用户名
            game: 游戏名称
            server: 服务器名称
            created_at: 创建时间，如果为 None 则使用当前时间
            last_login: 最后登录时间
            
        Raises:
            AccountValidationError: 当用户名或密码为空时
        """
        if not username:
            raise AccountValidationError("用户名不能为空")
        if not password:
            raise AccountValidationError("密码不能为空")
        
        self.id = id or str(uuid.uuid4())
        self.username = username
        self.password = password
        self.nickname = nickname or username
        self.game = game
        self.server = server
        self.created_at = created_at or datetime.now().isoformat()
        self.last_login = last_login
    
    def to_dict(self, include_password: bool = False) -> Dict[str, Any]:
        """
        将账号转换为字典
        
        Args:
            include_password: 是否包含明文密码（默认不包含，出于安全考虑）
            
        Returns:
            账号数据的字典表示
        """
        data = {
            "id": self.id,
            "username": self.username,
            "nickname": self.nickname,
            "game": self.game,
            "server": self.server,
            "created_at": self.created_at,
            "last_login": self.last_login
        }
        
        # 出于安全考虑，默认不包含明文密码
        if include_password:
            data["password"] = self.password
            
        return data
    
    def to_encrypted_dict(self, crypto: CryptoManager) -> Dict[str, Any]:
        """
        将账号转换为加密存储格式的字典
        
        用户名和密码会被加密存储，其他字段保持明文。
        
        Args:
            crypto: 加密管理器实例
            
        Returns:
            包含加密凭证的账号字典
            
        Raises:
            EncryptionError: 加密失败时抛出
        """
        try:
            return {
                "id": self.id,
                "username_encrypted": crypto.encrypt_password(self.username),
                "password_encrypted": crypto.encrypt_password(self.password),
                "nickname": self.nickname,
                "game": self.game,
                "server": self.server,
                "created_at": self.created_at,
                "last_login": self.last_login
            }
        except EncryptionError as e:
            raise EncryptionError(f"账号加密失败 (ID: {self.id}): {str(e)}") from e
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], 
                  crypto: Optional[CryptoManager] = None) -> 'Account':
        """
        从字典创建账号对象
        
        支持两种格式：
        1. 明文格式：包含 username 和 password 字段
        2. 加密格式：包含 username_encrypted 和 password_encrypted 字段
        
        Args:
            data: 账号数据字典
            crypto: 加密管理器实例（如果数据是加密的则必需）
            
        Returns:
            Account 实例
            
        Raises:
            AccountValidationError: 数据格式无效时
            DecryptionError: 解密失败时
        """
        # 检查是否为加密格式
        if "username_encrypted" in data and "password_encrypted" in data:
            if crypto is None:
                raise AccountValidationError(
                    "需要 CryptoManager 来解密账号数据"
                )
            try:
                username = crypto.decrypt_password(data["username_encrypted"])
                password = crypto.decrypt_password(data["password_encrypted"])
            except DecryptionError as e:
                raise DecryptionError(
                    f"账号解密失败 (ID: {data.get('id', 'unknown')}): {str(e)}"
                ) from e
        elif "username" in data and "password" in data:
            username = data["username"]
            password = data["password"]
        else:
            raise AccountValidationError(
                "账号数据必须包含 username/password 或 "
                "username_encrypted/password_encrypted 字段"
            )
        
        return cls(
            id=data.get("id"),
            username=username,
            password=password,
            nickname=data.get("nickname", ""),
            game=data.get("game", ""),
            server=data.get("server", ""),
            created_at=data.get("created_at"),
            last_login=data.get("last_login")
        )
    
    def update_last_login(self) -> None:
        """更新最后登录时间为当前时间"""
        self.last_login = datetime.now().isoformat()
    
    def __repr__(self) -> str:
        """返回账号的字符串表示"""
        return f"Account(id={self.id}, username={self.username}, nickname={self.nickname})"
    
    def __eq__(self, other) -> bool:
        """比较两个账号是否相等（基于 ID）"""
        if not isinstance(other, Account):
            return False
        return self.id == other.id


class AccountManager:
    """
    账号管理器类
    
    负责账号的增删改查操作，支持加密存储。
    使用 JSON 文件持久化账号数据。
    
    Attributes:
        accounts_file (Path): 账号数据文件路径
        crypto (Optional[CryptoManager]): 加密管理器
        _accounts (Dict[str, Account]): 内存中的账号缓存
        encryption_enabled (bool): 是否启用加密
    """
    
    def __init__(self, 
                 accounts_file: Optional[str] = None,
                 config_manager: Optional[ConfigManager] = None,
                 crypto_manager: Optional[CryptoManager] = None):
        """
        初始化账号管理器
        
        Args:
            accounts_file: 账号数据文件路径，如果为 None 则使用默认路径
            config_manager: 配置管理器实例（用于获取配置）
            crypto_manager: 加密管理器实例（用于加密解密）
            
        Note:
            如果提供了 config_manager，会从中读取加密设置；
            如果提供了 crypto_manager，则使用它进行加密操作。
        """
        # 确定账号文件路径
        if accounts_file is None:
            if config_manager:
                # 从配置获取数据目录
                data_dir = Path.home() / ".config" / "purple-controller"
            else:
                # 使用默认路径
                data_dir = Path.home() / ".config" / "purple-controller"
            data_dir.mkdir(parents=True, exist_ok=True)
            self.accounts_file = data_dir / "accounts.json"
        else:
            self.accounts_file = Path(accounts_file)
            self.accounts_file.parent.mkdir(parents=True, exist_ok=True)
        
        # 加密设置
        self._config = config_manager
        self.crypto = crypto_manager
        
        # 判断是否启用加密
        if self._config:
            self.encryption_enabled = self._config.get(
                "security.encryption_enabled", True
            )
        else:
            self.encryption_enabled = self.crypto is not None
        
        # 账号缓存
        self._accounts: Dict[str, Account] = {}
        
        # 加载账号
        self._load_accounts()
    
    def _load_accounts(self) -> None:
        """
        从文件加载账号数据
        
        如果文件不存在或格式错误，会创建空的账号列表。
        """
        if not self.accounts_file.exists():
            self._accounts = {}
            return
        
        try:
            with open(self.accounts_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            accounts_data = data.get("accounts", [])
            loaded_count = 0
            error_count = 0
            
            for acc_data in accounts_data:
                try:
                    # 根据是否启用加密决定如何加载
                    if self.encryption_enabled and self.crypto:
                        account = Account.from_dict(acc_data, crypto=self.crypto)
                    else:
                        account = Account.from_dict(acc_data)
                    
                    self._accounts[account.id] = account
                    loaded_count += 1
                    
                except (AccountValidationError, DecryptionError) as e:
                    print(f"[警告] 加载账号失败: {e}")
                    error_count += 1
                    continue
            
            if loaded_count > 0:
                print(f"[信息] 成功加载 {loaded_count} 个账号")
            if error_count > 0:
                print(f"[警告] {error_count} 个账号加载失败")
                
        except json.JSONDecodeError as e:
            print(f"[错误] 账号文件格式错误: {e}")
            self._accounts = {}
        except Exception as e:
            print(f"[错误] 加载账号时发生未知错误: {e}")
            self._accounts = {}
    
    def _save_accounts(self) -> bool:
        """
        保存账号数据到文件
        
        Returns:
            保存成功返回 True，否则返回 False
        """
        try:
            # 构建保存数据
            accounts_data = []
            for account in self._accounts.values():
                if self.encryption_enabled and self.crypto:
                    accounts_data.append(account.to_encrypted_dict(self.crypto))
                else:
                    accounts_data.append(account.to_dict(include_password=True))
            
            data = {
                "version": "1.0",
                "encryption_enabled": self.encryption_enabled,
                "updated_at": datetime.now().isoformat(),
                "account_count": len(accounts_data),
                "accounts": accounts_data
            }
            
            # 写入文件（先写入临时文件，再重命名，确保原子性）
            temp_file = self.accounts_file.with_suffix('.tmp')
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
            
            # 原子替换
            temp_file.replace(self.accounts_file)
            
            return True
            
        except EncryptionError as e:
            print(f"[错误] 加密账号失败: {e}")
            return False
        except Exception as e:
            print(f"[错误] 保存账号失败: {e}")
            return False
    
    def add_account(self, 
                    username: str, 
                    password: str,
                    nickname: str = "",
                    game: str = "",
                    server: str = "") -> Account:
        """
        添加新账号
        
        Args:
            username: 用户名
            password: 密码
            nickname: 昵称（可选，默认为用户名）
            game: 游戏名称（可选）
            server: 服务器名称（可选）
            
        Returns:
            新创建的 Account 对象
            
        Raises:
            AccountValidationError: 当用户名或密码为空时
            AccountAlreadyExistsError: 当相同用户名的账号已存在时
        """
        # 验证输入
        if not username:
            raise AccountValidationError("用户名不能为空")
        if not password:
            raise AccountValidationError("密码不能为空")
        
        # 检查是否已存在相同用户名的账号
        for existing in self._accounts.values():
            if existing.username == username and existing.game == game:
                raise AccountAlreadyExistsError(
                    f"账号已存在: {username} ({game})"
                )
        
        # 创建新账号
        account = Account(
            username=username,
            password=password,
            nickname=nickname or username,
            game=game,
            server=server
        )
        
        # 添加到缓存
        self._accounts[account.id] = account
        
        # 保存到文件
        if not self._save_accounts():
            # 保存失败，回滚
            del self._accounts[account.id]
            raise AccountError("保存账号失败")
        
        print(f"[成功] 账号添加成功: {account.nickname} ({account.username})")
        return account
    
    def remove_account(self, account_id: str) -> bool:
        """
        删除账号
        
        Args:
            account_id: 要删除的账号 ID
            
        Returns:
            删除成功返回 True，账号不存在返回 False
        """
        if account_id not in self._accounts:
            print(f"[警告] 账号不存在: {account_id}")
            return False
        
        account = self._accounts[account_id]
        del self._accounts[account_id]
        
        if not self._save_accounts():
            # 保存失败，回滚
            self._accounts[account_id] = account
            print(f"[错误] 删除账号失败: {account.nickname}")
            return False
        
        print(f"[成功] 账号已删除: {account.nickname}")
        return True
    
    def update_account(self, 
                       account_id: str,
                       username: Optional[str] = None,
                       password: Optional[str] = None,
                       nickname: Optional[str] = None,
                       game: Optional[str] = None,
                       server: Optional[str] = None) -> Optional[Account]:
        """
        更新账号信息
        
        Args:
            account_id: 要更新的账号 ID
            username: 新用户名（可选）
            password: 新密码（可选）
            nickname: 新昵称（可选）
            game: 新游戏名称（可选）
            server: 新服务器名称（可选）
            
        Returns:
            更新后的 Account 对象，账号不存在返回 None
        """
        if account_id not in self._accounts:
            print(f"[警告] 账号不存在: {account_id}")
            return None
        
        account = self._accounts[account_id]
        
        # 更新字段
        if username is not None:
            account.username = username
        if password is not None:
            account.password = password
        if nickname is not None:
            account.nickname = nickname
        if game is not None:
            account.game = game
        if server is not None:
            account.server = server
        
        # 保存
        if not self._save_accounts():
            print(f"[错误] 更新账号失败: {account.nickname}")
            return None
        
        print(f"[成功] 账号已更新: {account.nickname}")
        return account
    
    def get_account(self, account_id: str) -> Optional[Account]:
        """
        根据 ID 获取账号
        
        Args:
            account_id: 账号 ID
            
        Returns:
            Account 对象，不存在返回 None
        """
        return self._accounts.get(account_id)
    
    def get_account_by_username(self, username: str, game: str = "") -> Optional[Account]:
        """
        根据用户名获取账号
        
        Args:
            username: 用户名
            game: 游戏名称（可选，用于区分同名账号）
            
        Returns:
            Account 对象，不存在返回 None
        """
        for account in self._accounts.values():
            if account.username == username:
                if not game or account.game == game:
                    return account
        return None
    
    def get_all_accounts(self) -> List[Account]:
        """
        获取所有账号
        
        Returns:
            所有 Account 对象的列表
        """
        return list(self._accounts.values())
    
    def get_accounts_by_game(self, game: str) -> List[Account]:
        """
        根据游戏名称获取账号列表
        
        Args:
            game: 游戏名称
            
        Returns:
            符合条件的 Account 列表
        """
        return [acc for acc in self._accounts.values() if acc.game == game]
    
    def get_accounts_by_server(self, server: str) -> List[Account]:
        """
        根据服务器名称获取账号列表
        
        Args:
            server: 服务器名称
            
        Returns:
            符合条件的 Account 列表
        """
        return [acc for acc in self._accounts.values() if acc.server == server]
    
    def update_last_login(self, account_id: str) -> bool:
        """
        更新账号的最后登录时间
        
        Args:
            account_id: 账号 ID
            
        Returns:
            更新成功返回 True，账号不存在返回 False
        """
        if account_id not in self._accounts:
            return False
        
        account = self._accounts[account_id]
        account.update_last_login()
        
        return self._save_accounts()
    
    def account_exists(self, username: str, game: str = "") -> bool:
        """
        检查账号是否已存在
        
        Args:
            username: 用户名
            game: 游戏名称（可选）
            
        Returns:
            存在返回 True，否则返回 False
        """
        for account in self._accounts.values():
            if account.username == username:
                if not game or account.game == game:
                    return True
        return False
    
    def get_account_count(self) -> int:
        """
        获取账号总数
        
        Returns:
            账号数量
        """
        return len(self._accounts)
    
    def export_accounts(self, include_passwords: bool = False) -> Dict[str, Any]:
        """
        导出所有账号数据
        
        Args:
            include_passwords: 是否包含明文密码（默认不包含）
            
        Returns:
            包含所有账号数据的字典
        """
        return {
            "version": "1.0",
            "export_time": datetime.now().isoformat(),
            "account_count": len(self._accounts),
            "accounts": [
                acc.to_dict(include_password=include_passwords)
                for acc in self._accounts.values()
            ]
        }
    
    def import_accounts(self, data: Dict[str, Any], 
                        crypto: Optional[CryptoManager] = None) -> int:
        """
        导入账号数据
        
        Args:
            data: 包含账号数据的字典
            crypto: 加密管理器（如果导入的数据是加密的）
            
        Returns:
            成功导入的账号数量
        """
        accounts_data = data.get("accounts", [])
        imported_count = 0
        
        for acc_data in accounts_data:
            try:
                account = Account.from_dict(acc_data, crypto=crypto)
                
                # 检查是否已存在
                if self.account_exists(account.username, account.game):
                    print(f"[警告] 跳过已存在的账号: {account.username}")
                    continue
                
                self._accounts[account.id] = account
                imported_count += 1
                
            except Exception as e:
                print(f"[警告] 导入账号失败: {e}")
                continue
        
        if imported_count > 0:
            self._save_accounts()
            print(f"[成功] 成功导入 {imported_count} 个账号")
        
        return imported_count
    
    def __len__(self) -> int:
        """返回账号数量"""
        return len(self._accounts)
    
    def __contains__(self, account_id: str) -> bool:
        """检查账号是否存在"""
        return account_id in self._accounts


# 便捷函数

def create_account_manager(config_manager: Optional[ConfigManager] = None,
                           crypto_manager: Optional[CryptoManager] = None,
                           accounts_file: Optional[str] = None) -> AccountManager:
    """
    创建账号管理器实例的便捷函数
    
    Args:
        config_manager: 配置管理器实例
        crypto_manager: 加密管理器实例
        accounts_file: 账号文件路径
        
    Returns:
        AccountManager 实例
    """
    return AccountManager(
        accounts_file=accounts_file,
        config_manager=config_manager,
        crypto_manager=crypto_manager
    )


if __name__ == "__main__":
    # 模块测试代码
    print("=" * 60)
    print("PURPLE Controller - 账号管理模块测试")
    print("=" * 60)
    
    # 创建临时测试文件
    test_file = "/tmp/purple-controller-test-accounts.json"
    if os.path.exists(test_file):
        os.remove(test_file)
    
    # 测试 1: 创建账号管理器（无加密）
    print("\n[测试 1] 创建账号管理器（无加密）...")
    manager = AccountManager(accounts_file=test_file)
    print(f"✓ 账号文件路径: {manager.accounts_file}")
    print(f"✓ 加密状态: {'启用' if manager.encryption_enabled else '禁用'}")
    
    # 测试 2: 添加账号
    print("\n[测试 2] 添加账号...")
    acc1 = manager.add_account(
        username="testuser1",
        password="password123",
        nickname="测试账号1",
        game="永恒之塔",
        server="电信一区"
    )
    print(f"✓ 添加账号: {acc1.nickname} (ID: {acc1.id[:8]}...)")
    
    acc2 = manager.add_account(
        username="testuser2",
        password="secure_pass456",
        nickname="测试账号2",
        game="永恒之塔",
        server="网通一区"
    )
    print(f"✓ 添加账号: {acc2.nickname} (ID: {acc2.id[:8]}...)")
    
    # 测试 3: 获取账号
    print("\n[测试 3] 获取账号...")
    retrieved = manager.get_account(acc1.id)
    print(f"✓ 通过 ID 获取: {retrieved.nickname}")
    
    retrieved2 = manager.get_account_by_username("testuser2")
    print(f"✓ 通过用户名获取: {retrieved2.nickname}")
    
    # 测试 4: 更新账号
    print("\n[测试 4] 更新账号...")
    updated = manager.update_account(
        acc1.id,
        nickname="更新后的昵称",
        server="电信二区"
    )
    print(f"✓ 更新昵称: {updated.nickname}")
    print(f"✓ 更新服务器: {updated.server}")
    
    # 测试 5: 更新最后登录时间
    print("\n[测试 5] 更新最后登录时间...")
    manager.update_last_login(acc1.id)
    acc = manager.get_account(acc1.id)
    print(f"✓ 最后登录时间: {acc.last_login}")
    
    # 测试 6: 获取所有账号
    print("\n[测试 6] 获取所有账号...")
    all_accounts = manager.get_all_accounts()
    print(f"✓ 账号总数: {len(all_accounts)}")
    for acc in all_accounts:
        print(f"  - {acc.nickname} ({acc.game} - {acc.server})")
    
    # 测试 7: 按游戏筛选
    print("\n[测试 7] 按游戏筛选...")
    aion_accounts = manager.get_accounts_by_game("永恒之塔")
    print(f"✓ 永恒之塔账号数: {len(aion_accounts)}")
    
    # 测试 8: 导出账号
    print("\n[测试 8] 导出账号...")
    export_data = manager.export_accounts(include_passwords=False)
    print(f"✓ 导出账号数: {export_data['account_count']}")
    print(f"✓ 导出时间: {export_data['export_time']}")
    
    # 测试 9: 删除账号
    print("\n[测试 9] 删除账号...")
    result = manager.remove_account(acc2.id)
    print(f"✓ 删除结果: {'成功' if result else '失败'}")
    print(f"✓ 剩余账号数: {manager.get_account_count()}")
    
    # 测试 10: 加密模式测试
    print("\n[测试 10] 加密模式测试...")
    # 使用已导入的 CryptoManager
    crypto = CryptoManager("TestMasterPassword123!")
    encrypted_manager = AccountManager(
        accounts_file="/tmp/purple-controller-test-accounts-enc.json",
        crypto_manager=crypto
    )
    
    enc_acc = encrypted_manager.add_account(
        username="encrypted_user",
        password="secret_password",
        nickname="加密账号",
        game="测试游戏"
    )
    print(f"✓ 添加加密账号: {enc_acc.nickname}")
    print(f"✓ 加密状态: {'启用' if encrypted_manager.encryption_enabled else '禁用'}")
    
    # 验证加密存储
    with open(encrypted_manager.accounts_file, 'r') as f:
        stored_data = json.load(f)
    first_acc = stored_data['accounts'][0]
    has_encrypted_fields = 'username_encrypted' in first_acc and 'password_encrypted' in first_acc
    print(f"✓ 存储格式验证: {'加密存储' if has_encrypted_fields else '明文存储'}")
    
    # 测试 11: 重复账号检测
    print("\n[测试 11] 重复账号检测...")
    try:
        manager.add_account(
            username="testuser1",  # 已存在的用户名
            password="newpass",
            game="永恒之塔"  # 相同的游戏
        )
        print("✗ 应该抛出 AccountAlreadyExistsError")
    except AccountAlreadyExistsError as e:
        print(f"✓ 正确捕获重复账号错误: {e}")
    
    # 清理测试文件
    print("\n[清理] 删除测试文件...")
    for f in [test_file, "/tmp/purple-controller-test-accounts-enc.json"]:
        if os.path.exists(f):
            os.remove(f)
    
    print("\n" + "=" * 60)
    print("所有测试完成!")
    print("=" * 60)
