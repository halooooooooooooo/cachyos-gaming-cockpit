#!/usr/bin/env python3
"""CachyOS Gaming Cockpit — vibrant local-first gaming control center."""
from __future__ import annotations

import csv
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QSize, QByteArray, QThread, Signal, QObject, QRunnable, QThreadPool
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtGui import (
    QAction, QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
)
from PySide6.QtWidgets import (
    QApplication, QAbstractItemView, QCheckBox, QComboBox, QFormLayout,
    QFrame, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QLayout, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QScrollArea, QSizePolicy, QGraphicsDropShadowEffect,
    QSlider, QSpinBox, QSplitter, QStackedWidget, QSystemTrayIcon,
    QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout, QWidget, QFileDialog, QTabWidget,
)

import profiles
import steam
import system_tools
import tool_catalog
import health_checks
import artwork
import performance
import plugin_manager
import game_sessions
import hardware_profiles
import driver_updates
import security_scanner
import json
import shlex

APP_NAME = "CachyOS Gaming Cockpit"
APP_VERSION = "0.6.0"

UI_TOKENS = {
    # Shared visual controls. Edit these values to tune the acrylic look.
    "background": "#080d18",
    "panel": "#111c2e",
    "accent": "#4de0c6",
    "blue": "#477ff4",
    "purple": "#ba96ff",
    "main_radius": "16px",
    "inner_radius": "10px",
    "glass_alpha": "218",
    "shadow_blur": 26,
    "shadow_alpha": 100,
}

STYLE = r"""
* { font-family: Inter, "Noto Sans", sans-serif; }
QMainWindow, QWidget#root, QWidget#pageHost, QStackedWidget#pageStack { background: @BACKGROUND@; color: #edf3ff; }
QWidget { color: #edf3ff; font-size: 13px; }
QWidget#pageContent { background: transparent; }
QScrollArea#pageScroll, QScrollArea#pageScroll > QWidget > QWidget { background: transparent; border: 0; }
QFrame#sidebar { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #121d32, stop:1 @BACKGROUND@); border-right: 1px solid rgba(131, 159, 207, 55); }
QLabel#brand { color: #f5f8ff; font-size: 19px; font-weight: 900; letter-spacing: 1px; }
QLabel#brandSub { color: #8194b4; font-size: 10px; font-weight: 800; letter-spacing: 2px; }
QLabel#pageTitle { font-size: 29px; font-weight: 900; color: #f4f7ff; }
QLabel#pageSubtitle { color: #9aabc5; font-size: 13px; }
QLabel#muted { color: #899bb7; }
QLabel#eyebrow { color: @ACCENT@; font-size: 10px; font-weight: 900; letter-spacing: 2px; }
QLabel#sectionTitle { color: #f2f6ff; font-size: 15px; font-weight: 850; }
QLabel#heroTitle { color: white; font-size: 27px; font-weight: 900; }
QLabel#heroSubtitle { color: #d2ddf2; font-size: 13px; }
QLabel#metricValue { color: #f6f8ff; font-size: 26px; font-weight: 900; }
QLabel#metricCaption { color: #9aabc5; font-size: 10px; font-weight: 850; letter-spacing: 1.4px; }
QLabel#metricDetail { color: #8192ae; font-size: 11px; }
QFrame#card, QFrame#toolCard, QFrame#glassPanel, QFrame#softPanel, QFrame#sidebarCard { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 rgba(30, 45, 72, @GLASS_ALPHA@), stop:1 rgba(12, 20, 37, @GLASS_ALPHA@)); border: 1px solid rgba(148, 174, 219, 100); border-radius: @RADIUS_MAIN@; }
QFrame#card:hover, QFrame#toolCard:hover, QFrame#glassPanel:hover { border-color: rgba(104, 151, 229, 145); }
QFrame#hero { background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 #18395b, stop:0.42 #243b68, stop:0.76 #342b5c, stop:1 #1a2947); border: 1px solid rgba(130, 164, 226, 185); border-radius: @RADIUS_MAIN@; }
QFrame#sidebarCard { background: @PANEL@; border: 1px solid rgba(157, 176, 220, 85); border-radius: @RADIUS_INNER@; }
QFrame#softPanel:hover { border-color: @PURPLE@; }
QFrame#commandPanel { background: rgba(24, 34, 60, 220); border: 1px solid rgba(153, 132, 255, 105); border-radius: @RADIUS_MAIN@; }
QPushButton#chip:hover { border-color: @PURPLE@; }
QFrame#toolCard { background: rgba(17, 28, 46, 225); }
QFrame#toolCard[warning="true"] { border-color: #88614b; }
QFrame#gameTile { background: rgba(17, 28, 46, 238); border: 1px solid rgba(121, 151, 199, 75); border-radius: 14px; }
QFrame#gameTile:hover { border-color: rgba(109, 159, 244, 185); background: rgba(27, 45, 72, 245); }
QFrame#gameTile[selected="true"] { border: 2px solid @BLUE@; background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 rgba(40, 81, 137, 250), stop:1 rgba(55, 42, 101, 245)); }
QLabel#coverPlaceholder { background: rgba(9, 18, 33, 235); color: #7890b2; border: 1px solid rgba(104, 134, 180, 90); border-radius: @RADIUS_INNER@; font-weight: 900; letter-spacing: 1px; }
QLabel#tileTitle { color: #f3f6ff; font-size: 13px; font-weight: 900; }
QLabel#tileMeta { color: #91a3c0; font-size: 10px; }
QLabel#logoPreview { color: #a8bad4; background: rgba(8, 16, 31, 170); border: 1px solid rgba(116, 151, 207, 95); border-radius: 14px; }
QTableWidget#sessionTable::item { padding: 7px; }
QLabel#bigNumber { font-size: 31px; font-weight: 950; color: #f4f7ff; }
QPushButton#chip { background: rgba(38, 55, 83, 190); border: 1px solid rgba(130, 158, 203, 100); border-radius: @RADIUS_INNER@; padding: 7px 12px; }
QPushButton { background: rgba(31, 47, 73, 235); border: 1px solid rgba(105, 133, 177, 100); border-radius: @RADIUS_INNER@; padding: 9px 14px; color: #eaf1ff; font-weight: 750; }
QPushButton:hover { background: rgba(48, 70, 106, 245); border-color: rgba(118, 163, 238, 190); }
QPushButton:pressed { background: rgba(19, 34, 57, 250); }
QPushButton:disabled { color: #667792; background: rgba(18, 28, 44, 210); border-color: rgba(60, 78, 105, 90); }
QPushButton#primary { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 @BLUE@, stop:1 #6796ff); border: 1px solid rgba(157, 190, 255, 130); color: #ffffff; font-weight: 900; }
QPushButton#primary:hover { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #6598ff, stop:1 #8bafff); border-color: #a9c5ff; }
QPushButton#ghost { background: rgba(12, 21, 37, 125); border: 1px solid rgba(112, 141, 190, 110); }
QPushButton#nav { text-align: left; background: transparent; border: 1px solid transparent; border-radius: @RADIUS_INNER@; padding: 12px 14px; color: #9aabc6; font-weight: 750; }
QPushButton#nav:hover { background: rgba(49, 71, 105, 130); color: #f5f8ff; border-color: rgba(113, 147, 202, 65); }
QPushButton#nav[active="true"] { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 rgba(48, 111, 190, 220), stop:0.62 rgba(74, 80, 159, 205), stop:1 rgba(114, 72, 155, 175)); color: #ffffff; border: 1px solid rgba(132, 178, 255, 185); }
QLineEdit, QPlainTextEdit, QComboBox, QSpinBox { background: rgba(8, 17, 32, 235); border: 1px solid rgba(91, 119, 164, 110); border-radius: @RADIUS_INNER@; padding: 9px; color: #edf3ff; selection-background-color: #315f9d; }
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus { border-color: @BLUE@; }
QComboBox::drop-down { border: 0; width: 25px; }
QComboBox QAbstractItemView { background: #142139; border: 1px solid #496188; selection-background-color: #315b91; outline: 0; }
QPlainTextEdit { font-family: "JetBrains Mono", monospace; font-size: 11px; }
QTableWidget, QListWidget { background: rgba(10, 19, 35, 235); border: 1px solid rgba(91, 119, 164, 100); border-radius: @RADIUS_MAIN@; gridline-color: rgba(91, 119, 164, 55); alternate-background-color: rgba(26, 41, 64, 225); outline: 0; }
QHeaderView::section { background: rgba(32, 49, 76, 245); color: #b9c9e2; border: 0; padding: 10px; font-weight: 850; }
QTableWidget::item { padding: 8px; }
QTableWidget::item:selected, QListWidget::item:selected { background: #315b91; color: white; }
QListWidget::item { padding: 11px; border-radius: 7px; }
QProgressBar { background: rgba(7, 15, 28, 235); border: 1px solid rgba(81, 109, 154, 90); border-radius: 5px; height: 7px; text-align: center; color: transparent; }
QProgressBar::chunk { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 @ACCENT@, stop:1 @BLUE@); border-radius: 4px; }
QCheckBox { spacing: 9px; color: #dce6f6; font-weight: 650; }
QCheckBox::indicator { width: 34px; height: 18px; border-radius: 9px; }
QCheckBox::indicator:unchecked { background: #24334a; border: 1px solid #526987; }
QCheckBox::indicator:checked { background: @ACCENT@; border: 1px solid @ACCENT@; }
QSlider::groove:horizontal { height: 6px; background: rgba(75, 97, 133, 180); border-radius: 3px; }
QSlider::handle:horizontal { background: @BLUE@; width: 18px; margin: -6px 0; border-radius: 9px; border: 2px solid #dce8ff; }
QSplitter::handle { background: rgba(93, 122, 169, 80); }
QSplitter::handle:horizontal { width: 7px; margin: 3px 1px; border-radius: 3px; }
QScrollArea { border: 0; background: transparent; }
QScrollBar:vertical { background: transparent; width: 9px; margin: 4px 2px; }
QScrollBar::handle:vertical { background: rgba(118, 145, 190, 130); min-height: 28px; border-radius: 4px; }
QScrollBar::handle:vertical:hover { background: rgba(147, 176, 226, 190); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar:horizontal { background: transparent; height: 9px; margin: 2px 4px; }
QScrollBar::handle:horizontal { background: rgba(118, 145, 190, 130); min-width: 28px; border-radius: 4px; }
QMenu { background: #15243b; color: #edf3ff; border: 1px solid #496188; padding: 5px; }
QMenu::item { padding: 7px 22px; border-radius: 6px; }
QMenu::item:selected { background: #315b91; }
QToolTip { background: #192b46; color: #f4f7ff; border: 1px solid #607ba6; padding: 6px; }
"""


def run_text(args: list[str], timeout: float = 3.0) -> str:
    try:
        cp = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return cp.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return ""


def human_bytes(value: int) -> str:
    number = float(max(0, value))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if number < 1024 or unit == "TB":
            return f"{number:.1f} {unit}"
        number /= 1024
    return f"{number:.1f} TB"



def svg_pixmap(source: str | Path, width: int = 900, height: int = 300) -> QPixmap:
    """Render an SVG file or source string to a transparent pixmap."""
    text_source = str(source)
    renderer = QSvgRenderer(QByteArray(text_source.encode("utf-8"))) if "<svg" in text_source[:500] else QSvgRenderer(text_source)
    if not renderer.isValid():
        return QPixmap()
    pixmap = QPixmap(max(1, width), max(1, height))
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def format_duration(seconds: float | int | None) -> str:
    total = max(0, int(seconds or 0))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


class SystemMonitor:
    def __init__(self):
        self.last_cpu = None
        self.cpu_history: list[float] = []
        self.gpu_history: list[float] = []
        self.ram_history: list[float] = []

    def _push(self, target: list[float], value: float | None):
        if value is None:
            return
        target.append(max(0.0, min(100.0, float(value))))
        del target[:-90]

    def cpu_percent(self) -> float | None:
        try:
            fields = Path("/proc/stat").read_text().splitlines()[0].split()[1:]
            values = [int(x) for x in fields]
            idle = values[3] + (values[4] if len(values) > 4 else 0)
            total = sum(values)
            previous = self.last_cpu
            self.last_cpu = (total, idle)
            if previous is None:
                return None
            dt, di = total - previous[0], idle - previous[1]
            return max(0.0, min(100.0, (1 - di / dt) * 100)) if dt > 0 else 0.0
        except (OSError, ValueError, IndexError, ZeroDivisionError):
            return None

    def memory(self) -> tuple[int, int]:
        try:
            data = {}
            for line in Path("/proc/meminfo").read_text().splitlines():
                key, raw = line.split(":", 1)
                data[key] = int(raw.strip().split()[0]) * 1024
            total = data.get("MemTotal", 0)
            available = data.get("MemAvailable", 0)
            return total - available, total
        except (OSError, ValueError, IndexError):
            return 0, 0

    def gpu(self) -> dict | None:
        query = "name,driver_version,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw,power.limit,clocks.gr"
        output = run_text(["nvidia-smi", f"--query-gpu={query}", "--format=csv,noheader,nounits"])
        if not output:
            return None
        fields = [x.strip() for x in output.splitlines()[0].split(",")]
        if len(fields) < 9:
            return None
        def num(value):
            try:
                return float(value)
            except (TypeError, ValueError):
                return None
        return {
            "name": fields[0], "driver": fields[1], "util": num(fields[2]),
            "mem_used": num(fields[3]), "mem_total": num(fields[4]),
            "temp": num(fields[5]), "power": num(fields[6]),
            "power_limit": num(fields[7]), "clock": num(fields[8]),
        }

    def snapshot(self) -> dict:
        cpu = self.cpu_percent()
        used, total = self.memory()
        gpu = self.gpu()
        self._push(self.cpu_history, cpu)
        self._push(self.ram_history, (used / total * 100) if total else None)
        self._push(self.gpu_history, gpu.get("util") if gpu else None)
        return {"cpu": cpu, "ram_used": used, "ram_total": total, "gpu": gpu}


class HealthScanWorker(QThread):
    completed = Signal(object, object)
    failed = Signal(str)

    def __init__(self, full_system: bool, parent=None):
        super().__init__(parent)
        self.full_system = full_system

    def run(self):
        try:
            result = health_checks.scan_integrity(self.full_system)
            snapshot = health_checks.system_snapshot()
            self.completed.emit(result, snapshot)
        except Exception as exc:
            self.failed.emit(str(exc))



class ClamAVScanWorker(QThread):
    output = Signal(str)
    completed = Signal(object)
    failed = Signal(str)

    def __init__(self, target: str, parent=None):
        super().__init__(parent)
        self.target = target

    def run(self):
        try:
            result = security_scanner.run_scan(self.target, self.output.emit)
            self.completed.emit(result)
        except Exception as exc:
            self.failed.emit(str(exc))


class FrametimeGraph(QWidget):
    """Draw real MangoHud frametime samples with 60/30 FPS reference lines."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.samples: list[float] = []
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_samples(self, samples: list[float] | None):
        self.samples = [float(value) for value in (samples or []) if 0 < float(value) < 10000]
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor("#0a1424"))
        bounds = self.rect().adjusted(42, 18, -18, -30)
        painter.setPen(QPen(QColor(105, 132, 177, 80), 1))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -2, -2), 12, 12)
        if not self.samples or bounds.width() < 40 or bounds.height() < 40:
            painter.setPen(QColor("#93a5c1"))
            painter.drawText(bounds, Qt.AlignCenter, "Select a captured session to inspect frametime.")
            painter.end()
            return

        peak = max(self.samples)
        maximum = max(40.0, min(250.0, peak * 1.12))
        for value, label in ((16.67, "60 FPS"), (33.33, "30 FPS")):
            y = bounds.bottom() - (value / maximum) * bounds.height()
            painter.setPen(QPen(QColor(123, 151, 196, 95), 1, Qt.DashLine))
            painter.drawLine(bounds.left(), int(y), bounds.right(), int(y))
            painter.setPen(QColor("#91a4c2"))
            painter.drawText(4, int(y) - 7, 34, 15, Qt.AlignRight | Qt.AlignVCenter, label)

        path = QPainterPath()
        denominator = max(1, len(self.samples) - 1)
        for index, value in enumerate(self.samples):
            x = bounds.left() + (index / denominator) * bounds.width()
            y = bounds.bottom() - (min(maximum, value) / maximum) * bounds.height()
            if index == 0:
                path.moveTo(x, y)
            else:
                path.lineTo(x, y)

        painter.setPen(QPen(QColor("#62cfff"), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawPath(path)
        painter.setPen(QColor("#e6efff"))
        average = sum(self.samples) / len(self.samples)
        ordered = sorted(self.samples)
        p95 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]
        painter.drawText(12, self.height() - 8, f"{len(self.samples)} samples  ·  avg {average:.2f} ms  ·  p95 {p95:.2f} ms")
        painter.setPen(QColor("#93a5c1"))
        painter.drawText(bounds.left(), self.height() - 8, bounds.width(), 16, Qt.AlignRight | Qt.AlignVCenter, "session timeline →")
        painter.end()


class DriverScanWorker(QThread):
    completed = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            self.completed.emit(driver_updates.check_driver_updates())
        except Exception as exc:
            self.failed.emit(str(exc))


class Sparkline(QWidget):
    def __init__(self, color: str = "#4edcc5", parent=None):
        super().__init__(parent)
        self.values: list[float] = []
        self.color = QColor(color)
        self.setMinimumHeight(76)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_values(self, values: list[float]):
        self.values = list(values)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(3, 8, -3, -8)
        if len(self.values) < 2:
            painter.setPen(QPen(QColor("#3a4b64"), 1, Qt.DashLine))
            painter.drawLine(rect.left(), rect.center().y(), rect.right(), rect.center().y())
            painter.setPen(QColor("#70839f"))
            painter.drawText(rect, Qt.AlignCenter, "Collecting telemetry…")
            return
        maxv = max(100.0, max(self.values))
        points = []
        for index, value in enumerate(self.values):
            x = rect.left() + (rect.width() * index / max(1, len(self.values) - 1))
            y = rect.bottom() - (max(0.0, value) / maxv) * rect.height()
            points.append((x, y))
        path = QPainterPath()
        path.moveTo(*points[0])
        for x, y in points[1:]:
            path.lineTo(x, y)
        fill = QPainterPath(path)
        fill.lineTo(points[-1][0], rect.bottom())
        fill.lineTo(points[0][0], rect.bottom())
        fill.closeSubpath()
        gradient = QLinearGradient(0, rect.top(), 0, rect.bottom())
        top = QColor(self.color); top.setAlpha(75)
        bottom = QColor(self.color); bottom.setAlpha(0)
        gradient.setColorAt(0, top); gradient.setColorAt(1, bottom)
        painter.fillPath(fill, gradient)
        painter.setPen(QPen(self.color, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.drawPath(path)
        painter.end()


class MetricCard(QFrame):
    def __init__(self, title: str, value: str, subtitle: str, color: str):
        super().__init__()
        self.setObjectName("card")
        self.setMinimumHeight(132)
        layout = QVBoxLayout(self); layout.setContentsMargins(16, 14, 16, 13); layout.setSpacing(5)
        top = QHBoxLayout()
        self.dot = QLabel("●"); self.dot.setStyleSheet(f"color:{color}; font-size:13px")
        label = QLabel(title.upper()); label.setObjectName("metricCaption")
        top.addWidget(self.dot); top.addWidget(label); top.addStretch(1)
        layout.addLayout(top)
        self.value_label = QLabel(value); self.value_label.setObjectName("metricValue")
        self.subtitle_label = QLabel(subtitle); self.subtitle_label.setObjectName("metricDetail")
        self.bar = QProgressBar(); self.bar.setRange(0, 100); self.bar.setValue(0); self.bar.setTextVisible(False)
        self.bar.setStyleSheet(f"QProgressBar::chunk{{background:{color};border-radius:4px}}")
        layout.addWidget(self.value_label); layout.addWidget(self.subtitle_label); layout.addStretch(1); layout.addWidget(self.bar)

    def set_metric(self, value: str, subtitle: str, percent: float | None = None):
        self.value_label.setText(value)
        self.subtitle_label.setText(subtitle)
        self.bar.setVisible(percent is not None)
        if percent is not None:
            self.bar.setValue(int(max(0, min(100, percent))))



class ArtworkLabel(QLabel):
    """Aspect-fill artwork label that keeps the original cover proportions."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._source_pixmap = None
        self.setObjectName("coverPlaceholder")
        self.setAlignment(Qt.AlignCenter)
        self.setText("◈\nSTEAM COVER")
        self.setMinimumHeight(150)
        self.setStyleSheet("background:#0b1423;color:#68809e;border:1px solid #24364f;border-radius:10px;font-weight:900;letter-spacing:1px")

    def set_artwork(self, path: str | None):
        pixmap = QPixmap(path) if path else QPixmap()
        self._source_pixmap = pixmap if not pixmap.isNull() else None
        self._render_artwork()

    def _render_artwork(self):
        if self._source_pixmap is None or self.width() < 2 or self.height() < 2:
            self.setPixmap(QPixmap())
            self.setText("◈\nSTEAM COVER")
            return
        scaled = self._source_pixmap.scaled(self.size() - QSize(22, 18), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self.setText("")
        self.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._render_artwork()


class GameTile(QFrame):
    activated = Signal(str)
    launch_requested = Signal(str)
    favorite_requested = Signal(str)

    def __init__(self, game: steam.SteamGame, favorite: bool = False, benchmarked: bool = False, parent=None):
        super().__init__(parent)
        self.appid = game.appid
        self.setObjectName("gameTile")
        self.setProperty("selected", False)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(145)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 9, 9, 10)
        layout.setSpacing(7)
        self.cover = ArtworkLabel()
        self.cover.setFixedHeight(132)
        self.cover.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.cover)
        title_row = QHBoxLayout()
        self.game_name = game.name
        self.title = QLabel(game.name)
        self.title.setObjectName("tileTitle")
        self.title.setWordWrap(True)
        self.title.setMinimumHeight(34)
        self.title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        title_row.addWidget(self.title, 1)
        self.favorite_button = QPushButton("★" if favorite else "☆")
        self.favorite_button.setObjectName("chip")
        self.favorite_button.setFixedWidth(38)
        self.favorite_button.setToolTip("Toggle favorite")
        self.favorite_button.clicked.connect(lambda: self.favorite_requested.emit(self.appid))
        title_row.addWidget(self.favorite_button)
        layout.addLayout(title_row)
        size_text = human_bytes(game.size_on_disk) if game.size_on_disk else "Installed"
        self.meta = QLabel(f"{size_text}  ·  AppID {game.appid}")
        self.meta.setObjectName("tileMeta")
        self.meta.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.meta)
        action_row = QHBoxLayout()
        badge = QLabel("BENCHMARKED" if benchmarked else "STEAM")
        badge.setObjectName("eyebrow")
        badge.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        action_row.addWidget(badge, 1)
        self.launch_button = QPushButton("▶  Play")
        self.launch_button.setObjectName("primary")
        self.launch_button.setFixedHeight(32)
        self.launch_button.clicked.connect(lambda: self.launch_requested.emit(self.appid))
        action_row.addWidget(self.launch_button)
        layout.addLayout(action_row)

    def set_selected(self, selected: bool):
        self.setProperty("selected", bool(selected))
        self.style().unpolish(self)
        self.style().polish(self)

    def set_favorite(self, favorite: bool):
        self.favorite_button.setText("★" if favorite else "☆")

    def set_artwork(self, path: str | None):
        self.cover.set_artwork(path)


    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.activated.emit(self.appid)
        super().mousePressEvent(event)


