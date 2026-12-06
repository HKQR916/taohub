"""Sleep deadlines are session-owned and never open an upstream connection."""
import threading
import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import test_access as fixture

app=fixture.app

class FakeTimer:
    instances=[]
    def __init__(self,seconds,callback):
        self.seconds=seconds;self.callback=callback;self.cancelled=False;self.started=False
        self.instances.append(self)
    def start(self):self.started=True
    def cancel(self):self.cancelled=True
    def fire(self):self.callback()

class SleepTimerTests(unittest.TestCase):
    setUpClass=classmethod(fixture.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(fixture.AccessTests.tearDownClass.__func__)
    request=fixture.AccessTests.request
    def setUp(self):
        fixture.AccessTests.setUp(self)
        self.item=SimpleNamespace(id='b'*32,owner='account:viewer',channel=fixture.CHANNEL,stop=Mock(),sleep_timer=None)
        app.SESSIONS[self.item.id]=self.item
        FakeTimer.instances=[]
        self.timer_patch=patch.object(app.threading,'Timer',FakeTimer);self.timer_patch.start()
    def tearDown(self):
        self.timer_patch.stop();fixture.AccessTests.tearDown(self)
    def update(self,seconds,user='viewer'):
        return self.request('/api/sleep-timer',{'id':self.item.id,'seconds':seconds},user=user)[0]
    def test_owner_arms_and_expiry_stops_only_once(self):
        self.assertEqual(self.update(60),200)
        timer=FakeTimer.instances[-1];self.assertTrue(timer.started);self.assertTrue(timer.daemon)
        timer.fire();timer.fire()
        self.item.stop.assert_called_once();self.assertNotIn(self.item.id,app.SESSIONS)
    def test_cancel_and_rearm_ignore_stale_callbacks(self):
        self.assertEqual(self.update(60),200);first=FakeTimer.instances[-1]
        self.assertEqual(self.update(120),200);second=FakeTimer.instances[-1]
        self.assertTrue(first.cancelled);first.fire();self.item.stop.assert_not_called()
        self.assertEqual(self.update(0),200);self.assertTrue(second.cancelled)
        second.fire();self.item.stop.assert_not_called();self.assertIsNone(self.item.sleep_timer)
    def test_old_session_callback_cannot_stop_replacement(self):
        self.update(60);old=FakeTimer.instances[-1]
        replacement=SimpleNamespace(stop=Mock());app.SESSIONS[self.item.id]=replacement
        old.fire();replacement.stop.assert_not_called();self.item.stop.assert_not_called()
    def test_auth_owner_acl_and_unknown_id_reject_before_upstream(self):
        with patch.object(app,'upstream',side_effect=AssertionError('must not open upstream')):
            self.assertEqual(self.update(60,None),401)
            self.assertEqual(self.update(60,'other'),404)
            with patch.object(app.Handler,'playback_allowed',return_value=False):self.assertEqual(self.update(60),404)
            app.SESSIONS.clear();self.assertEqual(self.update(60),404)
        self.assertEqual(FakeTimer.instances,[])
    def test_invalid_seconds_do_not_replace_existing_timer(self):
        self.update(60);timer=self.item.sleep_timer
        for value in (None,True,-1,86401,1.5,'60',[],{}):
            with self.subTest(value=value):self.assertEqual(self.update(value),400)
        self.assertIs(self.item.sleep_timer,timer);self.assertFalse(timer.cancelled)
    def test_maximum_duration_is_bounded_and_can_be_cancelled(self):
        self.assertEqual(self.update(86400),200)
        self.assertEqual(self.item.sleep_timer.seconds,86400)
        self.assertEqual(self.update(0),200)
        self.assertIsNone(self.item.sleep_timer)
    def test_real_deadline_works_without_a_browser(self):
        self.timer_patch.stop()
        stopped=threading.Event();self.item.stop=stopped.set
        try:
            self.assertTrue(app.set_sleep_timer(self.item,1))
            self.assertTrue(stopped.wait(2));self.assertNotIn(self.item.id,app.SESSIONS)
        finally:
            if self.item.sleep_timer:self.item.sleep_timer.cancel()
            self.timer_patch.start()
    def test_normal_playback_stop_cancels_timer(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'playback';folder.mkdir()
            item=app.Playback.__new__(app.Playback)
            item.sleep_timer=FakeTimer(60,lambda:None);item.datacast=None;item.captions=None
            item.error=None;item.proc=Mock();item.proc.poll.return_value=0;item.log=Mock();item.folder=folder
            item.stop();self.assertTrue(item.sleep_timer.cancelled);self.assertTrue(item.closed)
    def test_script_is_loaded_and_keeps_authentication_boundary(self):
        self.assertEqual(self.request('/sleep-timer.js')[0],401)
        self.assertEqual(self.request('/sleep-timer.js',user='viewer')[0],200)
        self.assertIn(b'/sleep-timer.js',self.request('/',user='viewer')[1])
        if b'/locales.js' in self.request('/',user='viewer')[1]:
            self.assertEqual(self.request('/locales.js?v=sleep-20261116',user='viewer')[0],200)

if __name__=='__main__':unittest.main()
