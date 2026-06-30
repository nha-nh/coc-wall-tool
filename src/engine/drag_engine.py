"""
拖拽引擎 — 坐标计算和逐格拖拽执行
"""

import time
from typing import Optional

from src.controller import BaseController
from src.ocr.grid_extractor import GridExtractor, GridCell


class DragEngine:
    """计算拖拽路径并依次执行"""

    def __init__(self, controller: BaseController, extractor: GridExtractor):
        self.controller = controller
        self.extractor = extractor
        self._paused = False
        self._cancelled = False
        self._progress_callback = None

    def set_progress_callback(self, callback):
        """设置进度回调 (done: int, total: int, current_cell: GridCell)"""
        self._progress_callback = callback

    def pause(self):
        self._paused = True

    def resume(self):
        self._paused = False

    def cancel(self):
        self._cancelled = True

    def reset(self):
        self._paused = False
        self._cancelled = False

    def execute_cells(self, cells: list[GridCell],
                      start_screen_x: int, start_screen_y: int,
                      overlay_x: float, overlay_y: float,
                      scale_x: float, scale_y: float,
                      duration_ms: int = 300,
                      interval_ms: int = 200,
                      emulator_rect: Optional[tuple[int, int, int, int]] = None):
        """
        逐格执行拖拽
        - cells: 要拖拽的目标格子列表
        - start_screen_x, start_screen_y: 起始点屏幕坐标（城墙位置）
        - overlay_x, overlay_y: 覆盖层图片在屏幕上的位置
        - scale_x, scale_y: 覆盖层宽/高缩放比例
        - duration_ms: 每次拖拽的持续时间
        - interval_ms: 两次拖拽之间的间隔
        - emulator_rect: 模拟器窗口矩形 (x, y, w, h)，仅 ADB 模式需要
        """
        total = len(cells)
        self.reset()

        for i, cell in enumerate(cells):
            if self._cancelled:
                break

            while self._paused and not self._cancelled:
                time.sleep(0.1)

            if self._cancelled:
                break

            # 计算目标格子的屏幕坐标（含 +1 偏移）
            target_screen_x, target_screen_y = self.extractor.get_cell_screen_pos(
                cell.row, cell.col, overlay_x, overlay_y, scale_x, scale_y
            )

            self.controller.drag(
                start_screen_x, start_screen_y,
                int(target_screen_x), int(target_screen_y),
                duration_ms
            )

            if self._progress_callback:
                self._progress_callback(i + 1, total, cell)

            if interval_ms > 0:
                time.sleep(interval_ms / 1000.0)

        return not self._cancelled

    def get_test_path_points(self, start_screen_x: int, start_screen_y: int,
                             overlay_x: float, overlay_y: float,
                             scale_x: float, scale_y: float,
                             test_coords: list[tuple[int, int]]
                             ) -> list[tuple[int, int, int, int]]:
        """
        获取测试路径的线段列表
        返回：[(x1, y1, x2, y2), ...]
        """
        segments = []
        for grid_row, grid_col in test_coords:
            tx, ty = self.extractor.get_cell_screen_pos(
                grid_row, grid_col, overlay_x, overlay_y, scale_x, scale_y
            )
            segments.append((start_screen_x, start_screen_y, int(tx), int(ty)))
        return segments
