"""
网格提取模块 — 从44×44菱形图片中提取灰色/白色格子坐标
纯图像处理，无 OCR 依赖

用户指定的坐标公式：
  x = W/2 + col * (W/88) + row * (-W/88)  =  W/2 + (col - row) * W/88
  y = (H/44) * col + (row + 1) * 0.5

+1 偏移：鼠标放到 (row+1, col+1) 格点位置
  x = W/2 + ((col+1) - (row+1)) * W/88 = W/2 + (col - row) * W/88   (不变)
  y = H/44 * (col+1) + ((row+1) + 1) * 0.5 = H/44*(col+1) + (row+2)*0.5
"""

import cv2
import numpy as np
from typing import Optional
from dataclasses import dataclass


@dataclass
class GridCell:
    row: int
    col: int
    img_x: float
    img_y: float
    is_target: bool


class GridExtractor:
    def __init__(self, grid_size: int = 44):
        self.cells: list[GridCell] = []
        self.image_width: int = 0
        self.image_height: int = 0
        self.grid_rows: int = grid_size
        self.grid_cols: int = grid_size
        self._size = grid_size

    # ----------------------------------------------------------------
    # 坐标公式
    # ----------------------------------------------------------------

    def _grid_x(self, row: int, col: int) -> float:
        s2 = self._size * 2
        return self.image_width / 2.0 + (col - row) * (self.image_width / s2)

    def _grid_y(self, row: int, col: int) -> float:
        s2 = self._size * 2
        return (self.image_height / s2) * (col + row + 1)

    # ----------------------------------------------------------------
    # 主入口
    # ----------------------------------------------------------------

    def extract(self, image_path: str) -> list[GridCell]:
        img = cv2.imdecode(np.fromfile(image_path, dtype=np.uint8),
                           cv2.IMREAD_UNCHANGED)
        if img is None:
            raise ValueError(f"无法加载图片：{image_path}")

        self.image_height, self.image_width = img.shape[:2]

        if img.shape[2] == 4:
            gray = cv2.cvtColor(img, cv2.COLOR_BGRA2GRAY)
        else:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        cells = []
        for row in range(self._size):
            for col in range(self._size):
                px = self._grid_x(row, col)
                py = self._grid_y(row, col)
                ix, iy = int(px), int(py)

                # 在格点周围环形采样判断灰色底/白色底
                is_target = self._is_gray_cell(gray, ix, iy)

                cells.append(GridCell(
                    row=row, col=col,
                    img_x=px, img_y=py,
                    is_target=is_target
                ))

        self.cells = cells
        return cells

    # ----------------------------------------------------------------
    # 黑白（灰/白）判断
    # ----------------------------------------------------------------

    def _is_gray_cell(self, gray: np.ndarray, cx: int, cy: int) -> bool:
        """
        格点周围环形采样，避开文字中心，判断格子底是灰色还是白色。
        采样 8 个方向，取中位数和均值综合判断。
        """
        h, w = gray.shape
        # 采样半径固定 2px
        r = 2

        offsets = [
            (r, 0), (-r, 0), (0, r), (0, -r),
            (r // 2, r // 2), (-r // 2, r // 2),
            (r // 2, -r // 2), (-r // 2, -r // 2),
        ]
        samples = []
        for dx, dy in offsets:
            sx, sy = cx + dx, cy + dy
            if 0 <= sx < w and 0 <= sy < h:
                samples.append(float(gray[sy, sx]))

        if len(samples) < 4:
            return False

        # 中位数（抗文字干扰）
        samples.sort()
        median = samples[len(samples) // 2]
        avg = sum(samples) / len(samples)

        # 灰色底格子：中位数偏低（灰底+白底有明显差别）
        # 阈值：如果大部分采样点偏暗，就是灰底
        return median < 140 or avg < 145

    # ----------------------------------------------------------------
    # 坐标转换（含 +1 偏移）
    # ----------------------------------------------------------------

    def get_cell_screen_pos(self, row: int, col: int,
                            overlay_x: float, overlay_y: float,
                            scale_x: float, scale_y: float) -> tuple[float, float]:
        """
        返回格子在屏幕上的坐标，含 +1 偏移（鼠标放到 (row+1, col+1)）。
        """
        cell = self._find_cell(row, col)
        if cell:
            # 检测到的位置是格点 (row, col)
            # +1 偏移 → 用公式算 (row+1, col+1)
            img_x = self._grid_x(row + 1, col + 1)
            img_y = self._grid_y(row + 1, col + 1)
            # cell.img_x/y 是原始格点，这里直接用公式保证一致性
        else:
            img_x = self._grid_x(row + 1, col + 1)
            img_y = self._grid_y(row + 1, col + 1)

        return (overlay_x + img_x * scale_x,
                overlay_y + img_y * scale_y)

    def _find_cell(self, row: int, col: int) -> Optional[GridCell]:
        for c in self.cells:
            if c.row == row and c.col == col:
                return c
        return None

    # ----------------------------------------------------------------
    # 上半/下半查询
    # ----------------------------------------------------------------

    def get_target_cells(self) -> list[GridCell]:
        return [c for c in self.cells if c.is_target]

    def get_upper_half_cells(self) -> list[GridCell]:
        n = self._size
        result = []
        for row in range(n):
            for col in range(n - row):
                cell = self._find_cell(row, col)
                if cell and cell.is_target:
                    result.append(cell)
        return sorted(result, key=lambda c: (c.row, c.col))

    def get_lower_half_cells(self) -> list[GridCell]:
        n = self._size
        result = []
        for row in range(1, n):
            for col in range(n - row, n):
                cell = self._find_cell(row, col)
                if cell and cell.is_target:
                    result.append(cell)
        return sorted(result, key=lambda c: (c.row, c.col))
