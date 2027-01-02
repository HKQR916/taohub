"""Unit tests for admin-only Tvheadend status monitoring."""
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError, URLError

import tvh_status


class Denied(PermissionError):
    pass


class TvhStatusTests(unittest.TestCase):
    def setUp(self):
        self.app = SimpleNamespace(
            ChannelAccessDenied=Denied,
            connection_snapshot=Mock(return_value={'url': 'http://tvh.example:9981', 'username': 'secret', 'password': 'pw'}),
            tvh_json=Mock(),
        )
        self.admin = SimpleNamespace(principal={'role': 'admin', 'username': 'admin'})

    def test_non_admin_rejected_before_upstream(self):
        for principal in (
            {'role': 'viewer', 'username': 'alice'},
            {'role': 'viewer', 'username': None},
            {},
            None,
        ):
            handler = SimpleNamespace(principal=principal)
            with self.subTest(principal=principal), self.assertRaises(Denied):
                tvh_status.snapshot(self.app, handler)
        self.app.connection_snapshot.assert_not_called()
        self.app.tvh_json.assert_not_called()

    def test_unconfigured_returns_empty_without_upstream_call(self):
        self.app.connection_snapshot.return_value = {'url': ''}
        data = tvh_status.snapshot(self.app, self.admin)
        self.assertFalse(data['configured'])
        self.assertFalse(data['permission_denied'])
        self.assertEqual(data['inputs'], [])
        self.assertEqual(data['subscriptions'], [])
        self.assertEqual(data['connections'], [])
        self.assertIsNone(data['server'])
        self.assertEqual(data['errors'], {})
        self.app.tvh_json.assert_not_called()

    def test_format_signal_scales(self):
        self.assertEqual(tvh_status.format_signal(47922, 1, is_snr=False), (73, '73%'))
        self.assertEqual(tvh_status.format_signal(65535, 1, is_snr=False), (100, '100%'))
        self.assertEqual(tvh_status.format_signal(-48500, 2, is_snr=False), (64, '-48.5 dBm'))
        self.assertEqual(tvh_status.format_signal(28500, 2, is_snr=True), (71, '28.5 dB'))
        self.assertEqual(tvh_status.format_signal(0, 2, is_snr=True), (None, ''))
        self.assertEqual(tvh_status.format_signal(0, 2, is_snr=False), (None, ''))
        self.assertEqual(tvh_status.format_signal(0, 0, is_snr=False), (None, ''))

    def test_full_snapshot_normalization_and_summary(self):
        payloads = {
            '/api/serverinfo': {
                'name': 'Tvheadend',
                'sw_version': '4.3-2951',
                'api_version': 20,
                'build_timestamp': '2026-12-23T13:32:52+0000',
                'capabilities': ['tvadapters', 'satip_client'],
            },
            '/api/status/inputs': {
                'entries': [
                    {
                        'uuid': 'idle-1',
                        'input': 'Adapter B Idle',
                        'subs': 0,
                        'weight': 0,
                        'signal': 0,
                        'signal_scale': 0,
                        'snr': 0,
                        'snr_scale': 0,
                        'bps': 0,
                        'ber': 0,
                        'unc': 0,
                        'te': 0,
                        'cc': 4,
                    },
                    {
                        'uuid': 'act-1',
                        'input': 'Adapter A Active',
                        'stream': '602MHz in DTMB',
                        'subs': 1,
                        'weight': 100,
                        'pids': [0, 1, 16, 810],
                        'signal': 47922,
                        'signal_scale': 1,
                        'snr': 0,
                        'snr_scale': 2,
                        'bps': 12500000,
                        'ber': 0,
                        'unc': 1,
                        'te': 2,
                        'cc': 3,
                    },
                ]
            },
            '/api/status/subscriptions': {
                'entries': [
                    {
                        'id': 100,
                        'start': 1700000100,
                        'state': 'Running',
                        'errors': 2,
                        'username': 'alice',
                        'client': 'TaoHub/0.27',
                        'title': 'HTTP',
                        'hostname': '192.0.2.10',
                        'channel': 'Jade',
                        'service': 'DTMB/602MHz/Jade',
                        'profile': 'pass',
                        'in': 927592,
                        'out': 927592,
                        'total_in': 1656468,
                        'total_out': 1656468,
                        'pids': [810, 811],
                    }
                ]
            },
            '/api/status/connections': {
                'entries': [
                    {
                        'id': 10,
                        'user': '',
                        'type': 'HTSP',
                        'peer': '192.0.2.20',
                        'peer_port': 50000,
                        'server': '192.0.2.1',
                        'server_port': 9982,
                        'started': 1700000000,
                        'streaming': 0,
                    },
                    {
                        'id': 20,
                        'user': 'alice',
                        'type': 'HTTP',
                        'peer': '192.0.2.10',
                        'peer_port': 35868,
                        'server': '192.0.2.1',
                        'server_port': 9981,
                        'started': 1700000100,
                        'streaming': 1,
                    },
                ]
            },
        }
        self.app.tvh_json.side_effect = lambda path, connection=None: payloads[path]

        data = tvh_status.snapshot(self.app, self.admin)
        self.assertTrue(data['configured'])
        self.assertFalse(data['permission_denied'])
        self.assertEqual(data['errors'], {})
        self.assertEqual(data['server']['sw_version'], '4.3-2951')
        # Active tuner sorted first
        self.assertEqual([x['uuid'] for x in data['inputs']], ['act-1', 'idle-1'])
        self.assertEqual(data['inputs'][0]['signal_pct'], 73)
        self.assertEqual(data['inputs'][0]['signal_text'], '73%')
        self.assertIsNone(data['inputs'][0]['snr_pct'])
        self.assertEqual(data['inputs'][0]['pid_count'], 4)
        # Subscription bandwidth converted bytes/sec -> bits/sec
        sub = data['subscriptions'][0]
        self.assertEqual(sub['in_bps'], 927592 * 8)
        self.assertEqual(sub['out_bps'], 927592 * 8)
        self.assertEqual(sub['username'], 'alice')
        self.assertEqual(sub['hostname'], '192.0.2.10')
        # Streaming connection sorted first
        self.assertEqual([c['id'] for c in data['connections']], [20, 10])
        # Summary counts deduplicate alice and 192.0.2.10 across subs/conns
        s = data['summary']
        self.assertEqual(s['inputs_total'], 2)
        self.assertEqual(s['inputs_active'], 1)
        self.assertEqual(s['inputs_bps'], 12500000)
        self.assertEqual(s['subscriptions_total'], 1)
        self.assertEqual(s['subscriptions_in_bps'], 927592 * 8)
        self.assertEqual(s['subscriptions_errors'], 2)
        self.assertEqual(s['connections_total'], 2)
        self.assertEqual(s['connections_streaming'], 1)
        self.assertEqual(s['unique_users'], 1)
        self.assertEqual(s['unique_peers'], 2)
        # No credentials leaked
        blob = json.dumps(data)
        self.assertNotIn('tvh.example', blob)
        self.assertNotIn('secret', blob)

    def test_partial_403_keeps_serverinfo_and_flags_denied(self):
        def fake_fetch(path, connection=None):
            if path == '/api/serverinfo':
                return {'name': 'Tvheadend', 'sw_version': '4.3-2951', 'api_version': 20}
            raise HTTPError('http://secret.invalid:9981' + path, 403, 'Forbidden', None, None)

        self.app.tvh_json.side_effect = fake_fetch
        data = tvh_status.snapshot(self.app, self.admin)
        self.assertTrue(data['configured'])
        self.assertTrue(data['permission_denied'])
        self.assertEqual(data['server']['sw_version'], '4.3-2951')
        self.assertIn('inputs', data['errors'])
        self.assertIn('subscriptions', data['errors'])
        self.assertIn('connections', data['errors'])
        self.assertNotIn('server', data['errors'])
        blob = json.dumps(data)
        self.assertNotIn('secret.invalid', blob)
        self.assertNotIn('tvh.example', blob)

    def test_network_error_message_is_sanitized(self):
        self.app.tvh_json.side_effect = URLError('connection refused to secret-host')
        data = tvh_status.snapshot(self.app, self.admin)
        self.assertFalse(data['permission_denied'])
        self.assertEqual(data['errors']['inputs'], 'Could not reach Tvheadend.')
        self.assertNotIn('secret-host', json.dumps(data))

    def test_server_route_and_static_allowlist(self):
        import server
        with open(server.__file__, 'r', encoding='utf-8') as f:
            source = f.read()
        self.assertIn("if path == '/api/tvh-status':", source)
        self.assertIn("'/tvh-status.js':'tvh-status.js'", source)


if __name__ == '__main__':
    unittest.main()
