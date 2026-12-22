"""ScreenRest 2.0 — local Windows break reminders. Python 3.10+."""
import ctypes
import json
import math
import os
import sys
import time
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QRectF, QLockFile, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSpinBox, QCheckBox, QSystemTrayIcon, QMenu, QMessageBox, QDialog,
    QFrame, QStackedWidget, QScrollArea, QProgressBar, QButtonGroup,
    QGridLayout,
)

VERSION = '2.0.1'
DATA = Path(os.environ.get('APPDATA', str(Path.home()))) / 'ScreenRest'
DEFAULT = dict(eye=20, movement=60, duration=20, movement_duration=120,
               sound=True, reduced=False, idle=True)
LIMITS = dict(eye=(1, 180), duration=(10, 120), movement=(5, 240),
              movement_duration=(30, 600))
OUTCOMES = ('completed', 'snoozed', 'skipped')
ACCENT = '#B8F4CF'



class Clock:
    """Accumulate active time; ignore sleep gaps, pauses and idle periods."""
    def __init__(self):
        self.eye = self.move = 0.0
        self.snooze_until = 0.0

    def advance(self, delta, active=True):
        if active and 0 <= delta <= 5:
            self.eye += delta
            self.move += delta

    def due(self, now, settings):
        if now < self.snooze_until:
            return None
        if self.move >= settings['movement'] * 60:
            return 'movement'
        if self.eye >= settings['eye'] * 60:
            return 'eye'
        return None

    def reset(self, kind):
        self.eye = 0
        if kind == 'movement':
            self.move = 0
        self.snooze_until = 0


def idle_seconds():
    if sys.platform != 'win32':
        return 0
    class LASTINPUTINFO(ctypes.Structure):
        _fields_ = [('cbSize', ctypes.c_uint), ('dwTime', ctypes.c_uint32)]
    info = LASTINPUTINFO()
    info.cbSize = ctypes.sizeof(info)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    tick = ctypes.windll.kernel32.GetTickCount()
    return ((tick - info.dwTime) & 0xffffffff) / 1000


def format_time(seconds):
    seconds = max(0, math.ceil(seconds))
    return f'{seconds // 60:02}:{seconds % 60:02}'


def duration_text(seconds):
    minutes, rest = divmod(seconds, 60)
    if not minutes:
        return f'{rest} sec'
    return f'{minutes} min' + (f' {rest} sec' if rest else '')


def load_settings():
    settings = DEFAULT.copy()
    try:
        saved = json.loads((DATA / 'settings.json').read_text(encoding='utf-8'))
        if isinstance(saved, dict):
            for key, default in DEFAULT.items():
                value = saved.get(key, default)
                if type(default) is bool:
                    settings[key] = value if type(value) is bool else default
                elif type(value) is int:
                    low, high = LIMITS[key]
                    settings[key] = max(low, min(high, value))
    except (OSError, ValueError, UnicodeError):
        pass
    return settings


def load_history():
    try:
        raw = json.loads((DATA / 'history.json').read_text(encoding='utf-8'))
        if isinstance(raw, dict):
            clean = {}
            for day, counts in raw.items():
                try:
                    date.fromisoformat(day)
                except (ValueError, TypeError):
                    continue
                if isinstance(counts, dict):
                    clean[day] = {key: count for key, count in counts.items()
                                  if key in OUTCOMES and type(count) is int and count >= 0}
            return clean
    except (OSError, ValueError, UnicodeError):
        pass
    return {}


