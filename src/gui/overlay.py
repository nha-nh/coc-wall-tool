"""
覆盖层窗口 — 图片展示、拖拽对齐
"""

from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtCore import Qt, QPoint, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QPixmap, QMouseEvent
from typing import Optional


class OverlayWindow(QWidget):
    """
    半透明覆盖层窗口
    仅负责显示图片和响应拖拽，透明度/缩放由主窗口控制
    """

    position_confirmed = Signal()
    position_changed = Signal(int, int)  # x, y

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        self._pixmap: Optional[QPixmap] = None
        self._opacity: float = 0.7
        self._scale_x: float = 1.0
        self._scale_y: float = 1.0
        self._dragging = False
        self._drag_offset = QPoint()
        self._capture_mode = False
        self._markers_red: list[tuple[float, float]] = []    # 上半目标
        self._markers_blue: list[tuple[float, float]] = []   # 下半目标
        self._markers_green: list[tuple[float, float]] = []  # 非目标

    def set_image(self, image_path: str):
        """设置要显示的图片"""
        pixmap = QPixmap(image_path)
        if pixmap.isNull():
            raise ValueError(f"无法加载图片：{image_path}")
        self._pixmap = pixmap
        self._update_window_size()
        self._center_on_screen()
        self.update()
        self.show()

    def set_opacity(self, value: float):
        """由主窗口调用：设置透明度 (0.0~1.0)"""
        self._opacity = max(0.05, min(1.0, value))
        self.update()

    def set_scale_x(self, value: float):
        """由主窗口调用：设置宽度缩放 (0.1~5.0)"""
        self._scale_x = max(0.1, min(5.0, value))
        self._update_window_size()
        self.update()

    def set_scale_y(self, value: float):
        """由主窗口调用：设置高度缩放 (0.1~5.0)"""
        self._scale_y = max(0.1, min(5.0, value))
        self._update_window_size()
        self.update()

    def set_markers(self, red: list[tuple[float, float]],
                    blue: list[tuple[float, float]],
                    green: list[tuple[float, float]]):
        self._markers_red = red
        self._markers_blue = blue
        self._markers_green = green
        self.update()

    def clear_markers(self):
        self._markers_red = []
        self._markers_blue = []
        self._markers_green = []
        self.update()
        """进入起始点捕获模式：覆盖层变淡"""
        self._capture_mode = True
        self.setCursor(Qt.CrossCursor)

    def exit_capture_mode(self):
        self._capture_mode = False
        self.setCursor(Qt.ArrowCursor)

    @property
    def opacity(self) -> float:
        return self._opacity

    @property
    def scale_x(self) -> float:
        return self._scale_x

    @property
    def scale_y(self) -> float:
        return self._scale_y

    @property
    def image_pos(self) -> tuple[float, float]:
        return self.x(), self.y()

    # ---------- events ----------

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.SmoothPixmapTransform)

        if self._pixmap and not self._pixmap.isNull():
            target_w = int(self._pixmap.width() * self._scale_x)
            target_h = int(self._pixmap.height() * self._scale_y)
            scaled = self._pixmap.scaled(
                target_w, target_h,
                Qt.IgnoreAspectRatio,
                Qt.SmoothTransformation
            )
            # 保存 painter 状态，避免透明度污染
            painter.save()
            painter.setOpacity(self._opacity)
            painter.drawPixmap(0, 0, scaled)
            painter.restore()

            # 绘制蓝色圆点（下半目标）
            if self._markers_blue:
                painter.save()
                painter.setOpacity(1.0)
                painter.setPen(QPen(QColor(60, 140, 255, 220), 2))
                painter.setBrush(QColor(60, 140, 255, 120))
                for mx, my in self._markers_blue:
                    sx = mx * self._scale_x
                    sy = my * self._scale_y
                    painter.drawEllipse(QPoint(int(sx), int(sy)), 4, 4)
                painter.restore()

            # 绘制红色圆点（上半目标）
            if self._markers_red:
                painter.save()
                painter.setOpacity(1.0)
                painter.setPen(QPen(QColor(255, 40, 40, 220), 2))
                painter.setBrush(QColor(255, 40, 40, 120))
                for mx, my in self._markers_red:
                    sx = mx * self._scale_x
                    sy = my * self._scale_y
                    painter.drawEllipse(QPoint(int(sx), int(sy)), 4, 4)
                painter.restore()

            # 绘制绿色圆点（非目标）
            if self._markers_green:
                painter.save()
                painter.setOpacity(0.9)
                painter.setPen(QPen(QColor(40, 200, 40, 180), 1))
                painter.setBrush(QColor(40, 200, 40, 80))
                for mx, my in self._markers_green:
                    sx = mx * self._scale_x
                    sy = my * self._scale_y
                    painter.drawEllipse(QPoint(int(sx), int(sy)), 3, 3)
                painter.restore()

            # 居中参考圆（直径=图宽/44/28*6，不透明填充，无描边）
            d = target_w / 44.0 / 28.0 * 6.0
            if d >= 2:
                painter.save()
                painter.setOpacity(1.0)
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(0, 200, 255, 255))
                painter.drawEllipse(
                    QPoint(int(target_w / 2), int(target_h / 2)),
                    int(d / 2), int(d / 2))
                painter.restore()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton and not self._capture_mode:
            self._dragging = True
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._dragging and not self._capture_mode:
            new_pos = event.globalPosition().toPoint() - self._drag_offset
            self.move(new_pos)
            self.position_changed.emit(new_pos.x(), new_pos.y())
            self.update()

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.LeftButton:
            self._dragging = False

    # ---------- private ----------

    def _update_window_size(self):
        if self._pixmap:
            w = int(self._pixmap.width() * self._scale_x)
            h = int(self._pixmap.height() * self._scale_y)
            self.setFixedSize(w, h)

    def _center_on_screen(self):
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            x = (geo.width() - self.width()) // 2
            y = (geo.height() - self.height()) // 2
            self.move(x, y)


