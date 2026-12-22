"""Các widget tái sử dụng cho giao diện GetInfo."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    Property,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from .formatter import UNKNOWN, fmt_percent, nz
from .theme import (
    ACCENT,
    AMBER,
    BADGE_TONES,
    BORDER,
    CARD,
    GREEN,
    RED,
    TONES,
    icon,
    icon_pixmap,
    paint_logo,
    usage_color,
)


# ---------------------------------------------------------------------------
# Helper tạo label
# ---------------------------------------------------------------------------
def make_label(
    text: str,
    object_name: str | None = None,
    *,
    wrap: bool = False,
    selectable: bool = False,
    align: Qt.AlignmentFlag | None = None,
) -> QLabel:
    label = QLabel()
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setText(text)
    if object_name:
        label.setObjectName(object_name)
    if wrap:
        label.setWordWrap(True)
    if selectable:
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setCursor(Qt.CursorShape.IBeamCursor)
        # Không nhận focus bàn phím để QScrollArea không tự cuộn khi chuyển trang.
        label.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    if align is not None:
        label.setAlignment(align)
    return label


def make_button(
    text: str,
    object_name: str,
    icon_name: str | None = None,
    icon_color: str | None = None,
    tooltip: str | None = None,
    parent: QWidget | None = None,
) -> QPushButton:
    button = QPushButton(text, parent)
    button.setObjectName(object_name)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFixedHeight(40)
    button.setIconSize(QSize(17, 17))
    button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    if icon_name:
        colors = {
            "primaryButton": "#06242E",
            "copyButton": "#A5F3FC",
            "secondaryButton": "#C7D7EA",
        }
        button.setIcon(icon(icon_name, icon_color or colors.get(object_name, "#DCE8F5"), 17))
    if tooltip:
        button.setToolTip(tooltip)
    return button


class ElidedLabel(QLabel):
    """QLabel tự cắt ngắn bằng dấu … khi không đủ chỗ, tooltip hiển thị đầy đủ."""

    def __init__(
        self,
        text: str = "",
        object_name: str | None = None,
        parent: QWidget | None = None,
        *,
        elide_mode: Qt.TextElideMode = Qt.TextElideMode.ElideRight,
    ) -> None:
        super().__init__(parent)
        self._full_text = text
        self._elide_mode = elide_mode
        self.setTextFormat(Qt.TextFormat.PlainText)
        if object_name:
            self.setObjectName(object_name)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(0)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._apply_elide()

    def set_full_text(self, text: str) -> None:
        self._full_text = text
        if not text:
            self.setToolTip("")
        else:
            self.setToolTip(text)
        self._apply_elide()

    def full_text(self) -> str:
        return self._full_text

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._apply_elide()

    def _apply_elide(self) -> None:
        width = max(0, self.width() - 2)
        elided = self.fontMetrics().elidedText(
            self._full_text, self._elide_mode, width
        ) if width > 0 else self._full_text
        if super().text() != elided:
            super().setText(elided)


# ---------------------------------------------------------------------------
# Thẻ trạng thái ở chân sidebar
# ---------------------------------------------------------------------------
STATUS_KIND_COLORS = {
    "ready": GREEN,
    "scan": AMBER,
    "error": RED,
    "idle": "#64748B",
}


class StatusDot(QWidget):
    """Chấm trạng thái có quầng sáng mờ (tự vẽ để không phụ thuộc font hệ thống)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = QColor(STATUS_KIND_COLORS["idle"])
        self.setFixedSize(18, 18)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        halo = QColor(self._color)
        halo.setAlpha(52)
        painter.setBrush(halo)
        painter.drawEllipse(QRectF(cx - 8.5, cy - 8.5, 17.0, 17.0))
        painter.setBrush(self._color)
        painter.drawEllipse(QRectF(cx - 4.5, cy - 4.5, 9.0, 9.0))
        painter.end()


