"""Linux IANA timezone validation, auto-DST conversion, HTTP API, guide and DVR integration tests."""
from datetime import datetime
import io
import json
import sys
import time
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

import test_access as base
from test_access import app, CHANNEL
from epg import guide_range
import timezone_settings

PROFILE = 'p' * 32


class _FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class TimezoneUnitTests(unittest.TestCase):
    def test_validate_and_zone_info(self):
        self.assertEqual(timezone_settings.validate_timezone('Asia/Hong_Kong'), 'Asia/Hong_Kong')
        self.assertEqual(timezone_settings.validate_timezone('America/New_York'), 'America/New_York')
        self.assertEqual(timezone_settings.validate_timezone('default', allow_default=True), 'default')
        for bad in ('', 'Invalid/Zone', '../etc/passwd', 'default', 123, None):
            with self.assertRaises(ValueError):
                timezone_settings.validate_timezone(bad)
        winter = int(datetime(2026, 12, 22, 12, 0, tzinfo=ZoneInfo('UTC')).timestamp())
        summer = int(datetime(2026, 7, 15, 12, 0, tzinfo=ZoneInfo('UTC')).timestamp())
        self.assertEqual(timezone_settings.zone_info('America/New_York', winter)['offset'], 'UTC-05:00')
        self.assertFalse(timezone_settings.zone_info('America/New_York', winter)['dst'])
        self.assertEqual(timezone_settings.zone_info('America/New_York', summer)['offset'], 'UTC-04:00')
        self.assertTrue(timezone_settings.zone_info('America/New_York', summer)['dst'])
        self.assertEqual(timezone_settings.zone_info('Europe/London', winter)['offset'], 'UTC+00:00')
        self.assertEqual(timezone_settings.zone_info('Europe/London', summer)['offset'], 'UTC+01:00')

    def test_local_to_epoch_auto_dst(self):
        w = timezone_settings.local_to_epoch('2026-12-22T20:00:00', 'America/New_York')
        s = timezone_settings.local_to_epoch('2026-07-15T20:00:00', 'America/New_York')
        self.assertEqual(datetime.fromtimestamp(w, ZoneInfo('UTC')).hour, 1)
        self.assertEqual(datetime.fromtimestamp(s, ZoneInfo('UTC')).hour, 0)
        # Same clock time in HK has fixed UTC+8 regardless of season
        hk_w = timezone_settings.local_to_epoch('2026-12-22T20:00:00', 'Asia/Hong_Kong')
        self.assertEqual(datetime.fromtimestamp(hk_w, ZoneInfo('UTC')).hour, 12)
        with self.assertRaises(ValueError):
            timezone_settings.local_to_epoch('2026-02-30T10:00:00', 'UTC')

    def test_convert_rule_times_dst_and_weekday_rollover(self):
        winter_ref = int(datetime(2026, 12, 22, 12, 0, tzinfo=ZoneInfo('UTC')).timestamp())
        summer_ref = int(datetime(2026, 7, 15, 12, 0, tzinfo=ZoneInfo('UTC')).timestamp())
        # NY Fri 20:00 -> HK Sat 09:00 (winter, +13h)
        st, sp, win, days, shift = timezone_settings.convert_rule_times(
            20 * 60, 21 * 60, -1, [5], 'America/New_York', 'Asia/Hong_Kong', winter_ref
        )
        self.assertEqual((st, sp, win, days, shift), (9 * 60, 10 * 60, -1, [6], 1))
        # NY Fri 20:00 -> HK Sat 08:00 (summer EDT, +12h)
        st, sp, win, days, shift = timezone_settings.convert_rule_times(
            20 * 60, 21 * 60, -1, [5], 'America/New_York', 'Asia/Hong_Kong', summer_ref
        )
        self.assertEqual((st, sp, win, days, shift), (8 * 60, 9 * 60, -1, [6], 1))
        # Tokyo Mon 00:30 -> HK Sun 23:30 (-1h, dayShift=-1)
        st, sp, win, days, shift = timezone_settings.convert_rule_times(
            30, 90, -1, [1], 'Asia/Tokyo', 'Asia/Hong_Kong', winter_ref
        )
        self.assertEqual((st, sp, win, days, shift), (23 * 60 + 30, 30, -1, [7], -1))

    def test_guide_range_accepts_25_hour_dst_fallback_day(self):
        # 2026-11-01 is America/New_York fall-back DST day (25 hours)
        now = int(datetime(2026, 11, 1, 12, 0, tzinfo=ZoneInfo('America/New_York')).timestamp())
        start = int(datetime(2026, 11, 1, 0, 0, tzinfo=ZoneInfo('America/New_York')).timestamp())
        stop = int(datetime(2026, 11, 2, 0, 0, tzinfo=ZoneInfo('America/New_York')).timestamp())
        self.assertEqual(stop - start, 25 * 3600)
        got = guide_range({'from': [str(start)], 'to': [str(stop)], 'channel': [CHANNEL], 'tz': ['America/New_York']}, now)
        self.assertEqual(got, (start, stop, CHANNEL))