def draw_symbol(p, kind, color, size):
    """Small vector symbols painted by Qt; crisp at any display scale."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 48, size / 48)
    p.setPen(QPen(QColor(color), 2.8, Qt.PenStyle.SolidLine,
                  Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if kind == 'eye':
        from PySide6.QtGui import QPainterPath
        path = QPainterPath(QPointF(5, 24))
        path.quadTo(24, 4, 43, 24)
        path.quadTo(24, 44, 5, 24)
        p.drawPath(path)
        p.drawEllipse(QRectF(18, 18, 12, 12))
    elif kind == 'movement':
        p.drawEllipse(QRectF(20, 4, 8, 8))
        p.drawLine(24, 15, 24, 29)
        p.drawLine(24, 18, 11, 13)
        p.drawLine(24, 18, 37, 13)
        p.drawLine(24, 29, 13, 43)
        p.drawLine(24, 29, 35, 43)
    p.restore()


def symbol_pixmap(kind, size=48, background='#274136', foreground=ACCENT):
    pix = QPixmap(size * 2, size * 2)
    pix.setDevicePixelRatio(2)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(background))
    p.drawRoundedRect(QRectF(0, 0, size, size), size * .29, size * .29)
    p.translate(size * .20, size * .20)
    draw_symbol(p, kind, foreground, size * .60)
    p.end()
    return pix


def icon():
    return QIcon(symbol_pixmap('eye', 64, '#B8F4CF', '#163125'))


def label(text='', role='', wrap=False):
    item = QLabel(text)
    if role:
        item.setObjectName(role)
    item.setWordWrap(wrap)
    return item


def button(text, callback=None, role='secondary'):
    item = QPushButton(text)
    item.setProperty('role', role)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    if callback:
        item.clicked.connect(callback)
    return item


def card():
    item = QFrame()
    item.setObjectName('card')
    layout = QVBoxLayout(item)
    layout.setContentsMargins(20, 18, 20, 18)
    layout.setSpacing(10)
    return item, layout


def divider():
    line = QFrame()
    line.setObjectName('divider')
    line.setFixedHeight(1)
    return line


def scroll_page():
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    body = QWidget()
    body.setObjectName('page')
    layout = QVBoxLayout(body)
    layout.setContentsMargins(0, 0, 8, 3)
    layout.setSpacing(16)
    scroll.setWidget(body)
    return scroll, layout


class TimerCard(QFrame):
    def __init__(self, kind, callback):
        super().__init__()
        self.kind = kind
        self.setObjectName('card')
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(12)
        art = QLabel()
        art.setPixmap(symbol_pixmap(kind, 44))
        head.addWidget(art)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        titles.addWidget(label('Eye break' if kind == 'eye' else 'Movement break', 'cardTitle'))
        self.schedule = label('', 'muted')
        titles.addWidget(self.schedule)
        head.addLayout(titles, 1)
        layout.addLayout(head)
        self.count = label('00:00', 'timerNumber')
        self.count.setAccessibleName('Time until next ' + kind + ' break')
        layout.addWidget(self.count)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1000)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(7)
        self.progress.setAccessibleName(kind.capitalize() + ' work interval progress')
        layout.addWidget(self.progress)
        self.caption = label('Until reminder', 'muted', True)
        self.caption.setMinimumHeight(23)
        layout.addWidget(self.caption)
        self.action = button('Take eye break' if kind == 'eye' else 'Take movement break',
                             callback, 'primary' if kind == 'eye' else 'secondary')
        layout.addWidget(self.action)

    def update_timer(self, elapsed, interval, duration, state, snooze):
        total = interval * 60
        remaining = max(0, total - elapsed)
        self.count.setText(format_time(remaining))
        self.schedule.setText(f'Every {interval} min  ·  {duration_text(duration)} break')
        self.progress.setValue(min(1000, int(1000 * elapsed / total)))
        if state == 'break':
            message = 'Work timer on hold during break'
        elif state in ('paused', 'idle'):
            message = 'Work timer paused'
        elif state == 'snoozed':
            message = 'Due after snooze' if remaining <= snooze else 'Active work time remaining'
        elif remaining <= 0:
            message = 'Reminder due'
        else:
            message = 'Active work time remaining'
        self.caption.setText(message)
        self.action.setEnabled(state != 'break')


class Illustration(QWidget):
    """A brief, optional preview. Animation runs only while visible."""
    def __init__(self, kind, reduced=False):
        super().__init__()
        self.kind = kind
        self.phase = 0.0
        self.reduced = reduced
        self.setMinimumHeight(104)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)

    def showEvent(self, event):
        if not self.reduced:
            self.timer.start(40)
        super().showEvent(event)

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def animate(self):
        if not self.reduced:
            self.phase += .04
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(.72, .72)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#1D382C'))
        p.drawEllipse(QRectF(-67, -67, 134, 134))
        p.setPen(QPen(QColor(ACCENT), 4, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if self.kind == 'movement':
            lift = 12 * math.sin(self.phase * 1.5)
            p.drawEllipse(QRectF(-13, -62, 26, 26))
            p.drawLine(0, -31, 0, 20)
            p.drawLine(0, -20, -40, int(-35 - lift))
            p.drawLine(0, -20, 40, int(-35 - lift))
            p.drawLine(0, 20, -27, 60)
            p.drawLine(0, 20, 27, 60)
        elif self.kind == 'blink':
            cycle = self.phase % 4.0
            openness = 1.0 if cycle < 3.2 else max(.03, abs((cycle - 3.6) / .4))
            for x in [-42, 42]:
                p.drawEllipse(QRectF(x - 26, -17 * openness, 52, 34 * openness))
                if openness > .4:
                    radius = min(7, max(0, 17 * openness - 4))
                    p.drawEllipse(QRectF(x - radius, -radius, 2 * radius, 2 * radius))
        else:
            p.drawLine(-55, 22, 55, 22)
            p.drawLine(-52, 22, -18, -23)
            p.drawLine(-18, -23, 8, 22)
            p.drawLine(1, 8, 28, -29)
            p.drawLine(28, -29, 53, 22)
            p.drawEllipse(QRectF(32, -40, 13, 13))
        p.end()


class Ring(QWidget):
    def __init__(self):
        super().__init__()
        self.fraction = 1.0
        self.setFixedSize(126, 126)

    def set_fraction(self, value):
        self.fraction = max(0.0, min(1.0, value))
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(8, 8, self.width() - 16, self.height() - 16)
        p.setPen(QPen(QColor('#31443B'), 6, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        p.drawEllipse(rect)
        p.setPen(QPen(QColor(ACCENT), 6, Qt.PenStyle.SolidLine,
                      Qt.PenCapStyle.RoundCap))
        p.drawArc(rect, 90 * 16, int(-360 * 16 * self.fraction))
        p.end()


class BreakDialog(QDialog):
    def __init__(self, owner, kind):
        # Non-modal dialog: work can continue until the user chooses to start.
        super().__init__(owner)
        self.owner = owner
        self.kind = kind
        self.started = None
        self.elapsed = 0.0
        self.last_tick = None
        self.finished_once = False
        self.duration = owner.settings['duration' if kind == 'eye' else 'movement_duration']
        self.setWindowTitle('ScreenRest — Eye break' if kind == 'eye' else 'ScreenRest — Movement break')
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        self.setMinimumWidth(440)
        self.resize(500, 448)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 23, 26, 23)
        layout.setSpacing(12)
        header = QHBoxLayout()
        mark = QLabel()
        mark.setPixmap(symbol_pixmap(kind, 40))
        header.addWidget(mark)
        heading = QVBoxLayout()
        heading.setSpacing(3)
        heading.addWidget(label('Eye break' if kind == 'eye' else 'Movement break', 'cardTitle'))
        self.stage = label('Ready to start', 'muted')
        heading.addWidget(self.stage)
        header.addLayout(heading, 1)
        layout.addLayout(header)
        layout.addWidget(divider())
        self.title = label('Give your eyes a moment' if kind == 'eye' else 'Time to get moving',
                           'dialogTitle', True)
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title)
        self.visual = QStackedWidget()
        self.visual.setFixedHeight(140)
        self.art = Illustration('blink' if kind == 'eye' else 'movement', owner.settings['reduced'])
        self.visual.addWidget(self.art)
        timer_page = QWidget()
        timer_layout = QVBoxLayout(timer_page)
        timer_layout.setContentsMargins(0, 0, 0, 0)
        self.ring = Ring()
        ring_layout = QVBoxLayout(self.ring)
        ring_layout.setContentsMargins(13, 13, 13, 13)
        ring_layout.setSpacing(0)
        self.count = label(format_time(self.duration), 'breakNumber')
        self.count.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.count.setAccessibleName('Break time remaining')
        ring_layout.addWidget(self.count)
        timer_layout.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignCenter)
        self.visual.addWidget(timer_page)
        layout.addWidget(self.visual)
        self.instruction = label(
            'Blink gently, then look at something about 6 metres (20 feet) away.'
            if kind == 'eye' else 'Stand up and move around at a comfortable pace.',
            'bodyText', True)
        self.instruction.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.instruction.setMinimumHeight(48)
        layout.addWidget(self.instruction)
        self.start = button(f'Start break  ·  {duration_text(self.duration)}', self.begin, 'primary')
        self.start.setDefault(True)
        layout.addWidget(self.start)
        actions = QHBoxLayout()
        self.snooze = button('Snooze 5 min', lambda: self.finish('snoozed'))
        self.skip = button('Skip this break', lambda: self.finish('skipped'), 'quiet')
        self.skip.setAutoDefault(False)
        self.snooze.setAutoDefault(False)
        self.skip.setToolTip('Ends this reminder and counts it as skipped.')
        self.snooze.setToolTip('Delay all reminders by five minutes. Escape does the same.')
        actions.addWidget(self.snooze, 1)
        actions.addWidget(self.skip, 1)
        layout.addLayout(actions)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.start.setFocus()

    def begin(self):
        if self.started is not None or self.finished_once:
            return
        self.started = time.monotonic()
        self.last_tick = self.started
        self.duration = self.owner.settings['duration' if self.kind == 'eye' else 'movement_duration']
        self.start.setDefault(False)
        self.start.setEnabled(False)
        self.start.hide()
        self.timer.start(100)
        self.stage.setText('In progress')
        self.title.setText('Look away from the screen' if self.kind == 'eye' else 'Enjoy your movement break')
        self.count.setText(format_time(self.duration))
        self.visual.setCurrentIndex(1)
        self.ring.set_fraction(1.0)
        if self.kind == 'eye':
            self.instruction.setText('You can look away now. ' +
                                     ('A sound marks the end.' if self.owner.settings['sound']
                                      else 'Return when the timer finishes.'))
        else:
            self.instruction.setText('Take a comfortable walk or stretch. You can leave the screen.')
        self.skip.setText('End early')
        self.skip.setDefault(False)
        self.owner.tick()

    def tick(self):
        if self.started is None or self.finished_once:
            return
        now = time.monotonic()
        delta = now - self.last_tick
        self.last_tick = now
        if 0 <= delta <= 5:
            self.elapsed += delta
        remaining = max(0, self.duration - self.elapsed)
        self.count.setText(format_time(remaining))
        self.ring.set_fraction((math.ceil(remaining) if self.owner.settings['reduced']
                                else remaining) / self.duration)
        if self.elapsed >= self.duration:
            self.finish('completed')

    def finish(self, result):
        if self.finished_once:
            return
        self.finished_once = True
        self.timer.stop()
        self.art.timer.stop()
        self.owner.break_finished(self.kind, result)
        self.accept()

    def reject(self):
        self.finish('snoozed')


class Window(QWidget):
    def __init__(self):
        super().__init__()
        DATA.mkdir(parents=True, exist_ok=True)
        self.settings = load_settings()
        self.history = load_history()
        self.clock = Clock()
        self.paused = False
        self.pause_until = None
        self.dialog = None
        self.last = time.monotonic()
        self.tray_notice_shown = False
        self.controls = {}
        self._settings_initializing = True
        self._activity_snapshot = None
        self.setWindowTitle('ScreenRest')
        self.setWindowIcon(icon())
        space = self.screen().availableGeometry()
        self.setMinimumSize(720, 500)
        self.resize(min(910, max(720, space.width() - 48)),
                    min(715, max(500, space.height() - 72)))
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 14)
        root.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(12)
        logo = QLabel()
        logo.setPixmap(symbol_pixmap('eye', 46, '#B8F4CF', '#163125'))
        header.addWidget(logo)
        brand = QVBoxLayout()
        brand.setSpacing(1)
        brand.addWidget(label('ScreenRest', 'brand'))
        brand.addWidget(label('Break reminders', 'muted'))
        header.addLayout(brand, 1)
        self.status = label('Reminders active', 'status')
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setMinimumWidth(160)
        header.addWidget(self.status)
        root.addLayout(header)

        nav = QHBoxLayout()
        nav.setSpacing(7)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav = []
        for i, title in enumerate(('Overview', 'Activity', 'Preferences')):
            item = button(title, lambda checked=False, i=i: self.show_page(i), 'nav')
            item.setCheckable(True)
            self.nav_group.addButton(item, i)
            nav.addWidget(item)
            self.nav.append(item)
        self.nav[0].setChecked(True)
        nav.addStretch(1)
        tips = button('Desk comfort', self.show_tips, 'quiet')
        nav.addWidget(tips)
        root.addLayout(nav)
        root.addWidget(divider())

        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)
        self.build_overview()
        self.build_activity()
        self.build_preferences()

        footer = QHBoxLayout()
        self.note = label('Close to keep reminders in the system tray. Right-click the tray icon to quit.'
                          if QSystemTrayIcon.isSystemTrayAvailable() else
                          'The system tray is unavailable. Closing this window quits ScreenRest.', 'muted', True)
        footer.addWidget(self.note, 1)
        footer.addWidget(label(f'v{VERSION}', 'muted'))
        root.addLayout(footer)

        self.tray = QSystemTrayIcon(icon(), self)
        menu = QMenu(self)
        menu.addAction('Open ScreenRest', self.reveal)
        menu.addSeparator()
        menu.addAction('Eye break now', lambda: self.open_break('eye'))
        menu.addAction('Movement break now', lambda: self.open_break('movement'))
        menu.addSeparator()
        self.pause_action = menu.addAction('Pause reminders', self.toggle_pause)
        pause_menu = menu.addMenu('Pause for...')
        for minutes in (15, 30, 60):
            pause_menu.addAction(f'{minutes} minutes', lambda checked=False, m=minutes: self.pause_for(m))
        menu.addSeparator()
        menu.addAction('Quit ScreenRest', QApplication.instance().quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(lambda reason: self.reveal() if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick) else None)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self._settings_initializing = False
        self.update_dirty()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(500)
        self.tick()

    def show_page(self, index):
        self.nav[index].setChecked(True)
        self.nav[index].setFocus()
        self.pages.setCurrentIndex(index)
        if index == 1:
            self.refresh_activity(force=True)

    def build_overview(self):
        page, layout = scroll_page()
        self.pages.addWidget(page)
        heading = QHBoxLayout()
        heading.addWidget(label('Your break schedule', 'sectionTitle'), 1)
        self.pause = button('Pause reminders', self.toggle_pause)
        heading.addWidget(self.pause)
        pause_for = button('Pause for…')
        menu = QMenu(pause_for)
        for minutes in (15, 30, 60):
            menu.addAction(f'{minutes} minutes', lambda checked=False, m=minutes: self.pause_for(m))
        pause_for.setMenu(menu)
        heading.addWidget(pause_for)
        layout.addLayout(heading)
        cards = QHBoxLayout()
        cards.setSpacing(14)
        self.eye_card = TimerCard('eye', lambda: self.open_break('eye'))
        self.move_card = TimerCard('movement', lambda: self.open_break('movement'))
        cards.addWidget(self.eye_card, 1)
        cards.addWidget(self.move_card, 1)
        layout.addLayout(cards)
        self.state_line = label('', 'bodyText', True)
        status_row = QHBoxLayout()
        status_row.addWidget(self.state_line, 1)
        self.cancel_snooze = button('Cancel snooze', self.end_snooze, 'quiet')
        status_row.addWidget(self.cancel_snooze)
        self.return_to_break = button('Show break', self.show_break, 'quiet')
        status_row.addWidget(self.return_to_break)
        layout.addLayout(status_row)
        row = QHBoxLayout()
        row.addWidget(label('Today', 'sectionTitle'), 1)
        row.addWidget(button('View activity', lambda: self.show_page(1), 'quiet'))
        layout.addLayout(row)
        stats, stats_layout = card()
        grid = QHBoxLayout()
        grid.setSpacing(16)
        self.today_labels = {}
        for key, title in (('completed', 'Completed'), ('snoozed', 'Snoozed'), ('skipped', 'Skipped')):
            col = QVBoxLayout()
            col.setSpacing(3)
            value = label('0', 'metric')
            self.today_labels[key] = value
            col.addWidget(value)
            col.addWidget(label(title, 'muted'))
            grid.addLayout(col, 1)
        stats_layout.addLayout(grid)
        layout.addWidget(stats)
        layout.addStretch(1)

    def build_activity(self):
        page, layout = scroll_page()
        self.pages.addWidget(page)
        layout.addWidget(label('Last 7 days', 'sectionTitle'))
        layout.addWidget(label('A record of timer outcomes, not a measure of your health.', 'muted', True))
        stats, sl = card()
        summary = QHBoxLayout()
        self.week_labels = {}
        for key, title in (('completed', 'Completed'), ('snoozed', 'Snoozed'), ('skipped', 'Skipped')):
            col = QVBoxLayout()
            col.setSpacing(3)
            val = label('0', 'metric')
            self.week_labels[key] = val
            col.addWidget(val)
            col.addWidget(label(title, 'muted'))
            summary.addLayout(col, 1)
        sl.addLayout(summary)
        layout.addWidget(stats)
        table, tl = card()
        grid = QGridLayout()
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(10)
        for col, title in enumerate(('Date', 'Completed', 'Snoozed', 'Skipped')):
            head = label(title, 'muted')
            if col:
                head.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(head, 0, col)
        self.activity_rows = []
        for n in range(7):
            row = []
            grid.addWidget(divider(), n * 2 + 1, 0, 1, 4)
            for col in range(4):
                value = label('—', 'bodyText')
                if col:
                    value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                grid.addWidget(value, n * 2 + 2, col)
                row.append(value)
            self.activity_rows.append(row)
        grid.setColumnStretch(0, 2)
        for col in (1, 2, 3):
            grid.setColumnStretch(col, 1)
        tl.addLayout(grid)
        layout.addWidget(table)
        layout.addStretch(1)

    def build_preferences(self):
        page, layout = scroll_page()
        container = QWidget()
        outer = QVBoxLayout(container)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)
        outer.addWidget(page, 1)
        self.pages.addWidget(container)
        layout.addWidget(label('Preferences', 'sectionTitle'))
        layout.addWidget(label('Set the active work time between reminders and the length of each break.',
                               'muted', True))
        timers, tl = card()
        timer_header = QHBoxLayout()
        timer_header.addWidget(label('Break schedule', 'cardTitle'), 1)
        tl.addLayout(timer_header)
        form = QGridLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        for c, (title, first, second) in enumerate((
                ('Eye break', 'eye', 'duration'), ('Movement break', 'movement', 'movement_duration'))):
            form.addWidget(label(title, 'bodyText'), 0, c)
            for r, (key, name, suffix) in enumerate(((first, 'Remind every', ' min'),
                                                    (second, 'Break length', ' sec'))):
                row = QHBoxLayout()
                row.setSpacing(8)
                caption = label(name, 'muted')
                row.addWidget(caption, 1)
                box = QSpinBox()
                box.setRange(*LIMITS[key])
                box.setSuffix(suffix)
                box.setValue(self.settings[key])
                box.setMinimumWidth(120)
                box.setAccessibleName(f'{title} {name.lower()}')
                box.valueChanged.connect(self.update_dirty)
                self.controls[key] = box
                caption.setBuddy(box)
                row.addWidget(box)
                form.addLayout(row, r + 1, c)
            form.setColumnStretch(c, 1)
        tl.addLayout(form)
        layout.addWidget(timers)
        behavior, bl = card()
        bl.addWidget(label('Behavior & accessibility', 'cardTitle'))
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(12)
        for i, (key, title, description) in enumerate((
                ('sound', 'Completion sound', 'Play the system sound at the end of a break.'),
                ('idle', 'Pause when away', 'After one minute without keyboard or mouse activity.'),
                ('reduced', 'Reduce motion', 'Use still previews instead of animated illustrations.'))):
            check = QCheckBox(title)
            check.setChecked(self.settings[key])
            check.setAccessibleDescription(description)
            check.toggled.connect(self.update_dirty)
            self.controls[key] = check
            col = QVBoxLayout()
            col.setSpacing(3)
            col.addWidget(check)
            col.addWidget(label(description, 'muted', True))
            grid.addLayout(col, i // 2, i % 2)
        self.startup = QCheckBox('Start at Windows sign-in')
        self.startup.setEnabled(sys.platform == 'win32')
        self.startup.setChecked(self.has_startup())
        self.startup.toggled.connect(self.update_dirty)
        self.saved_startup = self.startup.isChecked()
        col = QVBoxLayout()
        col.setSpacing(3)
        col.addWidget(self.startup)
        col.addWidget(label('Launch quietly in the system tray.' if sys.platform == 'win32' else
                           'Available on Windows.', 'muted', True))
        grid.addLayout(col, 1, 1)
        for c in (0, 1):
            grid.setColumnStretch(c, 1)
        bl.addLayout(grid)
        layout.addWidget(behavior)
        layout.addStretch(1)
        outer.addWidget(divider())
        controls = QHBoxLayout()
        self.defaults_button = button('Restore defaults', self.restore_defaults, 'quiet')
        self.defaults_button.setToolTip('Restore break and behavior defaults. Windows startup stays as selected.')
        controls.addWidget(self.defaults_button)
        controls.addStretch(1)
        self.discard = button('Discard changes', self.discard_changes, 'quiet')
        controls.addWidget(self.discard)
        self.save = button('Save preferences', self.save_settings, 'primary')
        controls.addWidget(self.save)
        outer.addLayout(controls)
        self.settings_message = label('', 'muted', True)
        outer.addWidget(self.settings_message)

    def read_controls(self):
        return {key: control.isChecked() if isinstance(control, QCheckBox) else control.value()
                for key, control in self.controls.items()}

    def update_dirty(self, *args):
        if self._settings_initializing:
            return
        dirty = self.read_controls() != self.settings or self.startup.isChecked() != self.saved_startup
        self.save.setEnabled(dirty)
        self.discard.setEnabled(dirty)
        self.settings_message.setText('Unsaved changes' if dirty else 'Preferences are saved locally.')
        self.nav[2].setText('Preferences  •' if dirty else 'Preferences')

    def restore_defaults(self):
        for key, control in self.controls.items():
            if isinstance(control, QCheckBox):
                control.setChecked(DEFAULT[key])
            else:
                control.setValue(DEFAULT[key])
        self.update_dirty()

    def discard_changes(self):
        for key, control in self.controls.items():
            if isinstance(control, QCheckBox):
                control.setChecked(self.settings[key])
            else:
                control.setValue(self.settings[key])
        self.startup.setChecked(self.saved_startup)
        self.update_dirty()

    def show_tips(self):
        QMessageBox.information(self, 'Desk comfort checklist',
            '• Look away from the screen during eye breaks.\n'
            '• Change activity and move regularly; consider 5–10 minutes away from screen work each hour.\n'
            '• Check glare, readable text size, chair support and comfortable keyboard/mouse reach.\n'
            '• Relax your shoulders and change position comfortably.\n\n'
            'Guidance: aoa.org (20-20-20 rule); hse.gov.uk/msd/dse/work-routine.htm and '
            'hse.gov.uk/pubns/ck1.htm.\nThese reminders do not measure or guarantee health benefits.')

    def reveal(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def has_startup(self):
        if sys.platform != 'win32':
            return False
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
                return bool(winreg.QueryValueEx(key, 'ScreenRest')[0])
        except OSError:
            return False

    def set_startup(self, enabled):
        if sys.platform != 'win32':
            return
        import winreg
        import subprocess
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Run') as key:
            if enabled:
                exe = Path(sys.executable)
                if not getattr(sys, 'frozen', False) and exe.with_name('pythonw.exe').exists():
                    exe = exe.with_name('pythonw.exe')
                args = [str(exe)] if getattr(sys, 'frozen', False) else [str(exe), str(Path(__file__).resolve())]
                winreg.SetValueEx(key, 'ScreenRest', 0, winreg.REG_SZ, subprocess.list2cmdline(args + ['--tray']))
            else:
                try:
                    winreg.DeleteValue(key, 'ScreenRest')
                except FileNotFoundError:
                    pass

    def write_json(self, name, value):
        try:
            temp = DATA / (name + '.tmp')
            temp.write_text(json.dumps(value, indent=2), encoding='utf-8')
            temp.replace(DATA / name)
            return True
        except OSError as error:
            self.note.setText(f'Could not save local data: {error}')
            return False

    def save_settings(self):
        pending = self.read_controls()
        if not self.write_json('settings.json', pending):
            self.settings_message.setText('Could not save preferences. Your previous settings are still active.')
            return
        self.settings = pending
        if self.dialog is not None and self.dialog.started is None:
            dlg = self.dialog
            dlg.duration = pending['duration' if dlg.kind == 'eye' else 'movement_duration']
            dlg.start.setText(f'Start break  ·  {duration_text(dlg.duration)}')
            dlg.art.reduced = pending['reduced']
            if dlg.art.reduced:
                dlg.art.timer.stop()
                dlg.art.phase = 0
                dlg.art.update()
            elif dlg.art.isVisible():
                dlg.art.timer.start(40)
        startup_error = False
        try:
            if self.startup.isChecked() != self.saved_startup:
                self.set_startup(self.startup.isChecked())
            self.saved_startup = self.startup.isChecked()
        except OSError as error:
            startup_error = True
            QMessageBox.warning(self, 'Startup setting', str(error))
            self.saved_startup = self.has_startup()
            self.startup.setChecked(self.saved_startup)
        self.update_dirty()
        self.settings_message.setText('Schedule saved. Windows startup could not be changed.'
                                      if startup_error else 'Saved. New intervals apply to the current work timers.')
        self.tick()

    def end_snooze(self):
        self.clock.snooze_until = 0
        self.tick()

    def show_break(self):
        if self.dialog is not None:
            self.dialog.showNormal()
            self.dialog.raise_()
            self.dialog.activateWindow()

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_until = None
        self.last = time.monotonic()
        self.tick()

    def pause_for(self, minutes):
        self.paused = True
        self.pause_until = time.monotonic() + 60 * minutes
        self.last = time.monotonic()
        self.tick()

    def refresh_activity(self, force=False):
        today = date.today()
        dates = [today - timedelta(days=i) for i in range(7)]
        rows = [self.history.get(str(day), {}) for day in dates]
        snapshot = (today, tuple(tuple(counts.get(key, 0) for key in OUTCOMES) for counts in rows))
        if snapshot == self._activity_snapshot and not force:
            return
        self._activity_snapshot = snapshot
        for key in OUTCOMES:
            self.today_labels[key].setText(str(rows[0].get(key, 0)))
            self.week_labels[key].setText(str(sum(row.get(key, 0) for row in rows)))
        for day, counts, widgets in zip(dates, rows, self.activity_rows):
            widgets[0].setText('Today' if day == today else day.strftime('%a, %d %b'))
            for key, widget in zip(OUTCOMES, widgets[1:]):
                widget.setText(str(counts.get(key, 0)))

    def tick(self, allow_prompt=True):
        now = time.monotonic()
        delta = now - self.last
        self.last = now
        was_paused = self.paused
        if self.paused and self.pause_until is not None and now >= self.pause_until:
            self.paused = False
            self.pause_until = None
        idle = self.settings['idle'] and idle_seconds() >= 60
        self.clock.advance(delta, allow_prompt and not was_paused and not self.paused and not idle and self.dialog is None)
        snooze = max(0, self.clock.snooze_until - now)
        if self.dialog is not None:
            state = 'break'
            name = 'Eye break' if self.dialog.kind == 'eye' else 'Movement break'
            status = name if self.dialog.started is not None else 'Break ready'
            detail = ('Reminders will stay paused after this break.' if self.paused
                      else 'Work timers are on hold during this break.')
        elif self.paused:
            state, status = 'paused', 'Reminders paused'
            detail = ('Paused for another ' + format_time(self.pause_until - now) + '.'
                      if self.pause_until is not None else 'Paused until you resume. Manual breaks are still available.')
        elif idle:
            state, status, detail = 'idle', 'Away · paused', 'Timers resume with keyboard or mouse activity.'
        elif snooze > 0:
            state, status, detail = 'snoozed', 'Snoozed', 'Reminders resume in ' + format_time(snooze) + '.'
        else:
            state, status = 'active', 'Reminders active'
            eye_left = self.settings['eye'] * 60 - self.clock.eye
            move_left = self.settings['movement'] * 60 - self.clock.move
            detail = ('Up next   ·   Movement break' if move_left <= eye_left
                      else 'Up next   ·   Eye break')
        self.cancel_snooze.setVisible(state == 'snoozed')
        self.return_to_break.setVisible(state == 'break')
        self.status.setText(status)
        if self.status.property('state') != state:
            self.status.setProperty('state', state)
            self.status.style().unpolish(self.status)
            self.status.style().polish(self.status)
        self.state_line.setText(detail)
        self.eye_card.update_timer(self.clock.eye, self.settings['eye'], self.settings['duration'], state, snooze)
        self.move_card.update_timer(self.clock.move, self.settings['movement'], self.settings['movement_duration'], state, snooze)
        pause_text = 'Resume reminders' if self.paused else 'Pause reminders'
        self.pause.setText(pause_text)
        self.pause_action.setText(pause_text)
        self.tray.setToolTip('ScreenRest · ' + status + '\nEye ' + self.eye_card.count.text() +
                             ' · Movement ' + self.move_card.count.text())
        self.refresh_activity()
        if state == 'active' and allow_prompt:
            kind = self.clock.due(now, self.settings)
            if kind:
                self.open_break(kind)

    def open_break(self, kind):
        if self.dialog:
            self.show_break()
            return
        self.dialog = BreakDialog(self, kind)
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
        self.tick()

    def break_finished(self, kind, result):
        today = self.history.setdefault(str(date.today()), {})
        today[result] = today.get(result, 0) + 1
        self.write_json('history.json', self.history)
        if result == 'snoozed':
            self.clock.snooze_until = time.monotonic() + 300
        else:
            self.clock.reset(kind)
        if result == 'completed' and self.settings['sound']:
            QApplication.beep()
        old = self.dialog
        self.dialog = None
        if old:
            old.deleteLater()
        self.last = time.monotonic()
        self.refresh_activity()
        self.tick(allow_prompt=False)

    def closeEvent(self, event):
        if QSystemTrayIcon.isSystemTrayAvailable():
            event.ignore()
            if not self.tray.isVisible():
                self.tray.show()
            self.hide()
            if not self.tray_notice_shown:
                self.tray.showMessage('ScreenRest is running',
                    'Right-click the eye icon to open ScreenRest or quit.',
                    QSystemTrayIcon.MessageIcon.Information, 2500)
                self.tray_notice_shown = True
        else:
            QApplication.instance().quit()


STYLE = '''
QWidget {
    background: #111B17; color: #E8F0EB;
    font-family: "Segoe UI", "DejaVu Sans"; font-size: 13px;
}
QWidget#page, QStackedWidget, QScrollArea { background: #111B17; }
QFrame#card { background: #1B2923; border: 1px solid #34463C; border-radius: 15px; }
QFrame#card QLabel { background: transparent; }
QFrame#divider { background: #35463E; }
QLabel { background: transparent; border: none; }
QLabel#brand { font-size: 23px; font-weight: 700; color: #F1F8F3; }
QLabel#sectionTitle { font-size: 19px; font-weight: 700; }
QLabel#cardTitle { font-size: 15px; font-weight: 700; }
QLabel#dialogTitle { font-size: 22px; font-weight: 700; }
QLabel#muted { color: #A5B6B0; font-size: 12px; }
QLabel#bodyText { color: #D5E3DB; font-size: 13px; }
QLabel#timerNumber { font-size: 44px; font-weight: 700; color: #E9F7EF; }
QLabel#breakNumber { font-size: 23px; font-weight: 700; color: #E9F7EF; }
QLabel#metric { font-size: 29px; font-weight: 700; color: #C8F5D7; }
QLabel#status {
    color: #B8F4CF; background: #203B2C; border: 1px solid #406651;
    border-radius: 14px; padding: 8px 12px; font-weight: 600;
}
QLabel#status[state="paused"], QLabel#status[state="idle"], QLabel#status[state="snoozed"] {
    color: #F0DBA8; background: #352D1D; border-color: #76633D;
}
QLabel#status[state="break"] { color: #D0E5FF; background: #253649; border-color: #4F6D91; }
QPushButton {
    min-height: 20px; padding: 9px 13px; border-radius: 8px;
    background: #26382E; border: 1px solid #466251;
    color: #E9F2ED; font-weight: 600;
}
QPushButton:hover { background: #314B3A; }
QPushButton:pressed { background: #21382A; }
QPushButton[role="primary"] {
    background: #B8F4CF; border: 1px solid #B8F4CF; color: #173224;
}
QPushButton[role="primary"]:hover { background: #D1F9DD; border-color: #D1F9DD; }
QPushButton[role="primary"]:pressed { background: #8FD7A9; }
QPushButton[role="quiet"], QPushButton[role="nav"] {
    background: transparent; border: 1px solid transparent; color: #B7CAC0;
}
QPushButton[role="quiet"]:hover, QPushButton[role="nav"]:hover {
    background: #26382E; color: #F1F8F3; border-color: #3A5043;
}
QPushButton[role="nav"]:checked {
    background: #203B2C; color: #B8F4CF; border-color: #406651;
}
QPushButton:focus, QPushButton[role="primary"]:focus,
QPushButton[role="quiet"]:focus, QPushButton[role="nav"]:focus {
    border: 2px solid #F3EDB9; padding: 8px 12px;
}
QPushButton:disabled, QPushButton[role="primary"]:disabled,
QPushButton[role="quiet"]:disabled {
    color: #81938B; background: #26332C; border-color: #35463C;
}
QPushButton::menu-indicator { subcontrol-origin: padding; subcontrol-position: right center; }
QProgressBar { background: #33473C; border: none; border-radius: 3px; }
QProgressBar::chunk { background: #A9E9BF; border-radius: 3px; }
QSpinBox {
    background: #111E18; color: #E9F4EC; border: 1px solid #4E6858;
    border-radius: 7px; padding: 6px 28px 6px 8px; min-height: 23px;
}
QSpinBox:focus { border: 2px solid #B8F4CF; padding: 5px 27px 5px 7px; }
QSpinBox::up-button, QSpinBox::down-button {
    subcontrol-origin: border; width: 24px; background: #2A3D31;
    border-left: 1px solid #4E6858;
}
QSpinBox::up-button { subcontrol-position: top right; border-top-right-radius: 7px; border-bottom: 1px solid #4E6858; }
QSpinBox::down-button { subcontrol-position: bottom right; border-bottom-right-radius: 7px; }
QSpinBox::up-button:hover, QSpinBox::down-button:hover { background: #3A5945; }
QSpinBox::up-arrow { image: url("@ASSETS@/up.png"); width: 15px; height: 15px; }
QSpinBox::down-arrow { image: url("@ASSETS@/down.png"); width: 15px; height: 15px; }
QCheckBox { background: transparent; padding: 3px 0; spacing: 9px; font-weight: 600; }
QCheckBox::indicator {
    width: 17px; height: 17px; background: #14241B; border: 1px solid #6C9279;
    border-radius: 4px;
}
QCheckBox::indicator:checked {
    background: #B8F4CF; border-color: #B8F4CF;
    image: url("@ASSETS@/check.png");
}
QCheckBox::indicator:hover { border-color: #F3EDB9; }
QCheckBox::indicator:disabled { background: #26332C; border-color: #46574E; }
QCheckBox:disabled { color: #81938B; }
QCheckBox:focus { color: #F3EDB9; }
QMenu { background: #1B2923; border: 1px solid #466251; padding: 5px; }
QMenu::item { padding: 8px 22px 8px 12px; border-radius: 5px; }
QMenu::item:selected { background: #314B3A; }
QMenu::separator { height: 1px; background: #3D5246; margin: 4px; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 2px; }
QScrollBar::handle:vertical { background: #466251; border-radius: 3px; min-height: 24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; }
'''.replace('@ASSETS@', (Path(__file__).resolve().parent / 'assets').as_posix())


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('ScreenRest')
    app.setStyle('Fusion')
    app.setStyleSheet(STYLE)
    DATA.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(DATA / 'screenrest.lock'))
    lock.setStaleLockTime(30000)
    if not lock.tryLock(100):
        QMessageBox.information(None, 'ScreenRest', 'ScreenRest is already running. Open it from the system tray.')
        return 0
    app.setQuitOnLastWindowClosed(False)
    window = Window()
    if '--tray' not in sys.argv or not QSystemTrayIcon.isSystemTrayAvailable():
        window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
