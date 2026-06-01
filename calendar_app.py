# -*- coding: utf-8 -*-
"""
바탕화면 카드형 캘린더 위젯
- 한국 공휴일 자동 표시 (holidays 라이브러리, 오프라인)
- 날짜별 간단한 일정 메모 (로컬 events.json 저장)
- 프레임 없는 카드 디자인, 드래그 이동, 바탕화면 고정
"""

import sys
import json
import calendar
from datetime import date
from pathlib import Path

import holidays
from PySide6.QtCore import Qt, QSize, QTimer, QEvent, QSharedMemory
from PySide6.QtGui import QFont, QColor, QIcon, QPainter, QPainterPath, QGuiApplication
from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QGridLayout, QVBoxLayout,
    QHBoxLayout, QPlainTextEdit, QGraphicsDropShadowEffect, QSlider,
)

# ---------------------------------------------------------------- 설정/저장 경로
APP_DIR = Path(__file__).resolve().parent
EVENTS_FILE = APP_DIR / "events.json"
CONFIG_FILE = APP_DIR / "config.json"

WEEKDAYS_KO = ["일", "월", "화", "수", "목", "금", "토"]  # 일요일 시작


# ---------------------------------------------------------------- 데이터 헬퍼
def load_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json(path: Path, data):
    try:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        print("저장 실패:", e)