class TimezoneHTTPTests(unittest.TestCase):
    setUpClass = classmethod(base.AccessTests.setUpClass.__func__)
    tearDownClass = classmethod(base.AccessTests.tearDownClass.__func__)
    request = base.AccessTests.request

    def setUp(self):
        base.AccessTests.setUp(self)
        self.tz_path = app.TIMEZONE_SETTINGS.path
        if self.tz_path.exists():
            self.tz_path.unlink()

    def tearDown(self):
        if self.tz_path.exists():
            self.tz_path.unlink()
        base.AccessTests.tearDown(self)

    def test_timezone_api_permissions_and_revision_conflict(self):
        self.assertEqual(self.request('/api/timezone')[0], 401)
        self.assertEqual(self.request('/timezone.js')[0], 401)
        self.assertEqual(self.request('/timezone.js', user='viewer')[0], 200)

        code, body, _ = self.request('/api/timezone', user='viewer')
        self.assertEqual(code, 200)
        data = json.loads(body)
        self.assertEqual(data['effective'], 'Asia/Hong_Kong')
        self.assertFalse(data['can_edit'])
        self.assertTrue(any(z['id'] == 'America/New_York' for z in data['timezones']))

        # Viewer cannot save global defaults
        self.assertEqual(self.request('/api/timezone/defaults', {'revision': 0, 'default_timezone': 'Europe/London'}, user='viewer')[0], 403)
        # Viewer can save own timezone preference
        code, body, _ = self.request('/api/timezone', {'timezone': 'America/New_York'}, user='viewer')
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)['effective'], 'America/New_York')
        # Admin updates global default & server timezone
        rev = json.loads(body)['revision']
        code, body, _ = self.request('/api/timezone/defaults', {
            'revision': rev,
            'default_timezone': 'Asia/Tokyo',
            'server_timezone': 'Asia/Hong_Kong',
        }, user='admin')
        self.assertEqual(code, 200)
        saved = json.loads(body)
        self.assertEqual(saved['default_timezone'], 'Asia/Tokyo')
        self.assertEqual(saved['server_timezone'], 'Asia/Hong_Kong')
        # Stale revision returns 409
        self.assertEqual(self.request('/api/timezone/defaults', {'revision': rev, 'default_timezone': 'UTC'}, user='admin')[0], 409)
        # Clearing viewer preference falls back to new default_timezone (Asia/Tokyo)
        code, body, _ = self.request('/api/timezone', {'timezone': 'default'}, user='viewer')
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(body)['effective'], 'Asia/Tokyo')

    def test_recordings_manage_converts_entry_and_rule_timezones(self):
        captured = []

        def fake_upstream(path, params, connection=None, method='GET', timeout=12):
            captured.append((path, params))
            if path == '/api/dvr/config/grid':
                return _FakeResponse(json.dumps({'entries': [{'uuid': 'c' * 32, 'name': 'Default'}], 'total': 1}).encode())
            if path in ('/api/dvr/entry/create', '/api/dvr/timerec/create'):
                return _FakeResponse(json.dumps({'uuid': 'd' * 32}).encode())
            return _FakeResponse(json.dumps({'entries': [], 'total': 0}).encode())

        with patch.dict(sys.modules, {app.__name__: app}), \
             patch.object(app, 'upstream', side_effect=fake_upstream), \
             patch.object(app, 'channels', return_value=[{'id': CHANNEL, 'name': 'NHK', 'number': 101, 'tags': []}]):
            # One-time entry in America/New_York winter time (UTC-5)
            code, body, _ = self.request('/api/recordings/manage', {
                'scope': app.visibility_scope(),
                'kind': 'entry',
                'action': 'save',
                'timezone': 'America/New_York',
                'start_local': '2027-01-15T20:00:00',
                'stop_local': '2027-01-15T21:00:00',
                'settings': {
                    'channel': CHANNEL,
                    'config_name': 'c' * 32,
                    'title': {'eng': 'NY Evening'},
                    'start': 0,
                    'stop': 1,
                },
            }, user='admin')
            self.assertEqual(code, 200, body)
            entry_conf = json.loads(dict(captured)['/api/dvr/entry/create']['conf'])
            expected_start = timezone_settings.local_to_epoch('2027-01-15T20:00:00', 'America/New_York')
            expected_stop = timezone_settings.local_to_epoch('2027-01-15T21:00:00', 'America/New_York')
            self.assertEqual(entry_conf['start'], expected_start)
            self.assertEqual(entry_conf['stop'], expected_stop)

            # Time Record rule in Asia/Tokyo (Mon 00:30-01:30) converted to server default Asia/Hong_Kong (Sun 23:30-00:30)
            captured.clear()
            code, body, _ = self.request('/api/recordings/manage', {
                'scope': app.visibility_scope(),
                'kind': 'timerec',
                'action': 'save',
                'timezone': 'Asia/Tokyo',
                'settings': {
                    'channel': CHANNEL,
                    'config_name': 'c' * 32,
                    'title': 'Midnight Show',
                    'start': 30,
                    'stop': 90,
                    'weekdays': [1],
                },
            }, user='admin')
            self.assertEqual(code, 200, body)
            rule_conf = json.loads(dict(captured)['/api/dvr/timerec/create']['conf'])
            self.assertEqual(rule_conf['start'], '23:30')
            self.assertEqual(rule_conf['stop'], '00:30')
            self.assertEqual(rule_conf['weekdays'], [7])


if __name__ == '__main__':
    unittest.main()
