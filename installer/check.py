"""Offline Windows installation check. Never load or update a user's history."""
import os
import sys
import tempfile
import traceback
from pathlib import Path

root = Path(__file__).resolve().parent
report = root / 'InstallTest.txt'
try:
    with tempfile.TemporaryDirectory(prefix='ScreenRestCheck-') as tmp:
        os.environ['APPDATA'] = tmp
        os.environ['QT_QPA_PLATFORM'] = 'windows'
        import screenrest as sr
        from PySide6.QtCore import qVersion
        from PySide6.QtGui import QPixmap
        app = sr.QApplication([])
        app.setStyle('Fusion')
        app.setStyleSheet(sr.STYLE)
        app.setQuitOnLastWindowClosed(False)
        def require(value, label):
            if not value:
                raise RuntimeError(label)
        require(app.platformName() == 'windows', 'Windows Qt platform unavailable')
        require(sr.DATA.parent == Path(tmp), 'Test profile is not isolated')
        for file in ('up.png', 'down.png', 'check.png', 'icon.png'):
            require(not QPixmap(str(root / 'assets' / file)).isNull(), file)
        w = sr.Window()
        w.timer.stop()
        w.tray.hide()
        w.settings['sound'] = False
        for i in range(3):
            w.show_page(i)
            require(not w.grab().isNull(), 'Cannot draw screen')
        w.toggle_pause()
        require(w.paused, 'Pause')
        w.toggle_pause()
        w.open_break('eye')
        d = w.dialog
        d.start.click()
        require(d.started is not None, 'Start countdown')
        d.elapsed = d.duration
        d.tick()
        require(w.dialog is None, 'Completion')
        w.open_break('movement')
        w.dialog.snooze.click()
        today = sr.load_history()[str(sr.date.today())]
        require(today == {'completed': 1, 'snoozed': 1}, 'Temporary history')
        require(w.clock.snooze_until > 0, 'Snooze')
        w.hide()
        app.processEvents()
        report.write_text(
            f'PASS   ScreenRest {sr.VERSION}   Qt {qVersion()}   Python {sys.version.split()[0]}\n'
            'Windows Qt loaded, controls rendered, pause/resume, simulated break completion, '
            'snooze and temporary history passed.\n'
            'The test used temporary data. Check tray interaction, sound and startup manually.\n',
            encoding='utf-8')
except BaseException:
    report.write_text('FAIL\n' + traceback.format_exc(), encoding='utf-8')
    sys.exit(1)