class ArtworkSignals(QObject):
    finished = Signal(str, str)


class ArtworkTask(QRunnable):
    def __init__(self, game: steam.SteamGame):
        super().__init__()
        self.game = game
        self.appid = game.appid
        self.signals = ArtworkSignals()

    def run(self):
        path = artwork.fetch_artwork(self.appid, self.game) or ""
        self.signals.finished.emit(self.appid, path)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} · {APP_VERSION}")
        self.setMinimumSize(1120, 740)
        self.resize(1480, 940)
        self.monitor = SystemMonitor()
        self.games: list[steam.SteamGame] = []
        self.selected_game: steam.SteamGame | None = None
        self.scan_errors: list[str] = []
        self.profile_data = profiles.load_profiles()
        self.preferences = self._load_preferences()
        self.health_result = None
        self.optimization_checks = {}
        self._loading_game = False
        self.tool_cards: dict[str, dict] = {}
        self.artwork_pool = QThreadPool(self); self.artwork_pool.setMaxThreadCount(4)
        self.artwork_requested: set[str] = set()
        self.artwork_attempted: set[str] = set()
        self.game_tiles: dict[str, GameTile] = {}
        self.active_session_id: int | None = None
        self.active_session_appid: str | None = None
        self.active_session_game: str | None = None
        self.active_session_started = 0.0
        self.active_session_baseline: set[str] = set()
        self.session_auto_power_changed = False
        self.driver_result: dict | None = None
        self.gpu_devices = driver_updates.detect_gpus()
        self.driver_worker = None
        self._session_restore_checked = False
        self.recovered_sessions = game_sessions.recover_orphaned_sessions()
        self._build_ui()
        self._setup_tray()
        self.refresh_games()
        self.refresh_stats()
        self.refresh_tools()
        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh_stats); self.timer.start(2000)
        self.tool_timer = QTimer(self); self.tool_timer.timeout.connect(self.refresh_tools); self.tool_timer.start(15000)
        self.session_timer = QTimer(self); self.session_timer.timeout.connect(self.poll_game_sessions); self.session_timer.start(5000)
        self.driver_timer = QTimer(self)
        self.driver_timer.setInterval(6 * 60 * 60 * 1000)
        self.driver_timer.timeout.connect(self.start_driver_scan)
        if self.preferences.get("auto_driver_checks", True):
            self.driver_timer.start()
            QTimer.singleShot(3000, self.start_driver_scan)
        QTimer.singleShot(0, self.poll_game_sessions)
        self.refresh_cockpit_briefing()

    # ---------- shared layout helpers ----------
    def _scroll_page(self, title: str, subtitle: str):
        # Each built-in tab owns a dedicated page host and a single content scroll area.
        page = QWidget()
        page.setObjectName("pageHost")
        page.setAttribute(Qt.WA_StyledBackground, True)
        page.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(0)

        scroll = QScrollArea(page)
        scroll.setObjectName("pageScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        scroll.viewport().setAutoFillBackground(False)

        body = QWidget()
        body.setObjectName("pageContent")
        body.setAttribute(Qt.WA_StyledBackground, True)
        body.setMinimumWidth(0)
        body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(30, 26, 30, 32)
        layout.setSpacing(18)
        layout.setSizeConstraint(QLayout.SetMinimumSize)

        header = QHBoxLayout()
        labels = QVBoxLayout()
        labels.setSpacing(4)
        eyebrow = QLabel("CACHYOS GAMING COCKPIT  /  LOCAL CONTROL")
        eyebrow.setObjectName("eyebrow")
        title_label = QLabel(title)
        title_label.setObjectName("pageTitle")
        sub = QLabel(subtitle)
        sub.setObjectName("pageSubtitle")
        sub.setWordWrap(True)
        labels.addWidget(eyebrow)
        labels.addWidget(title_label)
        labels.addWidget(sub)
        header.addLayout(labels, 1)
        layout.addLayout(header)

        scroll.setWidget(body)
        page_layout.addWidget(scroll)
        return page, layout

    def _card(self, parent_layout, margins=(17, 15, 17, 15)):
        card = QFrame(); card.setObjectName("card")
        shadow = QGraphicsDropShadowEffect(card); shadow.setBlurRadius(int(UI_TOKENS["shadow_blur"])); shadow.setOffset(0, 7); shadow.setColor(QColor(0, 0, 0, int(UI_TOKENS["shadow_alpha"]))); card.setGraphicsEffect(shadow)
        layout = QVBoxLayout(card); layout.setContentsMargins(*margins); layout.setSpacing(11)
        parent_layout.addWidget(card)
        return card, layout

    def _section_header(self, layout, title: str, detail: str = ""):
        row = QHBoxLayout()
        label = QLabel(title); label.setObjectName("sectionTitle"); row.addWidget(label)
        row.addStretch(1)
        if detail:
            text = QLabel(detail); text.setObjectName("muted"); row.addWidget(text)
        layout.addLayout(row)

    def _build_ui(self):
        root = QWidget(); root.setObjectName("root"); self.setCentralWidget(root)
        shell = QHBoxLayout(root); shell.setContentsMargins(0, 0, 0, 0); shell.setSpacing(0)
        sidebar = QFrame(); sidebar.setObjectName("sidebar"); sidebar.setFixedWidth(242)
        side = QVBoxLayout(sidebar); side.setContentsMargins(17, 23, 17, 18); side.setSpacing(7)
        brand = QLabel("◈  CACHYOS"); brand.setObjectName("brand")
        brand_sub = QLabel("GAMING COCKPIT"); brand_sub.setObjectName("brandSub")
        side.addWidget(brand); side.addWidget(brand_sub); side.addSpacing(22)
        self.gpu_badge = QLabel("◉  NVIDIA GPU CHECKING"); self.gpu_badge.setObjectName("muted")
        self.gpu_badge.setStyleSheet("background:#13243a;border:1px solid #29405e;border-radius:9px;padding:9px;color:#9deede;font-size:10px;font-weight:850")
        side.addWidget(self.gpu_badge); side.addSpacing(16)
        self.nav_buttons = {}
        self.loaded_plugins, self.plugin_errors = plugin_manager.load_plugins(self)
        self.nav_scroll = QScrollArea()
        self.nav_scroll.setWidgetResizable(True)
        self.nav_scroll.setFrameShape(QFrame.NoFrame)
        self.nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        nav_host = QWidget()
        nav_layout = QVBoxLayout(nav_host)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(6)
        nav_items = [
            ("overview", "⌂", "Overview"),
            ("library", "▣", "Game library"),
            ("performance", "⌁", "Performance"),
            ("optimize", "✦", "Optimization center"),
            ("system", "⬡", "System & security"),
            ("tools", "⚒", "Gaming tools"),
            ("profiles", "◈", "Saved profiles"),
            ("settings", "⚙", "Settings"),
        ]
        for plugin in self.loaded_plugins:
            nav_items.append((f"plugin:{plugin.plugin_id}", plugin.icon, plugin.name))
        for key, glyph, label in nav_items:
            button = QPushButton(f"{glyph}    {label}")
            button.setObjectName("nav")
            button.setProperty("active", key == "overview")
            button.clicked.connect(lambda checked=False, k=key: self.show_page(k))
            nav_layout.addWidget(button)
            self.nav_buttons[key] = button
        nav_layout.addStretch(1)
        self.nav_scroll.setWidget(nav_host)
        side.addWidget(self.nav_scroll, 1)

        self.side_game_status = QLabel("◉  No game session active")
        self.side_game_status.setObjectName("muted")
        self.side_game_status.setWordWrap(True)
        side.addWidget(self.side_game_status)
        self.side_steam = QLabel("●  Steam: checking"); self.side_steam.setObjectName("muted"); side.addWidget(self.side_steam)
        self.side_session = QLabel(f"{os.environ.get('XDG_CURRENT_DESKTOP','Desktop')} · {os.environ.get('XDG_SESSION_TYPE','session')}")
        self.side_session.setObjectName("muted"); self.side_session.setWordWrap(True); side.addWidget(self.side_session)
        v = QLabel(f"VERSION {APP_VERSION}  ·  LOCAL-FIRST"); v.setStyleSheet("color:#5f7494;font-size:9px;font-weight:900;letter-spacing:1px")
        side.addWidget(v)

        self.pages = QStackedWidget()
        self.pages.setObjectName("pageStack")
        self.pages.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.pages.setAttribute(Qt.WA_StyledBackground, True)
        self.page_map = {
            "overview": self._make_overview(),
            "library": self._make_library(),
            "performance": self._make_performance(),
            "optimize": self._make_hardware_profiles(),
            "system": self._make_health(),
            "tools": self._make_tools(),
            "profiles": self._make_profiles(),
            "settings": self._make_settings(),
        }
        for plugin in self.loaded_plugins:
            key = f"plugin:{plugin.plugin_id}"
            try:
                plugin_page = plugin.create_page(self)
                if not isinstance(plugin_page, QWidget):
                    raise TypeError("create_page(parent) must return a QWidget.")
            except Exception as exc:
                plugin_page = QLabel(f"Plugin {plugin.name} could not be loaded.\n\n{exc}")
                plugin_page.setWordWrap(True); plugin_page.setContentsMargins(28, 28, 28, 28)
            self.page_map[key] = plugin_page
        for page in self.page_map.values():
            page.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            for panel in page.findChildren(QFrame):
                if panel.graphicsEffect() is None and panel.objectName() in {"hero", "card", "glassPanel", "commandPanel", "toolCard"}:
                    glow = QGraphicsDropShadowEffect(panel)
                    glow.setBlurRadius(30 if panel.objectName() == "hero" else 22)
                    glow.setOffset(0, 6)
                    glow.setColor(QColor(71, 132, 255, 74 if panel.objectName() == "hero" else 48))
                    panel.setGraphicsEffect(glow)
            self.pages.addWidget(page)
        shell.addWidget(sidebar); shell.addWidget(self.pages, 1)
        self.show_page("overview")
        self.apply_theme(self.preferences.get("theme", "Midnight Glass"))

    # ---------- preferences / themes ----------
    def _load_preferences(self):
        path = profiles.CONFIG_DIR / "preferences.json"
        try: return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError): return {"theme": "Midnight Glass"}

    def save_preferences(self):
        profiles.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        (profiles.CONFIG_DIR / "preferences.json").write_text(json.dumps(self.preferences, indent=2), encoding="utf-8")

    def apply_theme(self, name: str):
        palettes = {
            "Midnight Glass": {"background": "#080d18", "panel": "#111c2e", "accent": "#4de0c6", "blue": "#477ff4", "purple": "#ba96ff"},
            "Aurora": {"background": "#07131a", "panel": "#102a32", "accent": "#53e6bd", "blue": "#3e9fff", "purple": "#9a8cff"},
            "Violet Haze": {"background": "#100b1c", "panel": "#211833", "accent": "#c3a0ff", "blue": "#718cff", "purple": "#e39aff"},
            "Ember": {"background": "#160d0b", "panel": "#2a1918", "accent": "#ffb36b", "blue": "#e87979", "purple": "#c69aff"},
            "Arctic": {"background": "#08121b", "panel": "#142638", "accent": "#79e7f2", "blue": "#6ba8ff", "purple": "#b4a5ff"},
            "Cyberpunk": {"background": "#0c0618", "panel": "#21102e", "accent": "#ff4fd8", "blue": "#37c9ff", "purple": "#a879ff"},
            "Emerald Pulse": {"background": "#061612", "panel": "#102a25", "accent": "#6ef5b5", "blue": "#31c7d4", "purple": "#8d9dff"},
            "Crimson Core": {"background": "#16090e", "panel": "#2b141f", "accent": "#ff718f", "blue": "#ee8b67", "purple": "#bf86ff"},
            "Obsidian": {"background": "#090b10", "panel": "#181d27", "accent": "#d4e1f5", "blue": "#7fa9ff", "purple": "#b7a2ef"},
        }
        tokens = {**UI_TOKENS, **palettes.get(name, palettes["Midnight Glass"])}
        style = STYLE
        replacements = {
            "@BACKGROUND@": tokens["background"],
            "@PANEL@": tokens["panel"],
            "@ACCENT@": tokens["accent"],
            "@BLUE@": tokens["blue"],
            "@PURPLE@": tokens["purple"],
            "@RADIUS_MAIN@": tokens["main_radius"],
            "@RADIUS_INNER@": tokens["inner_radius"],
            "@GLASS_ALPHA@": str(tokens["glass_alpha"]),
        }
        for marker, value in replacements.items():
            style = style.replace(marker, value)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(style)
        self.preferences["theme"] = name
        self.save_preferences()
        if hasattr(self, "theme_status"):
            self.theme_status.setText(f"{name} theme active · acrylic panels and soft elevation")

    # ---------- Overview ----------
    def _make_overview(self):
        page, layout = self._scroll_page(
            "Your gaming command center",
            "A clear view of what is running, how your system feels, and where to go next."
        )
        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(26, 22, 26, 22)
        hero_layout.setSpacing(24)

        intro = QVBoxLayout()
        intro.setSpacing(8)
        eyebrow = QLabel("CACHYOS GAMING COCKPIT  /  LIVE STATUS")
        eyebrow.setObjectName("eyebrow")
        self.hero_title = QLabel("Ready when you are.")
        self.hero_title.setObjectName("heroTitle")
        self.hero_sub = QLabel("Detecting your Steam library and graphics stack…")
        self.hero_sub.setObjectName("heroSubtitle")
        self.hero_sub.setWordWrap(True)
        intro.addWidget(eyebrow)
        intro.addWidget(self.hero_title)
        intro.addWidget(self.hero_sub)
        actions = QHBoxLayout()
        library_btn = QPushButton("Open game library")
        library_btn.setObjectName("primary")
        library_btn.clicked.connect(lambda: self.show_page("library"))
        performance_btn = QPushButton("Performance history")
        performance_btn.clicked.connect(lambda: self.show_page("performance"))
        actions.addWidget(library_btn)
        actions.addWidget(performance_btn)
        actions.addStretch(1)
        intro.addLayout(actions)
        hero_layout.addLayout(intro, 1)

        device = QFrame()
        device.setObjectName("sidebarCard")
        device.setMinimumWidth(245)
        device_layout = QVBoxLayout(device)
        device_layout.setContentsMargins(18, 16, 18, 16)
        device_layout.setSpacing(7)
        device_label = QLabel("GRAPHICS DEVICE")
        device_label.setObjectName("metricCaption")
        self.hero_gpu = QLabel("Detecting GPU…")
        self.hero_gpu.setWordWrap(True)
        self.hero_gpu.setStyleSheet("font-size:16px;font-weight:900;color:white")
        self.hero_driver = QLabel("Kernel driver —")
        self.hero_driver.setObjectName("muted")
        self.hero_resolution = QLabel(os.environ.get("XDG_SESSION_TYPE", "Desktop").title() + " session")
        self.hero_resolution.setObjectName("eyebrow")
        device_layout.addWidget(device_label)
        device_layout.addWidget(self.hero_gpu)
        device_layout.addWidget(self.hero_driver)
        device_layout.addStretch(1)
        device_layout.addWidget(self.hero_resolution)
        hero_layout.addWidget(device)
        layout.addWidget(hero)

        metrics = QGridLayout()
        metrics.setSpacing(12)
        self.cpu_card = MetricCard("CPU LOAD", "—", "Total processor utilization", "#56d9c5")
        self.gpu_card = MetricCard("GPU LOAD", "—", "Graphics utilization", "#7f9cff")
        self.ram_card = MetricCard("SYSTEM MEMORY", "—", "Used physical RAM", "#d8b3ff")
        self.temp_card = MetricCard("GPU TEMPERATURE", "—", "Core temperature", "#ffac7b")
        # These detail-only cards are also consumed by the shared telemetry refresh.
        self.vram_card = MetricCard("VRAM", "—", "Dedicated graphics memory", "#ba96ff")
        self.power_card = MetricCard("GPU POWER", "—", "Board power draw", "#c29cff")
        for index, card in enumerate((self.cpu_card, self.gpu_card, self.ram_card, self.temp_card)):
            metrics.addWidget(card, 0, index)
        layout.addLayout(metrics)

        now_card = QFrame()
        now_card.setObjectName("glassPanel")
        now_layout = QVBoxLayout(now_card)
        now_layout.setContentsMargins(20, 17, 20, 17)
        self._section_header(now_layout, "NOW PLAYING", "Automatic Steam process detection")
        self.overview_session_status = QLabel(
            "No compatible game detected. Open an installed Steam game to begin session tracking."
        )
        self.overview_session_status.setObjectName("sectionTitle")
        self.overview_session_status.setWordWrap(True)
        self.overview_briefing_title = QLabel("Your session intelligence is standing by.")
        self.overview_briefing_title.setObjectName("muted")
        self.overview_briefing_detail = QLabel(
            "Playtime starts when an installed Steam game is positively identified. "
            "FPS and frametime metrics appear when MangoHud logging is enabled for that title."
        )
        self.overview_briefing_detail.setObjectName("muted")
        self.overview_briefing_detail.setWordWrap(True)
        now_layout.addWidget(self.overview_session_status)
        now_layout.addWidget(self.overview_briefing_title)
        now_layout.addWidget(self.overview_briefing_detail)
        row = QHBoxLayout()
        system_btn = QPushButton("System & security")
        system_btn.clicked.connect(lambda: self.show_page("system"))
        optimize_btn = QPushButton("Optimization center")
        optimize_btn.clicked.connect(lambda: self.show_page("optimize"))
        row.addWidget(system_btn)
        row.addWidget(optimize_btn)
        row.addStretch(1)
        now_layout.addLayout(row)
        layout.addWidget(now_card)

        self.cpu_trend_value = QLabel("—")
        self.gpu_trend_value = QLabel("—")
        self.cpu_spark = Sparkline("#50d8c2")
        self.gpu_spark = Sparkline("#819cff")
        self.stack_labels = {
            key: QLabel("Checking") for key in ("nvidia", "steam", "mangohud", "gamemode", "gamescope", "protontricks")
        }
        return page

    # ---------- Game library and per-game settings ----------
    def _make_library(self):
        page, layout = self._scroll_page(
            "Game library",
            "One place for installed Steam games, launch settings, compatibility tools and per-game recording."
        )
        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        hero_copy = QVBoxLayout()
        eyebrow = QLabel("YOUR INSTALLED STEAM COLLECTION")
        eyebrow.setObjectName("eyebrow")
        self.library_headline = QLabel("Your games. Your settings.")
        self.library_headline.setObjectName("heroTitle")
        self.library_subtitle = QLabel("Scanning Steam libraries…")
        self.library_subtitle.setObjectName("heroSubtitle")
        hero_copy.addWidget(eyebrow)
        hero_copy.addWidget(self.library_headline)
        hero_copy.addWidget(self.library_subtitle)
        hero_layout.addLayout(hero_copy, 1)
        scan = QPushButton("Scan library")
        scan.setObjectName("primary")
        scan.clicked.connect(self.refresh_games)
        hero_layout.addWidget(scan)
        layout.addWidget(hero)

        toolbar = QHBoxLayout()
        self.game_search = QLineEdit()
        self.game_search.setPlaceholderText("Search installed games…")
        self.game_search.textChanged.connect(self.filter_games)
        self.game_filter = QComboBox()
        self.game_filter.addItems(["All games", "Favorites", "With saved profile", "Tracked performance"])
        self.game_filter.currentTextChanged.connect(self.filter_games)
        self.game_sort = QComboBox()
        self.game_sort.addItems(["A–Z", "Recently installed"])
        self.game_sort.currentTextChanged.connect(self.filter_games)
        toolbar.addWidget(self.game_search, 1)
        toolbar.addWidget(self.game_filter)
        toolbar.addWidget(self.game_sort)
        layout.addLayout(toolbar)

        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(8)
        split.setMinimumHeight(650)

        collection = QFrame()
        collection.setObjectName("softPanel")
        collection.setMinimumWidth(360)
        collection_layout = QVBoxLayout(collection)
        collection_layout.setContentsMargins(14, 13, 14, 14)
        collection_layout.setSpacing(9)
        self._section_header(collection_layout, "COLLECTION", "Local game icons · no generated placeholders")
        self.game_scroll = QScrollArea()
        self.game_scroll.setWidgetResizable(True)
        self.game_scroll.setFrameShape(QFrame.NoFrame)
        self.game_grid_host = QWidget()
        self.game_grid = QGridLayout(self.game_grid_host)
        self.game_grid.setContentsMargins(2, 2, 4, 4)
        self.game_grid.setSpacing(12)
        self.game_scroll.setWidget(self.game_grid_host)
        self.game_scroll.setMinimumHeight(550)
        collection_layout.addWidget(self.game_scroll, 1)
        split.addWidget(collection)

        details = QFrame()
        details.setObjectName("card")
        details.setMinimumWidth(390)
        detail_layout = QVBoxLayout(details)
        detail_layout.setContentsMargins(18, 15, 18, 16)
        detail_layout.setSpacing(10)

        self.game_detail_art = ArtworkLabel()
        self.game_detail_art.setFixedHeight(118)
        detail_layout.addWidget(self.game_detail_art)
        self.game_name = QLabel("Select a game")
        self.game_name.setObjectName("sectionTitle")
        self.game_name.setStyleSheet("font-size:21px;font-weight:950")
        self.game_meta = QLabel("Choose a title to view its install location, performance baseline and launch configuration.")
        self.game_meta.setObjectName("muted")
        self.game_meta.setWordWrap(True)
        detail_layout.addWidget(self.game_name)
        detail_layout.addWidget(self.game_meta)

        quick_actions = QHBoxLayout()
        self.launch_game_btn = QPushButton("Launch in Steam")
        self.launch_game_btn.setObjectName("primary")
        self.launch_game_btn.clicked.connect(self.launch_selected_game)
        self.open_game_folder_btn = QPushButton("Open folder")
        self.open_game_folder_btn.clicked.connect(self.open_selected_game_folder)
        self.favorite_btn = QPushButton("☆ Favorite")
        self.favorite_btn.clicked.connect(self.toggle_favorite)
        quick_actions.addWidget(self.launch_game_btn)
        quick_actions.addWidget(self.open_game_folder_btn)
        quick_actions.addWidget(self.favorite_btn)
        detail_layout.addLayout(quick_actions)

        history_card = QFrame()
        history_card.setObjectName("softPanel")
        history_layout = QVBoxLayout(history_card)
        history_layout.setContentsMargins(13, 11, 13, 11)
        self._section_header(history_layout, "PERFORMANCE BASELINE", "Latest recorded MangoHud session")
        self.game_perf_summary = QLabel("No recorded benchmark for this game yet.")
        self.game_perf_summary.setWordWrap(True)
        self.game_perf_summary.setObjectName("sectionTitle")
        self.game_advice_label = QLabel("Enable local MangoHud recording below to build a per-game baseline.")
        self.game_advice_label.setWordWrap(True)
        self.game_advice_label.setObjectName("muted")
        history_layout.addWidget(self.game_perf_summary)
        history_layout.addWidget(self.game_advice_label)
        detail_layout.addWidget(history_card)

        launch_card = QFrame()
        launch_card.setObjectName("glassPanel")
        launch_layout = QVBoxLayout(launch_card)
        launch_layout.setContentsMargins(14, 12, 14, 13)
        self._section_header(launch_layout, "LAUNCH CONFIGURATION", "Applied per-game · timestamped Steam backups")
        self.launch_editor = QPlainTextEdit()
        self.launch_editor.setPlaceholderText("Example: gamemoderun mangohud %command%")
        self.launch_editor.setMinimumHeight(72)
        launch_layout.addWidget(self.launch_editor)
        controls = QGridLayout()
        self.sharpen_check = QCheckBox("NVIDIA sharpening")
        self.sharpen_check.setChecked(False)
        self.sharpen_value = QSpinBox()
        self.sharpen_value.setRange(0, 100)
        self.sharpen_value.setValue(40)
        self.sharpen_value.setSuffix("%")
        self.mangohud_check = QCheckBox("MangoHud overlay")
        self.gamemode_check = QCheckBox("GameMode")
        self.ngx_check = QCheckBox("Proton NGX updater")
        controls.addWidget(self.sharpen_check, 0, 0)
        controls.addWidget(self.sharpen_value, 0, 1)
        controls.addWidget(self.mangohud_check, 1, 0)
        controls.addWidget(self.gamemode_check, 1, 1)
        controls.addWidget(self.ngx_check, 2, 0)
        launch_layout.addLayout(controls)
        self.record_perf_check = QCheckBox("Record FPS, lows, frametime and sensors")
        self.record_perf_check.setToolTip("Opt-in MangoHud CSV logging. Captures remain local and uploads are disabled.")
        self.record_perf_check.setEnabled(bool(shutil.which("mangohud")))
        launch_layout.addWidget(self.record_perf_check)
        form = QFormLayout()
        self.preset_combo = QComboBox()
        for label, value in [
            ("No DLSS preset override", ""),
            ("K · Quality / Balanced", "render_preset_k"),
            ("Latest recommended", "render_preset_latest"),
            ("M · experimental", "render_preset_m"),
            ("L · experimental", "render_preset_l"),
        ]:
            self.preset_combo.addItem(label, value)
        self.proton_combo = QComboBox()
        self.proton_combo.addItem("Steam default")
        form.addRow("DLSS render preset", self.preset_combo)
        form.addRow("Compatibility tool", self.proton_combo)
        launch_layout.addLayout(form)

        buttons = QGridLayout()
        self.generate_btn = QPushButton("Generate options")
        self.generate_btn.clicked.connect(self.generate_launch_options)
        self.copy_btn = QPushButton("Copy command")
        self.copy_btn.clicked.connect(self.copy_launch_options)
        self.save_profile_btn = QPushButton("Save local profile")
        self.save_profile_btn.clicked.connect(self.save_game_profile)
        self.apply_btn = QPushButton("Apply to Steam")
        self.apply_btn.setObjectName("primary")
        self.apply_btn.clicked.connect(self.apply_to_steam)
        buttons.addWidget(self.generate_btn, 0, 0)
        buttons.addWidget(self.copy_btn, 0, 1)
        buttons.addWidget(self.save_profile_btn, 1, 0)
        buttons.addWidget(self.apply_btn, 1, 1)
        launch_layout.addLayout(buttons)
        self.library_action_status = QLabel("Steam must be fully closed before applying. A timestamped backup is created first.")
        self.library_action_status.setObjectName("muted")
        self.library_action_status.setWordWrap(True)
        launch_layout.addWidget(self.library_action_status)
        detail_layout.addWidget(launch_card, 1)

        split.addWidget(details)
        split.setSizes([760, 590])
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        layout.addWidget(split, 1)
        self._set_game_detail_enabled(False)
        return page

    # ---------- Profiles ----------
    def _make_profiles(self):
        page, layout = self._scroll_page("Game profiles", "Keep known-good settings as reusable local presets. Nothing is written to Steam until you apply it.")
        banner = QFrame(); banner.setObjectName("softPanel"); bl = QHBoxLayout(banner); bl.setContentsMargins(16, 14, 16, 14)
        label = QLabel("PROFILE WORKFLOW\nSelect a game → tune settings → save a reusable preset → apply it when Steam is closed."); label.setWordWrap(True); bl.addWidget(label, 1)
        layout.addWidget(banner)
        row = QHBoxLayout(); self.profile_name = QLineEdit(); self.profile_name.setPlaceholderText("Name this profile…")
        save = QPushButton("Save from selected game"); save.setObjectName("primary"); save.clicked.connect(self.save_template_profile)
        row.addWidget(self.profile_name, 1); row.addWidget(save); layout.addLayout(row)
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.setHandleWidth(8)
        split.setMinimumHeight(390)
        self.profile_list = QListWidget()
        self.profile_list.setMinimumWidth(260)
        self.profile_list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.profile_list.currentItemChanged.connect(self.describe_template)
        split.addWidget(self.profile_list)
        right = QFrame()
        right.setObjectName("card")
        right.setMinimumWidth(330)
        r = QVBoxLayout(right)
        r.setContentsMargins(18, 16, 18, 16)
        r.setSpacing(12)
        self.profile_desc = QLabel("Choose a profile to inspect it.")
        self.profile_desc.setWordWrap(True)
        self.profile_desc.setMinimumHeight(70)
        self.profile_desc.setObjectName("muted")
        r.addWidget(self.profile_desc)
        load = QPushButton("Load into selected game")
        load.clicked.connect(self.load_selected_template_into_game)
        copy = QPushButton("Copy launch options")
        copy.clicked.connect(self.copy_selected_template)
        delete = QPushButton("Delete profile")
        delete.clicked.connect(self.delete_selected_template)
        r.addWidget(load)
        r.addWidget(copy)
        r.addWidget(delete)
        r.addStretch(1)
        split.addWidget(right)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 3)
        split.setSizes([420, 650])
        layout.addWidget(split, 1)
        self.refresh_profiles(); return page


    # ---------- Launch Options Composer ----------
    def _make_composer(self):
        page, layout = self._scroll_page(
            "Launch options composer",
            "Build a per-game launch command with visible, reversible options. Review the generated string before saving it to Steam."
        )
        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        eyebrow = QLabel("PER-GAME CONFIGURATION  /  PREVIEW BEFORE APPLY")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Compose your launch stack.")
        title.setObjectName("heroTitle")
        description = QLabel("The composer edits local settings first. Steam is only changed when you explicitly choose Apply.")
        description.setObjectName("heroSubtitle")
        description.setWordWrap(True)
        hero_layout.addWidget(eyebrow)
        hero_layout.addWidget(title)
        hero_layout.addWidget(description)
        layout.addWidget(hero)

        select_card, select_layout = self._card(layout)
        self._section_header(select_layout, "TARGET GAME", "Select an installed Steam title")
        self.composer_game_combo = QComboBox()
        self.composer_game_combo.currentIndexChanged.connect(self._composer_game_changed)
        select_layout.addWidget(self.composer_game_combo)

        options_card, options_layout = self._card(layout)
        self._section_header(options_layout, "LAUNCH FEATURES", "Enable only what you need")
        controls = QGridLayout()
        self.composer_sharpen_check = QCheckBox("NVIDIA driver sharpening")
        self.composer_sharpen_value = QSpinBox()
        self.composer_sharpen_value.setRange(0, 100)
        self.composer_sharpen_value.setValue(40)
        self.composer_sharpen_value.setSuffix("%")
        self.composer_ngx_check = QCheckBox("Proton NGX updater")
        self.composer_mangohud_check = QCheckBox("MangoHud overlay")
        self.composer_gamemode_check = QCheckBox("GameMode performance request")
        self.composer_record_check = QCheckBox("Record FPS and frametime locally")
        self.composer_preset_combo = QComboBox()
        for label, value in [
            ("No DLSS render-preset override", ""),
            ("K · Quality / Balanced", "render_preset_k"),
            ("Latest recommended", "render_preset_latest"),
            ("M · experimental", "render_preset_m"),
            ("L · experimental", "render_preset_l"),
        ]:
            self.composer_preset_combo.addItem(label, value)
        self.composer_proton_combo = QComboBox()
        self.composer_proton_combo.addItem("Steam default")
        controls.addWidget(self.composer_sharpen_check, 0, 0)
        controls.addWidget(self.composer_sharpen_value, 0, 1)
        controls.addWidget(self.composer_ngx_check, 1, 0)
        controls.addWidget(self.composer_gamemode_check, 1, 1)
        controls.addWidget(self.composer_mangohud_check, 2, 0)
        controls.addWidget(self.composer_record_check, 2, 1)
        controls.addWidget(QLabel("DLSS render preset"), 3, 0)
        controls.addWidget(self.composer_preset_combo, 3, 1)
        controls.addWidget(QLabel("Compatibility tool"), 4, 0)
        controls.addWidget(self.composer_proton_combo, 4, 1)
        options_layout.addLayout(controls)

        output_card, output_layout = self._card(layout)
        self._section_header(output_layout, "GENERATED STEAM LAUNCH OPTIONS", "Editable output · copied or applied only on request")
        self.composer_output = QPlainTextEdit()
        self.composer_output.setPlaceholderText("Choose a game, enable options, then generate your command…")
        self.composer_output.setMinimumHeight(145)
        output_layout.addWidget(self.composer_output)
        self.composer_status = QLabel("Select options, generate a command, then review before saving or applying.")
        self.composer_status.setObjectName("muted")
        output_layout.addWidget(self.composer_status)
        actions = QGridLayout()
        generate = QPushButton("Generate command")
        generate.setObjectName("primary")
        generate.clicked.connect(self.generate_composer_options)
        copy = QPushButton("Copy command")
        copy.clicked.connect(self.copy_composer_options)
        save = QPushButton("Save local profile")
        save.clicked.connect(self.save_composer_options)
        apply = QPushButton("Apply to Steam")
        apply.setObjectName("primary")
        apply.clicked.connect(self.apply_composer_options)
        actions.addWidget(generate, 0, 0)
        actions.addWidget(copy, 0, 1)
        actions.addWidget(save, 1, 0)
        actions.addWidget(apply, 1, 1)
        output_layout.addLayout(actions)
        note = QLabel("Applying requires Steam to be fully closed and creates timestamped backups. MangoHud FPS capture requires MangoHud to be injected into the game at launch.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        output_layout.addWidget(note)
        return page

    # ---------- Game Logo Studio ----------
    def _make_logo_studio(self):
        page, layout = self._scroll_page(
            "Game logo studio",
            "Build custom, scalable wordmarks for your Steam library. Logo creation is local and works without an AI key or network service."
        )
        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        eyebrow = QLabel("GAME IDENTITY  /  OFFLINE SVG CREATOR")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Give every game its own identity.")
        title.setObjectName("heroTitle")
        desc = QLabel("Generate editable SVG logos, assign them to individual games, and export transparent PNG artwork.")
        desc.setObjectName("heroSubtitle")
        desc.setWordWrap(True)
        hero_layout.addWidget(eyebrow)
        hero_layout.addWidget(title)
        hero_layout.addWidget(desc)
        layout.addWidget(hero)

        editor_card, editor_layout = self._card(layout)
        self._section_header(editor_layout, "LOGO DESIGN CONTROLS", "Preview before assigning")
        self.logo_game_combo = QComboBox()
        self.logo_game_combo.currentIndexChanged.connect(self._logo_game_changed)
        editor_layout.addWidget(QLabel("Game"))
        editor_layout.addWidget(self.logo_game_combo)
        self.logo_name_input = QLineEdit()
        self.logo_name_input.setPlaceholderText("Game title / wordmark…")
        editor_layout.addWidget(QLabel("Logo text"))
        editor_layout.addWidget(self.logo_name_input)
        self.logo_subtitle_input = QLineEdit()
        self.logo_subtitle_input.setPlaceholderText("Optional subtitle (e.g. WORLD CHAMPIONSHIP)")
        editor_layout.addWidget(QLabel("Subtitle"))
        editor_layout.addWidget(self.logo_subtitle_input)
        row = QHBoxLayout()
        self.logo_style_combo = QComboBox()
        self.logo_style_combo.addItems(list(game_logos.STYLES))
        self.logo_palette_combo = QComboBox()
        self.logo_palette_combo.addItems(list(game_logos.PALETTES))
        self.logo_emblem_combo = QComboBox()
        self.logo_emblem_combo.addItems(list(game_logos.EMBLEMS))
        for label, combo in (("Style", self.logo_style_combo), ("Palette", self.logo_palette_combo), ("Emblem", self.logo_emblem_combo)):
            field = QVBoxLayout()
            caption = QLabel(label)
            caption.setObjectName("muted")
            field.addWidget(caption)
            field.addWidget(combo)
            row.addLayout(field, 1)
        editor_layout.addLayout(row)

        preview_card, preview_layout = self._card(layout)
        self._section_header(preview_layout, "LIVE PREVIEW", "Original vector artwork · transparent export")
        self.logo_preview = QLabel("Choose a game and generate a logo preview.")
        self.logo_preview.setAlignment(Qt.AlignCenter)
        self.logo_preview.setMinimumHeight(230)
        self.logo_preview.setObjectName("logoPreview")
        self.logo_preview.setStyleSheet("background:rgba(5,12,25,150);border:1px dashed rgba(119,157,220,120);border-radius:14px;padding:14px;color:#899bb7")
        preview_layout.addWidget(self.logo_preview)
        self.logo_status = QLabel("Logos are saved per Steam AppID under the Cockpit's local data directory.")
        self.logo_status.setObjectName("muted")
        self.logo_status.setWordWrap(True)
        preview_layout.addWidget(self.logo_status)
        actions = QGridLayout()
        preview_btn = QPushButton("Generate preview")
        preview_btn.setObjectName("primary")
        preview_btn.clicked.connect(self.generate_logo_preview)
        save_btn = QPushButton("Save to game")
        save_btn.clicked.connect(self.save_game_logo)
        import_btn = QPushButton("Import SVG")
        import_btn.clicked.connect(self.import_game_logo)
        export_svg_btn = QPushButton("Export SVG")
        export_svg_btn.clicked.connect(self.export_game_logo_svg)
        export_png_btn = QPushButton("Export PNG")
        export_png_btn.clicked.connect(self.export_game_logo_png)
        actions.addWidget(preview_btn, 0, 0)
        actions.addWidget(save_btn, 0, 1)
        actions.addWidget(import_btn, 1, 0)
        actions.addWidget(export_svg_btn, 1, 1)
        actions.addWidget(export_png_btn, 2, 0, 1, 2)
        preview_layout.addLayout(actions)
        return page

    # ---------- Game Sessions ----------
    def _make_sessions(self):
        page, layout = self._scroll_page(
            "Game sessions",
            "Automatic playtime tracking for installed Steam games. Metrics are linked to a session only when a matching game process is detected."
        )
        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        eyebrow = QLabel("SESSION INTELLIGENCE  /  LOCAL ONLY")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Every session, accounted for.")
        title.setObjectName("heroTitle")
        desc = QLabel("The monitor ignores the Steam client itself. It waits for a process that matches an installed game's AppID or install path.")
        desc.setObjectName("heroSubtitle")
        desc.setWordWrap(True)
        hero_layout.addWidget(eyebrow)
        hero_layout.addWidget(title)
        hero_layout.addWidget(desc)
        layout.addWidget(hero)

        active_card, active_layout = self._card(layout)
        self._section_header(active_layout, "LIVE SESSION", "5-second process scan")
        self.session_active_title = QLabel("No compatible game detected")
        self.session_active_title.setObjectName("metricValue")
        self.session_active_detail = QLabel("Open an installed Steam game to start local playtime tracking.")
        self.session_active_detail.setObjectName("muted")
        self.session_active_detail.setWordWrap(True)
        active_layout.addWidget(self.session_active_title)
        active_layout.addWidget(self.session_active_detail)
        self.session_capture_detail = QLabel("FPS / frametime: waiting for a MangoHud-enabled session.")
        self.session_capture_detail.setObjectName("muted")
        active_layout.addWidget(self.session_capture_detail)

        history_card, history_layout = self._card(layout)
        self._section_header(history_layout, "PLAYTIME HISTORY", "FPS and sensor metrics are left blank when no MangoHud CSV exists")
        self.session_table = QTableWidget(0, 15)
        self.session_table.setHorizontalHeaderLabels([
            "GAME", "STARTED", "PLAY TIME", "AVG FPS", "1% LOW", "0.1% LOW",
            "AVG FRAME", "P99 FRAME", "GPU LOAD", "CPU LOAD", "GPU TEMP",
            "CPU TEMP", "GPU POWER", "PEAK VRAM", "CAPTURE",
        ])
        self.session_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.session_table.horizontalHeader().setSectionResizeMode(14, QHeaderView.Stretch)
        for column in range(1, 14):
            self.session_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)
        self.session_table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.session_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.session_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.session_table.verticalHeader().setVisible(False)
        self.session_table.setMinimumHeight(320)
        self.session_table.itemDoubleClicked.connect(self.show_session_details)
        history_layout.addWidget(self.session_table)
        actions = QHBoxLayout()
        refresh = QPushButton("Refresh history")
        refresh.clicked.connect(self.refresh_session_history)
        details = QPushButton("View selected details")
        details.clicked.connect(self.show_session_details)
        folder = QPushButton("Open session data folder")
        folder.clicked.connect(lambda: self.open_local_folder(game_sessions.database_path().parent))
        actions.addWidget(refresh)
        actions.addWidget(details)
        actions.addWidget(folder)
        actions.addStretch(1)
        history_layout.addLayout(actions)
        note = QLabel("Session time is tracked automatically. FPS, 1% lows, frametime, GPU / CPU load, temperatures, VRAM and RAM come only from compatible MangoHud CSV logs. The Cockpit never estimates missing metrics or uploads captures.")
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.refresh_session_history()
        return page

    # ---------- Optimization center and power profiles ----------
    def _make_hardware_profiles(self):
        page, layout = self._scroll_page(
            "Optimization center",
            "Apply measured, reversible gaming improvements without piles of duplicate controls or risky system tweaks."
        )
        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        copy = QVBoxLayout()
        eyebrow = QLabel("TUNING  /  SAFE BY DEFAULT")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Make changes with evidence.")
        title.setObjectName("heroTitle")
        desc = QLabel("Recommendations use recorded game sessions. Power-profile changes are reversible; per-game launch changes keep Steam backups.")
        desc.setObjectName("heroSubtitle")
        desc.setWordWrap(True)
        copy.addWidget(eyebrow)
        copy.addWidget(title)
        copy.addWidget(desc)
        hero_layout.addLayout(copy, 1)
        layout.addWidget(hero)

        recommendation = QFrame()
        recommendation.setObjectName("glassPanel")
        recommendation_layout = QVBoxLayout(recommendation)
        recommendation_layout.setContentsMargins(18, 15, 18, 15)
        self._section_header(recommendation_layout, "RECOMMENDED ACTION", "Based on your selected game's latest capture")
        self.optimization_title = QLabel("Select a game from your library")
        self.optimization_title.setObjectName("sectionTitle")
        self.optimization_detail = QLabel(
            "The Cockpit will only recommend an action when the hardware and recorded measurements support it."
        )
        self.optimization_detail.setObjectName("muted")
        self.optimization_detail.setWordWrap(True)
        recommendation_layout.addWidget(self.optimization_title)
        recommendation_layout.addWidget(self.optimization_detail)
        self.optimization_apply_btn = QPushButton("Apply recommendation to selected game")
        self.optimization_apply_btn.setObjectName("primary")
        self.optimization_apply_btn.clicked.connect(self.apply_gamemode_recommendation)
        self.optimization_apply_btn.setEnabled(False)
        recommendation_layout.addWidget(self.optimization_apply_btn, 0, Qt.AlignLeft)
        layout.addWidget(recommendation)

        status_card, status_layout = self._card(layout)
        self._section_header(status_layout, "POWER PROFILE", "Uses only profiles available on this hardware")
        self.hardware_current_label = QLabel("Detecting power profiles…")
        self.hardware_current_label.setObjectName("metricValue")
        self.hardware_detail_label = QLabel("Power Profiles Daemon is optional.")
        self.hardware_detail_label.setObjectName("muted")
        self.hardware_detail_label.setWordWrap(True)
        status_layout.addWidget(self.hardware_current_label)
        status_layout.addWidget(self.hardware_detail_label)

        config_card, config_layout = self._card(layout)
        self._section_header(config_layout, "GAMING AND QUIET PRESETS", "Configure once; apply here")
        profiles = hardware_profiles.inspect()
        available = profiles.get("available", [])
        choices = available or list(hardware_profiles.PROFILE_NAMES)
        recommended = hardware_profiles.recommended_targets(choices)
        self.hardware_gaming_combo = QComboBox()
        self.hardware_quiet_combo = QComboBox()
        self.hardware_gaming_combo.addItems(choices)
        self.hardware_quiet_combo.addItems(choices)
        self.hardware_gaming_combo.setCurrentText(self.preferences.get("gaming_power_profile", recommended["gaming"]))
        self.hardware_quiet_combo.setCurrentText(self.preferences.get("quiet_power_profile", recommended["quiet"]))
        form = QFormLayout()
        form.addRow("Gaming behavior", self.hardware_gaming_combo)
        form.addRow("Quiet / desktop use", self.hardware_quiet_combo)
        config_layout.addLayout(form)
        self.hardware_gaming_combo.currentTextChanged.connect(self.save_hardware_preferences)
        self.hardware_quiet_combo.currentTextChanged.connect(self.save_hardware_preferences)
        actions = QHBoxLayout()
        gaming = QPushButton("Apply Gaming")
        gaming.setObjectName("primary")
        gaming.clicked.connect(lambda: self.apply_hardware_profile("gaming"))
        quiet = QPushButton("Apply Quiet")
        quiet.clicked.connect(lambda: self.apply_hardware_profile("quiet"))
        restore = QPushButton("Restore previous")
        restore.clicked.connect(self.restore_hardware_profile)
        actions.addWidget(gaming)
        actions.addWidget(quiet)
        actions.addWidget(restore)
        config_layout.addLayout(actions)
        self.hardware_auto_game_check = QCheckBox("Switch to Gaming while a detected game is running")
        self.hardware_auto_game_check.setChecked(bool(self.preferences.get("auto_power_on_game", False)))
        self.hardware_auto_game_check.toggled.connect(self.save_hardware_preferences)
        config_layout.addWidget(self.hardware_auto_game_check)
        self.hardware_action_status = QLabel("Automatic switching is off by default. Manual changes can be restored.")
        self.hardware_action_status.setObjectName("muted")
        self.hardware_action_status.setWordWrap(True)
        config_layout.addWidget(self.hardware_action_status)
        note = QLabel(
            "The Cockpit uses power-profiles-daemon only. It does not overclock, change voltage, edit fan curves, "
            "or alter kernel parameters. Restore will not overwrite a manual change made elsewhere."
        )
        note.setObjectName("muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.refresh_hardware_status()
        self.refresh_optimizations()
        return page

    # ---------- GPU Drivers ----------
    def _make_driver_page(self):
        page, layout = self._scroll_page(
            "GPU driver center",
            "Detect NVIDIA and AMD graphics devices, inspect their bound kernel drivers, and check package updates without installing anything automatically."
        )
        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        eyebrow = QLabel("GRAPHICS STACK  /  CHECK BEFORE YOU UPDATE")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Know what is driving your display.")
        title.setObjectName("heroTitle")
        desc = QLabel("Checks installed graphics packages against the current Arch / CachyOS repositories. Driver updates are never applied in the background.")
        desc.setObjectName("heroSubtitle")
        desc.setWordWrap(True)
        hero_layout.addWidget(eyebrow)
        hero_layout.addWidget(title)
        hero_layout.addWidget(desc)
        layout.addWidget(hero)

        status_card, status_layout = self._card(layout)
        self._section_header(status_layout, "DETECTED GRAPHICS DEVICES", "PCI / kernel driver identification")
        self.driver_status_label = QLabel("Press Check drivers to scan NVIDIA / AMD packages.")
        self.driver_status_label.setObjectName("muted")
        self.driver_status_label.setWordWrap(True)
        status_layout.addWidget(self.driver_status_label)
        self.driver_table = QTableWidget(0, 5)
        self.driver_table.setHorizontalHeaderLabels(["GPU", "PCI ID", "KERNEL DRIVER", "PACKAGE STATUS", "PENDING PACKAGES"])
        self.driver_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.driver_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        for column in range(1, 4):
            self.driver_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)
        self.driver_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.driver_table.verticalHeader().setVisible(False)
        self.driver_table.setMinimumHeight(160)
        status_layout.addWidget(self.driver_table)
        actions = QHBoxLayout()
        self.driver_check_btn = QPushButton("Check drivers now")
        self.driver_check_btn.setObjectName("primary")
        self.driver_check_btn.clicked.connect(self.start_driver_scan)
        self.driver_update_btn = QPushButton("Open full system update")
        self.driver_update_btn.clicked.connect(self.open_driver_update_terminal)
        self.driver_update_btn.setEnabled(False)
        actions.addWidget(self.driver_check_btn)
        actions.addWidget(self.driver_update_btn)
        actions.addStretch(1)
        status_layout.addLayout(actions)
        self.driver_checked_label = QLabel("Fresh checks use checkupdates when pacman-contrib is installed.")
        self.driver_checked_label.setObjectName("muted")
        self.driver_checked_label.setWordWrap(True)
        status_layout.addWidget(self.driver_checked_label)
        self.driver_auto_check = QCheckBox("Automatically check at startup and every 6 hours")
        self.driver_auto_check.setChecked(bool(self.preferences.get("auto_driver_checks", True)))
        self.driver_auto_check.toggled.connect(self.set_auto_driver_checks)
        status_layout.addWidget(self.driver_auto_check)

        help_card, help_layout = self._card(layout)
        self._section_header(help_layout, "UPDATE SAFETY")
        help_text = QLabel(
            "A green check means a fresh check found no pending updates for the detected vendor's installed graphics packages. "
            "A warning means package ownership or update freshness could not be confirmed. "
            "The checker does not use partial upgrades; when updates are found, the action opens a visible terminal for a full system upgrade."
        )
        help_text.setObjectName("muted")
        help_text.setWordWrap(True)
        help_layout.addWidget(help_text)
        install_hint = QLabel("For fresh isolated checks install pacman-contrib: sudo pacman -S --needed pacman-contrib")
        install_hint.setObjectName("muted")
        install_hint.setWordWrap(True)
        help_layout.addWidget(install_hint)
        return page

    # ---------- Gaming tools ----------
    def _make_tools(self):
        page, layout = self._scroll_page("Gaming tools", "Find what is installed, install missing utilities, and launch tools from one place.")
        hero = QFrame(); hero.setObjectName("hero"); hl = QHBoxLayout(hero); hl.setContentsMargins(20, 16, 20, 16)
        txt = QVBoxLayout(); eye = QLabel("YOUR LINUX GAMING STACK"); eye.setObjectName("eyebrow"); title = QLabel("Build your perfect setup."); title.setObjectName("heroTitle")
        desc = QLabel("Install actions open a visible terminal so you can review and approve every package operation."); desc.setObjectName("heroSubtitle"); desc.setWordWrap(True)
        txt.addWidget(eye); txt.addWidget(title); txt.addWidget(desc); hl.addLayout(txt, 1)
        refresh = QPushButton("↻  Rescan tools"); refresh.setObjectName("primary"); refresh.clicked.connect(self.refresh_tools); hl.addWidget(refresh); layout.addWidget(hero)
        filter_row = QHBoxLayout(); self.tool_search = QLineEdit(); self.tool_search.setPlaceholderText("Search tools…"); self.tool_search.textChanged.connect(self.filter_tool_cards)
        self.tool_category = QComboBox(); self.tool_category.addItems(tool_catalog.CATEGORIES); self.tool_category.currentTextChanged.connect(self.filter_tool_cards)
        filter_row.addWidget(self.tool_search, 1); filter_row.addWidget(self.tool_category); layout.addLayout(filter_row)
        summary = QHBoxLayout()
        self.tools_count = QLabel("Checking tools…"); self.tools_count.setObjectName("sectionTitle")
        self.tools_source = QLabel("Sources: pacman repositories · Shelly AUR"); self.tools_source.setObjectName("muted")
        summary.addWidget(self.tools_count); summary.addStretch(1); summary.addWidget(self.tools_source); layout.addLayout(summary)
        self.tools_grid_host = QWidget(); self.tools_grid = QGridLayout(self.tools_grid_host); self.tools_grid.setContentsMargins(0, 0, 0, 0); self.tools_grid.setSpacing(13)
        for tool in system_tools.curated_tools():
            card, labels = self._make_tool_card(tool)
            self.tool_cards[tool["id"]] = {"widget": card, **labels, "tool": tool}
        for index, entry in enumerate(self.tool_cards.values()):
            self.tools_grid.addWidget(entry["widget"], index // 2, index % 2)
        layout.addWidget(self.tools_grid_host)
        foot = QLabel("Safety: the Cockpit never runs package installs invisibly. Repository installs use sudo pacman; AUR installs use Shelly. Review build prompts, especially for AUR packages. vkBasalt is marked with a compatibility warning because it previously crashed AION 2 on this system.")
        foot.setObjectName("muted"); foot.setWordWrap(True); layout.addWidget(foot)
        return page

    def _make_tool_card(self, tool: dict):
        card = QFrame(); card.setObjectName("toolCard"); card.setProperty("warning", bool(tool.get("warning")))
        cl = QVBoxLayout(card); cl.setContentsMargins(16, 14, 16, 14); cl.setSpacing(9)
        head = QHBoxLayout(); icon = QLabel(self._tool_glyph(tool["category"])); icon.setFixedSize(38, 38); icon.setAlignment(Qt.AlignCenter)
        icon.setStyleSheet(f"background:{tool['accent']}22;border:1px solid {tool['accent']}77;border-radius:12px;color:{tool['accent']};font-size:18px;font-weight:900")
        name_box = QVBoxLayout(); name = QLabel(tool["name"]); name.setStyleSheet("font-size:14px;font-weight:900;color:#f4f7ff")
        tag = QLabel(f"{tool['tag']}  ·  {tool['kind'].upper()}"); tag.setStyleSheet(f"color:{tool['accent']};font-size:9px;font-weight:900;letter-spacing:1px")
        name_box.addWidget(name); name_box.addWidget(tag); head.addWidget(icon); head.addLayout(name_box, 1)
        status = QLabel("Checking…"); status.setAlignment(Qt.AlignRight | Qt.AlignVCenter); status.setStyleSheet("color:#8295b2;font-size:10px;font-weight:900")
        head.addWidget(status); cl.addLayout(head)
        summary = QLabel(tool["summary"]); summary.setWordWrap(True); summary.setStyleSheet("color:#d0dbec;font-weight:650")
        detail = QLabel(tool["detail"]); detail.setWordWrap(True); detail.setStyleSheet("color:#8295b2;font-size:11px")
        cl.addWidget(summary); cl.addWidget(detail)
        if tool.get("warning"):
            warning = QLabel("⚠  CAUTION  ·  NOT RECOMMENDED FOR AION 2"); warning.setStyleSheet("color:#ffbd8b;background:#3b2822;border-radius:7px;padding:7px;font-size:9px;font-weight:900")
            cl.addWidget(warning)
        actions = QHBoxLayout(); actions.addStretch(1)
        optional = QPushButton("Add 32-bit support")
        optional.setObjectName("ghost")
        optional.clicked.connect(lambda checked=False, key=tool["id"]: self.install_optional_tool_support(key))
        optional.setVisible(bool(tool.get("optional_packages")))
        action = QPushButton("Checking…"); action.setObjectName("primary"); action.clicked.connect(lambda checked=False, key=tool["id"]: self.tool_action(key))
        actions.addWidget(optional); actions.addWidget(action); cl.addLayout(actions)
        return card, {"status": status, "action": action, "optional": optional, "name": name, "summary": summary}

    @staticmethod
    def _tool_glyph(category: str) -> str:
        return {"Performance": "↗", "Monitoring": "◉", "Compatibility": "⇄", "Launchers": "▣", "Capture": "●", "Advanced": "⚡", "System": "⌘"}.get(category, "◈")

    def _make_performance(self):
        page, layout = self._scroll_page(
            "Performance",
            "Live system pulse, per-game history and real MangoHud frametime samples in one workspace."
        )
        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 17, 22, 17)
        hero_text = QVBoxLayout()
        eyebrow = QLabel("PERFORMANCE LAB  /  LOCAL SESSION DATA")
        eyebrow.setObjectName("eyebrow")
        headline = QLabel("Measure what matters.")
        headline.setObjectName("heroTitle")
        sub = QLabel("Compare real captures. Missing telemetry stays blank; no FPS values are guessed.")
        sub.setObjectName("heroSubtitle")
        sub.setWordWrap(True)
        hero_text.addWidget(eyebrow)
        hero_text.addWidget(headline)
        hero_text.addWidget(sub)
        hero_layout.addLayout(hero_text, 1)
        refresh = QPushButton("Refresh history")
        refresh.setObjectName("primary")
        refresh.clicked.connect(self.refresh_session_history)
        hero_layout.addWidget(refresh)
        layout.addWidget(hero)

        metrics = QGridLayout()
        metrics.setSpacing(12)
        self.perf_cpu = MetricCard("CPU LOAD", "—", "Current overall utilization", "#55d9c5")
        self.perf_gpu = MetricCard("GPU LOAD", "—", "Current graphics utilization", "#829cff")
        self.perf_temp = MetricCard("GPU TEMPERATURE", "—", "Current core temperature", "#ffa36f")
        self.perf_power = MetricCard("GPU POWER", "—", "Current board power", "#c09cff")
        for index, card in enumerate((self.perf_cpu, self.perf_gpu, self.perf_temp, self.perf_power)):
            metrics.addWidget(card, 0, index)
        layout.addLayout(metrics)

        charts = QHBoxLayout()
        charts.setSpacing(13)
        cpu_box = QFrame()
        cpu_box.setObjectName("card")
        cpu_layout = QVBoxLayout(cpu_box)
        cpu_layout.setContentsMargins(17, 14, 17, 14)
        self._section_header(cpu_layout, "CPU utilization", "Recent live samples")
        self.cpu_spark_perf = Sparkline("#55d9c5")
        cpu_layout.addWidget(self.cpu_spark_perf)
        gpu_box = QFrame()
        gpu_box.setObjectName("card")
        gpu_layout = QVBoxLayout(gpu_box)
        gpu_layout.setContentsMargins(17, 14, 17, 14)
        self._section_header(gpu_layout, "GPU utilization", "Recent live samples")
        self.gpu_spark_perf = Sparkline("#829cff")
        gpu_layout.addWidget(self.gpu_spark_perf)
        charts.addWidget(cpu_box)
        charts.addWidget(gpu_box)
        layout.addLayout(charts)

        history = QFrame()
        history.setObjectName("card")
        history_layout = QVBoxLayout(history)
        history_layout.setContentsMargins(17, 15, 17, 15)
        self._section_header(history_layout, "GAME SESSION HISTORY", "Select a row to inspect its frame pacing")
        self.performance_info = QLabel(
            "Sessions are detected automatically. FPS and frametime appear only for games launched with MangoHud logging enabled."
        )
        self.performance_info.setObjectName("muted")
        self.performance_info.setWordWrap(True)
        history_layout.addWidget(self.performance_info)
        self.session_table = QTableWidget(0, 8)
        self.session_table.setHorizontalHeaderLabels([
            "GAME", "STARTED", "PLAY TIME", "AVG FPS", "1% LOW", "AVG FRAME", "GPU TEMP", "CAPTURE"
        ])
        self.session_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.session_table.horizontalHeader().setSectionResizeMode(7, QHeaderView.Stretch)
        for column in range(1, 7):
            self.session_table.horizontalHeader().setSectionResizeMode(column, QHeaderView.ResizeToContents)
        self.session_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.session_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.session_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.session_table.verticalHeader().setVisible(False)
        self.session_table.setMinimumHeight(230)
        self.session_table.itemSelectionChanged.connect(self.update_selected_session_graph)
        self.session_table.itemDoubleClicked.connect(self.show_session_details)
        history_layout.addWidget(self.session_table)

        graph_card = QFrame()
        graph_card.setObjectName("glassPanel")
        graph_layout = QVBoxLayout(graph_card)
        graph_layout.setContentsMargins(17, 14, 17, 14)
        self.frametime_title = QLabel("Frame pacing analysis")
        self.frametime_title.setObjectName("sectionTitle")
        self.frametime_summary = QLabel("Choose a session with a recorded MangoHud CSV.")
        self.frametime_summary.setObjectName("muted")
        self.frametime_summary.setWordWrap(True)
        graph_layout.addWidget(self.frametime_title)
        graph_layout.addWidget(self.frametime_summary)
        self.frametime_graph = FrametimeGraph()
        graph_layout.addWidget(self.frametime_graph)
        graph_actions = QHBoxLayout()
        detail_btn = QPushButton("Full session details")
        detail_btn.clicked.connect(self.show_session_details)
        folder_btn = QPushButton("Open raw captures")
        folder_btn.clicked.connect(lambda: self.open_local_folder(performance.data_root() / "mangohud-logs"))
        graph_actions.addWidget(detail_btn)
        graph_actions.addWidget(folder_btn)
        graph_actions.addStretch(1)
        graph_layout.addLayout(graph_actions)
        history_layout.addWidget(graph_card)
        layout.addWidget(history)
        self.refresh_session_history()
        self.refresh_diagnostics()
        return page

    def _make_health(self):
        page, layout = self._scroll_page(
            "System & security",
            "Package-file integrity, GPU driver status and on-demand malware scanning. All scans run visibly and do not modify or delete files."
        )
        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 18, 22, 18)
        copy = QVBoxLayout()
        eyebrow = QLabel("SYSTEM HEALTH  /  SECURITY")
        eyebrow.setObjectName("eyebrow")
        title = QLabel("Check your system with confidence.")
        title.setObjectName("heroTitle")
        desc = QLabel("Three focused checks. Review the results before choosing any repair or package operation.")
        desc.setObjectName("heroSubtitle")
        desc.setWordWrap(True)
        copy.addWidget(eyebrow)
        copy.addWidget(title)
        copy.addWidget(desc)
        hero_layout.addLayout(copy, 1)
        layout.addWidget(hero)

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.setMovable(False)
        self.system_tabs = tabs

        integrity_tab = QWidget()
        integrity_layout = QVBoxLayout(integrity_tab)
        integrity_layout.setContentsMargins(10, 13, 10, 10)
        summary_grid = QGridLayout()
        summary_grid.setSpacing(10)
        self.integrity_status = MetricCard("PACKAGE FILES", "Not scanned", "Gaming packages or full system", "#8b9cff")
        self.journal_status = MetricCard("BOOT ERRORS", "Not scanned", "Recent journal errors", "#f1b36f")
        self.storage_status = MetricCard("ROOT STORAGE", "Not scanned", "Filesystem capacity", "#62d9bd")
        for index, card in enumerate((self.integrity_status, self.journal_status, self.storage_status)):
            summary_grid.addWidget(card, 0, index)
        integrity_layout.addLayout(summary_grid)

        scan_card = QFrame()
        scan_card.setObjectName("card")
        scan_layout = QVBoxLayout(scan_card)
        scan_layout.setContentsMargins(16, 14, 16, 14)
        self._section_header(scan_layout, "PACKAGE FILE INTEGRITY", "pacman -Qkk · read-only verification")
        scan_desc = QLabel(
            "Checks installed package files for missing files and detectable metadata / checksum mismatches. "
            "This is not a filesystem repair tool and it does not modify files."
        )
        scan_desc.setObjectName("muted")
        scan_desc.setWordWrap(True)
        scan_layout.addWidget(scan_desc)
        scan_controls = QHBoxLayout()
        self.full_system_check = QCheckBox("Check all installed packages (slower)")
        self.full_system_check.setChecked(False)
        scan_controls.addWidget(self.full_system_check)
        scan_controls.addStretch(1)
        self.health_scan_btn = QPushButton("Run integrity scan")
        self.health_scan_btn.setObjectName("primary")
        self.health_scan_btn.clicked.connect(self.run_health_scan)
        scan_controls.addWidget(self.health_scan_btn)
        scan_layout.addLayout(scan_controls)
        self.integrity_text = QPlainTextEdit()
        self.integrity_text.setReadOnly(True)
        self.integrity_text.setMinimumHeight(150)
        self.integrity_text.setPlaceholderText("Run a scan to inspect package-managed files.")
        scan_layout.addWidget(self.integrity_text)
        self.repair_box = QFrame()
        self.repair_box.setObjectName("softPanel")
        repair_layout = QVBoxLayout(self.repair_box)
        repair_layout.setContentsMargins(12, 10, 12, 10)
        repair_layout.addWidget(QLabel("REINSTALL PACKAGES WITH REPORTED FILE WARNINGS"))
        self.repair_checks_host = QWidget()
        self.repair_checks = QVBoxLayout(self.repair_checks_host)
        repair_layout.addWidget(self.repair_checks_host)
        self.repair_btn = QPushButton("Review package reinstall")
        self.repair_btn.setObjectName("primary")
        self.repair_btn.clicked.connect(self.repair_selected_packages)
        self.repair_btn.setEnabled(False)
        repair_layout.addWidget(self.repair_btn)
        scan_layout.addWidget(self.repair_box)
        integrity_layout.addWidget(scan_card)

        diagnostics = QFrame()
        diagnostics.setObjectName("card")
        diagnostics_layout = QVBoxLayout(diagnostics)
        diagnostics_layout.setContentsMargins(16, 13, 16, 13)
        self._section_header(diagnostics_layout, "SYSTEM REPORT", "Kernel · package database · journal · filesystem capacity")
        self.system_scan_text = QPlainTextEdit()
        self.system_scan_text.setReadOnly(True)
        self.system_scan_text.setMinimumHeight(125)
        diagnostics_layout.addWidget(self.system_scan_text)
        integrity_layout.addWidget(diagnostics)
        integrity_layout.addStretch(1)
        tabs.addTab(integrity_tab, "Integrity")

        # Reuse the dedicated driver UI inside this consolidated System page.
        tabs.addTab(self._make_driver_page(), "GPU drivers")

        clamav_tab = QWidget()
        clamav_layout = QVBoxLayout(clamav_tab)
        clamav_layout.setContentsMargins(10, 13, 10, 10)
        clam_card = QFrame()
        clam_card.setObjectName("card")
        clam_card_layout = QVBoxLayout(clam_card)
        clam_card_layout.setContentsMargins(16, 14, 16, 14)
        self._section_header(clam_card_layout, "CLAMAV MALWARE SCAN", "Optional · user-selected folder · read-only")
        clam_intro = QLabel(
            "ClamAV is optional. The Cockpit will offer to install it when you request a scan. "
            "Scans run in the background with live output; infected files are reported but never removed or quarantined."
        )
        clam_intro.setObjectName("muted")
        clam_intro.setWordWrap(True)
        clam_card_layout.addWidget(clam_intro)

        target_row = QHBoxLayout()
        self.clamav_path_input = QLineEdit(self.preferences.get("clamav_scan_path", ""))
        self.clamav_path_input.setPlaceholderText("Choose a folder to scan…")
        self.clamav_path_input.textChanged.connect(self.save_clamav_path)
        browse = QPushButton("Browse")
        browse.clicked.connect(self.choose_clamav_folder)
        target_row.addWidget(self.clamav_path_input, 1)
        target_row.addWidget(browse)
        clam_card_layout.addLayout(target_row)

        self.clamav_status = QLabel("Checking ClamAV installation and virus definitions…")
        self.clamav_status.setObjectName("sectionTitle")
        self.clamav_status.setWordWrap(True)
        clam_card_layout.addWidget(self.clamav_status)
        self.clamav_progress = QProgressBar()
        self.clamav_progress.setRange(0, 100)
        self.clamav_progress.setValue(0)
        self.clamav_progress.setVisible(False)
        clam_card_layout.addWidget(self.clamav_progress)

        clam_actions = QHBoxLayout()
        self.clamav_scan_btn = QPushButton("Scan selected folder")
        self.clamav_scan_btn.setObjectName("primary")
        self.clamav_scan_btn.clicked.connect(self.start_clamav_scan)
        self.clamav_update_btn = QPushButton("Update virus definitions")
        self.clamav_update_btn.clicked.connect(self.update_clamav_definitions)
        clam_actions.addWidget(self.clamav_scan_btn)
        clam_actions.addWidget(self.clamav_update_btn)
        clam_actions.addStretch(1)
        clam_card_layout.addLayout(clam_actions)

        self.clamav_log = QPlainTextEdit()
        self.clamav_log.setReadOnly(True)
        self.clamav_log.setMaximumBlockCount(2500)
        self.clamav_log.setMinimumHeight(250)
        self.clamav_log.setPlaceholderText("Live scan output appears here.")
        clam_card_layout.addWidget(self.clamav_log)
        clamav_layout.addWidget(clam_card)
        clamav_layout.addStretch(1)
        tabs.addTab(clamav_tab, "ClamAV")
        layout.addWidget(tabs, 1)
        self.refresh_clamav_status()
        self.refresh_optimizations()
        return page

    def _make_settings(self):
        page, layout = self._scroll_page("Settings & safety", "Local preferences, locations and the actions the Cockpit is allowed to take.")
        identity = QFrame(); identity.setObjectName("card"); il = QVBoxLayout(identity); il.setContentsMargins(18, 16, 18, 16)
        self._section_header(il, "Appearance · frosted glass themes")
        theme_row = QHBoxLayout(); theme_label = QLabel("Cockpit theme"); self.theme_combo = QComboBox(); self.theme_combo.addItems(["Midnight Glass", "Aurora", "Violet Haze", "Ember", "Arctic", "Cyberpunk", "Emerald Pulse", "Crimson Core", "Obsidian"]); self.theme_combo.setCurrentText(self.preferences.get("theme", "Midnight Glass")); self.theme_combo.currentTextChanged.connect(self.apply_theme); theme_row.addWidget(theme_label); theme_row.addWidget(self.theme_combo); theme_row.addStretch(1); il.addLayout(theme_row)
        self.theme_status = QLabel("Theme preferences are stored locally."); self.theme_status.setObjectName("muted"); il.addWidget(self.theme_status)
        self._section_header(il, "Plugin modules · API v1")
        plugin_status = QLabel(f"{len(self.loaded_plugins)} plugin(s) loaded · {len(self.plugin_errors)} error(s) · {plugin_manager.plugin_directory()}")
        plugin_status.setObjectName("muted"); plugin_status.setWordWrap(True); il.addWidget(plugin_status)
        plugin_security = QLabel("Plugins are local Python code and run with your desktop-user permissions. Review every plugin before installing it.")
        plugin_security.setObjectName("muted"); plugin_security.setWordWrap(True); il.addWidget(plugin_security)
        self._section_header(il, "System environment")
        self.settings_labels = []
        for caption, value in [
            ("Desktop", os.environ.get("XDG_CURRENT_DESKTOP", "Unknown")),
            ("Session", os.environ.get("XDG_SESSION_TYPE", "Unknown")),
            ("Steam roots", "\n".join(str(p) for p in steam.steam_roots()) or "Not detected"),
            ("Profile storage", str(profiles.PROFILE_FILE)),
            ("Application install", str(Path.home() / ".local/share/cachyos-gaming-cockpit")),
        ]:
            row = QHBoxLayout(); label = QLabel(caption); label.setStyleSheet("font-weight:850;color:#a9bbd4"); val = QLabel(value); val.setObjectName("muted"); val.setWordWrap(True)
            row.addWidget(label, 1); row.addWidget(val, 3); il.addLayout(row); self.settings_labels.append(val)
        layout.addWidget(identity)
        safety = QFrame(); safety.setObjectName("card"); sl = QVBoxLayout(safety); sl.setContentsMargins(18, 16, 18, 16)
        self._section_header(sl, "Safety model")
        notes = [
            "Game discovery and telemetry are read-only.",
            "Package installation opens a visible terminal; you approve pacman or Shelly prompts yourself.",
            "Steam launch-option and Proton changes require Steam to be fully closed and create timestamped backups.",
            "Per-game MangoHud logs are opt-in, stay under the local user data directory and have online uploads disabled.",
            "FPS and frametime history comes only from MangoHud CSV captures; missing data is displayed as unavailable, never estimated.",
            "The Cockpit does not edit game binaries, anti-cheat files, Proton DLLs, kernel modules or NVIDIA driver settings.",
            "AUR packages are community-maintained. Review their PKGBUILDs and build prompts before approving.",
        ]
        for note in notes:
            l = QLabel("•  " + note); l.setWordWrap(True); l.setObjectName("muted"); sl.addWidget(l)
        layout.addWidget(safety)
        return page


    # ---------- Game selection helpers ----------
    def _refresh_game_selectors(self):
        for attribute in ("composer_game_combo", "logo_game_combo"):
            combo = getattr(self, attribute, None)
            if combo is None:
                continue
            preferred = self.selected_game.appid if self.selected_game else combo.currentData()
            previous = combo.blockSignals(True)
            combo.clear()
            for game in self.games:
                combo.addItem(game.name, game.appid)
            if not self.games:
                combo.addItem("No installed Steam games found", None)
            index = combo.findData(str(preferred)) if preferred is not None else -1
            combo.setCurrentIndex(index if index >= 0 else (0 if combo.count() else -1))
            combo.blockSignals(previous)
        if getattr(self, "logo_game_combo", None) and self.logo_game_combo.currentData():
            self._logo_game_changed(self.logo_game_combo.currentIndex())
        if self.selected_game:
            self._sync_composer_from_library()

    def _composer_game_changed(self, index: int):
        if index < 0:
            return
        appid = self.composer_game_combo.currentData()
        if not appid:
            return
        if not self.selected_game or self.selected_game.appid != str(appid):
            self.select_game_from_grid(str(appid))

    def _sync_composer_from_library(self):
        if not hasattr(self, "composer_output") or not self.selected_game:
            return
        combo = self.composer_game_combo
        previous = combo.blockSignals(True)
        index = combo.findData(self.selected_game.appid)
        if index >= 0:
            combo.setCurrentIndex(index)
        combo.blockSignals(previous)

        self.composer_sharpen_check.setChecked(self.sharpen_check.isChecked())
        self.composer_sharpen_value.setValue(self.sharpen_value.value())
        self.composer_ngx_check.setChecked(self.ngx_check.isChecked())
        self.composer_mangohud_check.setChecked(self.mangohud_check.isChecked())
        self.composer_gamemode_check.setChecked(self.gamemode_check.isChecked())
        self.composer_record_check.setChecked(self.record_perf_check.isChecked())
        preset_index = self.composer_preset_combo.findData(self.preset_combo.currentData())
        if preset_index >= 0:
            self.composer_preset_combo.setCurrentIndex(preset_index)
        self.composer_proton_combo.clear()
        for index in range(self.proton_combo.count()):
            self.composer_proton_combo.addItem(self.proton_combo.itemText(index))
        proton_index = self.composer_proton_combo.findText(self.proton_combo.currentText())
        if proton_index >= 0:
            self.composer_proton_combo.setCurrentIndex(proton_index)
        self.composer_output.setPlainText(self.launch_editor.toPlainText())

    def _sync_logo_game(self, appid: str):
        if not hasattr(self, "logo_game_combo"):
            return
        previous = self.logo_game_combo.blockSignals(True)
        index = self.logo_game_combo.findData(str(appid))
        if index >= 0:
            self.logo_game_combo.setCurrentIndex(index)
        self.logo_game_combo.blockSignals(previous)

    def _apply_composer_values(self):
        self.sharpen_check.setChecked(self.composer_sharpen_check.isChecked())
        self.sharpen_value.setValue(self.composer_sharpen_value.value())
        self.ngx_check.setChecked(self.composer_ngx_check.isChecked())
        self.mangohud_check.setChecked(self.composer_mangohud_check.isChecked())
        self.gamemode_check.setChecked(self.composer_gamemode_check.isChecked())
        self.record_perf_check.setChecked(self.composer_record_check.isChecked())
        self.preset_combo.setCurrentIndex(max(0, self.preset_combo.findData(self.composer_preset_combo.currentData())))
        proton = self.composer_proton_combo.currentText()
        index = self.proton_combo.findText(proton)
        if index < 0 and proton:
            self.proton_combo.addItem(proton)
            index = self.proton_combo.findText(proton)
        if index >= 0:
            self.proton_combo.setCurrentIndex(index)
        self.launch_editor.setPlainText(self.composer_output.toPlainText())

    def generate_composer_options(self):
        appid = self.composer_game_combo.currentData()
        if not appid:
            QMessageBox.information(self, "No Steam games", "Scan your Steam library before composing launch options.")
            return
        if not self.selected_game or self.selected_game.appid != str(appid):
            self.select_game_from_grid(str(appid))
        self._apply_composer_values()
        self.generate_launch_options()
        self.composer_output.setPlainText(self.launch_editor.toPlainText())
        self.composer_status.setText("Command generated. Edit the output if needed; Steam has not been changed.")

    def copy_composer_options(self):
        if not self.composer_output.toPlainText().strip():
            self.generate_composer_options()
        QApplication.clipboard().setText(self.composer_output.toPlainText())
        self.composer_status.setText("Launch command copied to the clipboard.")

    def save_composer_options(self):
        if not self.selected_game:
            QMessageBox.information(self, "Select a game", "Choose an installed game first.")
            return
        if not self.composer_output.toPlainText().strip():
            self.generate_composer_options()
        self._apply_composer_values()
        self.save_game_profile()
        self.composer_status.setText(f"Saved a local launch profile for {self.selected_game.name}.")

    def apply_composer_options(self):
        if not self.selected_game:
            QMessageBox.information(self, "Select a game", "Choose an installed game first.")
            return
        if not self.composer_output.toPlainText().strip():
            self.generate_composer_options()
        self._apply_composer_values()
        self.apply_to_steam()
        self.composer_status.setText("Reviewed the Steam apply action. Check the confirmation dialog for the result.")

    # ---------- Game logo actions ----------
    def _logo_game_changed(self, index: int):
        if index < 0 or not hasattr(self, "logo_game_combo"):
            return
        appid = self.logo_game_combo.currentData()
        game = next((item for item in self.games if item.appid == str(appid)), None)
        if not game:
            return
        self.logo_name_input.setText(game.name)
        path = game_logos.logo_path(game.appid)
        if path and path.suffix.lower() == ".svg":
            try:
                self.logo_preview_svg = path.read_text(encoding="utf-8")
                pixmap = svg_pixmap(self.logo_preview_svg, 1200, 400)
                if not pixmap.isNull():
                    self.logo_preview.setPixmap(pixmap.scaled(self.logo_preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
                self.logo_status.setText(f"Saved logo loaded for {game.name}. Generate a new design or export this SVG.")
                return
            except OSError:
                pass
        self.logo_preview_svg = ""
        self.logo_preview.setPixmap(QPixmap())
        self.logo_preview.setText("Generate a preview to create a logo for this game.")
        self.logo_status.setText(f"No custom SVG logo is saved for {game.name} yet.")

    def generate_logo_preview(self):
        appid = self.logo_game_combo.currentData()
        game = next((item for item in self.games if item.appid == str(appid)), None)
        if not game:
            QMessageBox.information(self, "Select a game", "Scan your Steam library and select a game.")
            return
        title = self.logo_name_input.text().strip() or game.name
        self.logo_preview_svg = game_logos.generate_svg(
            title,
            style=self.logo_style_combo.currentText(),
            palette=self.logo_palette_combo.currentText(),
            emblem=self.logo_emblem_combo.currentText(),
            subtitle=self.logo_subtitle_input.text().strip(),
        )
        pixmap = svg_pixmap(self.logo_preview_svg, 1500, 500)
        self.logo_preview.setPixmap(pixmap.scaled(self.logo_preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.logo_status.setText("Preview generated locally. Save to game to show it on the library tile.")

    def save_game_logo(self):
        appid = self.logo_game_combo.currentData()
        game = next((item for item in self.games if item.appid == str(appid)), None)
        if not game:
            QMessageBox.information(self, "Select a game", "Choose a game before saving a logo.")
            return
        if not self.logo_preview_svg:
            self.generate_logo_preview()
        if not self.logo_preview_svg:
            return
        try:
            path = game_logos.save_logo(game.appid, self.logo_preview_svg)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Logo save failed", str(exc))
            return
        tile = self.game_tiles.get(game.appid)
        if tile:
            tile.set_logo(str(path))
        self.logo_status.setText(f"Saved {path}. The custom wordmark now appears on {game.name}'s library tile.")

    def import_game_logo(self):
        appid = self.logo_game_combo.currentData()
        game = next((item for item in self.games if item.appid == str(appid)), None)
        if not game:
            QMessageBox.information(self, "Select a game", "Choose a game before importing a logo.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import game SVG logo", str(Path.home()), "SVG logos (*.svg)")
        if not path:
            return
        try:
            source = Path(path).read_text(encoding="utf-8")
            if not QSvgRenderer(QByteArray(source.encode("utf-8"))).isValid():
                raise ValueError("The selected file is not a valid SVG image.")
            saved = game_logos.save_logo(game.appid, source)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "Import failed", str(exc))
            return
        self.logo_preview_svg = source
        pixmap = svg_pixmap(source, 1500, 500)
        self.logo_preview.setPixmap(pixmap.scaled(self.logo_preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        tile = self.game_tiles.get(game.appid)
        if tile:
            tile.set_logo(str(saved))
        self.logo_status.setText(f"Imported and assigned SVG logo to {game.name}.")

    def export_game_logo_svg(self):
        if not self.logo_preview_svg:
            self.generate_logo_preview()
        if not self.logo_preview_svg:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export game logo as SVG", str(Path.home() / "game-logo.svg"), "SVG files (*.svg)")
        if not path:
            return
        try:
            Path(path).write_text(self.logo_preview_svg, encoding="utf-8")
            self.logo_status.setText(f"Exported SVG: {path}")
        except OSError as exc:
            QMessageBox.warning(self, "Export failed", str(exc))

    def export_game_logo_png(self):
        if not self.logo_preview_svg:
            self.generate_logo_preview()
        if not self.logo_preview_svg:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export game logo as PNG", str(Path.home() / "game-logo.png"), "PNG images (*.png)")
        if not path:
            return
        pixmap = svg_pixmap(self.logo_preview_svg, 2400, 800)
        if pixmap.isNull() or not pixmap.save(path, "PNG"):
            QMessageBox.warning(self, "PNG export failed", "Qt could not render the current SVG logo.")
            return
        self.logo_status.setText(f"Exported transparent PNG: {path}")

    # ---------- Local play-session monitor ----------
    def poll_game_sessions(self):
        detected = game_sessions.detect_running_game(self.games)
        if detected:
            game = detected["game"]
            appid = str(game.appid)
            if self.active_session_id is None or self.active_session_appid != appid:
                if self.active_session_id is not None:
                    self.finish_active_session()
                self.active_session_id, self.active_session_baseline = game_sessions.start_session(
                    game, detected.get("pids", [])
                )
                self.active_session_appid = appid
                self.active_session_game = game.name
                self.active_session_started = time.time()
                self.session_auto_power_changed = False
                self._session_restore_checked = False
                if getattr(self, "hardware_auto_game_check", None) and self.hardware_auto_game_check.isChecked():
                    target = self.preferences.get("gaming_power_profile", "")
                    previous = hardware_profiles.current_profile()
                    if target and previous and previous != target:
                        ok, message = hardware_profiles.apply_profile(target, automatic=True)
                        self.session_auto_power_changed = bool(ok)
                        if hasattr(self, "hardware_action_status"):
                            self.hardware_action_status.setText(message)
                self.refresh_session_history()
            else:
                elapsed = game_sessions.update_session(self.active_session_id, detected.get("pids", []))
                self.active_session_started = time.time() - elapsed
            self._update_session_live_labels(detected.get("detected_by", "Steam process match"))
            return

        if self.active_session_id is not None:
            self.finish_active_session()
        elif not self._session_restore_checked:
            self._session_restore_checked = True
            # Recover only a profile changed automatically by a previous Cockpit run.
            hardware_profiles.restore_previous(automatic_only=True)
        self._update_session_live_labels("No game process matched an installed Steam title.")

    def _update_session_live_labels(self, reason: str):
        if self.active_session_id is not None:
            elapsed = max(0, time.time() - self.active_session_started)
            title = self.active_session_game or "Game session active"
            detail = f"Steam AppID {self.active_session_appid} · {format_duration(elapsed)} · process match confirmed"
            capture = (
                "MangoHud is installed. FPS / frametime metrics are saved only if this game's launch options enable MangoHud logging."
                if shutil.which("mangohud") else
                "FPS capture unavailable: install MangoHud and enable it in Launch Composer."
            )
            if hasattr(self, "session_active_title"):
                self.session_active_title.setText(title)
                self.session_active_detail.setText(detail)
                self.session_capture_detail.setText(capture)
            if hasattr(self, "overview_session_status"):
                self.overview_session_status.setText(f"Playing {title} · {format_duration(elapsed)} elapsed. {capture}")
            if hasattr(self, "side_game_status"):
                self.side_game_status.setText(f"◉  PLAYING  ·  {title}")
        else:
            if hasattr(self, "session_active_title"):
                self.session_active_title.setText("No compatible game detected")
                self.session_active_detail.setText(reason)
                self.session_capture_detail.setText("FPS / frametime capture starts only when a compatible game is detected and MangoHud is configured.")
            if hasattr(self, "overview_session_status"):
                self.overview_session_status.setText(
                    "Waiting for a running process that matches an installed Steam game. "
                    "FPS metrics are collected only when MangoHud logging is configured."
                )
            if hasattr(self, "side_game_status"):
                self.side_game_status.setText("◉  No game session active")

    def finish_active_session(self):
        if self.active_session_id is None:
            return
        saved = game_sessions.finish_session(
            self.active_session_id,
            self.active_session_baseline,
        )
        if self.session_auto_power_changed:
            ok, message = hardware_profiles.restore_previous(automatic_only=True)
            if hasattr(self, "hardware_action_status"):
                self.hardware_action_status.setText(message)
            self.refresh_hardware_status()
        self.active_session_id = None
        self.active_session_appid = None
        self.active_session_game = None
        self.active_session_started = 0.0
        self.active_session_baseline = set()
        self.session_auto_power_changed = False
        self.refresh_session_history()
        self.refresh_performance_history()
        if saved and hasattr(self, "overview_session_status"):
            self.overview_session_status.setText(
                f"Last session: {saved['game_name']} · {format_duration(saved['duration_seconds'])} · {saved['capture_status']}"
            )

    def refresh_session_history(self):
        table = getattr(self, "session_table", None)
        if table is None:
            return
        table.setRowCount(0)
        for session in game_sessions.list_sessions(100):
            row = table.rowCount()
            table.insertRow(row)
            started = time.strftime("%b %d %H:%M", time.localtime(session["started_at"]))
            values = [
                session["game_name"],
                started,
                format_duration(session.get("duration_seconds")),
                self._format_metric(session.get("avg_fps")),
                self._format_metric(session.get("one_percent_low")),
                self._format_metric(session.get("zero_point_one_percent_low")),
                self._format_metric(session.get("avg_frametime_ms"), " ms"),
                self._format_metric(session.get("p99_frametime_ms"), " ms"),
                self._format_metric(session.get("avg_gpu_load"), "%"),
                self._format_metric(session.get("avg_cpu_load"), "%"),
                self._format_metric(session.get("max_gpu_temp"), " °C"),
                self._format_metric(session.get("max_cpu_temp"), " °C"),
                self._format_metric(session.get("avg_gpu_power_w"), " W"),
                self._format_metric(session.get("peak_vram_mb"), " MB"),
                session.get("capture_status", ""),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 14 and "captured" not in str(value).lower():
                    item.setForeground(QColor("#d7ad78"))
                if column == 14:
                    item.setToolTip(
                        f"GPU clock avg/max: {self._format_metric(session.get('avg_gpu_clock_mhz'))} / {self._format_metric(session.get('max_gpu_clock_mhz'))} MHz\n"
                        f"CPU clock avg/max: {self._format_metric(session.get('avg_cpu_clock_mhz'))} / {self._format_metric(session.get('max_cpu_clock_mhz'))} MHz\n"
                        f"GPU memory clock avg/max: {self._format_metric(session.get('avg_gpu_mem_clock_mhz'))} / {self._format_metric(session.get('max_gpu_mem_clock_mhz'))} MHz\n"
                        f"RAM average: {self._format_metric(session.get('avg_ram_mb'))} MB\n"
                        f"Capture: {session.get('capture_status', '')}"
                    )
                if column == 0:
                    item.setData(Qt.UserRole, int(session["id"]))
                table.setItem(row, column, item)
        self.refresh_cockpit_briefing()

    def show_session_details(self, item=None):
        table = getattr(self, "session_table", None)
        if table is None:
            return
        row = item.row() if item is not None else table.currentRow()
        if row < 0:
            return
        first_cell = table.item(row, 0)
        if first_cell is None:
            return
        session_id = first_cell.data(Qt.UserRole)
        session = next((entry for entry in game_sessions.list_sessions(500) if entry["id"] == session_id), None)
        if session is None:
            QMessageBox.information(self, "Session not found", "Refresh the session history and try again.")
            return

        started = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(session["started_at"]))
        ended_value = session.get("ended_at")
        ended = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ended_value)) if ended_value else "Still active"
        fields = [
            ("Game", session.get("game_name")),
            ("Steam AppID", session.get("appid")),
            ("Started", started),
            ("Ended", ended),
            ("Play time", format_duration(session.get("duration_seconds"))),
            ("Captured samples", session.get("samples")),
            ("Average FPS", self._format_metric(session.get("avg_fps"))),
            ("Minimum / maximum FPS", f"{self._format_metric(session.get('min_fps'))} / {self._format_metric(session.get('max_fps'))}"),
            ("1% low", self._format_metric(session.get("one_percent_low"))),
            ("0.1% low", self._format_metric(session.get("zero_point_one_percent_low"))),
            ("Average / p99 frametime", f"{self._format_metric(session.get('avg_frametime_ms'), ' ms')} / {self._format_metric(session.get('p99_frametime_ms'), ' ms')}"),
            ("GPU / CPU load", f"{self._format_metric(session.get('avg_gpu_load'), '%')} / {self._format_metric(session.get('avg_cpu_load'), '%')}"),
            ("GPU / CPU temperature max", f"{self._format_metric(session.get('max_gpu_temp'), ' °C')} / {self._format_metric(session.get('max_cpu_temp'), ' °C')}"),
            ("GPU power avg / max", f"{self._format_metric(session.get('avg_gpu_power_w'), ' W')} / {self._format_metric(session.get('max_gpu_power_w'), ' W')}"),
            ("Peak VRAM / average RAM", f"{self._format_metric(session.get('peak_vram_mb'), ' MB')} / {self._format_metric(session.get('avg_ram_mb'), ' MB')}"),
            ("CPU clock avg / max", f"{self._format_metric(session.get('avg_cpu_clock_mhz'))} / {self._format_metric(session.get('max_cpu_clock_mhz'))} MHz"),
            ("GPU core clock avg / max", f"{self._format_metric(session.get('avg_gpu_clock_mhz'))} / {self._format_metric(session.get('max_gpu_clock_mhz'))} MHz"),
            ("GPU memory clock avg / max", f"{self._format_metric(session.get('avg_gpu_mem_clock_mhz'))} / {self._format_metric(session.get('max_gpu_mem_clock_mhz'))} MHz"),
            ("Capture status", session.get("capture_status")),
            ("MangoHud CSV", session.get("capture_file") or "No capture file linked"),
        ]
        body = "\\n".join(f"{label}: {value if value is not None else '—'}" for label, value in fields)
        QMessageBox.information(self, f"Session details · {session.get('game_name', 'Game')}", body)

    def refresh_cockpit_briefing(self):
        title_widget = getattr(self, "overview_briefing_title", None)
        detail_widget = getattr(self, "overview_briefing_detail", None)
        if title_widget is None or detail_widget is None:
            return

        session = game_sessions.latest_session()
        if not session:
            title_widget.setText("Listening for your first game session")
            detail_widget.setText(
                "Once an installed Steam game is detected, playtime begins automatically. "
                "Performance insights appear only when MangoHud has written a local capture."
            )
            return

        game_name = session.get("game_name", "Unknown game")
        duration = format_duration(session.get("duration_seconds"))
        if session.get("avg_fps") is None:
            title_widget.setText(f"Session saved · {game_name} · {duration}")
            detail_widget.setText(
                f"{session.get('capture_status', 'No MangoHud metrics captured')}. "
                "For FPS, 1% lows and frametime, enable local MangoHud recording in Launch Composer before the next session."
            )
            return

        summary = dict(session)
        summary["samples"] = int(summary.get("samples") or 0)
        gpu = self.monitor.gpu()
        assessment = performance.assess_bottleneck(
            summary,
            total_vram_mb=(gpu.get("mem_total") if gpu else None),
        )
        detail = (
            f"{duration} played · AVG {self._format_metric(summary.get('avg_fps'))} FPS · "
            f"1% low {self._format_metric(summary.get('one_percent_low'))} FPS · "
            f"average frametime {self._format_metric(summary.get('avg_frametime_ms'), ' ms')}. "
            f"{assessment['title']}: {assessment['detail']} "
            "This is a cautious pattern, not a hardware diagnosis."
        )
        title_widget.setText(f"Latest session · {game_name}")
        detail_widget.setText(detail)

    @staticmethod
    def _format_metric(value, suffix: str = "") -> str:
        return f"{float(value):.1f}{suffix}" if isinstance(value, (int, float)) else "—"

    # ---------- Hardware profile actions ----------
    def save_hardware_preferences(self, *_):
        if hasattr(self, "hardware_gaming_combo"):
            self.preferences["gaming_power_profile"] = self.hardware_gaming_combo.currentText()
            self.preferences["quiet_power_profile"] = self.hardware_quiet_combo.currentText()
            self.preferences["auto_power_on_game"] = self.hardware_auto_game_check.isChecked()
            self.save_preferences()

    def refresh_hardware_status(self):
        if not hasattr(self, "hardware_current_label"):
            return
        state = hardware_profiles.inspect()
        if state["supported"]:
            self.hardware_current_label.setText(state["current"].replace("-", " ").title())
            self.hardware_detail_label.setText(
                "Available on this device: " + ", ".join(state["available"]) +
                ". Changes are reversible and are never applied without a button press or your opt-in game-session setting."
            )
            self.hardware_gaming_combo.setEnabled(True)
            self.hardware_quiet_combo.setEnabled(True)
            self.hardware_auto_game_check.setEnabled(True)
        else:
            self.hardware_current_label.setText("Power profiles unavailable")
            self.hardware_detail_label.setText(state["message"] + " Install / enable power-profiles-daemon to use this feature.")
            self.hardware_gaming_combo.setEnabled(False)
            self.hardware_quiet_combo.setEnabled(False)
            self.hardware_auto_game_check.setEnabled(False)

    def apply_hardware_profile(self, kind: str):
        combo = self.hardware_gaming_combo if kind == "gaming" else self.hardware_quiet_combo
        target = combo.currentText()
        if not target:
            return
        ok, message = hardware_profiles.apply_profile(target)
        self.hardware_action_status.setText(message)
        self.refresh_hardware_status()
        if not ok:
            QMessageBox.warning(self, "Power profile unchanged", message)

    def restore_hardware_profile(self):
        ok, message = hardware_profiles.restore_previous()
        self.hardware_action_status.setText(message)
        self.refresh_hardware_status()
        if not ok:
            QMessageBox.information(self, "Nothing restored", message)

    # ---------- GPU driver checks ----------
    def start_driver_scan(self):
        if self.driver_worker and self.driver_worker.isRunning():
            return
        self.driver_check_btn.setEnabled(False)
        self.driver_check_btn.setText("Checking graphics packages…")
        self.driver_status_label.setText("Detecting NVIDIA / AMD PCI devices and checking repository package versions…")
        self.driver_worker = DriverScanWorker()
        self.driver_worker.completed.connect(self.driver_scan_finished)
        self.driver_worker.failed.connect(self.driver_scan_failed)
        self.driver_worker.start()

    def driver_scan_finished(self, result: dict):
        self.driver_result = result
        self.gpu_devices = result.get("devices", [])
        self.driver_check_btn.setEnabled(True)
        self.driver_check_btn.setText("Check drivers again")
        self.driver_table.setRowCount(0)
        devices = result.get("devices", [])
        if not devices:
            self.driver_status_label.setText("No NVIDIA or AMD PCI graphics device was detected. Intel-only graphics are not currently included in this checker.")
        else:
            current_count = sum(1 for device in devices if device["status"] == "current")
            update_count = sum(1 for device in devices if device["status"] == "update")
            self.driver_status_label.setText(
                f"Detected {len(devices)} NVIDIA / AMD GPU(s) · {current_count} up to date · {update_count} with updates"
            )
        for device in devices:
            row = self.driver_table.rowCount()
            self.driver_table.insertRow(row)
            if device["status"] == "current":
                status = "✓ CURRENT"
                color = QColor("#70e0b2")
            elif device["status"] == "update":
                status = "↑ UPDATE AVAILABLE"
                color = QColor("#ffbf79")
            else:
                status = "⚠ STATUS UNKNOWN"
                color = QColor("#e0bd83")
            updates = ", ".join(
                f"{name} ({version})" for name, version in device.get("updates", {}).items()
            ) or "No pending package updates"
            values = [device["name"], device["pci_id"], device["kernel_driver"], status, updates]
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 3:
                    item.setForeground(color)
                self.driver_table.setItem(row, column, item)
        source = result.get("source", "unknown")
        fresh = bool(result.get("fresh"))
        checked = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(result.get("checked_at", time.time())))
        note = f"Checked {checked} · source: {source} · " + (
            "fresh isolated package check." if fresh else result.get("error", "package result may be stale.")
        )
        self.driver_checked_label.setText(note)
        self.driver_update_btn.setEnabled(any(device.get("updates") for device in devices))

    def set_auto_driver_checks(self, enabled: bool):
        self.preferences["auto_driver_checks"] = bool(enabled)
        self.save_preferences()
        if not hasattr(self, "driver_timer"):
            return
        if enabled:
            self.driver_timer.start()
            self.start_driver_scan()
        else:
            self.driver_timer.stop()

    def driver_scan_failed(self, message: str):
        self.driver_check_btn.setEnabled(True)
        self.driver_check_btn.setText("Retry driver check")
        self.driver_status_label.setText("Driver scan failed: " + message)

    def open_driver_update_terminal(self):
        if not self.driver_result or not any(
            item.get("updates") for item in self.driver_result.get("devices", [])
        ):
            return
        ok, message = system_tools.open_terminal_command(
            ["sudo", "pacman", "-Syu"],
            "Review full system and graphics driver update",
        )
        if not ok:
            QMessageBox.warning(self, "Could not open update terminal", message)
        else:
            QMessageBox.information(self, "Update terminal opened", message)

    # ---------- system health / repair / optimization ----------
    def run_health_scan(self):
        if getattr(self, "health_worker", None) and self.health_worker.isRunning():
            return
        self.health_scan_btn.setEnabled(False); self.health_scan_btn.setText("Scanning in background…")
        self.integrity_text.setPlainText("Scanning package manifests and collecting system diagnostics…\nThe Cockpit remains responsive while this runs.")
        self.health_worker = HealthScanWorker(self.full_system_check.isChecked(), self)
        self.health_worker.completed.connect(self._health_scan_finished)
        self.health_worker.failed.connect(self._health_scan_failed)
        self.health_worker.start()

    def _health_scan_finished(self, result: dict, snapshot: dict):
        self.health_result = result
        self.integrity_status.set_metric("HEALTHY" if result.get("ok") else "REVIEW", result.get("summary", "Scan incomplete"))
        self.integrity_text.setPlainText(result.get("details", "No details"))
        for i in reversed(range(self.repair_checks.count())):
            item = self.repair_checks.takeAt(i)
            if item.widget(): item.widget().deleteLater()
        self.repair_package_checks = []
        for package in result.get("packages", []):
            check = QCheckBox(package); check.setChecked(True); self.repair_checks.addWidget(check); self.repair_package_checks.append(check)
        self.repair_btn.setEnabled(bool(self.repair_package_checks))
        if not self.repair_package_checks:
            empty = QLabel("No affected packages reported by this scan."); empty.setObjectName("muted"); self.repair_checks.addWidget(empty)
        boot_errors = next((out for label, rc, out in snapshot["results"] if label == "Recent boot errors"), "")
        error_lines = [line for line in boot_errors.splitlines() if line.strip() and "no entries" not in line.lower()]
        self.journal_status.set_metric(str(len(error_lines)), "Recent journal error lines · inspect details below")
        df = next((out for label, rc, out in snapshot["results"] if label == "Filesystem capacity"), "")
        root_line = next((line for line in df.splitlines() if line.rstrip().endswith(" /") or " /" in line), "Capacity data unavailable")
        self.storage_status.set_metric("See report", root_line.strip())
        report = [f"=== {label} (exit {rc}) ===\n{output}" for label, rc, output in snapshot["results"]]
        self.system_scan_text.setPlainText("\n\n".join(report))
        self.health_scan_btn.setEnabled(True); self.health_scan_btn.setText("Run full scan")

    def _health_scan_failed(self, message: str):
        self.health_scan_btn.setEnabled(True); self.health_scan_btn.setText("Run full scan")
        QMessageBox.critical(self, "Scan failed", message)

    def repair_selected_packages(self):
        selected = [c.text() for c in getattr(self, "repair_package_checks", []) if c.isChecked()]
        if not selected: return
        answer = QMessageBox.warning(self, "Confirm package reinstall", "This will ask pacman to reinstall these packages:\n\n" + ", ".join(selected) + "\n\nIt does not run fsck or overwrite arbitrary files. Review pacman's transaction in the terminal. Continue?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes: return
        ok, message = health_checks.open_action_terminal(["sudo", "pacman", "-S", *selected], "Reinstall selected gaming packages")
        QMessageBox.information(self, "Repair terminal", message) if ok else QMessageBox.warning(self, "Could not start repair", message)

    def refresh_optimizations(self):
        if not hasattr(self, "optimization_layout"): return
        while self.optimization_layout.count():
            item = self.optimization_layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        self.optimization_checks = {}
        for item in health_checks.optimization_candidates():
            row = QFrame(); row.setObjectName("softPanel"); rl = QHBoxLayout(row); rl.setContentsMargins(12, 9, 12, 9)
            check = QCheckBox(item["title"]); check.setEnabled(bool(item.get("available"))); check.setToolTip(item["description"])
            text = QLabel(item["description"]); text.setWordWrap(True); text.setObjectName("muted")
            column = QVBoxLayout(); column.addWidget(check); column.addWidget(text); rl.addLayout(column, 1)
            action = QPushButton("Apply selected"); action.setEnabled(bool(item.get("available"))); action.clicked.connect(lambda checked=False, data=item, box=check: self.apply_optimization(data, box))
            rl.addWidget(action); self.optimization_layout.addWidget(row); self.optimization_checks[item["id"]] = check
        self.optimization_layout.addStretch(1)

    def apply_optimization(self, item: dict, checkbox: QCheckBox):
        if not checkbox.isChecked():
            QMessageBox.information(self, "Select recommendation", "Tick the recommendation first so the action is explicit."); return
        action = item.get("action")
        if action == "profile":
            self.show_page("library"); QMessageBox.information(self, "Per-game GameMode", "Select a game, enable GameMode, then Generate options and save/apply its profile."); return
        if action == "tools":
            self.show_page("tools"); QMessageBox.information(self, "Install GameMode", "Install GameMode from Gaming Tools, then use it per game in the library."); return
        if action == "power":
            current = (item.get("current") or "").strip()
            if current == "performance":
                command = ["powerprofilesctl", "set", "balanced"]; title = "Restore balanced power profile"
            else:
                command = ["powerprofilesctl", "set", "performance"]; title = "Set performance power profile"
            warning = "This can increase power draw, fan noise and temperature. You can switch back to balanced afterward."
        elif action == "trim":
            if item.get("current") == "enabled":
                QMessageBox.information(self, "Already enabled", "The periodic fstrim timer is already enabled."); return
            command = ["sudo", "systemctl", "enable", "--now", "fstrim.timer"]; title = "Enable periodic SSD TRIM"
            warning = "This enables the standard weekly SSD TRIM timer. It is storage maintenance, not an FPS optimization."
        else: return
        answer = QMessageBox.question(self, title, warning + "\n\nOpen a terminal to review and run the command?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer != QMessageBox.Yes: return
        ok, message = health_checks.open_action_terminal(command, title)
        QMessageBox.information(self, title, message) if ok else QMessageBox.warning(self, title, message)

    # ---------- tray/navigation ----------
    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable(): self.tray = None; return
        self.tray = QSystemTrayIcon(self); self.tray.setToolTip(APP_NAME)
        menu = QMenu(); show = QAction("Open Gaming Cockpit", self); show.triggered.connect(self.showNormal); menu.addAction(show)
        refresh = QAction("Refresh system", self); refresh.triggered.connect(self.refresh_all); menu.addAction(refresh)
        menu.addSeparator(); quit_action = QAction("Quit", self); quit_action.triggered.connect(QApplication.quit); menu.addAction(quit_action)
        self.tray.setContextMenu(menu); self.tray.show()

    def show_page(self, key: str):
        page = self.page_map.get(key)
        if page is None:
            return

        # Direct page swaps avoid rendering a cached opacity layer over scroll content.
        self.pages.setCurrentWidget(page)
        page.update()
        self.pages.update()

        for name, button in self.nav_buttons.items():
            button.setProperty("active", name == key)
            button.style().unpolish(button)
            button.style().polish(button)
        if key == "tools":
            self.refresh_tools()
        if key == "profiles":
            self.refresh_profiles()
        if key == "performance":
            self.refresh_diagnostics()
        if key == "health":
            self.refresh_optimizations()
        if key == "sessions":
            self.refresh_session_history()
        if key == "hardware":
            self.refresh_hardware_status()
        if key == "drivers" and self.driver_result is None:
            self.start_driver_scan()

    # ---------- monitoring ----------
    def refresh_stats(self):
        snap = self.monitor.snapshot(); cpu = snap["cpu"]; used = snap["ram_used"]; total = snap["ram_total"]; gpu = snap["gpu"]
        cpu_text = f"{cpu:.0f}%" if cpu is not None else "—"
        ram_pct = (used / total * 100) if total else None
        self.cpu_card.set_metric(cpu_text, "Total processor utilization", cpu)
        self.ram_card.set_metric(f"{human_bytes(used)}" if total else "N/A", f"of {human_bytes(total)}" if total else "Memory telemetry unavailable", ram_pct)
        self.perf_cpu.set_metric(cpu_text, "Overall CPU load", cpu)
        if gpu:
            gu = gpu["util"]
            self.gpu_card.set_metric(f"{gu:.0f}%" if gu is not None else "N/A", gpu["name"], gu)
            if gpu["mem_used"] is not None and gpu["mem_total"]:
                vram_pct = gpu["mem_used"] / gpu["mem_total"] * 100
                self.vram_card.set_metric(f"{gpu['mem_used']/1024:.1f} / {gpu['mem_total']/1024:.1f} GB", "Dedicated VRAM used / total", vram_pct)
            else: self.vram_card.set_metric("N/A", "VRAM telemetry unavailable")
            self.perf_gpu.set_metric(f"{gu:.0f}%" if gu is not None else "N/A", "NVIDIA GPU load", gu)
            self.temp_card.set_metric(f"{gpu['temp']:.0f} °C" if gpu["temp"] is not None else "N/A", f"Core clock {gpu['clock']:.0f} MHz" if gpu["clock"] is not None else "GPU temperature")
            self.power_card.set_metric(f"{gpu['power']:.0f} W" if gpu["power"] is not None else "N/A", f"of {gpu['power_limit']:.0f} W limit" if gpu["power_limit"] is not None else "Board power")
            self.perf_temp.set_metric(f"{gpu['temp']:.0f} °C" if gpu["temp"] is not None else "N/A", "GPU core temperature")
            self.perf_power.set_metric(f"{gpu['power']:.0f} W" if gpu["power"] is not None else "N/A", f"GPU clock {gpu['clock']:.0f} MHz" if gpu["clock"] is not None else "Board power")
            self.hero_gpu.setText(gpu["name"]); self.hero_driver.setText(f"Driver {gpu['driver']}"); self.gpu_badge.setText("◉  NVIDIA GPU CONNECTED")
            self.stack_labels["nvidia"].setText(f"Driver {gpu['driver']}")
            self.hero_sub.setText(f"{gpu['name']}  ·  Driver {gpu['driver']}  ·  {os.environ.get('XDG_SESSION_TYPE','desktop').title()} session")
        else:
            devices = self.gpu_devices or driver_updates.detect_gpus()
            self.gpu_devices = devices
            for card in [self.gpu_card, self.vram_card, self.temp_card, self.power_card, self.perf_gpu, self.perf_temp, self.perf_power]:
                card.set_metric("DETECTED" if devices else "N/A", "Sensor telemetry unavailable" if devices else "No supported GPU telemetry")
            if devices:
                primary = devices[0]
                vendor = primary.get("vendor", "Graphics")
                model = primary.get("name", f"{vendor} GPU")
                kernel_driver = primary.get("kernel_driver", "unknown")
                self.hero_gpu.setText(model)
                self.hero_driver.setText(f"Kernel driver · {kernel_driver}")
                self.gpu_badge.setText(f"◉  {vendor.upper()} GPU CONNECTED")
                self.stack_labels["nvidia"].setText(f"{vendor} · {kernel_driver}")
                self.hero_sub.setText(
                    f"{vendor} graphics detected · kernel driver {kernel_driver}. "
                    "Live vendor-specific sensors are not exposed through the NVIDIA nvidia-smi path on this device; "
                    "MangoHud captures can still record supported in-game metrics."
                )
            else:
                self.hero_gpu.setText("No NVIDIA / AMD GPU detected")
                self.hero_driver.setText("Check GPU Driver Center")
                self.gpu_badge.setText("◉  GPU NOT DETECTED")
                self.stack_labels["nvidia"].setText("Not detected")
                self.hero_sub.setText("CPU and memory monitoring are available; no supported NVIDIA or AMD PCI graphics device was found.")
        self.cpu_trend_value.setText(cpu_text); self.gpu_trend_value.setText(f"{gpu['util']:.0f}%" if gpu and gpu["util"] is not None else "—")
        self.cpu_spark.set_values(self.monitor.cpu_history); self.gpu_spark.set_values(self.monitor.gpu_history)
        self.cpu_spark_perf.set_values(self.monitor.cpu_history); self.gpu_spark_perf.set_values(self.monitor.gpu_history)
        self.side_steam.setText("●  Steam: running" if steam.detect_steam_running() else "●  Steam: closed")
        self.stack_labels["steam"].setText("Running" if steam.detect_steam_running() else ("Installed" if shutil.which("steam") else "Not detected"))
        for key, cmd in [("mangohud", "mangohud"), ("gamemode", "gamemoderun"), ("gamescope", "gamescope"), ("protontricks", "protontricks")]:
            self.stack_labels[key].setText("Installed" if shutil.which(cmd) else "Missing")
        self.apply_btn.setEnabled(bool(self.selected_game) and not steam.detect_steam_running())
        self.apply_btn.setToolTip("Fully exit Steam, including its tray icon, before applying." if steam.detect_steam_running() else "Writes launch options and Proton selection with timestamped backups.")

    def refresh_diagnostics(self):
        if not hasattr(self, "diag_text"): return
        lines = [f"Desktop: {os.environ.get('XDG_CURRENT_DESKTOP', 'Unknown')}", f"Session: {os.environ.get('XDG_SESSION_TYPE', 'Unknown')}", f"Kernel: {run_text(['uname', '-r']) or 'Unknown'}", f"CPU: {self._cpu_model()}"]
        gpu = self.monitor.gpu()
        if gpu:
            lines += [f"GPU: {gpu['name']}", f"NVIDIA driver: {gpu['driver']}", f"GPU utilization: {gpu['util']}%", f"VRAM: {gpu['mem_used']} / {gpu['mem_total']} MiB", f"Temperature: {gpu['temp']} °C", f"Power: {gpu['power']} / {gpu['power_limit']} W"]
        elif self.gpu_devices:
            lines += [f"GPU: {item['name']} · {item['vendor']} · kernel driver {item['kernel_driver']}" for item in self.gpu_devices]
            lines.append("Live GPU sensor telemetry is unavailable through nvidia-smi; MangoHud may provide per-game readings.")
        else:
            lines.append("GPU: no supported NVIDIA / AMD PCI device detected")
        lines += [f"Steam running: {'yes' if steam.detect_steam_running() else 'no'}", f"Steam games discovered: {len(self.games)}", f"Custom Proton tools: {len(steam.installed_compat_tools())}", f"MangoHud: {'installed' if shutil.which('mangohud') else 'missing'}", f"GameMode: {'installed' if shutil.which('gamemoderun') else 'missing'}"]
        self.diag_text.setPlainText("\n".join(lines))

    @staticmethod
    def _cpu_model() -> str:
        try:
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError: pass
        return "Unknown CPU"

    def export_telemetry(self):
        stamp = time.strftime("%Y%m%d-%H%M%S")
        default = str(Path.home() / "Documents" / f"cachyos-gaming-cockpit-{stamp}.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Export telemetry history", default, "CSV files (*.csv)")
        if not path: return
        histories = [self.monitor.cpu_history, self.monitor.gpu_history, self.monitor.ram_history]
        count = max((len(items) for items in histories), default=0)
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            with open(path, "w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["sample_from_oldest", "cpu_percent", "gpu_percent", "ram_percent"])
                for idx in range(count):
                    row = []
                    for items in histories:
                        offset = count - len(items)
                        row.append(f"{items[idx - offset]:.2f}" if idx >= offset else "")
                    writer.writerow([idx, *row])
            QMessageBox.information(self, "Telemetry exported", f"Saved {count} samples to:\n{path}")
        except OSError as exc:
            QMessageBox.critical(self, "Export failed", str(exc))

    def refresh_all(self):
        self.refresh_games(); self.refresh_stats(); self.refresh_tools(); self.refresh_diagnostics()

    # ---------- library ----------
    def refresh_games(self):
        self.games, self.scan_errors = steam.discover_games()
        for game in self.games:
            performance.ingest_logs(game.appid, game.name)
        if hasattr(self, "game_grid"):
            self._populate_game_grid()
        if hasattr(self, "recent_list"):
            self.recent_list.clear()
            for game in self.games[:10]:
                item = QListWidgetItem(f"▣  {game.name}   ·   AppID {game.appid}")
                item.setData(Qt.UserRole, game.appid); self.recent_list.addItem(item)
            if not self.games:
                self.recent_list.addItem("No Steam games found. Open Steam and rescan.")
        if hasattr(self, "hero_title"):
            self.hero_title.setText(f"{len(self.games)} games ready to play.")
        if hasattr(self, "library_total"):
            self.library_total.set_metric(str(len(self.games)), "Across detected Steam libraries")
            self.library_profiles.set_metric(str(len(self.profile_data.get("games", {}))), "Saved per-game profiles")
            self.library_proton.set_metric(str(len(steam.installed_compat_tools())), "Custom compatibility tools")
            self.library_roots.set_metric(str(len({str(g.steamapps) for g in self.games})), "Detected game library folders")
            self.library_subtitle.setText(
                f"{len(self.games)} installed titles · {len({str(g.steamapps) for g in self.games})} libraries · "
                f"{len(steam.installed_compat_tools())} custom Proton tools"
            )
        self.refresh_performance_history()
        if self.selected_game:
            self.refresh_game_performance(self.selected_game.appid)
        if hasattr(self, "diag_text"):
            self.refresh_diagnostics()

    def _populate_game_grid(self):
        if not hasattr(self, "game_grid"):
            return
        while self.game_grid.count():
            item = self.game_grid.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()
        self.game_tiles.clear()
        query = self.game_search.text().strip().lower()
        mode = self.game_filter.currentText() if hasattr(self, "game_filter") else "All games"
        games = list(self.games)
        if hasattr(self, "game_sort") and self.game_sort.currentText() == "Recently installed":
            games.sort(key=lambda game: game.manifest.stat().st_mtime if game.manifest.exists() else 0, reverse=True)
        else:
            games.sort(key=lambda game: game.name.casefold())
        favorites = set(self.profile_data.get("favorites", []))
        visible = []
        for game in games:
            if query and query not in game.name.casefold() and query not in game.appid:
                continue
            saved = game.appid in self.profile_data.get("games", {})
            _, proton = steam.read_game_settings(game)
            history = performance.latest_summary(game.appid)
            if mode == "Favorites" and game.appid not in favorites:
                continue
            if mode == "With saved profile" and not saved:
                continue
            if mode == "Tracked performance" and not history:
                continue
            if mode == "Custom Proton" and not proton:
                continue
            if mode == "AION 2" and game.appid != "141207476":
                continue
            visible.append((game, bool(history)))
        if not visible:
            empty = QLabel("No games match this view.\nTry another filter or scan your Steam libraries.")
            empty.setObjectName("muted"); empty.setAlignment(Qt.AlignCenter); empty.setMinimumHeight(180)
            self.game_grid.addWidget(empty, 0, 0, 1, 2)
            return
        columns = 3 if self.width() >= 1320 else 2
        for index, (game, benchmarked) in enumerate(visible):
            tile = GameTile(game, game.appid in favorites, benchmarked, self.game_grid_host)
            tile.activated.connect(self.select_game_from_grid)
            tile.launch_requested.connect(self.launch_game_by_appid)
            tile.favorite_requested.connect(self.toggle_favorite_for_appid)
            tile.set_selected(bool(self.selected_game and self.selected_game.appid == game.appid))
            self.game_tiles[game.appid] = tile
            row, column = divmod(index, columns)
            self.game_grid.addWidget(tile, row, column)
            self._request_game_artwork(game.appid, tile)
        for column in range(columns):
            self.game_grid.setColumnStretch(column, 1)

    def _request_game_artwork(self, appid: str, tile: GameTile | None = None):
        cached = artwork.cached_artwork_path(appid)
        if cached:
            if tile:
                tile.set_artwork(str(cached))
            if self.selected_game and self.selected_game.appid == appid and hasattr(self, "game_detail_art"):
                self.game_detail_art.set_artwork(str(cached))
            return
        if appid in self.artwork_requested or appid in self.artwork_attempted:
            return
        self.artwork_requested.add(appid)
        game = next((item for item in self.games if item.appid == appid), None)
        if game is None:
            return
        task = ArtworkTask(game)
        task.signals.finished.connect(self._artwork_loaded)
        self.artwork_pool.start(task)

    def _artwork_loaded(self, appid: str, path: str):
        self.artwork_requested.discard(appid)
        self.artwork_attempted.add(appid)
        if not path:
            return
        tile = self.game_tiles.get(appid)
        if tile:
            tile.set_artwork(path)
        if self.selected_game and self.selected_game.appid == appid and hasattr(self, "game_detail_art"):
            self.game_detail_art.set_artwork(path)

    def filter_games(self, *_):
        self._populate_game_grid()

    def toggle_favorite(self):
        if self.selected_game:
            self.toggle_favorite_for_appid(self.selected_game.appid)

    def toggle_favorite_for_appid(self, appid: str):
        favorites = set(self.profile_data.get("favorites", []))
        if appid in favorites:
            favorites.remove(appid)
        else:
            favorites.add(appid)
        self.profile_data["favorites"] = sorted(favorites)
        profiles.save_profiles(self.profile_data)
        if self.selected_game and self.selected_game.appid == appid:
            self.favorite_btn.setText("★ Favorited" if appid in favorites else "☆ Favorite")
        self._populate_game_grid()

    def select_game_from_grid(self, appid: str):
        game = next((item for item in self.games if item.appid == appid), None)
        if game:
            self.load_game(game)

    def launch_game_by_appid(self, appid: str):
        self.select_game_from_grid(appid)
        self.launch_selected_game()

    def open_game_from_recent(self, item):
        appid = item.data(Qt.UserRole)
        self.show_page("library")
        self.select_game_from_grid(str(appid))

    def _set_game_detail_enabled(self, enabled: bool):
        for widget in [
            self.launch_editor, self.sharpen_check, self.sharpen_value, self.mangohud_check,
            self.gamemode_check, self.ngx_check, self.record_perf_check, self.preset_combo,
            self.proton_combo, self.generate_btn, self.copy_btn, self.save_profile_btn,
            self.apply_btn, self.launch_game_btn, self.open_game_folder_btn, self.aion2_preset_btn,
            self.favorite_btn, self.build_profile_btn,
        ]:
            widget.setEnabled(enabled)
        if enabled:
            self.record_perf_check.setEnabled(bool(shutil.which("mangohud")))

    def refresh_game_performance(self, appid: str):
        if not hasattr(self, "game_perf_summary"):
            return
        summary = performance.latest_summary(appid)
        if not summary:
            self.game_perf_summary.setText("No recorded session yet · FPS is never estimated.")
            self.game_advice_label.setText("Enable MangoHud logging, play a representative session, then scan the library to import the CSV.")
            return
        def metric(key, suffix=""):
            value = summary.get(key)
            return f"{value:.1f}{suffix}" if isinstance(value, (int, float)) else "—"
        self.game_perf_summary.setText(
            f"AVG FPS  {metric('avg_fps')}   ·   1% LOW  {metric('one_percent_low')}   ·   "
            f"AVG FRAME  {metric('avg_frametime_ms', ' ms')}   ·   GPU TEMP  {metric('max_gpu_temp', ' °C')}"
        )
        gpu = self.monitor.gpu()
        _, ram_total_bytes = self.monitor.memory()
        ram_used_mb = summary.get("avg_ram_mb")
        ram_pct = (ram_used_mb / (ram_total_bytes / (1024 * 1024)) * 100) if ram_total_bytes and ram_used_mb is not None else None
        assessment = performance.assess_bottleneck(
            summary,
            total_vram_mb=(gpu.get("mem_total") if gpu else None),
            ram_used_pct=ram_pct,
        )
        self.game_advice_label.setText(
            f"{assessment['title']} — {assessment['detail']} "
            "This is a heuristic from the recorded capture, not a hardware diagnosis."
        )

    def refresh_performance_history(self):
        if not hasattr(self, "perf_table"):
            return
        summaries = performance.latest_summaries()
        by_appid = {row["appid"]: row for row in summaries}
        self.perf_table.setRowCount(0)
        gpu = self.monitor.gpu()
        for game in self.games:
            row_data = by_appid.get(game.appid)
            if not row_data:
                continue
            assessment = performance.assess_bottleneck(
                row_data,
                total_vram_mb=(gpu.get("mem_total") if gpu else None),
            )
            values = [
                game.name,
                f"{row_data['avg_fps']:.1f}" if row_data.get("avg_fps") is not None else "—",
                f"{row_data['one_percent_low']:.1f}" if row_data.get("one_percent_low") is not None else "—",
                f"{row_data['avg_frametime_ms']:.2f} ms" if row_data.get("avg_frametime_ms") is not None else "—",
                f"{row_data['max_gpu_temp']:.0f} °C" if row_data.get("max_gpu_temp") is not None else "—",
                assessment["title"],
            ]
            index = self.perf_table.rowCount()
            self.perf_table.insertRow(index)
            for column, value in enumerate(values):
                cell = QTableWidgetItem(value)
                cell.setData(Qt.UserRole, game.appid)
                cell.setToolTip(f"{row_data['samples']} samples · {row_data['game_name']}")
                self.perf_table.setItem(index, column, cell)
        self.perf_table.resizeRowsToContents()
        if not summaries and hasattr(self, "performance_info"):
            self.performance_info.setText(
                "No MangoHud CSV sessions imported yet. Enable per-game logging from Game Library and launch a game. "
                "Benchmark files remain local; online uploads are disabled."
            )

    def prepare_recommended_profile(self):
        if not self.selected_game:
            return
        summary = performance.latest_summary(self.selected_game.appid)
        gpu = self.monitor.gpu()
        assessment = performance.assess_bottleneck(summary, total_vram_mb=(gpu.get("mem_total") if gpu else None))
        if shutil.which("gamemoderun") and assessment["kind"] != "gpu":
            self.gamemode_check.setChecked(True)
        if shutil.which("mangohud"):
            self.mangohud_check.setChecked(True)
            self.record_perf_check.setChecked(True)
        self.generate_launch_options()
        QMessageBox.information(
            self, "Recommended launch profile prepared",
            "The Cockpit prepared reversible GameMode/MangoHud options where available. "
            "Review the command, then choose Save Profile or Apply to Steam yourself. "
            "Graphics settings and driver controls are not changed automatically."
        )

    def load_game(self, game: steam.SteamGame):
        self.selected_game = game
        launch, proton_tool = steam.read_game_settings(game)
        self._loading_game = True
        profile = self.profile_data.get("games", {}).get(game.appid)
        if profile:
            launch = profile.get("launch_options", launch)
            proton_tool = profile.get("proton_tool", proton_tool)
        self.launch_editor.setPlainText(launch)
        self.game_name.setText(game.name)
        self.game_meta.setText(f"AppID {game.appid}  ·  {game.path}\n" + ("Saved local profile loaded" if profile else "Loaded from Steam localconfig.vdf"))
        cached = artwork.cached_artwork_path(game.appid)
        self.game_detail_art.set_artwork(str(cached) if cached else None)
        if not cached:
            self._request_game_artwork(game.appid)
        self.proton_combo.clear()
        self.proton_combo.addItem("Steam default")
        for tool in steam.installed_compat_tools():
            self.proton_combo.addItem(tool)
        if proton_tool:
            idx = self.proton_combo.findText(proton_tool)
            if idx < 0:
                self.proton_combo.addItem(f"{proton_tool} (not detected)")
                idx = self.proton_combo.count() - 1
            self.proton_combo.setCurrentIndex(idx)
        else:
            self.proton_combo.setCurrentIndex(0)
        self.sharpen_check.setChecked("__GL_SHARPEN_ENABLE=1" in launch)
        match = re.search(r"__GL_SHARPEN_VALUE=(\d+)", launch)
        if match:
            self.sharpen_value.setValue(int(match.group(1)))
        self.mangohud_check.setChecked("mangohud" in launch.lower())
        self.gamemode_check.setChecked("gamemoderun" in launch.lower())
        self.ngx_check.setChecked("PROTON_ENABLE_NGX_UPDATER=1" in launch)
        self.record_perf_check.setChecked(bool(profile.get("record_performance", False)) if profile else "MANGOHUD_CONFIGFILE=" in launch)
        preset_match = re.search(r"DXVK_NVAPI_DRS_NGX_DLSS_SR_OVERRIDE_RENDER_PRESET_SELECTION=([^\s]+)", launch)
        if preset_match:
            idx = self.preset_combo.findData(preset_match.group(1))
            if idx >= 0:
                self.preset_combo.setCurrentIndex(idx)
        self._loading_game = False
        self._set_game_detail_enabled(True)
        self.favorite_btn.setText("★ Favorited" if game.appid in set(self.profile_data.get("favorites", [])) else "☆ Favorite")
        self.aion2_preset_btn.setVisible(game.appid == "141207476")
        for appid, tile in self.game_tiles.items():
            tile.set_selected(appid == game.appid)
        self.refresh_game_performance(game.appid)
        self.refresh_stats()

    def load_aion2_profile(self):
        if not self.selected_game or self.selected_game.appid != "141207476": return
        launcher = str(Path.home() / ".local/bin/a2qlinux-steam")
        options = (
            "__GL_SHARPEN_ENABLE=1 __GL_SHARPEN_VALUE=40 "
            "PROTON_ENABLE_NGX_UPDATER=1 "
            "DXVK_NVAPI_DRS_NGX_DLSS_SR_OVERRIDE=on "
            "DXVK_NVAPI_DRS_SL_DLSS_OVERRIDE=on "
            "DXVK_NVAPI_DRS_NGX_DLSS_SR_OVERRIDE_RENDER_PRESET_SELECTION=render_preset_k "
            f"{launcher} mangohud %command%"
        )
        self.launch_editor.setPlainText(options)
        self.sharpen_check.setChecked(True); self.sharpen_value.setValue(40)
        self.mangohud_check.setChecked(True); self.gamemode_check.setChecked(False); self.ngx_check.setChecked(True)
        idx = self.preset_combo.findData("render_preset_k")
        if idx >= 0: self.preset_combo.setCurrentIndex(idx)
        QMessageBox.information(self, "AION 2 profile loaded", "Loaded your known AION 2 setup: DLSS preset K, NVIDIA sharpening 40, NGX updater and your A2Q launcher with MangoHud. Review it, then save or apply to Steam. No debug indicators are included.")

    def launch_selected_game(self):
        if not self.selected_game: return
        uri = f"steam://rungameid/{self.selected_game.appid}"
        try:
            subprocess.Popen(["xdg-open", uri], start_new_session=True)
        except OSError as exc:
            QMessageBox.warning(self, "Couldn't launch game", str(exc))

    def open_selected_game_folder(self):
        if not self.selected_game: return
        if not self.selected_game.path.exists():
            QMessageBox.warning(self, "Game folder not found", str(self.selected_game.path)); return
        try:
            subprocess.Popen(["xdg-open", str(self.selected_game.path)], start_new_session=True)
        except OSError as exc:
            QMessageBox.warning(self, "Couldn't open folder", str(exc))

    def generate_launch_options(self):
        if not self.selected_game: return
        current = self.launch_editor.toPlainText().strip()
        managed = [r"__GL_SHARPEN_ENABLE=\S+", r"__GL_SHARPEN_VALUE=\S+", r"PROTON_ENABLE_NGX_UPDATER=\S+",
                   r"DXVK_NVAPI_DRS_NGX_DLSS_SR_OVERRIDE=\S+", r"DXVK_NVAPI_DRS_SL_DLSS_OVERRIDE=\S+",
                   r"DXVK_NVAPI_DRS_NGX_DLSS_SR_OVERRIDE_RENDER_PRESET_SELECTION=\S+",
                   r"DXVK_NVAPI_SET_NGX_DEBUG_OPTIONS=\S+", r"ENABLE_VKBASALT=\S+"]
        current = re.sub(r"MANGOHUD_CONFIGFILE=(?:\"[^\"]*\"|'[^']*'|\S+)", "", current)
        for pattern in managed: current = re.sub(pattern, "", current)
        current = re.sub(r"\s+", " ", current).strip()
        prefix = []
        if self.sharpen_check.isChecked(): prefix += ["__GL_SHARPEN_ENABLE=1", f"__GL_SHARPEN_VALUE={self.sharpen_value.value()}"]
        if self.ngx_check.isChecked(): prefix.append("PROTON_ENABLE_NGX_UPDATER=1")
        preset = self.preset_combo.currentData()
        if preset: prefix += ["DXVK_NVAPI_DRS_NGX_DLSS_SR_OVERRIDE=on", "DXVK_NVAPI_DRS_SL_DLSS_OVERRIDE=on", f"DXVK_NVAPI_DRS_NGX_DLSS_SR_OVERRIDE_RENDER_PRESET_SELECTION={preset}"]
        if self.record_perf_check.isChecked():
            if not shutil.which("mangohud"):
                QMessageBox.warning(self, "MangoHud missing", "Install MangoHud from Gaming Tools before enabling per-game logging.")
                return
            config_path = performance.write_mangohud_config(self.selected_game.appid)
            prefix.append(f"MANGOHUD_CONFIGFILE={shlex.quote(str(config_path))}")
        if not current: current = "%command%"
        for wrapper, checked in [("mangohud", self.mangohud_check.isChecked() or self.record_perf_check.isChecked()), ("gamemoderun", self.gamemode_check.isChecked())]:
            if checked and wrapper not in current.lower():
                current = current.replace("%command%", f"{wrapper} %command%") if "%command%" in current else f"{wrapper} {current} %command%"
        self.launch_editor.setPlainText(" ".join(prefix + [current]).strip())

    def copy_launch_options(self):
        QApplication.clipboard().setText(self.launch_editor.toPlainText()); QMessageBox.information(self, "Copied", "Launch options copied.")

    def save_game_profile(self):
        if not self.selected_game: return
        self.profile_data.setdefault("games", {})[self.selected_game.appid] = {"name": self.selected_game.name, "launch_options": self.launch_editor.toPlainText(), "proton_tool": self.proton_combo.currentText().replace(" (not detected)", ""), "record_performance": self.record_perf_check.isChecked()}
        profiles.save_profiles(self.profile_data); QMessageBox.information(self, "Saved", f"Saved local profile for {self.selected_game.name}. Steam has not been changed.")

    def apply_to_steam(self):
        if not self.selected_game: return
        if steam.detect_steam_running(): QMessageBox.warning(self, "Close Steam first", "Fully exit Steam, including its tray icon, before applying settings."); return
        if self.record_perf_check.isChecked() and "MANGOHUD_CONFIGFILE=" not in self.launch_editor.toPlainText():
            self.generate_launch_options()
            if "MANGOHUD_CONFIGFILE=" not in self.launch_editor.toPlainText():
                return
        proton = self.proton_combo.currentText().replace(" (not detected)", "")
        try: backups = steam.write_game_settings(self.selected_game, self.launch_editor.toPlainText(), proton)
        except Exception as exc: QMessageBox.critical(self, "Steam update failed", str(exc)); return
        QMessageBox.information(self, "Steam updated", f"Updated {self.selected_game.name}.\n\nBackups:\n" + "\n".join(map(str, backups)))
        self.refresh_stats()

    # ---------- profiles ----------
    def refresh_profiles(self):
        if not hasattr(self, "profile_list"): return
        self.profile_data = profiles.load_profiles(); self.profile_list.clear()
        for name in sorted(self.profile_data.get("templates", {}), key=str.lower): self.profile_list.addItem(name)
        if not self.profile_data.get("templates"): self.profile_desc.setText("No reusable templates yet. Select a game in the Game Library and save its settings as a profile.")

    def save_template_profile(self):
        if not self.selected_game: QMessageBox.information(self, "Select a game", "Open Game Library and select a game first."); return
        name = self.profile_name.text().strip()
        if not name: QMessageBox.warning(self, "Name required", "Enter a profile name."); return
        self.profile_data.setdefault("templates", {})[name] = {"launch_options": self.launch_editor.toPlainText(), "proton_tool": self.proton_combo.currentText().replace(" (not detected)", ""), "source_game": self.selected_game.name, "record_performance": self.record_perf_check.isChecked()}
        profiles.save_profiles(self.profile_data); self.profile_name.clear(); self.refresh_profiles()

    def describe_template(self, current, previous=None):
        if not current: return
        data = self.profile_data.get("templates", {}).get(current.text(), {})
        self.profile_desc.setText(f"From: {data.get('source_game', 'Unknown game')}\n\n{data.get('launch_options', '')}")

    def load_selected_template_into_game(self):
        item = self.profile_list.currentItem()
        if not item: return
        if not self.selected_game: QMessageBox.information(self, "Select a game", "Select a destination game in Game Library first."); return
        data = self.profile_data.get("templates", {}).get(item.text(), {})
        self.launch_editor.setPlainText(data.get("launch_options", "")); self.record_perf_check.setChecked(bool(data.get("record_performance", False))); proton = data.get("proton_tool", "Steam default")
        idx = self.proton_combo.findText(proton)
        if idx < 0 and proton != "Steam default": self.proton_combo.addItem(proton + " (not detected)"); idx = self.proton_combo.count() - 1
        if idx >= 0: self.proton_combo.setCurrentIndex(idx)
        self.show_page("library"); QMessageBox.information(self, "Profile loaded", f"Loaded '{item.text()}'. Review settings and apply to Steam when ready.")

    def copy_selected_template(self):
        item = self.profile_list.currentItem()
        if item: QApplication.clipboard().setText(self.profile_data.get("templates", {}).get(item.text(), {}).get("launch_options", "")); QMessageBox.information(self, "Copied", "Profile launch options copied.")

    def delete_selected_template(self):
        item = self.profile_list.currentItem()
        if not item: return
        if QMessageBox.question(self, "Delete profile", f"Delete '{item.text()}'?") != QMessageBox.Yes: return
        self.profile_data.get("templates", {}).pop(item.text(), None); profiles.save_profiles(self.profile_data); self.refresh_profiles()

    # ---------- tool install / launch ----------
    def refresh_tools(self):
        if not self.tool_cards: return
        installed = system_tools.installed_package_set()
        installed_count = 0
        for tool_id, entry in self.tool_cards.items():
            tool = entry["tool"]; state = system_tools.detect_tool(tool, installed)
            entry["optional"].setVisible(bool(tool.get("optional_packages")) and state["installed"] and bool(state["optional_missing"]))
            entry["optional"].setToolTip("Install optional packages: " + ", ".join(state["optional_missing"]))
            if state["installed"]:
                installed_count += 1; entry["status"].setText("● INSTALLED"); entry["status"].setStyleSheet("color:#66e0bd;font-size:10px;font-weight:950")
                can_launch = bool(tool.get("launch") and shutil.which(tool["launch"])) or bool(state.get("flatpak_installed"))
                entry["action"].setText("Open tool" if can_launch else ("Detected" if tool["kind"] == "local" else "Installed"))
                entry["action"].setEnabled(can_launch or bool(tool.get("warning")))
            else:
                entry["status"].setText("○ NOT INSTALLED"); entry["status"].setStyleSheet("color:#f2bb7d;font-size:10px;font-weight:950")
                entry["action"].setText("Install AUR" if tool["kind"] == "aur" else "Install")
                entry["action"].setEnabled(tool["kind"] in ("repo", "aur", "flatpak"))
        self.tools_count.setText(f"{installed_count} / {len(self.tool_cards)} tools installed")
        self.filter_tool_cards()

    def filter_tool_cards(self, *_):
        if not hasattr(self, "tool_search"): return
        query = self.tool_search.text().strip().lower(); category = self.tool_category.currentText()
        for i, (tool_id, entry) in enumerate(self.tool_cards.items()):
            tool = entry["tool"]
            visible = (category == "All tools" or tool["category"] == category) and (not query or query in tool["name"].lower() or query in tool["summary"].lower() or query in tool["category"].lower())
            entry["widget"].setVisible(visible)

    def install_optional_tool_support(self, tool_id: str):
        entry = self.tool_cards.get(tool_id)
        if not entry: return
        tool = entry["tool"]
        state = system_tools.detect_tool(tool, system_tools.installed_package_set())
        packages = state.get("optional_missing", [])
        if not packages: return
        ok, message = system_tools.install_optional_packages(tool, packages)
        if ok: QMessageBox.information(self, "Optional support installer opened", message + "\n\nThe packages are optional and may require the multilib repository.")
        else: QMessageBox.warning(self, "Couldn't open installer", message)

    def tool_action(self, tool_id: str):
        entry = self.tool_cards.get(tool_id)
        if not entry: return
        tool = entry["tool"]; installed = system_tools.detect_tool(tool, system_tools.installed_package_set())["installed"]
        if installed:
            binary = tool.get("launch", "")
            if binary and shutil.which(binary) and tool.get("launch_terminal"):
                ok, message = system_tools.open_terminal_command([binary], f"Launch {tool['name']}")
                if not ok: QMessageBox.warning(self, "Couldn't open tool", message)
            elif binary and shutil.which(binary):
                try: subprocess.Popen([binary], start_new_session=True)
                except OSError as exc: QMessageBox.warning(self, "Couldn't launch tool", str(exc))
            elif tool.get("flatpak_id") and shutil.which("flatpak") and system_tools.flatpak_installed(tool["flatpak_id"]):
                try: subprocess.Popen(["flatpak", "run", tool["flatpak_id"]], start_new_session=True)
                except OSError as exc: QMessageBox.warning(self, "Couldn't launch Flatpak", str(exc))
            elif tool.get("warning"):
                QMessageBox.warning(self, tool["name"], tool["detail"])
            else: QMessageBox.information(self, tool["name"], "This item is detected locally. It does not expose a standalone launcher.")
            return
        if tool.get("warning"):
            answer = QMessageBox.warning(self, "Advanced tool warning", tool["detail"] + "\n\nDo you still want to open the AUR install terminal?", QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes: return
        ok, message = system_tools.install_tool(tool)
        if ok: QMessageBox.information(self, "Installer opened", message + "\n\nAfter it completes, click Rescan tools.")
        else: QMessageBox.warning(self, "Can't start installer", message)

    # ---------- helpers ----------
    def open_mangohud_folder(self):
        path = Path.home() / ".config/MangoHud"; path.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["xdg-open", str(path)])

    def open_local_folder(self, path: Path):
        try:
            path.mkdir(parents=True, exist_ok=True)
            subprocess.Popen(["xdg-open", str(path)], start_new_session=True)
        except OSError as exc:
            QMessageBox.warning(self, "Couldn't open folder", str(exc))

    def open_tool_config(self):
        path = Path.home() / ".config/MangoHud"; path.mkdir(parents=True, exist_ok=True)
        subprocess.Popen(["xdg-open", str(path)])


def main():
    app = QApplication(sys.argv); app.setApplicationName(APP_NAME); app.setOrganizationName("CachyOS Gaming Cockpit")
    app.setStyle("Fusion"); app.setFont(QFont("Inter", 10))
    window = MainWindow(); window.show(); sys.exit(app.exec())


if __name__ == "__main__":
    main()