# ---------------------------------------------------------------- 날짜 셀 버튼
class DayCell(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(QSize(40, 40))
        self.setCursor(Qt.PointingHandCursor)
        self.has_event = False
        self.iso = None  # "YYYY-MM-DD"

    def paintEvent(self, event):
        super().paintEvent(event)
        # 메모가 있으면 우측 하단에 작은 점 표시
        if self.has_event:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setBrush(QColor("#f4a261"))
            p.setPen(Qt.NoPen)
            p.drawEllipse(self.width() - 12, self.height() - 12, 5, 5)
            p.end()


# ---------------------------------------------------------------- 메인 위젯
class CalendarCard(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("바탕화면 캘린더")
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.config = load_json(CONFIG_FILE, {})
        self.events = load_json(EVENTS_FILE, {})

        self.pinned = self.config.get("pinned", False)
        self._apply_window_flags()

        today = date.today()
        self.cur_year = today.year
        self.cur_month = today.month
        self.selected_iso = today.isoformat()

        self._holiday_cache = {}
        self._drag_pos = None
        self.panel_open = False  # 일정 패널 펼침 상태
        self.opacity = float(self.config.get("opacity", 1.0))

        self._build_ui()
        self.setWindowOpacity(self.opacity)
        self._restore_position()
        self.refresh()
        self._resize_to_content()

    # -------------------------------------------------- 창 플래그(고정/항상위)
    def _apply_window_flags(self):
        flags = Qt.FramelessWindowHint | Qt.Tool
        if self.pinned:
            flags |= Qt.WindowStaysOnTopHint       # 핀 ON: 항상 맨 앞
        else:
            flags |= Qt.WindowStaysOnBottomHint    # 평소: 바탕화면처럼 맨 뒤
        self.setWindowFlags(flags)

    # -------------------------------------------------- 공휴일 조회
    def holidays_for(self, year):
        if year not in self._holiday_cache:
            try:
                self._holiday_cache[year] = holidays.SouthKorea(years=year, language="ko")
            except Exception:
                self._holiday_cache[year] = holidays.SouthKorea(years=year)
        return self._holiday_cache[year]

    # -------------------------------------------------- UI 구성
    def _build_ui(self):
        self.card = QWidget(self)
        self.card.setObjectName("card")

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 90))
        self.card.setGraphicsEffect(shadow)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)  # 그림자 여백
        outer.addWidget(self.card)
        self.card.setFixedWidth(304)   # 창 너비 = 304 + 좌우 18*2 = 340
        self.setFixedWidth(340)        # 높이는 _resize_to_content() 가 내용에 맞춰 조절

        root = QVBoxLayout(self.card)
        root.setContentsMargins(18, 14, 18, 16)
        root.setSpacing(10)

        # --- 상단 바: 이전/타이틀/다음 + 핀/닫기
        top = QHBoxLayout()
        top.setSpacing(6)

        self.btn_prev = QPushButton("‹")
        self.btn_next = QPushButton("›")
        for b in (self.btn_prev, self.btn_next):
            b.setObjectName("nav")
            b.setFixedSize(28, 28)
            b.setCursor(Qt.PointingHandCursor)
        self.btn_prev.clicked.connect(lambda: self.change_month(-1))
        self.btn_next.clicked.connect(lambda: self.change_month(1))

        self.lbl_title = QLabel()
        self.lbl_title.setObjectName("title")
        self.lbl_title.setAlignment(Qt.AlignCenter)

        self.btn_pin = QPushButton("📌")
        self.btn_pin.setObjectName("tool")
        self.btn_pin.setCheckable(True)
        self.btn_pin.setChecked(self.pinned)
        self.btn_pin.setFixedSize(26, 26)
        self.btn_pin.setCursor(Qt.PointingHandCursor)
        self.btn_pin.setToolTip("항상 위에 고정")
        self.btn_pin.clicked.connect(self.toggle_pin)

        self.btn_close = QPushButton("✕")
        self.btn_close.setObjectName("tool")
        self.btn_close.setFixedSize(26, 26)
        self.btn_close.setCursor(Qt.PointingHandCursor)
        self.btn_close.clicked.connect(self.close)

        top.addWidget(self.btn_prev)
        top.addWidget(self.lbl_title, 1)
        top.addWidget(self.btn_next)
        top.addSpacing(4)
        top.addWidget(self.btn_pin)
        top.addWidget(self.btn_close)
        root.addLayout(top)

        # --- 투명도 슬라이더 (항상 표시, 좌우 드래그 또는 휠로 조절)
        self.opacity_row = QWidget()
        orow = QHBoxLayout(self.opacity_row)
        orow.setContentsMargins(2, 0, 2, 0)
        orow.setSpacing(8)
        self.slider_op = QSlider(Qt.Horizontal)
        self.slider_op.setObjectName("opslider")
        self.slider_op.setRange(30, 100)   # 30%~100%
        self.slider_op.setValue(int(self.opacity * 100))
        self.slider_op.setSingleStep(5)
        self.slider_op.setPageStep(10)
        self.slider_op.setCursor(Qt.PointingHandCursor)
        self.slider_op.setFixedWidth(37)   # 막대 길이 (짧게)
        self.slider_op.valueChanged.connect(lambda v: self.set_opacity(v / 100.0))
        orow.addWidget(self.slider_op)
        orow.addStretch(1)
        root.addWidget(self.opacity_row)

        # --- 오늘 버튼
        self.btn_today = QPushButton("오늘로")
        self.btn_today.setObjectName("today")
        self.btn_today.setCursor(Qt.PointingHandCursor)
        self.btn_today.clicked.connect(self.go_today)
        row_today = QHBoxLayout()
        row_today.addStretch(1)
        row_today.addWidget(self.btn_today)
        root.addLayout(row_today)

        # --- 요일 헤더
        self.grid = QGridLayout()
        self.grid.setSpacing(2)
        for col, wd in enumerate(WEEKDAYS_KO):
            lab = QLabel(wd)
            lab.setAlignment(Qt.AlignCenter)
            lab.setObjectName("wd_sun" if col == 0 else "wd_sat" if col == 6 else "wd")
            self.grid.addWidget(lab, 0, col)
        root.addLayout(self.grid)

        # --- 날짜 셀 (6주 x 7일)
        self.cells = []
        for r in range(1, 7):
            for c in range(7):
                cell = DayCell()
                cell.clicked.connect(lambda _=False, cc=cell: self.on_day_clicked(cc))
                self.grid.addWidget(cell, r, c)
                self.cells.append(cell)

        # --- 선택 날짜 메모 패널 (평소엔 숨김, 날짜 클릭 시 펼쳐짐)
        self.memo_panel = QWidget()
        self.memo_panel.setObjectName("panel")
        panel_lay = QVBoxLayout(self.memo_panel)
        panel_lay.setContentsMargins(0, 8, 0, 0)
        panel_lay.setSpacing(6)

        head = QHBoxLayout()
        self.lbl_memo_date = QLabel()
        self.lbl_memo_date.setObjectName("memodate")
        self.btn_panel_close = QPushButton("✕")
        self.btn_panel_close.setObjectName("tool")
        self.btn_panel_close.setFixedSize(22, 22)
        self.btn_panel_close.setCursor(Qt.PointingHandCursor)
        self.btn_panel_close.setToolTip("접기")
        self.btn_panel_close.clicked.connect(self.hide_memo_panel)
        head.addWidget(self.lbl_memo_date, 1)
        head.addWidget(self.btn_panel_close)
        panel_lay.addLayout(head)

        self.memo_edit = QPlainTextEdit()
        self.memo_edit.setObjectName("memo")
        self.memo_edit.setPlaceholderText("이 날의 일정을 적어보세요…")
        self.memo_edit.setFixedHeight(64)
        panel_lay.addWidget(self.memo_edit)

        btn_row = QHBoxLayout()
        self.btn_save = QPushButton("저장")
        self.btn_save.setObjectName("save")
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.clicked.connect(self.save_memo)
        self.btn_del = QPushButton("삭제")
        self.btn_del.setObjectName("del")
        self.btn_del.setCursor(Qt.PointingHandCursor)
        self.btn_del.clicked.connect(self.delete_memo)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_del)
        btn_row.addWidget(self.btn_save)
        panel_lay.addLayout(btn_row)

        root.addWidget(self.memo_panel)
        self.memo_panel.hide()  # 평소엔 달력만 보이게

        # --- 워터마크 (아주 흐리게, 자세히 봐야 보임)
        self.lbl_watermark = QLabel("ⓒ 2026 minji")
        self.lbl_watermark.setObjectName("watermark")
        self.lbl_watermark.setAlignment(Qt.AlignCenter)
        root.addWidget(self.lbl_watermark)

        self.setStyleSheet(STYLE)

    # -------------------------------------------------- 달력 갱신
    def refresh(self):
        self.lbl_title.setText(f"{self.cur_year}년 {self.cur_month}월")
        hol = self.holidays_for(self.cur_year)
        today_iso = date.today().isoformat()

        # 일요일 시작 달력 행렬
        cal = calendar.Calendar(firstweekday=6)  # 6 = 일요일
        weeks = cal.monthdayscalendar(self.cur_year, self.cur_month)
        # 6주로 패딩
        while len(weeks) < 6:
            weeks.append([0] * 7)

        idx = 0
        for w in range(6):
            for c in range(7):
                cell = self.cells[idx]
                idx += 1
                day = weeks[w][c]
                if day == 0:
                    cell.setText("")
                    cell.setEnabled(False)
                    cell.iso = None
                    cell.has_event = False
                    cell.setProperty("kind", "empty")
                    cell.setToolTip("")
                else:
                    d = date(self.cur_year, self.cur_month, day)
                    iso = d.isoformat()
                    cell.setText(str(day))
                    cell.setEnabled(True)
                    cell.iso = iso
                    cell.has_event = iso in self.events

                    is_holiday = d in hol
                    if iso == today_iso:
                        kind = "today"
                    elif is_holiday or c == 0:
                        kind = "sun"   # 공휴일/일요일 빨강
                    elif c == 6:
                        kind = "sat"   # 토요일 파랑
                    else:
                        kind = "day"
                    if iso == self.selected_iso and kind != "today" and self.panel_open:
                        kind = "selected"
                    cell.setProperty("kind", kind)

                    tip = []
                    if is_holiday:
                        tip.append("🇰🇷 " + hol.get(d))
                    if iso in self.events:
                        tip.append("📝 " + self.events[iso])
                    cell.setToolTip("\n".join(tip))

                # 스타일 재적용
                cell.style().unpolish(cell)
                cell.style().polish(cell)

        self._load_selected_memo()

    # -------------------------------------------------- 선택 날짜 메모 로드
    def _load_selected_memo(self):
        try:
            y, m, dd = map(int, self.selected_iso.split("-"))
            d = date(y, m, dd)
            hol = self.holidays_for(y)
            label = f"{m}월 {dd}일 ({WEEKDAYS_KO[(d.weekday() + 1) % 7]})"
            if d in hol:
                label += f"  ·  {hol.get(d)}"
            self.lbl_memo_date.setText(label)
        except Exception:
            self.lbl_memo_date.setText("")
        self.memo_edit.setPlainText(self.events.get(self.selected_iso, ""))

    # -------------------------------------------------- 이벤트 핸들러
    def on_day_clicked(self, cell: DayCell):
        if not cell.iso:
            return
        # 이미 펼쳐진 같은 날을 다시 누르면 접기
        if self.panel_open and cell.iso == self.selected_iso:
            self.hide_memo_panel()
            return
        self.selected_iso = cell.iso
        self.panel_open = True
        self.memo_panel.show()
        self.refresh()
        self.memo_edit.setFocus()
        self._resize_to_content()

    def hide_memo_panel(self):
        self.panel_open = False
        self.memo_panel.hide()
        self.refresh()
        self._resize_to_content()

    def _resize_to_content(self):
        # 패널 펼침/접힘에 맞춰 창 높이를 내용에 정확히 맞춤(접을 때 빈 공간/깨짐 방지)
        self.card.layout().invalidate()
        self.card.layout().activate()
        self.layout().invalidate()
        self.layout().activate()
        self.setFixedHeight(self.sizeHint().height())

    # -------------------------------------------------- 투명도
    def wheelEvent(self, event):
        # 캘린더 위에서 마우스 휠을 굴리면 투명도 조절
        d = event.angleDelta()
        delta = d.x() if d.x() != 0 else d.y()
        self.set_opacity(self.opacity + (0.05 if delta > 0 else -0.05))
        event.accept()

    def set_opacity(self, value):
        self.opacity = max(0.3, min(1.0, round(value, 2)))
        self.setWindowOpacity(self.opacity)
        if hasattr(self, "slider_op"):
            self.slider_op.blockSignals(True)
            self.slider_op.setValue(int(self.opacity * 100))
            self.slider_op.blockSignals(False)
            self.slider_op.setToolTip(f"투명도 {int(self.opacity*100)}%")
        self.config["opacity"] = self.opacity
        save_json(CONFIG_FILE, self.config)

    # -------------------------------------------------- 바탕화면 고정(최소화 방지)
    def showEvent(self, event):
        super().showEvent(event)
        if not self.pinned:
            self.lower()  # 켜질 때 맨 뒤로

    def changeEvent(self, event):
        # Win+D(바탕화면 보기) 등으로 최소화돼도 다시 바탕화면에 나타나게
        if event.type() == QEvent.WindowStateChange:
            if self.isMinimized() and not self.pinned:
                QTimer.singleShot(0, self._restore_to_desktop)
        super().changeEvent(event)

    def _restore_to_desktop(self):
        self.setWindowState(Qt.WindowNoState)
        self.show()
        self.lower()

    def change_month(self, delta):
        m = self.cur_month + delta
        y = self.cur_year
        if m < 1:
            m = 12
            y -= 1
        elif m > 12:
            m = 1
            y += 1
        self.cur_month, self.cur_year = m, y
        self.refresh()

    def go_today(self):
        t = date.today()
        self.cur_year, self.cur_month = t.year, t.month
        self.selected_iso = t.isoformat()
        self.refresh()

    def save_memo(self):
        text = self.memo_edit.toPlainText().strip()
        if text:
            self.events[self.selected_iso] = text
        else:
            self.events.pop(self.selected_iso, None)
        save_json(EVENTS_FILE, self.events)
        self.refresh()

    def delete_memo(self):
        self.events.pop(self.selected_iso, None)
        self.memo_edit.clear()
        save_json(EVENTS_FILE, self.events)
        self.refresh()

    def toggle_pin(self):
        self.pinned = self.btn_pin.isChecked()
        self.config["pinned"] = self.pinned
        save_json(CONFIG_FILE, self.config)
        pos = self.pos()
        self._apply_window_flags()
        self.move(pos)
        self.show()
        if self.pinned:
            self.raise_()          # 핀 ON: 다른 창들 위 맨 앞으로
            self.activateWindow()
        else:
            self.lower()           # 핀 OFF: 다시 바탕화면(맨 뒤)으로

    # -------------------------------------------------- 위치 저장/복원, 드래그
    def _restore_position(self):
        pos = self.config.get("pos")
        if pos and isinstance(pos, list) and len(pos) == 2:
            self.move(pos[0], pos[1])
        else:
            screen = QGuiApplication.primaryScreen().availableGeometry()
            self.move(screen.right() - 380, screen.top() + 60)

    def closeEvent(self, event):
        self.config["pos"] = [self.x(), self.y()]
        save_json(CONFIG_FILE, self.config)
        super().closeEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_pos = None
        self.config["pos"] = [self.x(), self.y()]
        save_json(CONFIG_FILE, self.config)


