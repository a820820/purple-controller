#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PURPLE Controller - 自动登录模块

该模块使用 pyautogui 模拟鼠标键盘操作，实现 PURPLE 平台的自动登录功能。
包含坐标测试工具，支持 Windows 坐标配置。

Author: PURPLE Controller Team
Date: 2026-03-01
"""

import sys
import time
import platform
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, Callable
from dataclasses import dataclass, asdict
from enum import Enum

# 处理相对导入
try:
    from .config import ConfigManager
except ImportError:
    sys.path.insert(0, str(Path(__file__).parent))
    from config import ConfigManager

# 尝试导入 pyautogui，如果不可用则提供模拟实现
try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False
    print("[警告] pyautogui 未安装，自动登录功能将使用模拟模式")

# 尝试导入 pygetwindow 用于窗口绑定
try:
    import pygetwindow as gw
    PYGETWINDOW_AVAILABLE = True
except ImportError:
    PYGETWINDOW_AVAILABLE = False
    print("[警告] pygetwindow 未安装，窗口绑定功能不可用")


class AutoLoginError(Exception):
    """自动登录相关的自定义异常基类"""
    pass


class CoordinateError(AutoLoginError):
    """坐标配置错误时抛出的异常"""
    pass


class LoginTimeoutError(AutoLoginError):
    """登录超时抛出的异常"""
    pass


class LoginFailedError(AutoLoginError):
    """登录失败抛出的异常"""
    pass


class LoginStatus(Enum):
    """登录状态枚举"""
    IDLE = "idle"                    # 空闲状态
    PREPARING = "preparing"          # 准备中
    ENTERING_USERNAME = "entering_username"  # 输入用户名中
    ENTERING_PASSWORD = "entering_password"  # 输入密码中
    CLICKING_LOGIN = "clicking_login"        # 点击登录中
    WAITING_RESPONSE = "waiting_response"    # 等待响应
    SUCCESS = "success"              # 登录成功
    FAILED = "failed"                # 登录失败
    TIMEOUT = "timeout"              # 登录超时


@dataclass
class LoginCoordinates:
    """
    登录界面坐标配置类
    
    存储 PURPLE 登录界面各元素的屏幕坐标。
    支持两种模式：
    1. 绝对坐标模式 - 基于屏幕的固定坐标
    2. 相对坐标模式 - 基于窗口的相对坐标（推荐）
    
    Attributes:
        username_x: 用户名输入框 X 坐标
        username_y: 用户名输入框 Y 坐标
        password_x: 密码输入框 X 坐标
        password_y: 密码输入框 Y 坐标
        login_button_x: 登录按钮 X 坐标
        login_button_y: 登录按钮 Y 坐标
        remember_me_x: "记住我"复选框 X 坐标（可选）
        remember_me_y: "记住我"复选框 Y 坐标（可选）
        use_relative: 是否使用相对坐标（基于窗口）
        window_title: 窗口标题（用于窗口绑定）
    """
    # 用户名输入框坐标
    username_x: int = 960
    username_y: int = 540
    
    # 密码输入框坐标
    password_x: int = 960
    password_y: int = 600
    
    # 登录按钮坐标
    login_button_x: int = 960
    login_button_y: int = 680
    
    # "记住我"复选框坐标（可选）
    remember_me_x: Optional[int] = None
    remember_me_y: Optional[int] = None
    
    # 窗口绑定设置
    use_relative: bool = False  # 是否使用相对坐标
    window_title: str = "PURPLE"  # 窗口标题关键字
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'LoginCoordinates':
        """从字典创建"""
        return cls(**data)


@dataclass
class WindowBinder:
    """
    窗口绑定类
    
    通过窗口标题查找并绑定 PURPLE 窗口，获取窗口位置和大小，
    实现基于窗口的相对坐标定位，避免固定坐标的分辨率依赖问题。
    """
    
    def __init__(self, window_title: str = "PURPLE"):
        """
        初始化窗口绑定器
        
        Args:
            window_title: 窗口标题关键字，用于查找窗口
        """
        self.window_title = window_title
        self.window = None
        self.original_pos = None
        
    def find_window(self) -> bool:
        """
        查找 PURPLE 窗口
        
        Returns:
            是否找到窗口
        """
        if not PYGETWINDOW_AVAILABLE:
            print("[错误] pygetwindow 未安装，无法使用窗口绑定功能")
            return False
        
        try:
            # 尝试精确匹配
            try:
                self.window = gw.getWindowsWithTitle(self.window_title)[0]
                print(f"[信息] 找到窗口: {self.window.title}")
                return True
            except IndexError:
                pass
            
            # 尝试模糊匹配
            all_windows = gw.getAllWindows()
            for win in all_windows:
                if self.window_title.lower() in win.title.lower():
                    self.window = win
                    print(f"[信息] 找到窗口（模糊匹配）: {win.title}")
                    return True
            
            print(f"[警告] 未找到包含 '{self.window_title}' 的窗口")
            return False
            
        except Exception as e:
            print(f"[错误] 查找窗口失败: {e}")
            return False
    
    def activate_window(self) -> bool:
        """
        激活窗口（置顶并聚焦）
        
        Returns:
            是否成功激活
        """
        if not self.window:
            if not self.find_window():
                return False
        
        try:
            # 如果窗口最小化，先恢复
            if self.window.isMinimized:
                self.window.restore()
                time.sleep(0.5)
            
            # 激活窗口
            self.window.activate()
            time.sleep(0.3)
            return True
            
        except Exception as e:
            print(f"[错误] 激活窗口失败: {e}")
            return False
    
    def get_window_rect(self) -> Optional[Tuple[int, int, int, int]]:
        """
        获取窗口位置和大小
        
        Returns:
            (x, y, width, height) 或 None
        """
        if not self.window:
            return None
        
        try:
            return (self.window.left, self.window.top, 
                   self.window.width, self.window.height)
        except Exception as e:
            print(f"[错误] 获取窗口位置失败: {e}")
            return None
    
    def calculate_absolute_coords(self, rel_x: int, rel_y: int) -> Optional[Tuple[int, int]]:
        """
        将相对坐标转换为绝对屏幕坐标
        
        Args:
            rel_x: 相对于窗口左上角的 X 坐标
            rel_y: 相对于窗口左上角的 Y 坐标
            
        Returns:
            (abs_x, abs_y) 绝对屏幕坐标，或 None
        """
        rect = self.get_window_rect()
        if not rect:
            return None
        
        win_x, win_y, win_w, win_h = rect
        
        # 计算绝对坐标（窗口中心偏移）
        abs_x = win_x + rel_x
        abs_y = win_y + rel_y
        
        return (abs_x, abs_y)
    
    def get_login_field_coords(self, coords: LoginCoordinates) -> Dict[str, Tuple[int, int]]:
        """
        获取所有登录字段的绝对坐标
        
        Args:
            coords: 登录坐标配置（相对坐标）
            
        Returns:
            字段名到绝对坐标的映射
        """
        if not coords.use_relative:
            # 使用绝对坐标
            return {
                'username': (coords.username_x, coords.username_y),
                'password': (coords.password_x, coords.password_y),
                'login_button': (coords.login_button_x, coords.login_button_y),
            }
        
        # 使用相对坐标，需要绑定窗口
        if not self.window and not self.find_window():
            raise WindowBindError("无法绑定窗口，无法计算相对坐标")
        
        result = {}
        
        # 计算各字段的绝对坐标
        username_abs = self.calculate_absolute_coords(
            coords.username_x, coords.username_y
        )
        if username_abs:
            result['username'] = username_abs
        
        password_abs = self.calculate_absolute_coords(
            coords.password_x, coords.password_y
        )
        if password_abs:
            result['password'] = password_abs
        
        login_abs = self.calculate_absolute_coords(
            coords.login_button_x, coords.login_button_y
        )
        if login_abs:
            result['login_button'] = login_abs
        
        return result
    
    def move_window(self, x: int, y: int) -> bool:
        """
        移动窗口到指定位置
        
        Args:
            x: 目标 X 坐标
            y: 目标 Y 坐标
            
        Returns:
            是否成功移动
        """
        if not self.window:
            if not self.find_window():
                return False
        
        try:
            self.window.moveTo(x, y)
            return True
        except Exception as e:
            print(f"[错误] 移动窗口失败: {e}")
            return False
    
    def resize_window(self, width: int, height: int) -> bool:
        """
        调整窗口大小
        
        Args:
            width: 目标宽度
            height: 目标高度
            
        Returns:
            是否成功调整
        """
        if not self.window:
            if not self.find_window():
                return False
        
        try:
            self.window.resizeTo(width, height)
            return True
        except Exception as e:
            print(f"[错误] 调整窗口大小失败: {e}")
            return False


class WindowBindError(AutoLoginError):
    """窗口绑定错误"""
    pass
    """
    自动登录配置类
    
    Attributes:
        typing_delay: 每次按键之间的延迟（秒）
        field_delay: 切换字段之间的延迟（秒）
        click_delay: 点击后的延迟（秒）
        timeout: 登录超时时间（秒）
        retry_count: 失败重试次数
        take_screenshot: 是否截图保存（调试用）
        screenshot_path: 截图保存路径
    """
    typing_delay: float = 0.05      # 打字延迟
    field_delay: float = 0.5        # 字段切换延迟
    click_delay: float = 1.0        # 点击延迟
    timeout: int = 30               # 超时时间
    retry_count: int = 3            # 重试次数
    take_screenshot: bool = False   # 是否截图
    screenshot_path: str = "./screenshots"  # 截图路径


class AutoLogin:
    """
    自动登录类
    
    使用 pyautogui 模拟鼠标键盘操作，自动完成 PURPLE 平台的登录流程。
    支持坐标配置、错误处理和重试机制。
    
    Attributes:
        coordinates: 登录界面坐标配置
        config: 自动登录配置
        status: 当前登录状态
        status_callback: 状态变更回调函数
    """
    
    def __init__(self, 
                 coordinates: Optional[LoginCoordinates] = None,
                 config: Optional[LoginConfig] = None,
                 config_manager: Optional[ConfigManager] = None):
        """
        初始化自动登录器
        
        Args:
            coordinates: 坐标配置，如果为 None 则使用默认配置
            config: 登录配置，如果为 None 则使用默认配置
            config_manager: 配置管理器，用于从配置文件加载设置
        """
        # 加载坐标配置
        if coordinates:
            self.coordinates = coordinates
        elif config_manager:
            # 尝试从配置加载
            coord_data = config_manager.get("autologin.coordinates")
            if coord_data:
                self.coordinates = LoginCoordinates.from_dict(coord_data)
            else:
                self.coordinates = LoginCoordinates()
        else:
            self.coordinates = LoginCoordinates()
        
        # 加载登录配置
        if config:
            self.config = config
        elif config_manager:
            config_data = config_manager.get("autologin.config", {})
            self.config = LoginConfig(**config_data)
        else:
            self.config = LoginConfig()
        
        self.status = LoginStatus.IDLE
        self.status_callback: Optional[Callable[[LoginStatus, str], None]] = None
        
        # 初始化窗口绑定器
        self.window_binder = WindowBinder(self.coordinates.window_title)
        
        # 配置 pyautogui
        if PYAUTOGUI_AVAILABLE:
            pyautogui.FAILSAFE = True  # 启用故障安全（鼠标移到左上角停止）
            pyautogui.PAUSE = 0.1      # 默认暂停时间
        
        self._config_manager = config_manager
    
    def set_status_callback(self, callback: Callable[[LoginStatus, str], None]) -> None:
        """
        设置状态变更回调函数
        
        Args:
            callback: 回调函数，接收状态和消息两个参数
        """
        self.status_callback = callback
    
    def _update_status(self, status: LoginStatus, message: str = "") -> None:
        """
        更新登录状态
        
        Args:
            status: 新状态
            message: 状态消息
        """
        self.status = status
        if self.status_callback:
            self.status_callback(status, message)
        print(f"[AutoLogin] {status.value}: {message}")
    
    def _validate_coordinates(self) -> bool:
        """
        验证坐标配置是否有效
        
        Returns:
            有效返回 True，否则返回 False
        """
        coords = self.coordinates
        
        # 检查必要的坐标
        if coords.username_x is None or coords.username_y is None:
            raise CoordinateError("用户名输入框坐标未设置")
        if coords.password_x is None or coords.password_y is None:
            raise CoordinateError("密码输入框坐标未设置")
        if coords.login_button_x is None or coords.login_button_y is None:
            raise CoordinateError("登录按钮坐标未设置")
        
        # 检查坐标范围（假设屏幕分辨率为 1920x1080 或更高）
        screen_width, screen_height = self._get_screen_size()
        
        for name, x, y in [
            ("用户名", coords.username_x, coords.username_y),
            ("密码", coords.password_x, coords.password_y),
            ("登录按钮", coords.login_button_x, coords.login_button_y)
        ]:
            if x < 0 or x > screen_width or y < 0 or y > screen_height:
                raise CoordinateError(
                    f"{name}坐标 ({x}, {y}) 超出屏幕范围 "
                    f"(屏幕尺寸: {screen_width}x{screen_height})"
                )
        
        return True
    
    def _get_screen_size(self) -> Tuple[int, int]:
        """
        获取屏幕尺寸
        
        Returns:
            (宽度, 高度) 元组
        """
        if PYAUTOGUI_AVAILABLE:
            return pyautogui.size()
        else:
            # 默认返回 1920x1080
            return (1920, 1080)
    
    def _click(self, x: int, y: int, duration: float = 0.2) -> None:
        """
        在指定坐标点击
        
        Args:
            x: X 坐标
            y: Y 坐标
            duration: 移动持续时间
        """
        if PYAUTOGUI_AVAILABLE:
            pyautogui.click(x, y, duration=duration)
        else:
            print(f"[模拟] 点击坐标 ({x}, {y})")
    
    def _type_text(self, text: str, interval: float = 0.05) -> None:
        """
        输入文本
        
        Args:
            text: 要输入的文本
            interval: 按键间隔
        """
        if PYAUTOGUI_AVAILABLE:
            pyautogui.typewrite(text, interval=interval)
        else:
            print(f"[模拟] 输入文本: {'*' * len(text)}")
    
    def _press_key(self, key: str) -> None:
        """
        按下指定按键
        
        Args:
            key: 按键名称
        """
        if PYAUTOGUI_AVAILABLE:
            pyautogui.press(key)
        else:
            print(f"[模拟] 按下按键: {key}")
    
    def _hotkey(self, *keys: str) -> None:
        """
        按下组合键
        
        Args:
            *keys: 要按下的按键序列
        """
        if PYAUTOGUI_AVAILABLE:
            pyautogui.hotkey(*keys)
        else:
            print(f"[模拟] 按下组合键: {'+'.join(keys)}")
    
    def _take_screenshot(self, filename: str) -> None:
        """
        截图保存
        
        Args:
            filename: 文件名
        """
        if not self.config.take_screenshot:
            return
        
        if PYAUTOGUI_AVAILABLE:
            import os
            os.makedirs(self.config.screenshot_path, exist_ok=True)
            filepath = Path(self.config.screenshot_path) / filename
            pyautogui.screenshot(str(filepath))
            print(f"[截图] 已保存: {filepath}")
    
    def login(self, username: str, password: str) -> Tuple[bool, str]:
        """
        执行自动登录
        
        Args:
            username: 用户名
            password: 密码
            
        Returns:
            (是否成功, 消息) 元组
            
        Raises:
            CoordinateError: 坐标配置无效时
            LoginTimeoutError: 登录超时时
            LoginFailedError: 登录失败时
        """
        if not PYAUTOGUI_AVAILABLE:
            return False, "pyautogui 未安装，无法执行自动登录"
        
        # 验证坐标
        try:
            self._validate_coordinates()
        except CoordinateError as e:
            return False, f"坐标配置错误: {e}"
        
        # 检查平台
        if platform.system() != "Windows":
            print("[警告] 当前不是 Windows 系统，自动登录可能无法正常工作")
        
        # 执行登录（带重试）
        for attempt in range(self.config.retry_count):
            try:
                self._update_status(LoginStatus.PREPARING, f"第 {attempt + 1} 次尝试")
                
                result = self._do_login(username, password)
                if result[0]:
                    return result
                
                # 失败则等待后重试
                if attempt < self.config.retry_count - 1:
                    time.sleep(2)
                    
            except Exception as e:
                self._update_status(LoginStatus.FAILED, str(e))
                if attempt < self.config.retry_count - 1:
                    time.sleep(2)
                else:
                    return False, f"登录失败: {e}"
        
        return False, "达到最大重试次数，登录失败"
    
    def _do_login(self, username: str, password: str) -> Tuple[bool, str]:
        """
        执行单次登录操作
        
        支持两种模式：
        1. 绝对坐标模式 - 直接使用配置的屏幕坐标
        2. 窗口绑定模式 - 自动查找 PURPLE 窗口，使用相对坐标
        
        Args:
            username: 用户名
            password: 密码
            
        Returns:
            (是否成功, 消息) 元组
        """
        coords = self.coordinates
        start_time = time.time()
        
        # 如果使用窗口绑定模式，先绑定窗口
        field_coords = {}
        if coords.use_relative:
            self._update_status(LoginStatus.PREPARING, "绑定 PURPLE 窗口")
            
            # 查找并激活窗口
            if not self.window_binder.find_window():
                return False, f"未找到标题包含 '{coords.window_title}' 的窗口"
            
            if not self.window_binder.activate_window():
                return False, "无法激活 PURPLE 窗口"
            
            # 获取所有字段的绝对坐标
            try:
                field_coords = self.window_binder.get_login_field_coords(coords)
            except WindowBindError as e:
                return False, f"窗口绑定失败: {e}"
            
            print(f"[信息] 窗口绑定成功，标题: {self.window_binder.window.title}")
            rect = self.window_binder.get_window_rect()
            if rect:
                print(f"[信息] 窗口位置: ({rect[0]}, {rect[1]}), 大小: {rect[2]}x{rect[3]}")
        else:
            # 使用绝对坐标
            field_coords = {
                'username': (coords.username_x, coords.username_y),
                'password': (coords.password_x, coords.password_y),
                'login_button': (coords.login_button_x, coords.login_button_y),
            }
        
        # 验证坐标
        if not field_coords:
            return False, "无法获取登录字段坐标"
        
        # 步骤 1: 点击用户名输入框
        self._update_status(LoginStatus.ENTERING_USERNAME, "点击用户名输入框")
        username_x, username_y = field_coords['username']
        self._click(username_x, username_y)
        time.sleep(self.config.field_delay)
        
        # 全选并清除现有内容
        self._hotkey('ctrl', 'a')
        self._press_key('delete')
        time.sleep(0.2)
        
        # 输入用户名
        self._type_text(username, interval=self.config.typing_delay)
        time.sleep(self.config.field_delay)
        
        # 检查超时
        if time.time() - start_time > self.config.timeout:
            raise LoginTimeoutError("输入用户名超时")
        
        # 步骤 2: 点击密码输入框
        self._update_status(LoginStatus.ENTERING_PASSWORD, "点击密码输入框")
        password_x, password_y = field_coords['password']
        self._click(password_x, password_y)
        time.sleep(self.config.field_delay)
        
        # 全选并清除现有内容
        self._hotkey('ctrl', 'a')
        self._press_key('delete')
        time.sleep(0.2)
        
        # 输入密码
        self._type_text(password, interval=self.config.typing_delay)
        time.sleep(self.config.field_delay)
        
        # 检查超时
        if time.time() - start_time > self.config.timeout:
            raise LoginTimeoutError("输入密码超时")
        
        # 步骤 3: 点击登录按钮
        self._update_status(LoginStatus.CLICKING_LOGIN, "点击登录按钮")
        login_x, login_y = field_coords['login_button']
        self._click(login_x, login_y)
        time.sleep(self.config.click_delay)
        
        # 截图（调试用）
        self._take_screenshot(f"login_attempt_{int(time.time())}.png")
        
        # 步骤 4: 等待响应
        self._update_status(LoginStatus.WAITING_RESPONSE, "等待登录响应")
        
        # 这里可以添加检测登录成功/失败的逻辑
        # 例如：检测特定像素颜色、查找特定图像等
        # 目前简化处理，等待固定时间后认为成功
        time.sleep(3)
        
        # 检查超时
        if time.time() - start_time > self.config.timeout:
            raise LoginTimeoutError("等待登录响应超时")
        
        self._update_status(LoginStatus.SUCCESS, "登录操作完成")
        return True, "登录操作已执行"
    
    def save_coordinates(self) -> None:
        """
        保存当前坐标配置到配置文件
        """
        if self._config_manager:
            self._config_manager.set(
                "autologin.coordinates", 
                self.coordinates.to_dict()
            )
            self._config_manager.save()
            print("[信息] 坐标配置已保存")
    
    def load_coordinates(self) -> None:
        """
        从配置文件加载坐标配置
        """
        if self._config_manager:
            coord_data = self._config_manager.get("autologin.coordinates")
            if coord_data:
                self.coordinates = LoginCoordinates.from_dict(coord_data)
                print("[信息] 坐标配置已加载")


class CoordinateTester:
    """
    坐标测试工具类
    
    用于测试和校准登录界面元素的坐标位置。
    提供可视化反馈，帮助用户确定正确的坐标。
    """
    
    def __init__(self):
        """初始化坐标测试器"""
        if not PYAUTOGUI_AVAILABLE:
            print("[警告] pyautogui 未安装，坐标测试功能不可用")
    
    def test_click(self, x: int, y: int, delay: int = 3) -> None:
        """
        测试点击指定坐标
        
        在点击前会有倒计时，让用户有时间将鼠标移开。
        
        Args:
            x: X 坐标
            y: Y 坐标
            delay: 倒计时秒数
        """
        if not PYAUTOGUI_AVAILABLE:
            print("[错误] pyautogui 未安装")
            return
        
        print(f"将在 {delay} 秒后点击坐标 ({x}, {y})")
        print("请将鼠标移开，避免干扰...")
        
        for i in range(delay, 0, -1):
            print(f"倒计时: {i}...")
            time.sleep(1)
        
        # 移动鼠标到指定位置（不点击）
        pyautogui.moveTo(x, y, duration=0.5)
        print(f"鼠标已移动到 ({x}, {y})")
        print("请检查位置是否正确")
    
    def test_coordinates(self, coordinates: LoginCoordinates) -> None:
        """
        测试所有登录坐标
        
        依次测试用户名、密码和登录按钮的坐标。
        
        Args:
            coordinates: 坐标配置
        """
        if not PYAUTOGUI_AVAILABLE:
            print("[错误] pyautogui 未安装")
            return
        
        print("=" * 50)
        print("坐标测试工具")
        print("=" * 50)
        print("\n这个工具将帮助你验证登录界面元素的坐标。")
        print("每次测试前有 3 秒倒计时，请将鼠标移开。\n")
        
        # 测试用户名输入框
        input("按 Enter 测试用户名输入框坐标...")
        self.test_click(coordinates.username_x, coordinates.username_y)
        time.sleep(2)
        
        # 测试密码输入框
        input("\n按 Enter 测试密码输入框坐标...")
        self.test_click(coordinates.password_x, coordinates.password_y)
        time.sleep(2)
        
        # 测试登录按钮
        input("\n按 Enter 测试登录按钮坐标...")
        self.test_click(coordinates.login_button_x, coordinates.login_button_y)
        time.sleep(2)
        
        print("\n" + "=" * 50)
        print("坐标测试完成")
        print("=" * 50)
    
    def get_mouse_position(self) -> Tuple[int, int]:
        """
        获取当前鼠标位置
        
        Returns:
            (x, y) 坐标元组
        """
        if not PYAUTOGUI_AVAILABLE:
            return (0, 0)
        
        return pyautogui.position()
    
    def track_mouse(self, duration: int = 10) -> None:
        """
        实时跟踪鼠标位置
        
        Args:
            duration: 跟踪持续时间（秒）
        """
        if not PYAUTOGUI_AVAILABLE:
            print("[错误] pyautogui 未安装")
            return
        
        print(f"鼠标位置跟踪（持续 {duration} 秒）...")
        print("按 Ctrl+C 提前结束\n")
        
        try:
            start_time = time.time()
            while time.time() - start_time < duration:
                x, y = pyautogui.position()
                print(f"\r当前位置: ({x}, {y})    ", end="", flush=True)
                time.sleep(0.1)
        except KeyboardInterrupt:
            pass
        
        print("\n\n跟踪结束")
    
    def interactive_calibration(self) -> LoginCoordinates:
        """
        交互式坐标校准
        
        引导用户逐步校准所有坐标点。
        
        Returns:
            校准后的坐标配置
        """
        if not PYAUTOGUI_AVAILABLE:
            print("[错误] pyautogui 未安装")
            return LoginCoordinates()
        
        print("=" * 60)
        print("交互式坐标校准工具")
        print("=" * 60)
        print("\n这个工具将引导你校准登录界面的所有坐标。")
        print("请在倒计时结束后，将鼠标移动到指定位置并保持不动。\n")
        
        coords = LoginCoordinates()
        
        def calibrate_point(name: str) -> Tuple[int, int]:
            """校准单个点"""
            print(f"\n准备校准: {name}")
            print("3 秒后将记录鼠标位置...")
            
            for i in range(3, 0, -1):
                print(f"{i}...")
                time.sleep(1)
            
            x, y = pyautogui.position()
            print(f"✓ 已记录 {name} 坐标: ({x}, {y})")
            return x, y
        
        # 校准用户名输入框
        coords.username_x, coords.username_y = calibrate_point("用户名输入框")
        
        # 校准密码输入框
        coords.password_x, coords.password_y = calibrate_point("密码输入框")
        
        # 校准登录按钮
        coords.login_button_x, coords.login_button_y = calibrate_point("登录按钮")
        
        # 可选：校准"记住我"复选框
        print('\n是否校准"记住我"复选框？')
        response = input("输入 y 校准，或按 Enter 跳过: ").lower()
        if response == 'y':
            coords.remember_me_x, coords.remember_me_y = calibrate_point("记住我复选框")
        
        print("\n" + "=" * 60)
        print("校准完成！")
        print("=" * 60)
        print(f"\n用户名输入框: ({coords.username_x}, {coords.username_y})")
        print(f"密码输入框: ({coords.password_x}, {coords.password_y})")
        print(f"登录按钮: ({coords.login_button_x}, {coords.login_button_y})")
        if coords.remember_me_x:
            print(f"记住我复选框: ({coords.remember_me_x}, {coords.remember_me_y})")
        
        return coords
    
    def interactive_window_calibration(self) -> LoginCoordinates:
        """
        交互式窗口绑定校准
        
        使用窗口绑定模式，通过相对坐标进行校准。
        自动查找 PURPLE 窗口，然后校准窗口内的相对坐标。
        
        Returns:
            校准后的坐标配置（启用窗口绑定模式）
        """
        if not PYAUTOGUI_AVAILABLE:
            print("[错误] pyautogui 未安装")
            return LoginCoordinates()
        
        if not PYGETWINDOW_AVAILABLE:
            print("[错误] pygetwindow 未安装，无法使用窗口绑定功能")
            print("请运行: pip install pygetwindow")
            return LoginCoordinates()
        
        print("=" * 60)
        print("交互式窗口绑定校准工具")
        print("=" * 60)
        print("\n此工具将自动查找 PURPLE 窗口并校准相对坐标。")
        print("确保 PURPLE 登录界面已经打开。\n")
        
        # 查找窗口
        binder = WindowBinder("PURPLE")
        print("正在查找 PURPLE 窗口...")
        
        if not binder.find_window():
            print("[错误] 未找到 PURPLE 窗口")
            print("请确保 PURPLE 已经启动并显示登录界面")
            return LoginCoordinates()
        
        print(f"✓ 找到窗口: {binder.window.title}")
        
        # 激活窗口
        if not binder.activate_window():
            print("[警告] 无法激活窗口，将尝试继续...")
        
        # 获取窗口信息
        rect = binder.get_window_rect()
        if rect:
            print(f"窗口位置: ({rect[0]}, {rect[1]})")
            print(f"窗口大小: {rect[2]}x{rect[3]}")
        
        print("\n现在将校准窗口内的相对坐标。")
        print("请在倒计时结束后，将鼠标移动到指定位置。\n")
        
        coords = LoginCoordinates()
        coords.use_relative = True  # 启用相对坐标模式
        coords.window_title = binder.window.title
        
        def calibrate_relative_point(name: str) -> Tuple[int, int]:
            """校准相对坐标点"""
            print(f"\n准备校准: {name}")
            print("3 秒后将记录鼠标相对于窗口的位置...")
            
            for i in range(3, 0, -1):
                print(f"{i}...")
                time.sleep(1)
            
            # 获取鼠标绝对位置
            abs_x, abs_y = pyautogui.position()
            
            # 计算相对位置
            if rect:
                rel_x = abs_x - rect[0]
                rel_y = abs_y - rect[1]
            else:
                rel_x = abs_x
                rel_y = abs_y
            
            print(f"✓ 已记录 {name} 相对坐标: ({rel_x}, {rel_y})")
            print(f"  (绝对坐标: {abs_x}, {abs_y})")
            return rel_x, rel_y
        
        # 校准各字段的相对坐标
        coords.username_x, coords.username_y = calibrate_relative_point("用户名输入框")
        coords.password_x, coords.password_y = calibrate_relative_point("密码输入框")
        coords.login_button_x, coords.login_button_y = calibrate_relative_point("登录按钮")
        
        # 可选：校准"记住我"复选框
        print('\n是否校准"记住我"复选框？')
        response = input("输入 y 校准，或按 Enter 跳过: ").lower()
        if response == 'y':
            coords.remember_me_x, coords.remember_me_y = calibrate_relative_point("记住我复选框")
        
        print("\n" + "=" * 60)
        print("窗口绑定校准完成！")
        print("=" * 60)
        print(f"\n窗口标题: {coords.window_title}")
        print(f"使用相对坐标: {coords.use_relative}")
        print(f"\n用户名输入框相对坐标: ({coords.username_x}, {coords.username_y})")
        print(f"密码输入框相对坐标: ({coords.password_x}, {coords.password_y})")
        print(f"登录按钮相对坐标: ({coords.login_button_x}, {coords.login_button_y})")
        if coords.remember_me_x:
            print(f"记住我复选框相对坐标: ({coords.remember_me_x}, {coords.remember_me_y})")
        print("\n提示: 使用相对坐标后，即使移动窗口位置也能正常登录！")
        
        return coords


def create_auto_login(config_manager: Optional[ConfigManager] = None) -> AutoLogin:
    """
    创建自动登录器实例的便捷函数
    
    Args:
        config_manager: 配置管理器实例
        
    Returns:
        AutoLogin 实例
    """
    return AutoLogin(config_manager=config_manager)


def test_coordinates_tool() -> None:
    """
    坐标测试工具入口函数
    """
    tester = CoordinateTester()
    
    print("=" * 60)
    print("PURPLE Controller - 坐标测试工具")
    print("=" * 60)
    print("\n1. 测试预设坐标")
    print("2. 交互式校准坐标")
    print("3. 跟踪鼠标位置")
    print("4. 获取当前鼠标位置")
    print("5. 退出")
    
    choice = input("\n请选择操作 (1-5): ").strip()
    
    if choice == "1":
        # 使用默认或配置的坐标进行测试
        coords = LoginCoordinates()
        tester.test_coordinates(coords)
    
    elif choice == "2":
        coords = tester.interactive_calibration()
        
        # 询问是否保存
        save = input("\n是否保存校准后的坐标？ (y/n): ").lower()
        if save == 'y':
            # 这里可以保存到配置文件
            print("坐标配置:")
            print(coords.to_dict())
    
    elif choice == "3":
        duration = input("输入跟踪持续时间（秒，默认 10）: ").strip()
        duration = int(duration) if duration.isdigit() else 10
        tester.track_mouse(duration)
    
    elif choice == "4":
        x, y = tester.get_mouse_position()
        print(f"当前鼠标位置: ({x}, {y})")
    
    elif choice == "5":
        print("退出")
    
    else:
        print("无效选择")


if __name__ == "__main__":
    print("=" * 60)
    print("PURPLE Controller - 自动登录模块测试")
    print("=" * 60)
    
    # 测试 1: 创建自动登录器
    print("\n[测试 1] 创建自动登录器...")
    auto_login = AutoLogin()
    print(f"✓ 自动登录器创建成功")
    print(f"  用户名坐标: ({auto_login.coordinates.username_x}, {auto_login.coordinates.username_y})")
    print(f"  密码坐标: ({auto_login.coordinates.password_x}, {auto_login.coordinates.password_y})")
    print(f"  登录按钮坐标: ({auto_login.coordinates.login_button_x}, {auto_login.coordinates.login_button_y})")
    
    # 测试 2: 坐标验证
    print("\n[测试 2] 坐标验证...")
    try:
        auto_login._validate_coordinates()
        print("✓ 坐标验证通过")
    except CoordinateError as e:
        print(f"✗ 坐标验证失败: {e}")
    
    # 测试 3: 坐标测试工具
    print("\n[测试 3] 坐标测试工具...")
    tester = CoordinateTester()
    print("✓ 坐标测试工具创建成功")
    
    # 测试 4: 获取屏幕尺寸
    print("\n[测试 4] 获取屏幕尺寸...")
    width, height = auto_login._get_screen_size()
    print(f"✓ 屏幕尺寸: {width}x{height}")
    
    # 测试 5: 配置保存和加载
    print("\n[测试 5] 配置保存和加载...")
    from config import ConfigManager
    test_config = ConfigManager("/tmp/purple-controller-autologin-test.json")
    
    # 修改坐标
    auto_login.coordinates.username_x = 100
    auto_login.coordinates.username_y = 200
    auto_login.save_coordinates()
    
    # 创建新的登录器加载配置
    auto_login2 = AutoLogin(config_manager=test_config)
    print(f"✓ 加载的坐标: ({auto_login2.coordinates.username_x}, {auto_login2.coordinates.username_y})")
    
    # 清理
    import os
    if os.path.exists("/tmp/purple-controller-autologin-test.json"):
        os.remove("/tmp/purple-controller-autologin-test.json")
    
    print("\n" + "=" * 60)
    print("所有测试完成!")
    print("=" * 60)
    print("\n注意: 实际的自动登录测试需要在 Windows 系统上运行")
    print("      并且需要安装 pyautogui: pip install pyautogui")
