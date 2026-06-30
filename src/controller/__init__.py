"""
控制器模块 — ADB 控制和鼠标模拟
"""

import subprocess
import time
from abc import ABC, abstractmethod
from typing import Optional


class BaseController(ABC):
    """控制器的抽象基类"""

    @abstractmethod
    def connect(self) -> bool:
        """尝试连接，返回是否成功"""
        ...

    @abstractmethod
    def drag(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 200):
        """从 (x1,y1) 拖拽到 (x2,y2)"""
        ...

    @abstractmethod
    def tap(self, x: int, y: int):
        """点击 (x,y)"""
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    def disconnect(self):
        pass


class ADBController(BaseController):
    """通过 ADB 控制模拟器"""

    def __init__(self, adb_path: str = "adb", device_serial: Optional[str] = None):
        self.adb_path = adb_path
        self.device_serial = device_serial
        self._android_width: int = 1080
        self._android_height: int = 1920
        self._connected = False

    @property
    def name(self) -> str:
        return "ADB"

    def connect(self) -> bool:
        """检测 ADB 设备连接"""
        try:
            cmd = [self.adb_path, "devices"]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            lines = result.stdout.strip().split('\n')
            devices = []
            for line in lines[1:]:
                if '\tdevice' in line or '\tdevice\n' in line:
                    serial = line.split('\t')[0]
                    devices.append(serial)

            if not devices:
                return False

            if self.device_serial and self.device_serial in devices:
                pass
            elif devices:
                self.device_serial = devices[0]

            # 获取屏幕分辨率
            size_cmd = [self.adb_path, "-s", self.device_serial, "shell", "wm", "size"]
            size_result = subprocess.run(size_cmd, capture_output=True, text=True, timeout=5)
            if "Physical size:" in size_result.stdout:
                size_str = size_result.stdout.split("Physical size:")[-1].strip()
                w, h = size_str.split("x")
                self._android_width = int(w)
                self._android_height = int(h)

            self._connected = True
            return True
        except Exception:
            return False

    def drag(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 200):
        if not self._connected:
            raise RuntimeError("ADB 未连接")
        cmd = [
            self.adb_path, "-s", self.device_serial,
            "shell", "input", "touchscreen", "swipe",
            str(x1), str(y1), str(x2), str(y2),
            str(duration_ms)
        ]
        subprocess.run(cmd, capture_output=True, timeout=10)

    def tap(self, x: int, y: int):
        if not self._connected:
            raise RuntimeError("ADB 未连接")
        cmd = [
            self.adb_path, "-s", self.device_serial,
            "shell", "input", "tap", str(x), str(y)
        ]
        subprocess.run(cmd, capture_output=True, timeout=5)

    def screen_to_adb(self, screen_x: int, screen_y: int,
                      emulator_x: int, emulator_y: int,
                      emulator_w: int, emulator_h: int) -> tuple[int, int]:
        """将屏幕坐标转换为 ADB 坐标"""
        adb_x = int((screen_x - emulator_x) / emulator_w * self._android_width)
        adb_y = int((screen_y - emulator_y) / emulator_h * self._android_height)
        return adb_x, adb_y

    @property
    def android_width(self) -> int:
        return self._android_width

    @property
    def android_height(self) -> int:
        return self._android_height


class MouseController(BaseController):
    """通过模拟鼠标操作控制"""

    def __init__(self):
        self._connected = True  # 鼠标模式始终可用

    @property
    def name(self) -> str:
        return "鼠标模拟"

    def connect(self) -> bool:
        try:
            import pyautogui
            pyautogui.FAILSAFE = True
            pyautogui.PAUSE = 0.01
            return True
        except Exception:
            return False

    def drag(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 200):
        import pyautogui
        duration_sec = max(0.05, duration_ms / 1000.0)
        # 先移动到起点
        pyautogui.moveTo(x1, y1, duration=0.05)
        # 按下并拖动
        pyautogui.mouseDown(button='left')
        time.sleep(0.02)
        pyautogui.moveTo(x2, y2, duration=duration_sec)
        time.sleep(0.02)
        pyautogui.mouseUp(button='left')

    def tap(self, x: int, y: int):
        import pyautogui
        pyautogui.click(x, y)

    def screen_to_adb(self, screen_x: int, screen_y: int,
                      emulator_x: int, emulator_y: int,
                      emulator_w: int, emulator_h: int) -> tuple[int, int]:
        """鼠标模式：屏幕坐标即最终坐标，不需要转换"""
        return screen_x, screen_y


def create_controller(adb_path: str = "adb") -> BaseController:
    """工厂函数：优先 ADB，失败则创建鼠标控制器（由调用方处理）"""
    adb = ADBController(adb_path=adb_path)
    if adb.connect():
        return adb
    return MouseController()