# ---------------------------------------------------------------- 스타일시트
STYLE = """
#card {
    background: #fbfbfd;
    border-radius: 20px;
}
#title {
    font-size: 17px;
    font-weight: 700;
    color: #2b2d42;
}
#nav {
    border: none; background: transparent;
    font-size: 20px; color: #6c757d; border-radius: 14px;
}
#nav:hover { background: #eef0f4; color: #2b2d42; }
#tool {
    border: none; background: transparent;
    font-size: 12px; color: #adb5bd; border-radius: 13px;
}
#tool:hover { background: #f1f3f5; }
#tool:checked { background: #ffe3c2; }
#today {
    border: none; background: #eef2ff; color: #4361ee;
    font-size: 11px; font-weight: 600;
    padding: 3px 12px; border-radius: 11px;
}
#today:hover { background: #dfe6ff; }
QLabel#wd  { color: #868e96; font-size: 11px; font-weight: 600; }
QLabel#wd_sun { color: #e63946; font-size: 11px; font-weight: 700; }
QLabel#wd_sat { color: #1d6fb8; font-size: 11px; font-weight: 700; }

QPushButton[kind="day"] {
    border: none; background: transparent; color: #343a40;
    font-size: 13px; border-radius: 12px;
}
QPushButton[kind="sun"] {
    border: none; background: transparent; color: #e63946;
    font-size: 13px; font-weight: 600; border-radius: 12px;
}
QPushButton[kind="sat"] {
    border: none; background: transparent; color: #1d6fb8;
    font-size: 13px; border-radius: 12px;
}
QPushButton[kind="day"]:hover,
QPushButton[kind="sun"]:hover,
QPushButton[kind="sat"]:hover { background: #eef0f4; }
QPushButton[kind="selected"] {
    border: 2px solid #4361ee; background: #eef2ff; color: #2b2d42;
    font-size: 13px; font-weight: 700; border-radius: 12px;
}
QPushButton[kind="today"] {
    border: none; background: #4361ee; color: white;
    font-size: 13px; font-weight: 700; border-radius: 12px;
}
QPushButton[kind="empty"] { border: none; background: transparent; }

#memodate {
    color: #495057; font-size: 12px; font-weight: 600;
    padding-top: 4px;
}
#memo {
    border: 1px solid #e3e6ea; border-radius: 12px;
    background: #ffffff; padding: 6px 8px;
    font-size: 12px; color: #343a40;
}
#memo:focus { border: 1px solid #4361ee; }
#save {
    border: none; background: #4361ee; color: white;
    font-size: 12px; font-weight: 600;
    padding: 5px 16px; border-radius: 11px;
}
#save:hover { background: #3a56d4; }
#del {
    border: none; background: #f1f3f5; color: #868e96;
    font-size: 12px; font-weight: 600;
    padding: 5px 14px; border-radius: 11px;
}
#del:hover { background: #ffe3e3; color: #e63946; }
#tool:checked { background: #ffe3c2; }

QSlider#opslider::groove:horizontal {
    height: 4px; background: #f1f3f5; border-radius: 2px;
}
QSlider#opslider::sub-page:horizontal {
    background: #e9ecef; border-radius: 2px;
}
QSlider#opslider::handle:horizontal {
    width: 14px; height: 14px; margin: -5px 0;
    background: #ced4da; border: none; border-radius: 7px;
}
QSlider#opslider::handle:horizontal:hover { background: #adb5bd; }

#watermark {
    color: #d9dde2;
    font-size: 8px;
    padding-top: 2px;
}
"""


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(True)

    # 중복 실행 방지: 이미 떠 있으면 새로 켜지 않음
    lock = QSharedMemory("minji_desktop_calendar_singleton")
    if not lock.create(1):
        sys.exit(0)

    icon_path = APP_DIR / "icon.ico"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    w = CalendarCard()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
