"""
主窗口 — 步骤引导式 UI，浅色主题
"""

import sys
import os
import webbrowser
import threading
import time

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QTextEdit, QGroupBox, QSlider, QSpinBox,
    QFileDialog, QMessageBox, QProgressBar, QApplication,
    QFrame, QStackedWidget, QSizePolicy, QCheckBox
)
from PySide6.QtCore import (
    Qt, QTimer, Signal, Slot, QThread, QObject, QSize
)
from PySide6.QtGui import QFont, QIcon, QTextCursor, QPainter, QPen, QColor, QMouseEvent

from src.ocr.grid_extractor import GridExtractor
from src.controller import MouseController, BaseController
from src.engine.drag_engine import DragEngine
from src.gui.overlay import OverlayWindow, TestPathWindow

# ── 浅色主题色 ──────────────────────────────────────────
CLR_PRIMARY = "#1976D2"
CLR_PRIMARY_HOVER = "#1565C0"
CLR_ACCENT = "#FF6F00"
CLR_BG = "#F5F5F5"
CLR_CARD = "#FFFFFF"
CLR_TEXT = "#212121"
CLR_HINT = "#757575"
CLR_BORDER = "#E0E0E0"
CLR_SUCCESS = "#4CAF50"
CLR_DANGER = "#E53935"

# 菱形图片宽高比（用于计算最佳显示高度）
IMAGE_ASPECT = 1.3269844867378726
# 窗口宽 → 图片宽的比例（经典地图皮肤：图片宽 = 窗口宽 × 1150/1614）
WIN_TO_IMG_RATIO = 1150 / 1614

STYLE_GLOBAL = f"""
* {{ font-family: "Microsoft YaHei", "Segoe UI", sans-serif; }}
QMainWindow {{ background: {CLR_BG}; }}
QGroupBox {{
    background: {CLR_CARD};
    border: 1px solid {CLR_BORDER};
    border-radius: 8px;
    margin-top: 12px;
    padding: 12px 8px 8px 8px;
    font-weight: bold;
    color: {CLR_TEXT};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 16px;
    padding: 0 6px;
    color: {CLR_PRIMARY};
}}
QLabel {{ color: {CLR_TEXT}; font-size: 12px; }}
QSlider::groove:horizontal {{
    height: 6px;
    background: {CLR_BORDER};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    width: 16px; height: 16px;
    background: {CLR_PRIMARY};
    border-radius: 8px;
    margin: -5px 0;
}}
QProgressBar {{
    border: 1px solid {CLR_BORDER};
    border-radius: 6px;
    text-align: center;
    color: {CLR_TEXT};
    background: {CLR_BORDER};
    height: 22px;
}}
QProgressBar::chunk {{
    background: {CLR_PRIMARY};
    border-radius: 5px;
}}
QTextEdit {{
    background: {CLR_CARD};
    color: {CLR_TEXT};
    border: 1px solid {CLR_BORDER};
    border-radius: 6px;
    font-size: 11px;
}}
QSpinBox {{
    border: 1px solid {CLR_BORDER};
    border-radius: 4px;
    padding: 2px 6px;
    color: {CLR_TEXT};
    background: {CLR_CARD};
}}
QSpinBox::up-button {{
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 18px;
    border-left: 1px solid {CLR_BORDER};
    border-bottom: 1px solid {CLR_BORDER};
    border-top-right-radius: 3px;
    background: #E8E8E8;
}}
QSpinBox::down-button {{
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 18px;
    border-left: 1px solid {CLR_BORDER};
    border-bottom-right-radius: 3px;
    background: #E8E8E8;
}}
QSpinBox::up-arrow {{
    image: none;
    width: 0; height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-bottom: 5px solid #555;
}}
QSpinBox::down-arrow {{
    image: none;
    width: 0; height: 0;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #555;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: #D0D0D0; }}
"""

BTN_PRIMARY = f"""
QPushButton {{
    background: {CLR_PRIMARY};
    color: white;
    border: none;
    border-radius: 6px;
    padding: 8px 20px;
    font-size: 13px;
    font-weight: bold;
}}
QPushButton:hover {{ background: {CLR_PRIMARY_HOVER}; }}
QPushButton:disabled {{ background: #BDBDBD; color: #888; }}
"""

BTN_NORMAL = f"""
QPushButton {{
    background: {CLR_CARD};
    color: {CLR_TEXT};
    border: 1px solid {CLR_BORDER};
    border-radius: 6px;
    padding: 6px 14px;
    font-size: 12px;
}}
QPushButton:hover {{ background: #EEEEEE; }}
QPushButton:disabled {{ color: #BDBDBD; }}
"""

BTN_ACCENT = f"""
QPushButton {{
    background: {CLR_ACCENT};
    color: white;
    border: none;
    border-radius: 6px;
    padding: 8px 24px;
    font-size: 14px;
    font-weight: bold;
}}
QPushButton:hover {{ background: #EF6C00; }}
QPushButton:disabled {{ background: #BDBDBD; color: #888; }}
"""

BTN_LINK = f"""
QPushButton {{
    background: transparent;
    color: {CLR_PRIMARY};
    border: none;
    font-size: 11px;
    text-decoration: underline;
    padding: 0;
}}
QPushButton:hover {{ color: {CLR_PRIMARY_HOVER}; }}
"""


