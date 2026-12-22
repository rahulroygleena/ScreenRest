"""Offscreen UI and backward-compatibility checks with a temporary profile."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from datetime import date, timedelta
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea
import screenrest as sr


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle('Fusion')
        cls.app.setStyleSheet(sr.STYLE)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name, value in [('DATA', self.root), ('idle_seconds', lambda: 0)]:
            p = patch.object(sr, name, value)
            p.start()
            self.addCleanup(p.stop)
        startup = patch.object(sr.Window, 'has_startup', return_value=False)
        startup.start()
        self.addCleanup(startup.stop)
        self.w = sr.Window()
        self.w.timer.stop()
        self.w.resize(910, 715)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        if self.w.dialog:
            self.w.dialog.finish('skipped')
        self.w.tray.hide()
        self.w.hide()
        self.w.deleteLater()
        self.app.processEvents()

    def test_schedule_preview_and_save(self):
        w = self.w
        w.nav[2].click()
        w.controls['eye'].setValue(23)
        self.assertTrue(w.save.isEnabled())
        self.assertEqual(w.settings['eye'], 20)
        w.save.click()
        self.assertFalse(w.save.isEnabled())
        self.assertEqual(sr.load_settings()['eye'], 23)
        self.assertIn('23 min', w.eye_card.schedule.text())
        w.controls['duration'].setValue(30)
        w.discard.click()
        self.assertEqual(w.controls['duration'].value(), 20)
        w.defaults_button.click()
        self.assertEqual(w.controls['eye'].value(), 20)
        self.assertEqual(w.settings['eye'], 23)

    def test_write_failure_keeps_saved_values(self):
        w = self.w
        w.controls['eye'].setValue(30)
        with patch.object(w, 'write_json', return_value=False):
            w.save_settings()
        self.assertEqual(w.settings['eye'], 20)
        self.assertTrue(w.save.isEnabled())
        self.assertIn('Could not save', w.settings_message.text())

    def test_original_profile_with_invalid_entries(self):
        (self.root / 'settings.json').write_text(json.dumps(
            dict(eye=25, movement=70, duration=35, movement_duration=180,
                 sound=False, reduced=True, idle=True)))
        self.assertEqual(sr.load_settings()['movement_duration'], 180)
        today = str(date.today())
        (self.root / 'history.json').write_text(json.dumps({
            today: {'completed': 4, 'snoozed': -1, 'skipped': True},
            'malformed': {'completed': 999}}))
        self.assertEqual(sr.load_history(), {today: {'completed': 4}})
        (self.root / 'settings.json').write_text('{')
        self.assertEqual(sr.load_settings(), sr.DEFAULT)

    def test_week_and_day_rollup(self):
        today = date.today()
        self.w.history = {str(today - timedelta(days=i)): {'completed': i + 1} for i in range(8)}
        self.w.nav[1].click()
        self.assertEqual(self.w.today_labels['completed'].text(), '1')
        self.assertEqual(self.w.week_labels['completed'].text(), '28')
        self.assertEqual(self.w.activity_rows[6][1].text(), '7')

    def test_timed_pause_expiry_and_manual_resume(self):
        w = self.w
        w.pause_for(30)
        previous = w.clock.eye
        self.assertTrue(w.paused)
        self.assertIn('Resume', w.pause_action.text())
        w.last -= 2
        w.tick()
        self.assertEqual(w.clock.eye, previous)
        w.pause_until = time.monotonic() - 1
        w.tick()
        self.assertFalse(w.paused)
        self.assertEqual(w.clock.eye, previous)
        w.pause_for(15)
        w.pause.click()
        self.assertFalse(w.paused)
        self.assertIsNone(w.pause_until)

    def test_idle_then_both_due(self):
        w = self.w
        w.clock.eye, w.clock.move = 1200, 3600
        with patch.object(sr, 'idle_seconds', return_value=61):
            w.tick()
            self.assertIsNone(w.dialog)
            self.assertEqual(w.status.property('state'), 'idle')
        w.tick()
        self.assertEqual(w.dialog.kind, 'movement')
        w.dialog.skip.click()
        self.assertEqual((w.clock.eye, w.clock.move), (0, 0))

    def test_snooze_escape_and_cancel(self):
        w = self.w
        w.clock.eye = 1200
        w.tick()
        QTest.keyClick(w.dialog, Qt.Key.Key_Escape)
        self.assertIsNone(w.dialog)
        self.assertEqual(w.status.property('state'), 'snoozed')
        self.assertTrue(w.cancel_snooze.isVisible())
        self.assertEqual(w.today_labels['snoozed'].text(), '1')
        w.cancel_snooze.click()
        self.assertEqual(w.dialog.kind, 'eye')

    def test_countdown_and_single_completion(self):
        w = self.w
        w.settings['sound'] = False
        w.eye_card.action.click()
        dialog = w.dialog
        self.assertFalse(dialog.timer.isActive())
        dialog.start.click()
        self.assertTrue(dialog.timer.isActive())
        self.assertFalse(dialog.art.timer.isActive())
        self.assertEqual(dialog.visual.currentIndex(), 1)
        dialog.elapsed = 6
        dialog.tick()
        self.assertEqual(dialog.count.text(), '00:14')
        dialog.elapsed = dialog.duration
        dialog.tick()
        dialog.finish('completed')
        self.assertEqual(sr.load_history()[str(date.today())], {'completed': 1})
        self.assertIsNone(w.dialog)

    def test_edit_while_ready_and_during_break(self):
        w = self.w
        w.move_card.action.click()
        d = w.dialog
        w.controls['movement_duration'].setValue(90)
        w.controls['reduced'].setChecked(True)
        w.save.click()
        self.assertFalse(d.art.timer.isActive())
        self.assertIn('1 min 30 sec', d.start.text())
        d.start.click()
        w.controls['movement_duration'].setValue(140)
        w.save.click()
        self.assertEqual(d.duration, 90)

    def test_small_and_normal_window(self):
        w = self.w
        for width, height in [(720, 500), (910, 715)]:
            w.resize(width, height)
            for i in range(3):
                w.nav[i].click()
                self.app.processEvents()
                page = w.pages.currentWidget()
                area = page if isinstance(page, QScrollArea) else page.findChild(QScrollArea)
                detail = (f'page={i} window={w.size()} viewport={area.viewport().size()} '
                          f'body={area.widget().size()} min={area.widget().minimumSizeHint()} '
                          f'platform={self.app.platformName()}')
                self.assertEqual(area.horizontalScrollBar().maximum(), 0, detail)
                if width == 910:
                    self.assertEqual(area.verticalScrollBar().maximum(), 0, detail)
                if i == 2:
                    self.assertTrue(w.save.isVisible())
                    self.assertTrue(w.rect().contains(w.save.mapTo(w, w.save.rect().bottomRight())))

    def test_display_units(self):
        self.assertEqual(sr.duration_text(120), '2 min')
        self.assertEqual(sr.duration_text(61), '1 min 1 sec')
        self.assertEqual(sr.format_time(1.05), '00:02')
        self.assertEqual(sr.format_time(14400), '240:00')