class TestPathWindow(QWidget):
    """全屏透明窗口，纯展示测试路径 + 底部确认按钮"""

    def __init__(self, parent=None, on_confirm=None, on_reject=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.FramelessWindowHint |
            Qt.WindowStaysOnTopHint |
            Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)

        self._segments: list[tuple[int, int, int, int]] = []
        self._start_point: Optional[QPoint] = None
        self._on_confirm = on_confirm
        self._on_reject = on_reject

        screen = QApplication.primaryScreen()
        if screen:
            self.setGeometry(screen.geometry())

        self._init_controls()

    def _init_controls(self):
        from PySide6.QtWidgets import QLabel, QPushButton, QHBoxLayout
        self._ctrl = QWidget(self)
        self._ctrl.setStyleSheet("""
            QWidget {
                background: rgba(40, 40, 40, 220);
                border-radius: 8px;
                padding: 6px;
            }
            QLabel { color: white; font-size: 12px; }
            QPushButton {
                border-radius: 4px;
                padding: 5px 14px;
                font-size: 12px;
                font-weight: bold;
            }
            QPushButton#yesBtn { background: #4CAF50; color: white; border: none; }
            QPushButton#yesBtn:hover { background: #45a049; }
            QPushButton#noBtn { background: #888; color: white; border: none; }
            QPushButton#noBtn:hover { background: #999; }
        """)
        layout = QHBoxLayout(self._ctrl)
        layout.addWidget(QLabel("测试路径是否正确？"))
        yes_btn = QPushButton("✅ 正确")
        yes_btn.setObjectName("yesBtn")
        yes_btn.clicked.connect(self._on_confirm_clicked)
        no_btn = QPushButton("✖ 重新定位")
        no_btn.setObjectName("noBtn")
        no_btn.clicked.connect(self._on_reject_clicked)
        layout.addWidget(yes_btn)
        layout.addWidget(no_btn)
        self._ctrl.adjustSize()

    def _on_confirm_clicked(self):
        self.hide()
        if self._on_confirm:
            self._on_confirm()

    def _on_reject_clicked(self):
        self.hide()
        if self._on_reject:
            self._on_reject()

    def set_paths(self, segments: list[tuple[int, int, int, int]],
                  start_point: tuple[int, int]):
        self._segments = segments
        self._start_point = QPoint(start_point[0], start_point[1])
        # 控制条放在屏幕底部
        self._ctrl.move(
            (self.width() - self._ctrl.width()) // 2,
            self.height() - self._ctrl.height() - 30
        )
        self._ctrl.show()
        self.show()
        self.raise_()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 80))

        for i, seg in enumerate(self._segments):
            x1, y1, x2, y2 = seg
            color = QColor(255, 80, 80, 220) if i == 0 else QColor(80, 200, 255, 220)
            pen = QPen(color, 3)
            painter.setPen(pen)
            painter.setBrush(QColor(255, 255, 100, 220))
            painter.drawEllipse(QPoint(x1, y1), 5, 5)
            painter.setBrush(color)
            painter.drawEllipse(QPoint(x2, y2), 3, 3)
            painter.drawLine(x1, y1, x2, y2)

            from PySide6.QtGui import QFont
            font = QFont("Microsoft YaHei", 10)
            painter.setFont(font)
            painter.setPen(QColor(255, 255, 255, 240))
            mid_x, mid_y = (x1 + x2) // 2, (y1 + y2) // 2
            label = "→ (5, 5)" if i == 0 else "→ (38, 5)"
            painter.drawText(mid_x + 10, mid_y - 5, label)

        if self._start_point:
            from PySide6.QtGui import QFont
            painter.setPen(QColor(255, 255, 100, 240))
            painter.setFont(QFont("Microsoft YaHei", 11, QFont.Bold))
            painter.drawText(
                self._start_point.x() + 15,
                self._start_point.y() - 10,
                "🏰 起始点(城墙)"
            )