# ── 步骤指示器 ──────────────────────────────────────────
class StepIndicator(QWidget):
    step_changed = Signal(int)

    STEPS = ["① 加载图片", "② 定位测试", "③ 执行"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current = 0
        self.setFixedHeight(70)
        self.setMinimumWidth(400)

    def set_step(self, n: int):
        self._current = max(0, min(2, n))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()
        cy = 22  # circle center y
        r = 14   # circle radius

        # Evenly distribute steps
        step_w = w / 3

        for i in range(3):
            cx = int(step_w * (i + 0.5))
            label = self.STEPS[i]

            # Circle
            if i < self._current:
                painter.setBrush(QColor(CLR_SUCCESS))
                painter.setPen(Qt.NoPen)
            elif i == self._current:
                painter.setBrush(QColor(CLR_PRIMARY))
                painter.setPen(QPen(QColor(CLR_PRIMARY), 2))
            else:
                painter.setBrush(QColor("#E0E0E0"))
                painter.setPen(Qt.NoPen)
            painter.drawEllipse(cx - r, cy - r, r * 2, r * 2)

            # Number or checkmark inside circle
            if i < self._current:
                painter.setPen(QColor("white"))
                painter.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
                fm = painter.fontMetrics()
                check_w = fm.horizontalAdvance("✓")
                painter.drawText(cx - check_w // 2, cy + 5, "✓")
            elif i == self._current:
                painter.setPen(QColor("white"))
                painter.setFont(QFont("Microsoft YaHei", 10, QFont.Bold))
                num = str(i + 1)
                fm = painter.fontMetrics()
                nw = fm.horizontalAdvance(num)
                painter.drawText(cx - nw // 2, cy + 5, num)
            else:
                painter.setPen(QColor(CLR_HINT))
                painter.setFont(QFont("Microsoft YaHei", 10))
                num = str(i + 1)
                fm = painter.fontMetrics()
                nw = fm.horizontalAdvance(num)
                painter.drawText(cx - nw // 2, cy + 5, num)

            # Label below circle
            color = CLR_TEXT if i <= self._current else CLR_HINT
            painter.setPen(QColor(color))
            font = QFont("Microsoft YaHei", 9, QFont.Bold if i == self._current else QFont.Normal)
            painter.setFont(font)
            fm = painter.fontMetrics()
            lw = fm.horizontalAdvance(label)
            # Limit label width to step width
            max_lw = int(step_w * 0.85)
            if lw > max_lw:
                label = fm.elidedText(label, Qt.ElideRight, max_lw)
                lw = fm.horizontalAdvance(label)
            painter.drawText(cx - lw // 2, cy + r + 18, label)

        # Connecting lines between circles
        for i in range(2):
            x1 = int(step_w * (i + 0.5)) + r + 4
            x2 = int(step_w * (i + 1.5)) - r - 4
            ly = cy
            if i < self._current:
                pen = QPen(QColor(CLR_SUCCESS), 3)
            else:
                pen = QPen(QColor(CLR_BORDER), 2)
            painter.setPen(pen)
            painter.drawLine(x1, ly, x2, ly)


# ── 捕获监听器 ──────────────────────────────────────────
class CaptureListener(QObject):
    point_captured = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._window = None
        self._active = False

    def start(self):
        if self._active:
            return
        self._active = True
        self._window = _CaptureWindow(self)
        self._window.show()

    def stop(self):
        self._active = False
        if self._window:
            self._window.close()
            self._window = None

    def _on_clicked(self, x: int, y: int):
        if self._active:
            self._active = False
            self.point_captured.emit(x, y)
            if self._window:
                self._window.close()
                self._window = None


class _CaptureWindow(QWidget):
    def __init__(self, listener: CaptureListener):
        super().__init__()
        self._listener = listener
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setCursor(Qt.CrossCursor)
        screen = QApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())

    def mousePressEvent(self, event: QMouseEvent):
        pos = event.globalPosition().toPoint()
        self._listener._on_clicked(pos.x(), pos.y())

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1))


# ── 拖拽工作线程 ────────────────────────────────────────
class DragWorker(QThread):
    progress = Signal(int, int, str)
    finished = Signal(bool)
    log = Signal(str)

    def __init__(self, engine: DragEngine, cells: list,
                 start_x: int, start_y: int,
                 overlay_x: float, overlay_y: float,
                 scale_x: float, scale_y: float,
                 duration_ms: int, interval_ms: int,
                 emulator_rect=None, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.cells = cells
        self.start_x = start_x
        self.start_y = start_y
        self.overlay_x = overlay_x
        self.overlay_y = overlay_y
        self.scale_x = scale_x
        self.scale_y = scale_y
        self.duration_ms = duration_ms
        self.interval_ms = interval_ms
        self.emulator_rect = emulator_rect

    def run(self):
        def on_progress(done, total, cell):
            self.progress.emit(done, total, f"({cell.row}, {cell.col})")
        self.engine.set_progress_callback(on_progress)
        self.log.emit(f"开始执行 {len(self.cells)} 次拖拽...")
        success = self.engine.execute_cells(
            self.cells, self.start_x, self.start_y,
            self.overlay_x, self.overlay_y,
            self.scale_x, self.scale_y,
            self.duration_ms, self.interval_ms,
            self.emulator_rect
        )
        self.finished.emit(success)


# ════════════════════════════════════════════════════════
#  主窗口
# ════════════════════════════════════════════════════════

class MainWindow(QMainWindow):
    _cancel_signal = Signal()
    _toggle_signal = Signal()

    def __init__(self):
        super().__init__()
        self.setWindowTitle("🏰 部落冲突城墙自动拖放工具")
        self.setMinimumSize(640, 640)
        self.resize(640, 640)

        # 图标
        if getattr(sys, 'frozen', False):
            ico = os.path.join(sys._MEIPASS, "yyp.ico")
        else:
            ico = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "yyp.ico")
        if os.path.exists(ico):
            self.setWindowIcon(QIcon(ico))

        # 圆角窗口（Windows 11）
        try:
            import ctypes
            DWMWA_WINDOW_CORNER_PREFERENCE = 33
            DWMWCP_ROUND = 2
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                int(self.winId()), DWMWA_WINDOW_CORNER_PREFERENCE,
                ctypes.byref(ctypes.c_int(DWMWCP_ROUND)), ctypes.sizeof(ctypes.c_int))
        except Exception:
            pass

        # 核心组件
        self.controller = MouseController()
        self.controller.connect()
        self.extractor = GridExtractor(44)
        self.engine: DragEngine = None
        self.overlay: OverlayWindow = None
        self.test_path_window: TestPathWindow = None
        self.capture_listener = CaptureListener()
        self._kb_listener = None

        # 状态
        self._start_point: tuple = None
        self._overlay_confirmed = False
        self._test_confirmed = False
        self._current_half = "upper"
        self._worker = None
        self._drag_duration_ms = 300
        self._drag_interval_ms = 200

        self._init_ui()
        self._connect_signals()

        # 全局事件过滤器（Space/Esc）
        QApplication.instance().installEventFilter(self)
        self._kb_listener = None
        self._kb_last_toggle = 0
        self._cancel_signal.connect(self._on_cancel)
        self._toggle_signal.connect(self._on_toggle_pause)

        QTimer.singleShot(100, lambda: self._steps.set_step(0))

    # ── UI 构建 ───────────────────────────────────────

    def _init_ui(self):
        QApplication.instance().setStyle("Fusion")
        QApplication.instance().setStyleSheet(STYLE_GLOBAL)
        self.setStyleSheet("")

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(8)
        root.setContentsMargins(12, 8, 12, 8)

        # ── 顶部：步骤指示器 ──
        self._steps = StepIndicator()
        root.addWidget(self._steps)

        # ── 分隔线 ──
        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"color: {CLR_BORDER};")
        root.addWidget(sep)

        # ── 动态内容区 ──
        self._stack = QStackedWidget()
        self._stack.addWidget(self._build_load_page())
        self._stack.addWidget(self._build_test_page())
        self._stack.addWidget(self._build_execute_page())
        root.addWidget(self._stack, 1)

        # ── 参数设置（始终可见） ──
        root.addWidget(self._build_settings())

        # ── 日志 ──
        self._log_text = QTextEdit()
        self._log_text.setReadOnly(True)
        self._log_text.setMaximumHeight(140)
        self._log_text.setPlaceholderText("运行日志...")
        root.addWidget(self._log_text)

        # 底部弹簧：推内容向上，减少中间空白
        root.addStretch()

        # ── 底部链接 ──
        footer = QHBoxLayout()
        footer.addStretch()
        fl = QLabel("👤 由 你好啊你好 提供  ·  📐 配套工具：")
        fl.setStyleSheet(f"color: {CLR_HINT}; font-size: 11px;")
        footer.addWidget(fl)
        link = QPushButton("网格图片生成器 ↗")
        link.setStyleSheet(f"""
            QPushButton {{
                color: {CLR_PRIMARY};
                background: transparent;
                border: none;
                font-size: 11px;
                font-weight: bold;
                text-decoration: underline;
            }}
            QPushButton:hover {{ color: {CLR_PRIMARY_HOVER}; }}
        """)
        link.setCursor(Qt.PointingHandCursor)
        link.clicked.connect(lambda: webbrowser.open(
            "https://nha-nh.github.io/canvas/GridGenerator/"))
        footer.addWidget(link)
        footer.addStretch()
        root.addLayout(footer)

    # ── 各步骤页面 ───────────────────────────────────

    def _build_connect_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(10)

        title = QLabel("步骤 ① — 准备就绪")
        title.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {CLR_TEXT};")
        layout.addWidget(title)

        hint = QLabel("鼠标模拟模式，确保模拟器窗口可见即可")
        hint.setStyleSheet(f"color: {CLR_HINT}; font-size: 13px;")
        layout.addWidget(hint)

        layout.addStretch()

        self._lbl_connect_status = QLabel("🖱 鼠标模拟模式")
        self._lbl_connect_status.setStyleSheet(f"font-size: 15px; color: {CLR_PRIMARY};")
        self._lbl_connect_status.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._lbl_connect_status)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._btn_connect_next = QPushButton("→ 加载图片")
        self._btn_connect_next.setStyleSheet(BTN_PRIMARY)
        self._btn_connect_next.clicked.connect(lambda: self._go_step(0))
        btn_row.addWidget(self._btn_connect_next)
        btn_row.addStretch()
        layout.addLayout(btn_row)
        layout.addStretch()

        return page

    def _build_load_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(10)

        title = QLabel("步骤 ① — 加载图片并定位")
        title.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {CLR_TEXT};")
        layout.addWidget(title)

        # 加载按钮行（网格 + 选择图片 + 拾取窗口）
        load_row = QHBoxLayout()
        load_row.addWidget(QLabel("网格"))
        self._spin_grid = QSpinBox()
        self._spin_grid.setRange(2, 200)
        self._spin_grid.setValue(44)
        self._spin_grid.setToolTip("默认44×44")
        load_row.addWidget(self._spin_grid)
        self._btn_load = QPushButton("📷 选择网格图片")
        self._btn_load.setStyleSheet(BTN_NORMAL)
        self._btn_load.clicked.connect(self._on_load_image)
        load_row.addWidget(self._btn_load)
        self._btn_pick_win = QPushButton("📐 拾取游戏窗口尺寸")
        self._btn_pick_win.setStyleSheet(BTN_NORMAL)
        self._btn_pick_win.clicked.connect(self._on_pick_window)
        self._btn_pick_win.setEnabled(False)
        load_row.addWidget(self._btn_pick_win)
        load_row.addStretch()
        layout.addLayout(load_row)

        # 信息提示行
        self._lbl_image_info = QLabel("")
        self._lbl_image_info.setStyleSheet(f"color: {CLR_HINT};")
        layout.addWidget(self._lbl_image_info)

        self._lbl_ratio = QLabel("")
        self._lbl_ratio.setStyleSheet(f"color: {CLR_HINT}; font-size: 11px;")
        layout.addWidget(self._lbl_ratio)

        # 覆盖层控制
        ctrl_layout = QVBoxLayout()
        ctrl_layout.setSpacing(6)
        ctrl_frame = QFrame()
        ctrl_frame.setStyleSheet(f"background: {CLR_CARD}; border-radius: 6px; padding: 8px;")
        ctrl_frame.setLayout(ctrl_layout)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("透明度"))
        self._slider_opacity = QSlider(Qt.Horizontal)
        self._slider_opacity.setRange(10, 100)
        self._slider_opacity.setValue(70)
        self._slider_opacity.setEnabled(False)
        self._slider_opacity.valueChanged.connect(self._on_opacity_changed)
        row1.addWidget(self._slider_opacity)
        self._lbl_opacity = QLabel("70%")
        row1.addWidget(self._lbl_opacity)
        row1.addStretch()
        ctrl_layout.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("宽"))
        self._spin_w = QSpinBox()
        self._spin_w.setRange(1, 99999)
        self._spin_w.setValue(0)
        self._spin_w.setEnabled(False)
        self._spin_w.valueChanged.connect(self._on_size_changed)
        row2.addWidget(self._spin_w)
        row2.addWidget(QLabel("高"))
        self._spin_h = QSpinBox()
        self._spin_h.setRange(1, 99999)
        self._spin_h.setValue(0)
        self._spin_h.setEnabled(False)
        self._spin_h.valueChanged.connect(self._on_size_changed)
        row2.addWidget(self._spin_h)
        row2.addWidget(QLabel("横坐标"))
        self._spin_x = QSpinBox()
        self._spin_x.setRange(-99999, 99999)
        self._spin_x.setValue(0)
        self._spin_x.setEnabled(False)
        self._spin_x.setToolTip("覆盖层在屏幕上的横坐标（像素）")
        self._spin_x.valueChanged.connect(self._on_pos_changed)
        row2.addWidget(self._spin_x)
        row2.addWidget(QLabel("纵坐标"))
        self._spin_y = QSpinBox()
        self._spin_y.setRange(-99999, 99999)
        self._spin_y.setValue(0)
        self._spin_y.setEnabled(False)
        self._spin_y.setToolTip("覆盖层在屏幕上的纵坐标（像素）")
        self._spin_y.valueChanged.connect(self._on_pos_changed)
        row2.addWidget(self._spin_y)
        row2.addStretch()
        ctrl_layout.addLayout(row2)

        layout.addWidget(ctrl_frame)

        # 分拆选项
        self._cb_split = QCheckBox("分为上下两部分拖放（画面无法一次覆盖整个地图时勾选）")
        self._cb_split.setStyleSheet(f"color: {CLR_TEXT}; font-size: 12px;")
        layout.addWidget(self._cb_split)

        layout.addStretch()

        self._btn_load_next = QPushButton("→ 确认位置，下一步")
        self._btn_load_next.setStyleSheet(BTN_PRIMARY)
        self._btn_load_next.clicked.connect(self._on_confirm_overlay)
        self._btn_load_next.setEnabled(False)
        layout.addWidget(self._btn_load_next, alignment=Qt.AlignCenter)

        return page

    def _build_test_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(10)

        title = QLabel("步骤 ② — 定位测试")
        title.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {CLR_TEXT};")
        layout.addWidget(title)

        hint = QLabel("点击捕获起始点（城墙位置），然后检查两条测试路径")
        hint.setStyleSheet(f"color: {CLR_HINT}; font-size: 13px;")
        layout.addWidget(hint)

        self._lbl_start = QLabel("")
        self._lbl_start.setStyleSheet(f"font-weight: bold; color: {CLR_PRIMARY};")
        layout.addWidget(self._lbl_start)

        layout.addStretch()

        # 垂直步骤流
        flow_widget = QWidget()
        flow_widget.setStyleSheet(f"background: {CLR_CARD}; border-radius: 8px; padding: 8px;")
        flow = QVBoxLayout(flow_widget)
        flow.setSpacing(4)

        flow.addStretch()
        self._btn_capture = QPushButton("🎯 捕获起始点")
        self._btn_capture.setStyleSheet(BTN_PRIMARY)
        self._btn_capture.clicked.connect(self._on_capture_start)
        flow.addWidget(self._btn_capture, alignment=Qt.AlignCenter)

        a1 = QLabel("↓")
        a1.setStyleSheet(f"color: {CLR_HINT}; font-size: 16px;")
        a1.setAlignment(Qt.AlignCenter)
        flow.addWidget(a1)

        self._btn_test = QPushButton("🔍 显示测试路径")
        self._btn_test.setStyleSheet(BTN_NORMAL)
        self._btn_test.clicked.connect(self._on_show_test)
        self._btn_test.setEnabled(False)
        flow.addWidget(self._btn_test, alignment=Qt.AlignCenter)

        a2 = QLabel("↓")
        a2.setStyleSheet(f"color: {CLR_HINT}; font-size: 16px;")
        a2.setAlignment(Qt.AlignCenter)
        flow.addWidget(a2)

        self._btn_test_next = QPushButton("→ 确认测试，开始拖放")
        self._btn_test_next.setStyleSheet(BTN_ACCENT)
        self._btn_test_next.clicked.connect(self._on_test_confirmed_page)
        self._btn_test_next.setEnabled(False)
        flow.addWidget(self._btn_test_next, alignment=Qt.AlignCenter)
        flow.addStretch()

        layout.addWidget(flow_widget)
        layout.addStretch()

        # 导航
        nav = QHBoxLayout()
        self._btn_test_back = QPushButton("← 上一步")
        self._btn_test_back.setStyleSheet(BTN_NORMAL)
        self._btn_test_back.clicked.connect(self._on_back_to_load)
        nav.addWidget(self._btn_test_back)
        nav.addStretch()
        layout.addLayout(nav)

        return page

    def _build_execute_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(10)

        title = QLabel("步骤 ③ — 执行拖放")
        title.setStyleSheet(f"font-size: 18px; font-weight: bold; color: {CLR_TEXT};")
        layout.addWidget(title)

        self._lbl_exec_status = QLabel("")
        self._lbl_exec_status.setStyleSheet(f"font-size: 13px; color: {CLR_HINT};")
        layout.addWidget(self._lbl_exec_status)

        self._progress = QProgressBar()
        self._progress.setVisible(False)
        layout.addWidget(self._progress)

        layout.addStretch()

        btn_row = QHBoxLayout()
        self._btn_pause = QPushButton("⏸ 暂停 (Space)")
        self._btn_pause.setStyleSheet(BTN_NORMAL)
        self._btn_pause.clicked.connect(self._on_pause)
        self._btn_pause.setEnabled(False)
        btn_row.addWidget(self._btn_pause)

        self._btn_cancel_exec = QPushButton("⏹ 取消 (Esc)")
        self._btn_cancel_exec.setStyleSheet(BTN_NORMAL)
        self._btn_cancel_exec.clicked.connect(self._on_cancel)
        self._btn_cancel_exec.setEnabled(False)
        btn_row.addWidget(self._btn_cancel_exec)

        self._btn_lower_next = QPushButton("→ 继续下半部分")
        self._btn_lower_next.setStyleSheet(BTN_ACCENT)
        self._btn_lower_next.clicked.connect(self._on_continue_lower)
        self._btn_lower_next.setVisible(False)
        btn_row.addWidget(self._btn_lower_next)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        nav = QHBoxLayout()
        self._btn_exec_back = QPushButton("← 上一步（重新测试）")
        self._btn_exec_back.setStyleSheet(BTN_NORMAL)
        self._btn_exec_back.clicked.connect(self._on_back_to_test)
        nav.addWidget(self._btn_exec_back)
        nav.addStretch()
        layout.addLayout(nav)

        return page

    def _build_settings(self) -> QWidget:
        frame = QFrame()
        frame.setStyleSheet(f"background: {CLR_CARD}; border: 1px solid {CLR_BORDER}; border-radius: 6px; padding: 6px;")
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(16)

        layout.addWidget(QLabel("拖拽速度"))
        self._slider_speed = QSlider(Qt.Horizontal)
        self._slider_speed.setRange(50, 500)
        self._slider_speed.setValue(300)
        self._slider_speed.setToolTip("每次拖拽持续时间 (ms)")
        self._slider_speed.valueChanged.connect(self._on_speed_changed)
        layout.addWidget(self._slider_speed)
        self._lbl_speed = QLabel("300ms")
        self._lbl_speed.setStyleSheet(f"font-size: 11px; color: {CLR_HINT};")
        layout.addWidget(self._lbl_speed)

        layout.addWidget(QLabel("间隔"))
        self._slider_interval = QSlider(Qt.Horizontal)
        self._slider_interval.setRange(0, 1000)
        self._slider_interval.setValue(200)
        self._slider_interval.setToolTip("两次拖拽之间间隔 (ms)")
        self._slider_interval.valueChanged.connect(self._on_interval_changed)
        layout.addWidget(self._slider_interval)
        self._lbl_interval = QLabel("200ms")
        self._lbl_interval.setStyleSheet(f"font-size: 11px; color: {CLR_HINT};")
        layout.addWidget(self._lbl_interval)

        return frame

    # ── 步骤导航 ───────────────────────────────────────

    def _go_step(self, n: int):
        self._steps.set_step(n)
        self._stack.setCurrentIndex(n)

    # ── 信号 ───────────────────────────────────────────

    def _connect_signals(self):
        self.capture_listener.point_captured.connect(self._on_point_captured)

    # ── 步骤 ①：就绪 ──────────────────────────────────

    def _on_load_image(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择网格图片", "",
                                               "图片文件 (*.png *.jpg *.jpeg *.bmp)")
        if not path:
            self._log("用户取消了图片选择")
            return
        self._log(f"加载: {path}")
        gs = self._spin_grid.value()
        self.extractor = GridExtractor(gs)
        try:
            cells = self.extractor.extract(path)
        except Exception as e:
            self._log(f"❌ 提取失败: {e}")
            self._msg(QMessageBox.Critical, "错误", f"图片处理失败：{e}")
            return

        try:
            black = [c for c in cells if c.is_target]
            self._log(f"提取到 {len(cells)} 个格子，目标(灰底): {len(black)} 个")
            if len(black) == 0:
                self._msg(QMessageBox.Warning, "未识别到黑色格子",
                    f"提取到 {len(cells)} 个格子，但没有识别出灰色底格子。\n"
                    "请检查图片质量后重试。")
                return

            if self.overlay is None:
                self.overlay = OverlayWindow()
                self.overlay.position_changed.connect(self._sync_overlay_pos_evt)
            self.overlay.set_image(path)

            self._spin_w.blockSignals(True)
            self._spin_w.setValue(self.extractor.image_width)
            self._spin_w.blockSignals(False)
            self._spin_h.blockSignals(True)
            self._spin_h.setValue(self.extractor.image_height)
            self._spin_h.blockSignals(False)

            # 显示最佳高度（菱形宽高比 ≈ 1.333）
            self._spin_w.valueChanged.connect(self._update_ratio_hint)
            self._update_ratio_hint()

            self._slider_opacity.setEnabled(True)
            self._spin_w.setEnabled(True)
            self._spin_h.setEnabled(True)
            self._spin_x.setEnabled(True)
            self._spin_y.setEnabled(True)
            self._btn_pick_win.setEnabled(True)
            self._sync_overlay_pos()
            self._btn_load_next.setEnabled(True)
            self._lbl_image_info.setText(
                f"尺寸: {self.extractor.image_width}×{self.extractor.image_height} | "
                f"目标格子: {len(black)}")

            self._log("已显示覆盖层，拖拽对齐画面后调整透明度/宽高，点击「确认位置，下一步」")
        except Exception as e:
            self._log(f"❌ 加载失败: {e}")
            self._msg(QMessageBox.Critical, "错误", f"加载图片失败：{e}")

    def _on_pick_window(self):
        """拾取窗口尺寸：红色边框跟随鼠标，左键点击确认"""
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32

        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                        ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

        class _HL(QWidget):
            def paintEvent(s, e):
                p = QPainter(s)
                p.setPen(QPen(QColor(255, 60, 60, 220), 3))
                p.drawRect(1, 1, s.width() - 2, s.height() - 2)

        hl = _HL()
        hl.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        hl.setAttribute(Qt.WA_TranslucentBackground)
        hl.setAttribute(Qt.WA_ShowWithoutActivating)
        hl.setAttribute(Qt.WA_TransparentForMouseEvents)

        skip = {int(hl.winId()), int(self.winId())}
        if self.overlay:
            skip.add(int(self.overlay.winId()))
        picked = []

        last_rect = None
        visible = False
        def tick():
            nonlocal last_rect, visible
            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            hwnd = user32.WindowFromPoint(pt)
            if hwnd and hwnd not in skip:
                r = RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                new_rect = (r.left, r.top, r.right - r.left, r.bottom - r.top)
                if new_rect != last_rect:
                    last_rect = new_rect
                    hl.setGeometry(r.left - 3, r.top - 3, r.right - r.left + 6, r.bottom - r.top + 6)
                    if not visible:
                        hl.show()
                        visible = True
                    else:
                        hl.update()
            else:
                if visible:
                    hl.hide()
                    visible = False
                    last_rect = None

        def on_click(x, y, button, pressed):
            if pressed:
                pt = wintypes.POINT(x, y)
                hwnd = user32.WindowFromPoint(pt)
                if hwnd in skip:
                    hwnd = user32.GetWindow(hwnd, 2)
                if hwnd:
                    r = RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(r))
                    picked.append((r.right - r.left, r.bottom - r.top))
                return False
            return True

        self._lbl_image_info.setText("🎯 点击游戏窗口确认")
        timer = QTimer(self)
        timer.timeout.connect(tick)
        timer.start(80)
        import time as _time

        try:
            from pynput.mouse import Listener
            listener = Listener(on_click=on_click)
            listener.start()
            while not picked:
                QApplication.processEvents()
                _time.sleep(0.03)
            listener.stop()
        except ImportError:
            while not picked:
                tick()
                if user32.GetAsyncKeyState(0x01) & 0x8000:
                    pt = wintypes.POINT()
                    user32.GetCursorPos(ctypes.byref(pt))
                    hwnd = user32.WindowFromPoint(pt)
                    if hwnd in skip:
                        hwnd = user32.GetWindow(hwnd, 2)
                    if hwnd:
                        r = RECT()
                        user32.GetWindowRect(hwnd, ctypes.byref(r))
                        picked.append((r.right - r.left, r.bottom - r.top))
                    while user32.GetAsyncKeyState(0x01) & 0x8000:
                        pass
                    break
                QApplication.processEvents()
                _time.sleep(0.05)

        timer.stop()
        hl.close()

        if picked:
            ww, wh = picked[0]
            img_w = int(ww * 1150 / 1614)
            img_h = int(img_w / 1.3269844867378726)
            self._spin_w.blockSignals(True)
            self._spin_w.setValue(img_w)
            self._spin_w.blockSignals(False)
            self._spin_h.blockSignals(True)
            self._spin_h.setValue(img_h)
            self._spin_h.blockSignals(False)
            self._on_size_changed()
            self._update_ratio_hint()
            self._lbl_image_info.setText(
                f"窗口: {ww}×{wh} | 经典皮肤 → 图: {img_w}×{img_h} (宽×{WIN_TO_IMG_RATIO:.3f})")
            self._log(f"拾取游戏窗口: {ww}×{wh} → 经典皮肤图片: {img_w}×{img_h} (比值={WIN_TO_IMG_RATIO:.4f})")
        else:
            self._lbl_image_info.setText("")
            self._log("拾取取消")

    def _on_confirm_overlay(self):
        if self.overlay:
            self._overlay_confirmed = True
            self._btn_load_next.setEnabled(False)
            self._slider_opacity.setEnabled(False)
            self._spin_w.setEnabled(False)
            self._spin_h.setEnabled(False)
            self._btn_pick_win.setEnabled(False)
            self._go_step(1)
            self._btn_capture.setEnabled(True)
            self._btn_test.setEnabled(False)
            self._log("✅ 位置已确认 → 进入测试步骤")

    # ── 步骤 ③：测试 ──────────────────────────────────

    def _on_capture_start(self):
        self._btn_capture.setEnabled(False)
        self.capture_listener.start()
        self._lbl_start.setText("🎯 请点击游戏画面中城墙的位置...")

    def _on_point_captured(self, x: int, y: int):
        self._on_start_point(x, y)

    def _on_start_point(self, x: int, y: int):
        self._start_point = (x, y)
        self._lbl_start.setText(f"📌 起始点: ({x}, {y})")
        self._log(f"捕获起始点: ({x}, {y})")
        self._btn_test.setEnabled(True)
        self._btn_capture.setEnabled(True)

    def _on_test_path_confirm(self):
        """测试路径窗口确认 — 清除标记，启用面板确认按钮"""
        if self.overlay:
            self.overlay.clear_markers()
        self._btn_test_next.setEnabled(True)
        self._log("测试路径已确认，请点击面板「→ 确认测试，开始拖放」")

    def _on_show_test(self):
        if not self._start_point or not self.overlay:
            return
        if self.engine is None:
            self.engine = DragEngine(self.controller, self.extractor)

        segments = self.engine.get_test_path_points(
            self._start_point[0], self._start_point[1],
            self.overlay.image_pos[0], self.overlay.image_pos[1],
            self.overlay.scale_x, self.overlay.scale_y,
            [(5, 5), (38, 5)]
        )

        if self.test_path_window is None:
            self.test_path_window = TestPathWindow(
                on_confirm=self._on_test_path_confirm,
                on_reject=self._on_test_rejected_page
            )

        self.test_path_window.set_paths(segments, self._start_point)

        if self.overlay:
            upper = self.extractor.get_upper_half_cells()
            lower = self.extractor.get_lower_half_cells()
            all_targets = {(c.row, c.col) for c in self.extractor.cells if c.is_target}
            red = [(c.img_x, c.img_y) for c in upper if c.is_target]
            blue = [(c.img_x, c.img_y) for c in lower if c.is_target]
            green = [(c.img_x, c.img_y) for c in self.extractor.cells
                     if (c.row, c.col) not in all_targets]
            self.overlay.set_markers(red, blue, green)
            self._log(f"标记: {len(red)} 上半(红) + {len(blue)} 下半(蓝) + {len(green)} 非目标(绿)")

        self._btn_test.setEnabled(False)
        self._btn_capture.setEnabled(False)

    def _on_back_to_load(self):
        """返回到加载页面，保留覆盖层和控件"""
        self._overlay_confirmed = False
        self._test_confirmed = False
        self._start_point = None
        if self.overlay:
            self.overlay.clear_markers()
        self._btn_load_next.setEnabled(True)
        self._slider_opacity.setEnabled(True)
        self._spin_w.setEnabled(True)
        self._spin_h.setEnabled(True)
        self._lbl_start.setText("")
        self._go_step(0)

    def _on_test_confirmed_page(self):
        if self._test_confirmed:
            return
        self._test_confirmed = True
        if self.test_path_window:
            self.test_path_window.hide()
        if self.overlay:
            self.overlay.clear_markers()
        self._btn_test_next.setEnabled(False)
        self._go_step(2)
        self._on_execute()

    def _on_test_rejected_page(self):
        if self.overlay:
            self.overlay.clear_markers()
        if self.test_path_window:
            self.test_path_window.hide()
        self._btn_test.setEnabled(True)
        self._btn_capture.setEnabled(True)
        self._log("⚠ 请重新调整覆盖层位置后再次测试")

    # ── 步骤 ④：执行 ──────────────────────────────────

    def _on_execute(self):
        if self.engine is None:
            self.engine = DragEngine(self.controller, self.extractor)

        split = self._cb_split.isChecked()
        if split:
            if self._current_half == "upper":
                cells = self.extractor.get_upper_half_cells()
            else:
                cells = self.extractor.get_lower_half_cells()
        else:
            cells = self.extractor.get_target_cells()

        cells = [c for c in cells if c.is_target]

        if not cells:
            self._msg(QMessageBox.Warning, "无目标",
                      f"{self._current_half}半部分没有需要放墙的格子。")
            return

        self._lbl_exec_status.setText(
            f"正在拖放 {self._current_half}半部分 — 共 {len(cells)} 个目标格子" if self._cb_split.isChecked() else
            f"正在拖放 — 共 {len(cells)} 个目标格子")
        self._progress.setMaximum(len(cells))
        self._progress.setValue(0)
        self._progress.setVisible(True)
        self._btn_pause.setEnabled(True)
        self._btn_cancel_exec.setEnabled(True)

        overlay_x, overlay_y = self.overlay.image_pos
        self._worker = DragWorker(
            self.engine, cells,
            self._start_point[0], self._start_point[1],
            overlay_x, overlay_y,
            self.overlay.scale_x, self.overlay.scale_y,
            self._drag_duration_ms, self._drag_interval_ms,
            None  # no emulator rect
        )
        self._worker.progress.connect(self._on_drag_progress)
        self._worker.log.connect(self._log)
        self._worker.finished.connect(self._on_drag_finished)
        self._worker.start()
        self._start_kb_listener()

    def _on_drag_progress(self, done: int, total: int, label: str):
        self._progress.setValue(done)
        split = self._cb_split.isChecked()
        self._lbl_exec_status.setText(
            f"⏳ {self._current_half}半部分 — {done}/{total} {label}" if split else
            f"⏳ — {done}/{total} {label}")

    def _on_drag_finished(self, success: bool):
        self._stop_kb_listener()
        self._progress.setVisible(False)
        self._btn_pause.setEnabled(False)
        self._btn_cancel_exec.setEnabled(False)

        if success:
            split = self._cb_split.isChecked()
            if split and self._current_half == "upper":
                self._lbl_exec_status.setText("✅ 上半部分完成！")
                self._btn_lower_next.setVisible(True)
            else:
                self._lbl_exec_status.setText("✅ 拖放完成！")
                self._log("🎉 全部完成！")
                if self.overlay:
                    self.overlay.close()
                    self.overlay = None
                # 重置所有状态
                self._test_confirmed = False
                self._overlay_confirmed = False
                self._start_point = None
                self._btn_load_next.setEnabled(False)
                self._slider_opacity.setEnabled(False)
                self._spin_w.setEnabled(False)
                self._spin_h.setEnabled(False)
                self._lbl_image_info.setText("")
                self._msg(QMessageBox.Information, "完成", "🎉 所有城墙拖放已完成！")
                self._go_step(0)
        else:
            self._lbl_exec_status.setText("⚠ 已取消")

    def _on_continue_lower(self):
        self._current_half = "lower"
        self._overlay_confirmed = False
        self._test_confirmed = False
        self._start_point = None
        self._btn_lower_next.setVisible(False)
        self._go_step(0)
        self._slider_opacity.setEnabled(True)
        self._spin_w.setEnabled(True)
        self._spin_h.setEnabled(True)
        self._btn_pick_win.setEnabled(True)
        self._btn_blink.setEnabled(True)
        self._btn_load_next.setEnabled(True)
        self._lbl_start.setText("")
        self._log("准备下半部分 — 请滚动画面后重新对齐覆盖层")

    # ── 暂停 / 取消 ────────────────────────────────────

    def _on_toggle_pause(self):
        """Space 切换暂停/继续"""
        if self.engine and not self.engine._cancelled:
            if self.engine._paused:
                self._on_resume()
            else:
                self._on_pause()

    def _on_pause(self):
        if self.engine:
            self.engine.pause()
            self._btn_pause.setText("▶ 继续 (Space)")
            self._btn_pause.clicked.disconnect()
            self._btn_pause.clicked.connect(self._on_resume)

    def _on_resume(self):
        if self.engine:
            self.engine.resume()
            self._btn_pause.setText("⏸ 暂停 (Space)")
            self._btn_pause.clicked.disconnect()
            self._btn_pause.clicked.connect(self._on_pause)

    def _on_back_to_test(self):
        """从执行页返回测试页重新开始"""
        if self._worker and self._worker.isRunning():
            if self.engine:
                self.engine.cancel()
            self._worker.wait(2000)
        self._stop_kb_listener()
        self._progress.setVisible(False)
        self._btn_pause.setEnabled(False)
        self._btn_cancel_exec.setEnabled(False)
        self._btn_lower_next.setVisible(False)
        self._test_confirmed = False
        self._btn_capture.setEnabled(True)
        self._btn_test.setEnabled(False)
        self._lbl_start.setText("")
        self._go_step(1)

    def _on_cancel(self):
        if self.engine:
            self.engine.cancel()
        self._btn_pause.setEnabled(False)
        self._btn_cancel_exec.setEnabled(False)
        self._stop_kb_listener()
        self._progress.setVisible(False)
        # 回到加载步骤，保留覆盖层
        self._overlay_confirmed = False
        self._test_confirmed = False
        self._start_point = None
        self._btn_lower_next.setVisible(False)
        self._btn_load_next.setEnabled(True)
        self._slider_opacity.setEnabled(True)
        self._spin_w.setEnabled(True)
        self._spin_h.setEnabled(True)
        self._lbl_start.setText("")
        self._lbl_image_info.setText(
            f"尺寸: {self.extractor.image_width}×{self.extractor.image_height} | "
            f"目标格子: {len(self.extractor.get_target_cells())}")
        self._go_step(0)
        self._log("⏹ 拖放已取消，覆盖层保留，调整后点「确认位置」继续")

    # ── 键盘监听 ───────────────────────────────────────

    def eventFilter(self, obj, event):
        """Qt 事件过滤器：Space/Esc（备用方案，含防抖）"""
        from PySide6.QtCore import QEvent, Qt as QQt
        if event.type() == QEvent.KeyPress and not event.isAutoRepeat():
            if self._worker and self._worker.isRunning():
                if event.key() == QQt.Key_Space:
                    self._on_toggle_pause()
                    return True
                elif event.key() == QQt.Key_Escape:
                    self._on_cancel()
                    return True
        return super().eventFilter(obj, event)

    def _start_kb_listener(self):
        try:
            from pynput.keyboard import Listener, Key
        except ImportError:
            return

        self._kb_last_toggle = 0  # debounce timestamp

        def on_press(key):
            try:
                if key == Key.space:
                    import time as _time
                    now = _time.time()
                    if now - self._kb_last_toggle < 0.4:
                        return True
                    self._kb_last_toggle = now
                    # 通过信号回到主线程操作
                    self._toggle_signal.emit()
                elif key == Key.esc:
                    self._cancel_signal.emit()
                    return False
            except Exception:
                pass
            return True

        self._kb_listener = Listener(on_press=on_press)
        self._kb_listener.start()

    def _stop_kb_listener(self):
        if self._kb_listener:
            try:
                self._kb_listener.stop()
            except Exception:
                pass
            self._kb_listener = None

    # ── 覆盖层参数 ─────────────────────────────────────

    def _on_opacity_changed(self, v: int):
        self._lbl_opacity.setText(f"{v}%")
        if self.overlay:
            self.overlay.set_opacity(v / 100.0)

    def _update_ratio_hint(self):
        """显示最佳高度"""
        w = self._spin_w.value()
        if w > 0:
            h_opt = int(w / IMAGE_ASPECT)
            self._lbl_ratio.setText(f"根据菱形比例 → 最佳高≈{h_opt}px (宽÷{IMAGE_ASPECT:.2f})")

    def _sync_overlay_pos_evt(self, x: int, y: int):
        """覆盖层拖拽时同步 X/Y 输入框"""
        self._spin_x.blockSignals(True)
        self._spin_x.setValue(x)
        self._spin_x.blockSignals(False)
        self._spin_y.blockSignals(True)
        self._spin_y.setValue(y)
        self._spin_y.blockSignals(False)

    def _on_pos_changed(self):
        """X/Y 输入框变更 → 移动覆盖层"""
        if not self.overlay:
            return
        self.overlay.move(self._spin_x.value(), self._spin_y.value())

    def _sync_overlay_pos(self):
        """覆盖层位置 → 同步到 X/Y 输入框"""
        if not self.overlay:
            return
        x, y = self.overlay.x(), self.overlay.y()
        self._spin_x.blockSignals(True)
        self._spin_x.setValue(x)
        self._spin_x.blockSignals(False)
        self._spin_y.blockSignals(True)
        self._spin_y.setValue(y)
        self._spin_y.blockSignals(False)

    def _on_size_changed(self):
        if not self.overlay or not self.extractor:
            return
        w, h = self._spin_w.value(), self._spin_h.value()
        sx = w / self.extractor.image_width if self.extractor.image_width > 0 and w > 0 else 1.0
        sy = h / self.extractor.image_height if self.extractor.image_height > 0 and h > 0 else 1.0
        self.overlay.set_scale_x(sx)
        self.overlay.set_scale_y(sy)

    def _on_speed_changed(self, v: int):
        self._drag_duration_ms = v
        self._lbl_speed.setText(f"{v}ms")

    def _on_interval_changed(self, v: int):
        self._drag_interval_ms = v
        self._lbl_interval.setText(f"{v}ms")

    # ── 日志 ────────────────────────────────────────────

    def _log(self, msg: str):
        import datetime
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self._log_text.append(f"[{ts}] {msg}")
        c = self._log_text.textCursor()
        c.movePosition(QTextCursor.End)
        self._log_text.setTextCursor(c)

    # ── 消息框 ──────────────────────────────────────────

    _MSG_STYLE = "QLabel{color:#000;font-size:12px;} QPushButton{color:#000;background:#e0e0e0;border:1px solid #999;border-radius:3px;padding:4px 14px;} QPushButton:hover{background:#d0d0d0;}"

    def _msg(self, icon, title, text, buttons=QMessageBox.Ok) -> int:
        box = QMessageBox(icon, title, text, buttons, self)
        box.setStyleSheet(self._MSG_STYLE)
        return box.exec()

    # ── 关闭 ────────────────────────────────────────────

    def closeEvent(self, event):
        self._stop_kb_listener()
        if hasattr(self, '_worker') and self._worker and self._worker.isRunning():
            if self.engine:
                self.engine.cancel()
            self._worker.wait(2000)
        self.capture_listener.stop()
        if self.overlay:
            self.overlay.close()
        if self.test_path_window:
            self.test_path_window.close()
        super().closeEvent(event)
