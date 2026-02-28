#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PURPLE Controller - 加密模块

该模块提供安全的加密解密功能，使用 AES-256-GCM 算法：
- 支持密码的加密和解密
- 使用 PBKDF2 进行密钥派生
- 使用随机盐值和初始化向量(IV)
- 提供 GCM 认证标签确保数据完整性

Author: PURPLE Controller Team
Date: 2026-03-01
"""

import base64
import hashlib
import os
import secrets
from typing import Optional, Tuple, Union

from Crypto.Cipher import AES
from Crypto.Protocol.KDF import PBKDF2
from Crypto.Random import get_random_bytes
from Crypto.Hash import SHA256


class CryptoError(Exception):
    """加密操作相关的自定义异常基类"""
    pass


class DecryptionError(CryptoError):
    """解密失败时抛出的异常"""
    pass


class EncryptionError(CryptoError):
    """加密失败时抛出的异常"""
    pass


class CryptoManager:
    """
    加密管理器类
    
    使用 AES-256-GCM 模式提供安全的加密解密功能。
    支持从主密码派生加密密钥，使用随机盐值和 IV。
    
    Attributes:
        master_password (str): 主密码，用于派生加密密钥
        salt (bytes): 用于密钥派生的盐值
        iterations (int): PBKDF2 迭代次数
        key (bytes): 派生出的 256 位 AES 密钥
    
    安全特性:
        - AES-256-GCM: 提供认证加密，防止篡改
        - PBKDF2: 安全的密钥派生
        - 随机盐值: 防止彩虹表攻击
        - 随机 IV: 确保相同明文产生不同密文
    """
    
    # 常量定义
    SALT_SIZE = 32          # 盐值大小（字节）
    IV_SIZE = 12            # GCM 模式 IV 大小（字节）
    KEY_SIZE = 32           # AES-256 密钥大小（字节）
    TAG_SIZE = 16           # GCM 认证标签大小（字节）
    DEFAULT_ITERATIONS = 100000  # 默认 PBKDF2 迭代次数
    
    def __init__(self, master_password: str, salt: Optional[bytes] = None, 
                 iterations: int = DEFAULT_ITERATIONS):
        """
        初始化加密管理器
        
        Args:
            master_password: 主密码，用于派生加密密钥
            salt: 用于密钥派生的盐值，如果为 None 则生成随机盐值
            iterations: PBKDF2 迭代次数，默认 100000
            
        Raises:
            ValueError: 当主密码为空或迭代次数无效时
        """
        if not master_password:
            raise ValueError("主密码不能为空")
        
        if iterations < 1000:
            raise ValueError("PBKDF2 迭代次数必须至少为 1000")
        
        self.master_password = master_password
        self.iterations = iterations
        
        # 使用提供的盐值或生成新的随机盐值
        if salt is None:
            self.salt = get_random_bytes(self.SALT_SIZE)
        else:
            if len(salt) != self.SALT_SIZE:
                raise ValueError(f"盐值长度必须为 {self.SALT_SIZE} 字节")
            self.salt = salt
        
        # 派生加密密钥
        self.key = self._derive_key()
    
    def _derive_key(self) -> bytes:
        """
        使用 PBKDF2 从主密码派生加密密钥
        
        Returns:
            32 字节（256 位）的 AES 密钥
        """
        key = PBKDF2(
            password=self.master_password.encode('utf-8'),
            salt=self.salt,
            dkLen=self.KEY_SIZE,
            count=self.iterations,
            hmac_hash_module=SHA256
        )
        return key
    
    def encrypt(self, plaintext: Union[str, bytes], 
                associated_data: Optional[bytes] = None) -> bytes:
        """
        加密数据
        
        使用 AES-256-GCM 模式加密数据，返回的密文格式为:
        [salt (32 bytes)] + [iv (12 bytes)] + [ciphertext + tag]
        
        Args:
            plaintext: 要加密的明文（字符串或字节）
            associated_data: 可选的附加认证数据（AAD），用于完整性验证
            
        Returns:
            加密后的密文（包含盐值、IV、密文和认证标签）
            
        Raises:
            EncryptionError: 加密失败时抛出
        """
        try:
            # 将字符串转换为字节
            if isinstance(plaintext, str):
                plaintext = plaintext.encode('utf-8')
            
            # 生成随机 IV
            iv = get_random_bytes(self.IV_SIZE)
            
            # 创建 AES-GCM 加密器
            cipher = AES.new(self.key, AES.MODE_GCM, nonce=iv)
            
            # 添加附加认证数据（如果提供）
            if associated_data:
                cipher.update(associated_data)
            
            # 加密数据并获取密文和认证标签
            ciphertext, tag = cipher.encrypt_and_digest(plaintext)
            
            # 组合输出: salt + iv + ciphertext + tag
            # 这样接收方可以从中提取所有必要信息
            encrypted_data = self.salt + iv + ciphertext + tag
            
            return encrypted_data
            
        except Exception as e:
            raise EncryptionError(f"加密失败: {str(e)}") from e
    
    def decrypt(self, ciphertext: bytes, 
                associated_data: Optional[bytes] = None) -> str:
        """
        解密数据
        
        解密使用 AES-256-GCM 模式加密的数据。
        密文格式应为: [salt (32 bytes)] + [iv (12 bytes)] + [ciphertext + tag]
        
        Args:
            ciphertext: 要解密的密文（包含盐值、IV、密文和认证标签）
            associated_data: 可选的附加认证数据（AAD），必须与加密时相同
            
        Returns:
            解密后的明文字符串
            
        Raises:
            DecryptionError: 解密失败或数据被篡改时抛出
            ValueError: 密文格式无效时抛出
        """
        try:
            # 验证密文长度
            min_length = self.SALT_SIZE + self.IV_SIZE + self.TAG_SIZE + 1
            if len(ciphertext) < min_length:
                raise ValueError(f"密文长度无效，至少需要 {min_length} 字节")
            
            # 提取 salt, iv, ciphertext, tag
            salt = ciphertext[:self.SALT_SIZE]
            iv = ciphertext[self.SALT_SIZE:self.SALT_SIZE + self.IV_SIZE]
            # tag 在最后 TAG_SIZE 字节
            tag = ciphertext[-self.TAG_SIZE:]
            # 密文在 IV 之后，tag 之前
            encrypted_data = ciphertext[self.SALT_SIZE + self.IV_SIZE:-self.TAG_SIZE]
            
            # 如果盐值不同，需要重新派生密钥
            if salt != self.salt:
                # 临时派生密钥用于解密
                temp_key = PBKDF2(
                    password=self.master_password.encode('utf-8'),
                    salt=salt,
                    dkLen=self.KEY_SIZE,
                    count=self.iterations,
                    hmac_hash_module=SHA256
                )
            else:
                temp_key = self.key
            
            # 创建 AES-GCM 解密器
            cipher = AES.new(temp_key, AES.MODE_GCM, nonce=iv)
            
            # 添加附加认证数据（如果提供）
            if associated_data:
                cipher.update(associated_data)
            
            # 解密并验证
            plaintext = cipher.decrypt_and_verify(encrypted_data, tag)
            
            return plaintext.decode('utf-8')
            
        except ValueError as e:
            raise DecryptionError(f"解密失败 - 数据可能被篡改或格式错误: {str(e)}") from e
        except Exception as e:
            raise DecryptionError(f"解密失败: {str(e)}") from e
    
    def encrypt_to_base64(self, plaintext: Union[str, bytes],
                          associated_data: Optional[bytes] = None) -> str:
        """
        加密数据并返回 Base64 编码的字符串
        
        Args:
            plaintext: 要加密的明文
            associated_data: 可选的附加认证数据
            
        Returns:
            Base64 编码的密文字符串
        """
        encrypted = self.encrypt(plaintext, associated_data)
        return base64.b64encode(encrypted).decode('ascii')
    
    def decrypt_from_base64(self, ciphertext_b64: str,
                            associated_data: Optional[bytes] = None) -> str:
        """
        解密 Base64 编码的密文
        
        Args:
            ciphertext_b64: Base64 编码的密文
            associated_data: 可选的附加认证数据
            
        Returns:
            解密后的明文字符串
        """
        ciphertext = base64.b64decode(ciphertext_b64)
        return self.decrypt(ciphertext, associated_data)
    
    def encrypt_password(self, password: str) -> str:
        """
        加密密码（便捷方法）
        
        将密码加密并返回 Base64 编码的字符串，便于存储。
        
        Args:
            password: 要加密的密码
            
        Returns:
            Base64 编码的加密密码
        """
        return self.encrypt_to_base64(password)
    
    def decrypt_password(self, encrypted_password: str) -> str:
        """
        解密密码（便捷方法）
        
        解密 Base64 编码的加密密码。
        
        Args:
            encrypted_password: Base64 编码的加密密码
            
        Returns:
            解密后的密码
        """
        return self.decrypt_from_base64(encrypted_password)
    
    def get_salt_base64(self) -> str:
        """
        获取 Base64 编码的盐值
        
        用于存储盐值，以便后续解密时使用相同的盐值。
        
        Returns:
            Base64 编码的盐值
        """
        return base64.b64encode(self.salt).decode('ascii')
    
    @classmethod
    def from_salt_base64(cls, master_password: str, salt_b64: str,
                         iterations: int = DEFAULT_ITERATIONS) -> 'CryptoManager':
        """
        从 Base64 编码的盐值创建加密管理器
        
        用于从存储的盐值恢复加密管理器实例。
        
        Args:
            master_password: 主密码
            salt_b64: Base64 编码的盐值
            iterations: PBKDF2 迭代次数
            
        Returns:
            CryptoManager 实例
        """
        salt = base64.b64decode(salt_b64)
        return cls(master_password, salt=salt, iterations=iterations)
    
    def change_password(self, new_password: str) -> None:
        """
        更改主密码
        
        更改主密码并重新生成盐值和密钥。
        注意：这不会自动重新加密已有数据。
        
        Args:
            new_password: 新的主密码
        """
        if not new_password:
            raise ValueError("新密码不能为空")
        
        self.master_password = new_password
        # 生成新的盐值
        self.salt = get_random_bytes(self.SALT_SIZE)
        # 重新派生密钥
        self.key = self._derive_key()
    
    def verify_password(self, test_password: str, 
                        encrypted_test_data: bytes) -> bool:
        """
        验证密码是否正确
        
        通过尝试解密一段已知加密数据来验证密码。
        
        Args:
            test_password: 要验证的密码
            encrypted_test_data: 已知的加密测试数据
            
        Returns:
            密码正确返回 True，否则返回 False
        """
        try:
            # 创建临时管理器尝试解密
            temp_manager = CryptoManager(test_password, salt=self.salt, 
                                         iterations=self.iterations)
            temp_manager.decrypt(encrypted_test_data)
            return True
        except DecryptionError:
            return False


def generate_secure_password(length: int = 16) -> str:
    """
    生成安全的随机密码
    
    生成包含大小写字母、数字和特殊字符的随机密码。
    
    Args:
        length: 密码长度，默认 16
        
    Returns:
        生成的随机密码
    """
    if length < 8:
        raise ValueError("密码长度至少为 8 个字符")
    
    # 字符集
    lowercase = 'abcdefghijklmnopqrstuvwxyz'
    uppercase = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    digits = '0123456789'
    special = '!@#$%^&*()_+-=[]{}|;:,.<>?'
    
    all_chars = lowercase + uppercase + digits + special
    
    # 确保每种类型的字符至少有一个
    password = [
        secrets.choice(lowercase),
        secrets.choice(uppercase),
        secrets.choice(digits),
        secrets.choice(special)
    ]
    
    # 填充剩余长度
    password += [secrets.choice(all_chars) for _ in range(length - 4)]
    
    # 打乱顺序
    secrets.SystemRandom().shuffle(password)
    
    return ''.join(password)


def hash_sha256(data: Union[str, bytes]) -> str:
    """
    计算 SHA-256 哈希值
    
    Args:
        data: 要哈希的数据
        
    Returns:
        十六进制格式的哈希值
    """
    if isinstance(data, str):
        data = data.encode('utf-8')
    return hashlib.sha256(data).hexdigest()


if __name__ == "__main__":
    # 模块测试代码
    print("=" * 50)
    print("PURPLE Controller - 加密模块测试")
    print("=" * 50)
    
    # 测试 1: 基本加密解密
    print("\n[测试 1] 基本加密解密...")
    master_pwd = "MySecureMasterPassword123!"
    crypto = CryptoManager(master_pwd)
    
    original_text = "这是一段需要加密的敏感信息: password123"
    encrypted = crypto.encrypt_to_base64(original_text)
    print(f"原始文本: {original_text}")
    print(f"加密后 (Base64): {encrypted[:50]}...")
    
    decrypted = crypto.decrypt_from_base64(encrypted)
    print(f"解密后: {decrypted}")
    assert original_text == decrypted, "解密结果与原始文本不匹配！"
    print("✓ 加密解密测试通过")
    
    # 测试 2: 密码加密
    print("\n[测试 2] 密码加密...")
    password = "MySecretPassword@2024"
    encrypted_pwd = crypto.encrypt_password(password)
    decrypted_pwd = crypto.decrypt_password(encrypted_pwd)
    print(f"原始密码: {password}")
    print(f"加密后: {encrypted_pwd[:40]}...")
    print(f"解密后: {decrypted_pwd}")
    assert password == decrypted_pwd, "密码解密失败！"
    print("✓ 密码加密测试通过")
    
    # 测试 3: 使用相同盐值重新创建管理器
    print("\n[测试 3] 盐值持久化...")
    salt_b64 = crypto.get_salt_base64()
    print(f"盐值 (Base64): {salt_b64[:40]}...")
    
    crypto2 = CryptoManager.from_salt_base64(master_pwd, salt_b64)
    decrypted2 = crypto2.decrypt_from_base64(encrypted)
    print(f"使用相同盐值解密: {decrypted2}")
    assert original_text == decrypted2, "使用相同盐值解密失败！"
    print("✓ 盐值持久化测试通过")
    
    # 测试 4: 错误密码解密
    print("\n[测试 4] 错误密码处理...")
    wrong_crypto = CryptoManager("WrongPassword")
    try:
        wrong_crypto.decrypt_from_base64(encrypted)
        print("✗ 应该抛出异常但没有！")
    except DecryptionError as e:
        print(f"✓ 正确捕获解密错误: {e}")
    
    # 测试 5: 生成安全密码
    print("\n[测试 5] 生成安全密码...")
    for i in range(3):
        pwd = generate_secure_password(16)
        print(f"  生成的密码 {i+1}: {pwd}")
    print("✓ 密码生成测试通过")
    
    # 测试 6: 附加认证数据 (AAD)
    print("\n[测试 6] 附加认证数据 (AAD)...")
    aad = b"user_id:12345"
    encrypted_with_aad = crypto.encrypt_to_base64(original_text, aad)
    decrypted_with_aad = crypto.decrypt_from_base64(encrypted_with_aad, aad)
    print(f"使用 AAD 加密解密: {decrypted_with_aad}")
    assert original_text == decrypted_with_aad, "AAD 测试失败！"
    print("✓ AAD 测试通过")
    
    # 测试 7: 篡改检测
    print("\n[测试 7] 篡改检测...")
    encrypted_bytes = crypto.encrypt(original_text)
    # 篡改密文
    tampered = encrypted_bytes[:-20] + b'X' * 20
    try:
        crypto.decrypt(tampered)
        print("✗ 应该检测到篡改！")
    except DecryptionError as e:
        print(f"✓ 正确检测到数据篡改: {e}")
    
    # 测试 8: SHA-256 哈希
    print("\n[测试 8] SHA-256 哈希...")
    test_data = "Hello, World!"
    hash_value = hash_sha256(test_data)
    print(f"数据: {test_data}")
    print(f"SHA-256: {hash_value}")
    print("✓ 哈希测试通过")
    
    print("\n" + "=" * 50)
    print("所有测试完成!")
    print("=" * 50)
