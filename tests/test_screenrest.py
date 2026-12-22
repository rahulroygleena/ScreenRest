import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QSystemTrayIcon
from screenrest import Clock, DEFAULT, QApplication, Window

class TimerTests(unittest.TestCase):
    def test_active_pause_and_sleep(self):
        c=Clock(); c.advance(3); c.advance(2,False); c.advance(300)
        self.assertEqual(c.eye,3)
    def test_priority_snooze_reset(self):
        c=Clock(); c.eye=1200; self.assertEqual(c.due(0,DEFAULT),'eye')
        c.move=3600; self.assertEqual(c.due(0,DEFAULT),'movement')
        c.snooze_until=300; self.assertIsNone(c.due(299,DEFAULT))
        self.assertEqual(c.due(300,DEFAULT),'movement')
        c.reset('movement'); self.assertIsNone(c.due(301,DEFAULT))
    def test_eye_reset_keeps_movement(self):
        c=Clock(); c.move=1800; c.eye=1200; c.reset('eye')
        self.assertEqual(c.move,1800); self.assertEqual(c.eye,0)

class InterfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app=QApplication.instance() or QApplication([])
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        data = patch("screenrest.DATA", Path(temp.name))
        data.start()
        self.addCleanup(data.stop)
    def test_tray_close_reopen_and_pause(self):
        w=Window(); w.show()
        with patch.object(QSystemTrayIcon, 'isSystemTrayAvailable', return_value=True):
            event=QCloseEvent(); w.closeEvent(event)
            self.assertFalse(event.isAccepted()); self.assertFalse(w.isVisible())
            self.assertTrue(w.tray.isVisible())
        w.reveal(); self.assertTrue(w.isVisible())
        w.toggle_pause(); self.assertEqual(w.pause_action.text(),'Resume reminders')
        w.timer.stop(); w.tray.hide(); w.deleteLater()
    def test_sleep_does_not_finish_break_and_duration_is_fixed(self):
        w=Window(); w.open_break('eye'); d=w.dialog; d.begin()
        duration=d.duration; w.settings['duration']=120
        d.last_tick-=300; d.tick()
        self.assertLess(d.elapsed,1); self.assertEqual(d.duration,duration)
        d.finish('skipped'); w.timer.stop(); w.tray.hide(); w.deleteLater()
    def test_animation_stops_when_hidden_and_reduced(self):
        from screenrest import Illustration
        art=Illustration('blink'); art.show(); self.app.processEvents()
        self.assertTrue(art.timer.isActive()); art.hide(); self.assertFalse(art.timer.isActive())
        reduced=Illustration('blink',True); reduced.show(); self.app.processEvents()
        self.assertFalse(reduced.timer.isActive()); reduced.close(); art.close()
    def test_break_start_snooze_skip_complete(self):
        w=Window(); w.settings['sound']=False
        w.open_break('eye'); d=w.dialog; self.assertIsNone(d.started)
        d.begin(); self.assertIsNotNone(d.started)
        d.finish('snoozed'); self.assertIsNone(w.dialog)
        self.assertGreater(w.clock.snooze_until,0)
        w.open_break('movement'); w.dialog.finish('skipped'); self.assertEqual(w.clock.move,0)
        w.open_break('eye'); d=w.dialog; d.begin(); d.elapsed=d.duration; d.tick()
        self.assertIsNone(w.dialog)
        w.timer.stop(); w.tray.hide(); w.deleteLater()

if __name__=='__main__': unittest.main()
