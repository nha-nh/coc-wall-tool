"""
PyInstaller 打包脚本
运行: python build_exe.py
"""

import subprocess
import sys
import os

def build():
    # 确保在项目根目录运行
    project_root = os.path.dirname(os.path.abspath(__file__))
    os.chdir(project_root)

    # PyInstaller 参数
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--console",
        "--name", "COCWallTool",
        "--icon", "yyp.ico",
        "--add-data", f"src{os.pathsep}src",
        "--add-data", f"yyp.ico{os.pathsep}.",
        "--exclude-module", "PyQt5",
        "--hidden-import", "cv2",
        "--hidden-import", "numpy",
        "--hidden-import", "pyautogui",
        "--clean",
        "--noconfirm",
        "main.py"
    ]

    print("开始打包...")
    result = subprocess.run(cmd, capture_output=False)
    if result.returncode == 0:
        print(f"\n✅ 打包完成！")
        print(f"输出目录: {os.path.join(project_root, 'dist')}")
    else:
        print(f"\n❌ 打包失败 with code {result.returncode}")

if __name__ == "__main__":
    build()