class StatusCard(QFrame):
    """Thẻ trạng thái chuyên nghiệp cho sidebar.

    Cấu trúc: chấm trạng thái + tiêu đề, đường phân cách, các dòng khoá/giá trị
    (giá trị dài tự cắt bằng dấu … và có tooltip đầy đủ), ghi chú và nút hành động.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("statusBox")
        self._row_specs: list[tuple[str, Qt.TextElideMode]] = []
        self._rows: dict[str, ElidedLabel] = {}
        self._has_rows = False
        self._has_detail = False
        self._has_action = False
        self._action_cb = None

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 14, 13)
        root.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(7)
        self.dot = StatusDot()
        header.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignTop)
        self.title = make_label("Sẵn sàng", "statusTitle", wrap=True)
        header.addWidget(self.title, 1)
        root.addLayout(header)

        self._sp_top = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        root.addItem(self._sp_top)
        self.divider = QFrame()
        self.divider.setObjectName("statusDivider")
        self.divider.setFixedHeight(1)
        root.addWidget(self.divider)
        self._sp_mid = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        root.addItem(self._sp_mid)

        self.rows_host = QWidget()
        self.rows_host.setObjectName("statusRows")
        self.rows_layout = QGridLayout(self.rows_host)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setHorizontalSpacing(8)
        self.rows_layout.setVerticalSpacing(6)
        self.rows_layout.setColumnStretch(0, 0)
        self.rows_layout.setColumnStretch(1, 1)
        root.addWidget(self.rows_host)

        self._sp_detail = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        root.addItem(self._sp_detail)
        self.detail = make_label("", "statusDetail", wrap=True)
        root.addWidget(self.detail)

        self._sp_action = QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        root.addItem(self._sp_action)
        self.action_btn = QPushButton("Mở thư mục", self)
        self.action_btn.setObjectName("statusAction")
        self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_btn.setFixedHeight(28)
        self.action_btn.setIcon(icon("folder", "#A5F3FC", 14))
        self.action_btn.setIconSize(QSize(14, 14))
        self.action_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.action_btn.clicked.connect(self._on_action_clicked)
        root.addWidget(self.action_btn)

        self._relayout()

    # -- API công khai -----------------------------------------------------
    def set_state(
        self,
        kind: str,
        title: str,
        *,
        rows: list[tuple[str, str]] | list[tuple[str, str, str]] | None = None,
        detail: str = "",
        tooltip: str = "",
        action_text: str | None = None,
        action_callback=None,
    ) -> None:
        self.dot.set_color(STATUS_KIND_COLORS.get(kind, STATUS_KIND_COLORS["idle"]))
        self.title.setText(title)
        self._set_rows(rows or [])
        self.detail.setText(detail or "")
        self._has_detail = bool(detail)
        self._has_action = bool(action_text) and action_callback is not None
        if self._has_action:
            self.action_btn.setText(action_text or "")
            self._action_cb = action_callback
        else:
            self._action_cb = None
        self.setToolTip(tooltip or "")
        self._relayout()

    def set_detail(self, text: str) -> None:
        self.detail.setText(text or "")
        self._has_detail = bool(text)
        self._relayout()

    def update_row(self, key: str, value: str, tooltip: str | None = None) -> None:
        label = self._rows.get(key)
        if label is None:
            return
        label.set_full_text(value)
        if tooltip:
            label.setToolTip(tooltip)

    # -- Nội bộ ------------------------------------------------------------
    def _set_rows(self, rows: list) -> None:
        norm: list[tuple[str, str, str, Qt.TextElideMode]] = []
        for row in rows:
            key, value = row[0], row[1]
            tip = row[2] if len(row) > 2 else ""
            mode = (
                Qt.TextElideMode.ElideMiddle
                if len(row) > 3 and str(row[3]).lower() == "middle"
                else Qt.TextElideMode.ElideRight
            )
            norm.append((key, value, tip, mode))
        specs = [(r[0], r[3]) for r in norm]
        if specs != self._row_specs:
            self._clear_rows()
            for i, (key, _value, _tip, mode) in enumerate(norm):
                key_label = make_label(key, "statusKey")
                key_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                value_label = ElidedLabel("", "statusValue", elide_mode=mode)
                value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.rows_layout.addWidget(key_label, i, 0)
                self.rows_layout.addWidget(value_label, i, 1)
                self._rows[key] = value_label
            self._row_specs = specs
        for key, value, tip, _mode in norm:
            label = self._rows[key]
            label.set_full_text(value)
            if tip:
                label.setToolTip(tip)
        self._has_rows = bool(norm)

    def _clear_rows(self) -> None:
        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                # Gỡ khỏi cây widget ngay để không bị vẽ chồng lên các dòng mới
                # (deleteLater chỉ thực sự xoá sau khi event loop xử lý).
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._rows.clear()
        self._row_specs = []

    @staticmethod
    def _gap(spacer: QSpacerItem, height: int) -> None:
        spacer.changeSize(0, height, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)

    def _relayout(self) -> None:
        has_rows, has_detail, has_action = self._has_rows, self._has_detail, self._has_action
        self.divider.setVisible(has_rows)
        self.rows_host.setVisible(has_rows)
        self.detail.setVisible(has_detail)
        self.action_btn.setVisible(has_action)
        self._gap(self._sp_top, 10 if has_rows else 0)
        self._gap(self._sp_mid, 8 if has_rows else 0)
        if has_rows and has_detail:
            gap_detail = 7
        elif has_detail:
            gap_detail = 5
        else:
            gap_detail = 0
        self._gap(self._sp_detail, gap_detail)
        self._gap(self._sp_action, 9 if has_action else 0)
        self.updateGeometry()

    def _on_action_clicked(self) -> None:
        callback = self._action_cb
        if callback is not None:
            callback()


# ---------------------------------------------------------------------------
# Card & badge
# ---------------------------------------------------------------------------
class Card(QFrame):
    def __init__(
        self,
        parent: QWidget | None = None,
        margins: tuple[int, int, int, int] = (20, 18, 20, 18),
        spacing: int = 12,
        object_name: str = "card",
    ) -> None:
        super().__init__(parent)
        self.setObjectName(object_name)
        self.vbox = QVBoxLayout(self)
        self.vbox.setContentsMargins(*margins)
        self.vbox.setSpacing(spacing)


class IconBadge(QLabel):
    def __init__(
        self,
        icon_name: str,
        tone: str = "cyan",
        size: int = 38,
        icon_size: int | None = None,
        fg: str | None = None,
        bg: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        color, background = TONES.get(tone, TONES["slate"])
        color = fg or color
        background = bg or background
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setPixmap(icon_pixmap(icon_name, color, icon_size or int(size * 0.52)))
        radius = int(round(size * 0.28))
        self.setStyleSheet(
            f"background-color: {background}; border: none; border-radius: {radius}px;"
        )


class Badge(QLabel):
    def __init__(self, text: str, tone: str = "accent", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        fg, bg, border = BADGE_TONES.get(tone, BADGE_TONES["slate"])
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setText(text)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(24)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setStyleSheet(
            "QLabel {"
            f" color: {fg}; background-color: {bg}; border: 1px solid {border};"
            " border-radius: 12px; padding: 0 10px; font-size: 8.5pt; font-weight: 600;"
            "}"
        )


class Divider(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("divider")
        self.setFixedHeight(1)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)


class InfoBanner(QFrame):
    def __init__(self, text: str, tone: str = "info", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        is_warning = tone == "warning"
        self.setObjectName("warnBanner" if is_warning else "infoBanner")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        layout.setSpacing(10)
        icon_label = QLabel(self)
        icon_label.setFixedSize(18, 18)
        icon_label.setPixmap(
            icon_pixmap("alert" if is_warning else "info", "#FBBF24" if is_warning else "#7DD3FC", 18)
        )
        icon_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        text_label = make_label(
            text, "warnText" if is_warning else "infoText", wrap=True, selectable=True
        )
        text_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout.addWidget(icon_label, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(text_label, 1)
        self.text_label = text_label


# ---------------------------------------------------------------------------
# Ô thông số
# ---------------------------------------------------------------------------
class Field(QWidget):
    def __init__(
        self,
        label: str,
        value: Any,
        *,
        mono: bool = False,
        muted: bool | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        text = nz(value, UNKNOWN)
        is_muted = muted if muted is not None else (text == UNKNOWN)
        label_widget = make_label(label.upper(), "fieldLabel", wrap=True)
        value_name = "monoValue" if mono else ("fieldValueMuted" if is_muted else "fieldValue")
        value_widget = make_label(text, value_name, wrap=True, selectable=True)
        value_widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout.addWidget(label_widget)
        layout.addWidget(value_widget)
        self.label_widget = label_widget
        self.value_widget = value_widget


def build_fields_grid(fields: list[dict[str, Any]], columns: int = 2) -> QWidget:
    """Tạo lưới các Field. Mỗi field: {label, value, mono?, muted?, span?}."""
    container = QWidget()
    grid = QGridLayout(container)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(28)
    grid.setVerticalSpacing(16)
    for col in range(columns):
        grid.setColumnStretch(col, 1)

    row = 0
    col = 0
    for item in fields:
        if item is None:
            col += 1
            if col >= columns:
                row += 1
                col = 0
            continue
        span = max(1, min(int(item.get("span", 1)), columns))
        if col + span > columns:
            row += 1
            col = 0
        widget = Field(
            item.get("label", ""),
            item.get("value"),
            mono=bool(item.get("mono")),
            muted=item.get("muted"),
        )
        grid.addWidget(widget, row, col, 1, span)
        col += span
        if col >= columns:
            row += 1
            col = 0
    return container


class StatTile(Card):
    """Thẻ thống kê nhỏ: icon + nhãn + giá trị lớn + mô tả."""

    def __init__(
        self,
        icon_name: str,
        tone: str,
        label: str,
        value: str,
        sub: str | None = None,
        *,
        accent_value: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, margins=(16, 14, 16, 14), spacing=0)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        row.addWidget(IconBadge(icon_name, tone, 40), 0, Qt.AlignmentFlag.AlignTop)
        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)
        text_col.addWidget(make_label(label.upper(), "fieldLabel", wrap=True))
        self.value_label = make_label(
            value, "bigValueAccent" if accent_value else "bigValue", wrap=True
        )
        self.value_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        text_col.addWidget(self.value_label)
        if sub:
            sub_label = make_label(sub, "cardSubtitle", wrap=True)
            sub_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            text_col.addWidget(sub_label)
        text_col.addStretch(1)
        row.addLayout(text_col, 1)
        self.vbox.addLayout(row)


class TilesRow(QWidget):
    """Hàng thẻ thống kê tự chuyển 4 cột -> 2 cột khi vùng nội dung hẹp."""

    MIN_WIDTH_FOUR_COLUMNS = 920

    def __init__(
        self,
        definitions: list[dict[str, Any]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._max_columns = min(4, max(1, len(definitions)))
        self._columns = 0
        self._tiles = [StatTile(**definition) for definition in definitions]
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(14)
        self._grid.setVerticalSpacing(14)

    def _target_columns(self, width: int) -> int:
        if self._max_columns <= 2:
            return self._max_columns
        return self._max_columns if width >= self.MIN_WIDTH_FOUR_COLUMNS else 2

    def _relayout(self, columns: int) -> None:
        if columns == self._columns:
            return
        self._columns = columns
        while self._grid.count():
            self._grid.takeAt(0)
        for index, tile in enumerate(self._tiles):
            self._grid.addWidget(tile, index // columns, index % columns)
        for column in range(self._max_columns):
            self._grid.setColumnStretch(column, 1 if column < columns else 0)
        self.updateGeometry()

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().resizeEvent(event)
        self._relayout(self._target_columns(event.size().width()))


class SummaryCard(QFrame):
    """Thẻ tóm tắt lớn ở trang Tổng quan, nhấn để mở trang chi tiết."""

    clicked = Signal()

    def __init__(
        self,
        icon_name: str,
        tone: str,
        label: str,
        value: str,
        sub: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("summaryCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setToolTip("Nhấn để xem thông tin chi tiết")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(8)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(10)
        top.addWidget(IconBadge(icon_name, tone, 38))
        title = make_label(label.upper(), "fieldLabel", wrap=False)
        title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        top.addWidget(title, 1)
        arrow = QLabel()
        arrow.setPixmap(icon_pixmap("arrow_right", "#4E86A6", 16))
        top.addWidget(arrow, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(top)

        value_label = make_label(value, "sectionTitle", wrap=True)
        value_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout.addWidget(value_label)
        sub_label = make_label(sub, "cardSubtitle", wrap=True)
        sub_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        layout.addWidget(sub_label)
        layout.addStretch(1)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


# ---------------------------------------------------------------------------
# Thanh tiến trình tự vẽ
# ---------------------------------------------------------------------------
class UsageBar(QWidget):
    def __init__(
        self,
        percent: float,
        color: str | None = None,
        height: int = 8,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._percent = max(0.0, min(100.0, float(percent or 0.0)))
        self._color = color or usage_color(self._percent)
        self._height = height
        self.setFixedHeight(height)
        self.setMinimumWidth(80)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_percent(self, percent: float) -> None:
        self._percent = max(0.0, min(100.0, float(percent or 0.0)))
        self._color = usage_color(self._percent)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self._height)
        radius = h / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1C2D46"))
        painter.drawRoundedRect(QRectF(0, 0, w, h), radius, radius)
        if self._percent > 0:
            fill_w = max(h, w * self._percent / 100.0)
            grad = QLinearGradient(0, 0, fill_w, 0)
            start = QColor(self._color)
            end = QColor(self._color)
            end = end.lighter(122)
            grad.setColorAt(0.0, start)
            grad.setColorAt(1.0, end)
            painter.setBrush(grad)
            painter.drawRoundedRect(QRectF(0, 0, fill_w, h), radius, radius)
        painter.end()


# ---------------------------------------------------------------------------
# Điều hướng
# ---------------------------------------------------------------------------
class NavButton(QPushButton):
    def __init__(self, text: str, icon_name: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._icon_name = icon_name
        self.setObjectName("navButton")
        self.setCheckable(True)
        self.setFixedHeight(42)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(18, 18))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.toggled.connect(self._update_icon)
        self._update_icon(False)

    def _update_icon(self, checked: bool) -> None:
        self.setIcon(icon(self._icon_name, ACCENT if checked else "#8FA4BE", 18))

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        if self.isChecked():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(ACCENT))
            bar_h = self.height() - 22
            painter.drawRoundedRect(QRectF(0, 11, 3.5, bar_h), 1.75, 1.75)
            painter.end()


# ---------------------------------------------------------------------------
# Logo & trang trí
# ---------------------------------------------------------------------------
class BrandMark(QWidget):
    def __init__(self, size: int = 42, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        paint_logo(painter, float(self._size))
        painter.end()


class HeroArt(QWidget):
    """Hoạ tiết trang trí cho hero card ở trang Tổng quan."""

    def __init__(self, size: int = 118, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        s = float(self._size)
        c = s / 2.0
        painter.setPen(Qt.PenStyle.NoPen)

        painter.setBrush(QColor(125, 211, 252, 20))
        painter.drawEllipse(QRectF(0, 0, s, s))
        painter.setBrush(QColor(125, 211, 252, 22))
        painter.drawEllipse(QRectF(s * 0.11, s * 0.11, s * 0.78, s * 0.78))
        pen = QPen(QColor(165, 243, 252, 95))
        pen.setWidthF(1.4)
        painter.setPen(pen)
        painter.setBrush(QColor(10, 38, 62, 120))
        painter.drawEllipse(QRectF(s * 0.21, s * 0.21, s * 0.58, s * 0.58))

        icon_size = 58
        pix = icon_pixmap("cpu", "#BAE6FD", icon_size)
        painter.drawPixmap(int(c - icon_size / 2), int(c - icon_size / 2), pix)

        # Các điểm nhấn nhỏ
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#67E8F9"))
        painter.drawEllipse(QRectF(s * 0.82, s * 0.14, 6, 6))
        painter.setBrush(QColor("#A78BFA"))
        painter.drawEllipse(QRectF(s * 0.08, s * 0.70, 5, 5))
        painter.setBrush(QColor(255, 255, 255, 110))
        painter.drawEllipse(QRectF(s * 0.74, s * 0.80, 4, 4))
        painter.end()


# ---------------------------------------------------------------------------
# Toggle Switch Standard / Pro (đặt trên header cạnh nút Quét lại)
# ---------------------------------------------------------------------------
class ModeToggle(QWidget):
    """Nút gạt 2 chế độ: Standard (Cơ bản) ↔ Pro (Chuyên sâu).

    Signal ``toggled(bool)`` phát ra True khi chuyển sang Pro.
    """

    toggled = Signal(bool)

    WIDTH = 150
    HEIGHT = 40

    def __init__(self, checked: bool = True, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._checked = bool(checked)
        self._offset = 1.0 if self._checked else 0.0
        self.setObjectName("modeToggle")
        self.setFixedSize(self.WIDTH, self.HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip(
            "Chuyển chế độ hiển thị:\n"
            "• Standard — thông số cơ bản, gọn nhẹ\n"
            "• Pro — toàn bộ chỉ số kỹ thuật chuyên sâu\n"
            "Báo cáo xuất ra luôn khớp với chế độ đang chọn."
        )
        self.setAccessibleName("Chuyển chế độ Standard / Pro")
        self._animation = QPropertyAnimation(self, b"offset", self)
        self._animation.setDuration(150)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    # -- property animation ------------------------------------------------
    def _get_offset(self) -> float:
        return self._offset

    def _set_offset(self, value: float) -> None:
        self._offset = float(value)
        self.update()

    offset = Property(float, _get_offset, _set_offset)

    # -- API ---------------------------------------------------------------
    def is_pro(self) -> bool:
        return self._checked

    def set_pro(self, pro: bool, *, animate: bool = True, emit: bool = False) -> None:
        pro = bool(pro)
        if pro == self._checked:
            return
        self._checked = pro
        target = 1.0 if pro else 0.0
        self._animation.stop()
        if animate and self.isVisible():
            self._animation.setStartValue(self._offset)
            self._animation.setEndValue(target)
            self._animation.start()
        else:
            self._set_offset(target)
        self.update()
        if emit:
            self.toggled.emit(pro)

    def toggle(self) -> None:
        self.set_pro(not self._checked, emit=True)

    # -- events ------------------------------------------------------------
    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.toggle()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.toggle()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w = float(self.width())
        h = float(self.height())

        # Nền bo góc + viền
        bg = QColor("#0F2A3C") if self._checked else QColor("#132137")
        border = QColor("#1F6F8B") if self._checked else QColor("#263A56")
        if self.hasFocus():
            border = QColor(ACCENT)
        painter.setPen(QPen(border, 1.2))
        painter.setBrush(bg)
        painter.drawRoundedRect(QRectF(0.8, 0.8, w - 1.6, h - 1.6), 10, 10)

        # Rãnh switch
        track_x, track_y, track_w, track_h = 10.0, (h - 22.0) / 2.0, 40.0, 22.0
        track_color = QColor("#0E7490") if self._checked else QColor("#2A3B55")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(QRectF(track_x, track_y, track_w, track_h), track_h / 2.0, track_h / 2.0)

        # Nút gạt
        knob_d = 16.0
        knob_x = track_x + 3.0 + self._offset * (track_w - knob_d - 6.0)
        knob_y = track_y + (track_h - knob_d) / 2.0
        painter.setBrush(QColor("#F8FAFC"))
        painter.drawEllipse(QRectF(knob_x, knob_y, knob_d, knob_d))

        # Nhãn chế độ
        font = QFont("Segoe UI", 9)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor("#A5F3FC") if self._checked else QColor("#C7D7EA"))
        text = "PRO MODE" if self._checked else "STANDARD"
        painter.drawText(QRectF(56, 0, w - 60, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
        painter.end()


# ---------------------------------------------------------------------------
# Spinner & trang đang quét
# ---------------------------------------------------------------------------
class Spinner(QWidget):
    def __init__(self, size: int = 48, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._size = size
        self._angle = 0
        self.setFixedSize(size, size)
        self._timer = QTimer(self)
        self._timer.setInterval(28)
        self._timer.timeout.connect(self._advance)

    def start(self) -> None:
        if not self._timer.isActive():
            self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def _advance(self) -> None:
        self._angle = (self._angle + 9) % 360
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        s = float(self._size)
        pen_w = max(3.2, s * 0.085)
        inset = pen_w / 2.0 + 2.0
        rect = QRectF(inset, inset, s - 2 * inset, s - 2 * inset)
        track_pen = QPen(QColor("#1D304B"), pen_w)
        track_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track_pen)
        painter.drawEllipse(rect)
        arc_pen = QPen(QColor(ACCENT), pen_w)
        arc_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(arc_pen)
        painter.drawArc(rect, int(-self._angle * 16), int(105 * 16))
        painter.end()


class LoadingPage(QWidget):
    retry_clicked = Signal()

    CARD_WIDTH = 600
    TEXT_WIDTH = 520
    LOADING_MESSAGE = "Đang khởi tạo bộ thu thập thông tin..."

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 10, 20, 20)
        outer.addStretch(3)

        box = QFrame()
        box.setObjectName("stateCard")
        box.setFixedWidth(self.CARD_WIDTH)
        self._box = box
        layout = QVBoxLayout(box)
        layout.setContentsMargins(40, 34, 40, 34)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self._layout = layout

        self.spinner = Spinner(56)
        layout.addWidget(self.spinner, 0, Qt.AlignmentFlag.AlignHCenter)

        self.error_icon = QLabel()
        self.error_icon.setFixedSize(60, 60)
        self.error_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_icon.setPixmap(icon_pixmap("alert", "#F87171", 46))
        self.error_icon.hide()
        layout.addWidget(self.error_icon, 0, Qt.AlignmentFlag.AlignHCenter)

        self.title = make_label("Đang quét phần cứng", align=Qt.AlignmentFlag.AlignHCenter)
        self.title.setStyleSheet("font-size: 17pt; font-weight: 700; color: #F8FAFC;")
        self.title.setWordWrap(True)
        self.title.setFixedWidth(self.TEXT_WIDTH)
        layout.addWidget(self.title)

        self.status = make_label(
            self.LOADING_MESSAGE,
            "stateText",
            wrap=True,
            align=Qt.AlignmentFlag.AlignHCenter,
        )
        self.status.setFixedWidth(self.TEXT_WIDTH)
        layout.addWidget(self.status)

        self.hint = make_label(
            "Hãy kiểm tra PowerShell hoặc thử chạy lại ứng dụng với quyền Administrator.",
            "stateHint",
            wrap=True,
            align=Qt.AlignmentFlag.AlignHCenter,
        )
        self.hint.setFixedWidth(self.TEXT_WIDTH)
        self.hint.hide()
        layout.addWidget(self.hint)

        self.percent = make_label("0%", align=Qt.AlignmentFlag.AlignHCenter)
        self.percent.setStyleSheet("font-size: 10pt; font-weight: 700; color: #67E8F9;")
        layout.addWidget(self.percent)

        self.retry_button = make_button("Thử lại", "primaryButton", "refresh")
        self.retry_button.setFixedWidth(140)
        self.retry_button.clicked.connect(self.retry_clicked.emit)
        layout.addSpacing(4)
        layout.addWidget(self.retry_button, 0, Qt.AlignmentFlag.AlignHCenter)
        self.retry_button.hide()

        outer.addWidget(box, 0, Qt.AlignmentFlag.AlignHCenter)
        outer.addStretch(4)
        self._fit_wrapped()
        self.spinner.start()

    def _set_status(self, text: str) -> None:
        self.status.setText(text)
        self._fit_wrapped()

    def _fit_wrapped(self) -> None:
        # QLabel wordWrap trong layout đôi khi tính thiếu chiều cao khi nội dung đổi;
        # đặt min-height theo heightForWidth với chiều rộng cố định để không bị cắt chữ.
        for label in (self.title, self.status, self.hint):
            width = label.width() if label.width() > 10 else self.TEXT_WIDTH
            needed = label.heightForWidth(width)
            if needed > 0:
                label.setMinimumHeight(needed)
        if hasattr(self, "_layout"):
            self._layout.activate()
            self._box.adjustSize()
            self._box.updateGeometry()

    def set_progress(self, percent: int, message: str) -> None:
        if self.status.text() != message:
            self._set_status(message)
        self.percent.setText(f"{max(0, min(100, int(percent)))}%")

    def show_error(self, message: str) -> None:
        self.spinner.stop()
        self.spinner.hide()
        self.error_icon.show()
        self.percent.hide()
        self.title.setText("Không thể quét phần cứng")
        self.hint.show()
        self._set_status(message)
        self.retry_button.show()
        self._fit_wrapped()

    def reset_loading(self) -> None:
        self.error_icon.hide()
        self.spinner.show()
        self.spinner.start()
        self.percent.show()
        self.percent.setText("0%")
        self.title.setText("Đang quét phần cứng")
        self.hint.hide()
        self._set_status(self.LOADING_MESSAGE)
        self.retry_button.hide()
        self._fit_wrapped()


# ---------------------------------------------------------------------------
# Toast thông báo
# ---------------------------------------------------------------------------
class Toast(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("toast")
        self.setFixedHeight(42)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 18, 0)
        layout.setSpacing(9)
        self._layout = layout
        self.icon_label = QLabel(self)
        self.icon_label.setFixedSize(16, 16)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text_label = make_label("", "toastText")
        layout.addWidget(self.icon_label)
        layout.addWidget(self.text_label)
        self.action_btn = QPushButton("Mở thư mục", self)
        self.action_btn.setObjectName("toastAction")
        self.action_btn.setIcon(icon("folder", "#A5F3FC", 14))
        self.action_btn.setIconSize(QSize(14, 14))
        self.action_btn.setFixedHeight(26)
        self.action_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.action_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.action_btn.hide()
        self.action_btn.clicked.connect(self._on_action_clicked)
        layout.addWidget(self.action_btn)
        self._action_cb = None

        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(1.0)
        self.setGraphicsEffect(self._effect)
        self._animation = QPropertyAnimation(self._effect, b"opacity", self)
        self._animation.setDuration(320)
        self._animation.setStartValue(1.0)
        self._animation.setEndValue(0.0)
        self._animation.setEasingCurve(QEasingCurve.Type.InQuad)
        self._animation.finished.connect(self.hide)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._animation.start)
        self.hide()

    def show_message(
        self,
        text: str,
        kind: str = "success",
        msec: int = 2800,
        *,
        action_text: str | None = None,
        action_callback=None,
    ) -> None:
        self._timer.stop()
        self._animation.stop()
        self._effect.setOpacity(1.0)
        if kind == "error":
            self.setObjectName("toastError")
            self.icon_label.setPixmap(icon_pixmap("alert", "#FCA5A5", 16))
        elif kind == "info":
            self.setObjectName("toast")
            self.icon_label.setPixmap(icon_pixmap("info", "#7DD3FC", 16))
        else:
            self.setObjectName("toast")
            self.icon_label.setPixmap(icon_pixmap("check", "#34D399", 16))
        self.style().unpolish(self)
        self.style().polish(self)
        self.text_label.setText(text)

        self._action_cb = action_callback
        if action_text and action_callback is not None:
            self.action_btn.setText(action_text)
            self.action_btn.show()
            self._layout.setContentsMargins(16, 0, 10, 0)
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
            # Có nút bấm thì giữ toast lâu hơn để người dùng kịp bấm.
            if msec <= 2800:
                msec = 9000
        else:
            self.action_btn.hide()
            self._layout.setContentsMargins(16, 0, 18, 0)
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        self._timer.start(msec)

    def _on_action_clicked(self) -> None:
        callback = self._action_cb
        self._action_cb = None
        self.dismiss()
        if callback is not None:
            try:
                callback()
            except Exception:
                pass

    def enterEvent(self, event) -> None:  # noqa: N802
        # Rê chuột vào toast có nút thì tạm dừng tự ẩn để người dùng kịp bấm.
        if self.action_btn.isVisible():
            self._timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        if self.action_btn.isVisible() and self.isVisible() and not self._timer.isActive():
            self._timer.start(2500)
        super().leaveEvent(event)

    def dismiss(self) -> None:
        """Ẩn toast ngay lập tức (không chạy hiệu ứng mờ dần)."""
        self._timer.stop()
        self._animation.stop()
        self.hide()

    def reposition(self) -> None:
        parent = self.parentWidget()
        if not parent:
            return
        x = (parent.width() - self.width()) // 2
        y = parent.height() - self.height() - 24
        self.move(QPoint(max(0, x), max(0, y)))


# ---------------------------------------------------------------------------
# Các khối bố cục dùng chung
# ---------------------------------------------------------------------------
def section_header(title: str, hint: str | None = None, right: QWidget | None = None) -> QWidget:
    container = QWidget()
    row = QHBoxLayout(container)
    row.setContentsMargins(2, 4, 2, 0)
    row.setSpacing(10)
    col = QVBoxLayout()
    col.setContentsMargins(0, 0, 0, 0)
    col.setSpacing(2)
    col.addWidget(make_label(title, "sectionTitle"))
    if hint:
        col.addWidget(make_label(hint, "sectionHint", wrap=True))
    row.addLayout(col, 1)
    if right is not None:
        row.addWidget(right, 0, Qt.AlignmentFlag.AlignTop)
    return container


def card_header(icon_name: str, tone: str, title: str, right_widgets: list[QWidget] | None = None) -> QWidget:
    container = QWidget()
    row = QHBoxLayout(container)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(11)
    if icon_name:
        row.addWidget(IconBadge(icon_name, tone, 38), 0, Qt.AlignmentFlag.AlignVCenter)
    title_label = make_label(title, "cardTitle", wrap=True)
    title_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    row.addWidget(title_label, 1)
    for widget in right_widgets or []:
        row.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
    return container
