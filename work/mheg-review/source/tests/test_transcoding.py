"""Global inheritance, permissions and adaptive GPU defaults; hardware calls are mocked."""
import json
from pathlib import Path
import subprocess
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import test_access as base
from test_access import app, CHANNEL
from access import Access, DEFAULT_TRANSCODING, ENCODER_DEFAULTS, validate_transcoding


class TranscodingTests(unittest.TestCase):
    def setUp(self):
        # Synthetic renderD128 must not inherit this machine's unrelated DRM vendor.
        directory=tempfile.TemporaryDirectory(prefix='taohub-mock-drm-')
        self.addCleanup(directory.cleanup)
        fixture=Path(directory.name)
        original_path=app.Path
        mapper=patch.object(app,'Path',side_effect=lambda value: fixture if str(value)=='/sys/class/drm' else original_path(value))
        mapper.start();self.addCleanup(mapper.stop)
        app._intel_bob_capability.cache_clear()

    def test_auto_pipeline_and_explicit_software_choices(self):
        for gpu, mode, algorithm in [(True, 'vaapi', 'vaapi_bob'), (False, 'cpu', 'bwdif')]:
            got = app.resolve_transcoding(DEFAULT_TRANSCODING, {'available': gpu})
            self.assertEqual((got['mode'], got['deinterlacer']), (mode, algorithm))
        got = app.resolve_transcoding(DEFAULT_TRANSCODING, {'available': True}, {'mode': 'cpu'})
        self.assertEqual(got['deinterlacer'], 'bwdif')
        for algorithm in ('bwdif', 'yadif', 'bob'):
            got = app.resolve_transcoding({**DEFAULT_TRANSCODING, 'deinterlacer': algorithm}, {'available': True})
            self.assertEqual((got['mode'], got['deinterlacer']), ('vaapi', algorithm))
        got = app.resolve_transcoding({**DEFAULT_TRANSCODING, 'mode': 'vaapi', 'deinterlacer': 'vaapi_bob'}, {'available': False})
        self.assertEqual((got['mode'], got['deinterlacer']), ('cpu', 'bwdif'))

    def test_global_validation(self):
        self.assertEqual(validate_transcoding(DEFAULT_TRANSCODING), DEFAULT_TRANSCODING)
        for compat in ('standard', 'hq', 'ios', 'sd_smooth', 'sd_low', 'oneseg', 'auto'):
            self.assertEqual(validate_transcoding({**DEFAULT_TRANSCODING, 'compatibility': compat})['compatibility'], compat)
        for key, value in [('mode', 'copy'), ('mode', []), ('codec', 'evil'), ('frame_rate', '120'),
                           ('compatibility', 'invalid'), ('deinterlacer', 'unknown'), ('subtitle_mode', True),
                           ('subtitle_language', 'xx'), ('bitrate_kbps', True), ('bitrate_kbps', 499),
                           ('bitrate_kbps', 40001), ('max_height', True), ('max_height', 999)]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate_transcoding({**DEFAULT_TRANSCODING, key: value})
        for value in (None, [], {}, {**DEFAULT_TRANSCODING, 'unexpected': 1}, {**DEFAULT_TRANSCODING, 'mode': 'cpu', 'deinterlacer': 'vaapi_bob'}):
            with self.assertRaises(ValueError): validate_transcoding(value)

    def test_global_encoder_validation_and_legacy_read_preserves_previous_choices(self):
        for key,value in [('cpu_preset','shell-command'),('cpu_preset',None),('vaapi_quality',True),('vaapi_quality',0),('vaapi_quality',8),('vaapi_quality','4')]:
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):
                validate_transcoding({**DEFAULT_TRANSCODING,key:value})
        with tempfile.TemporaryDirectory() as directory:
            access=Access(directory)
            old={k:v for k,v in DEFAULT_TRANSCODING.items() if k not in ENCODER_DEFAULTS}
            old.update(mode='cpu',deinterlacer='yadif',bitrate_kbps=3000)
            legacy=json.dumps({'revision':5,'settings':old})
            access.transcoding_path.write_text(legacy)
            data=access.transcoding_defaults()
            self.assertEqual(data['settings'],{**old,**ENCODER_DEFAULTS})
            self.assertEqual(access.transcoding_path.read_text(),legacy)
            saved=access.transcoding_defaults({'revision':5,'settings':{**data['settings'],'cpu_preset':'fast','vaapi_quality':3}})
            self.assertEqual(saved['settings']['cpu_preset'],'fast')
            # An older open client may save the original nine fields.
            saved=access.transcoding_defaults({'revision':6,'settings':{**old,'bitrate_kbps':4000}})
            self.assertEqual((saved['settings']['cpu_preset'],saved['settings']['vaapi_quality']),('fast',3))

    def test_encoder_presets_reach_the_correct_encoder_without_altering_bob(self):
        for codec in ['h264','h265']:
            for preset in ['veryfast','fast','medium']:
                args=app.command(Path('/tmp/fixture'),mode='cpu',codec=codec,cpu_preset=preset)
                self.assertEqual(args[args.index('-preset')+1],preset)
                self.assertNotIn('-quality',args)
            for level in [1,4,7]:
                args=app.command(Path('/tmp/fixture'),mode='vaapi',codec=codec,deinterlacer='vaapi_bob',vaapi_quality=level)
                self.assertEqual(args[args.index('-quality')+1],str(level))
                self.assertIn('deinterlace_vaapi=mode=bob:rate=field:auto=1',args[args.index('-vf')+1])
                self.assertNotIn('-preset',args)
            args=app.command(Path('/tmp/fixture'),mode='vaapi',codec=codec)
            self.assertNotIn('-quality',args)
        with patch.object(app,'CPU_PRESET','superfast'):
            self.assertEqual(app.cpu_encoding_preset('h264'),'superfast')
            self.assertEqual(app.cpu_encoding_preset('h265'),'ultrafast')

    def test_device_probe_checks_real_path_permissions_driver_and_bob_path(self):
        with tempfile.TemporaryDirectory() as folder:
            device = str(Path(folder) / 'renderD128')
            app._intel_bob_capability.cache_clear()
            with patch.object(app.subprocess, 'run') as run:
                self.assertFalse(app._intel_bob_capability(device, 0)['available']); run.assert_not_called()
                Path(device).touch()
                with patch.object(app.os, 'access', return_value=False):
                    self.assertFalse(app._intel_bob_capability(device, 1)['available']); run.assert_not_called()
                run.return_value = SimpleNamespace(returncode=0)
                self.assertTrue(app._intel_bob_capability(device, 2)['available'])
                args = run.call_args.args[0]
                self.assertIn('deinterlace_vaapi=mode=bob:rate=field:auto=1', args[args.index('-vf') + 1])
                self.assertIn('setfield=tff', args[args.index('-vf') + 1])
                self.assertEqual(args[args.index('-i') + 1], 'pipe:0')
                self.assertEqual(args[args.index('-video_size') + 1], '720x576')
                self.assertNotIn('lavfi', args)
                self.assertEqual(len(run.call_args.kwargs['input']), 720 * 576 * 3 // 2 * 4)
                first_args = run.call_args_list[0].args[0]
                self.assertNotIn('deinterlace_vaapi', first_args[first_args.index('-vf') + 1])
                self.assertIn('h264_vaapi', args)
                count = run.call_count
                app._intel_bob_capability(device, 2)
                self.assertEqual(run.call_count, count)  # Avoid probing per HLS request.
                run.return_value = SimpleNamespace(returncode=1)
                self.assertFalse(app._intel_bob_capability(device, 3)['available'])
                run.side_effect = subprocess.TimeoutExpired('ffmpeg', 5)
                self.assertFalse(app._intel_bob_capability(device, 4)['available'])
            app._intel_bob_capability.cache_clear()

    @unittest.skipUnless(shutil.which(app.FFMPEG), 'FFmpeg unavailable')
    def test_probe_input_decodes_without_lavfi_and_keeps_field_rate(self):
        source, frames = app.gpu_probe_input()
        output = subprocess.run([app.FFMPEG, '-hide_banner', '-loglevel', 'error', *source,
                                 '-vf', 'setfield=tff,bwdif=mode=send_field',
                                 '-frames:v', '4', '-c:v', 'rawvideo', '-f', 'framehash', '-'],
                                input=frames, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10, check=True)
        lines = output.stdout.decode().splitlines()
        self.assertIn('#tb 0: 1/50', lines)
        self.assertEqual(len([line for line in lines if not line.startswith('#')]), 4)

    def test_bob_failure_preserves_intel_encoding_and_captures_diagnostics(self):
        with tempfile.TemporaryDirectory() as folder:
            device = str(Path(folder) / 'renderD128'); Path(device).touch()
            app._intel_bob_capability.cache_clear()
            with patch.object(app.subprocess, 'run', side_effect=[SimpleNamespace(returncode=0), SimpleNamespace(returncode=1, stderr='Fixture: unsupported Bob\n')]) as run:
                hardware = app._intel_bob_capability(device, 0)
                self.assertTrue(hardware['available']); self.assertTrue(hardware['selectable'])
                self.assertFalse(hardware['bob_available']); self.assertIn('unsupported Bob', hardware['bob_error'])
                resolved = app.resolve_transcoding(DEFAULT_TRANSCODING, hardware)
                self.assertEqual((resolved['mode'], resolved['deinterlacer']), ('vaapi', 'bwdif'))
                args = app.command(Path(folder), **{k: resolved[k] for k in ('mode', 'deinterlacer')})
                self.assertIn('h264_vaapi', args); self.assertIn('hwupload', args[args.index('-vf') + 1])
                app._intel_bob_capability(device, 0); self.assertEqual(run.call_count, 2)
            app._intel_bob_capability.cache_clear()

    def test_encoding_probe_failure_is_not_a_manual_gpu_lockout(self):
        with tempfile.TemporaryDirectory() as folder:
            device = str(Path(folder) / 'renderD128'); Path(device).touch()
            app._intel_bob_capability.cache_clear()
            with patch.object(app.subprocess, 'run', return_value=SimpleNamespace(returncode=1, stderr='Fixture: encode test failed')) as run:
                hardware = app._intel_bob_capability(device, 0)
                self.assertTrue(hardware['selectable']); self.assertFalse(hardware['available'])
                self.assertIn('encode test failed', hardware['encode_error']); self.assertEqual(run.call_count, 1)
                self.assertEqual(app.resolve_transcoding(DEFAULT_TRANSCODING, hardware)['mode'], 'cpu')
                manual = app.resolve_transcoding(DEFAULT_TRANSCODING, hardware, {'mode': 'vaapi', 'deinterlacer': 'bob'})
                self.assertEqual((manual['mode'], manual['deinterlacer']), ('vaapi', 'bob'))
            app._intel_bob_capability.cache_clear()

    def test_inherited_bob_fallback_keeps_gpu_but_manual_bob_is_preserved(self):
        hardware = dict(available=True, selectable=True, bob_available=False)
        defaults = {**DEFAULT_TRANSCODING, 'mode': 'vaapi', 'deinterlacer': 'vaapi_bob'}
        self.assertEqual(app.resolve_transcoding(defaults, hardware)['deinterlacer'], 'bwdif')
        manual = app.resolve_transcoding(defaults, hardware, {'mode': 'vaapi', 'deinterlacer': 'vaapi_bob'})
        self.assertEqual(manual['deinterlacer'], 'vaapi_bob')


class TranscodingHTTPTests(unittest.TestCase):
    setUpClass = classmethod(base.AccessTests.setUpClass.__func__)
    tearDownClass = classmethod(base.AccessTests.tearDownClass.__func__)
    setUp = base.AccessTests.setUp
    tearDown = base.AccessTests.tearDown
    request = base.AccessTests.request

    def settings(self, **updates):
        return {'revision': self.access.transcoding_defaults()['revision'], 'settings': {**DEFAULT_TRANSCODING, **updates}}

    def test_admin_only_shared_storage_restart_revision_and_legacy_isolation(self):
        self.assertEqual(self.request('/api/transcoding-defaults')[0], 401)
        self.assertEqual(self.request('/api/transcoding-defaults', self.settings(), user='viewer')[0], 403)
        self.access.config['trusted_cidrs'] = ['127.0.0.1/32']
        self.assertEqual(self.request('/api/transcoding-defaults', self.settings())[0], 403)
        payload = self.settings(codec='h265', bitrate_kbps=6500, max_height=720, subtitle_language='jpn')
        self.assertEqual(self.request('/api/transcoding-defaults', payload, user='admin')[0], 200)
        for user in ('admin', 'viewer', 'other', None):
            result = json.loads(self.request('/api/transcoding-defaults', user=user)[1])
            self.assertEqual(result['settings'], payload['settings'])
            self.assertEqual(result['scope'], 'server')
            self.assertEqual(result['can_edit'], user == 'admin')
        self.assertEqual(Access(self.temp.name).transcoding_defaults()['settings'], payload['settings'])
        self.assertEqual(self.access.transcoding_path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.request('/api/transcoding-defaults', payload, user='admin')[0], 409)
        self.assertEqual(self.request('/api/transcoding-defaults', {'revision': 1, 'settings': {}}, user='admin')[0], 400)
        self.access.playback_defaults('viewer', {'subtitle_mode': 'off'})
        self.assertEqual(json.loads(self.request('/api/transcoding-defaults', user='viewer')[1])['settings'], payload['settings'])

    def test_default_subtitles_cpu_fallback_gpu_bob_and_per_channel_off(self):
        info = dict(audio_tracks=1, source_frame_rate='25', scan_known=True, interlaced=True,
                    width=1920, height=1080, subtitles=[dict(index=0, codec='dvb_subtitle', language='chi')])
        with patch.object(app, 'intel_bob_capability', return_value=dict(available=False, reason='fixture')), patch.object(app, 'track_info', return_value=info), patch.object(app, 'Playback') as playback:
            playback.return_value.id = CHANNEL
            self.assertEqual(self.request('/api/play', {'channel': CHANNEL}, user='admin')[0], 200)
            self.assertEqual(playback.call_args.args[1], 'cpu')
            self.assertEqual(playback.call_args.args[3:5], ('50', 0))
            self.assertEqual(playback.call_args.kwargs['deinterlacer'], 'bwdif')
            self.assertEqual(self.request('/api/play', {'channel': CHANNEL, 'subtitle': None, 'deinterlacer': 'yadif'}, user='admin')[0], 200)
            self.assertIsNone(playback.call_args.args[4])
            self.assertEqual(playback.call_args.kwargs['deinterlacer'], 'yadif')
            device = Path(self.temp.name) / 'renderD128'; device.touch()
            with patch.object(app, 'VAAPI_DEVICE', str(device)), patch.object(app, 'intel_bob_capability', return_value=dict(available=True, reason='fixture')):
                self.assertEqual(self.request('/api/play', {'channel': CHANNEL}, user='admin')[0], 200)
                self.assertEqual(playback.call_args.args[1], 'vaapi')
                self.assertEqual(playback.call_args.kwargs['deinterlacer'], 'vaapi_bob')

    def test_only_global_admin_settings_control_encoding_presets(self):
        payload=self.settings(cpu_preset='fast',vaapi_quality=4)
        self.assertEqual(self.request('/api/transcoding-defaults',payload,user='viewer')[0],403)
        self.assertEqual(self.request('/api/transcoding-defaults',payload,user='admin')[0],200)
        with patch.object(app,'Playback') as playback:
            playback.return_value.id=CHANNEL
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'mode':'cpu'},user='viewer')[0],200)
            self.assertEqual(playback.call_args.kwargs['cpu_preset'],'fast')
            self.assertEqual(playback.call_args.kwargs['vaapi_quality'],4)
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'cpu_preset':'medium'},user='viewer')[0],400)
            self.assertEqual(self.request('/api/play',{'channel':CHANNEL,'vaapi_quality':1},user='viewer')[0],400)
        self.assertEqual(Access(self.temp.name).transcoding_defaults()['settings']['cpu_preset'],'fast')

    def test_global_values_are_defaults_and_account_caps_still_enforced(self):
        self.assertEqual(self.request('/api/transcoding-defaults', self.settings(codec='h265', bitrate_kbps=6500, max_height=1080, frame_rate='60'), user='admin')[0], 200)
        with patch.object(app, 'Playback') as playback:
            playback.return_value.id = CHANNEL
            self.assertEqual(self.request('/api/play', {'channel': CHANNEL}, user='viewer')[0], 200)
            self.assertEqual(playback.call_args.args[6:8], ('h264', 2000))
            self.assertEqual(playback.call_args.args[3], '25')
            self.assertEqual(playback.call_args.kwargs['max_height'], 480)
            self.assertEqual(self.request('/api/play', {'channel': CHANNEL, 'codec': 'h265'}, user='viewer')[0], 403)
            self.assertEqual(self.request('/api/play', dict(channel=CHANNEL, codec='h264', bitrate_kbps=1000, max_height=360, frame_rate='25'), user='admin')[0], 200)
            self.assertEqual(playback.call_args.args[7], 1000)
            self.assertEqual(playback.call_args.kwargs['max_height'], 360)

    def test_auto_ios_compatibility_preserves_field_rate_and_radio_no_captions(self):
        with patch.object(app, 'Playback') as playback:
            playback.return_value.id = CHANNEL
            self.assertEqual(self.request('/api/play', {'channel': CHANNEL}, user='admin', headers={'User-Agent': 'iPad OS 18'})[0], 200)
            self.assertEqual(playback.call_args.args[3], '50')
            self.assertEqual(playback.call_args.args[6:8], ('h264', 4000))
            self.assertEqual(playback.call_args.args[11], 'ios')
            with patch.object(app, 'track_info', return_value=dict(audio_only=True, audio_tracks=1, subtitles=[])):
                self.assertEqual(self.request('/api/play', {'channel': CHANNEL}, user='admin')[0], 200)
                self.assertEqual(playback.call_args.args[1], 'audio')
                self.assertIsNone(playback.call_args.args[4])

    def test_partial_overrides_can_be_cleared_without_other_channels_or_global_change(self):
        payload = dict(channel=CHANNEL, settings={'bitrate_kbps': 3000, 'subtitle': None})
        self.assertEqual(self.request('/api/preferences', payload, user='viewer')[0], 200)
        self.assertEqual(self.access.preferences('viewer', app.visibility_scope(), CHANNEL), payload['settings'])
        self.assertEqual(self.request('/api/preferences', {'channel': CHANNEL, 'settings': {}}, user='viewer')[0], 200)
        self.assertEqual(self.access.preferences('viewer', app.visibility_scope(), CHANNEL), {})
        self.assertEqual(self.access.transcoding_defaults()['settings'], DEFAULT_TRANSCODING)

    def test_bob_failure_does_not_remove_gpu_from_status_defaults_or_playback(self):
        hardware = dict(available=True, selectable=True, bob_available=False,
                        reason='Fixture: Bob failed, encoding passed.', encode_error='', bob_error='Fixture Bob error')
        device = Path(self.temp.name) / 'renderD128'; device.touch()
        with patch.object(app, 'VAAPI_DEVICE', str(device)), patch.object(app, 'intel_bob_capability', return_value=hardware), patch.object(app, 'Playback') as playback:
            saved = json.loads(self.request('/api/transcoding-defaults', user='viewer')[1])
            self.assertEqual(saved['effective']['mode'], 'vaapi')
            self.assertEqual(saved['effective']['deinterlacer'], 'bwdif')
            self.assertTrue(saved['hardware']['selectable']); self.assertEqual(saved['hardware']['bob_error'], 'Fixture Bob error')
            status = json.loads(self.request('/api/status', user='viewer')[1])
            self.assertTrue(status['intel_bob']['available']); self.assertFalse(status['intel_bob']['bob_available'])
            playback.return_value.id = CHANNEL
            self.assertEqual(self.request('/api/play', {'channel': CHANNEL}, user='admin')[0], 200)
            self.assertEqual((playback.call_args.args[1], playback.call_args.kwargs['deinterlacer']), ('vaapi', 'bwdif'))
            self.assertEqual(playback.call_args.args[3], '50')
            self.assertEqual(self.request('/api/play', dict(channel=CHANNEL, mode='vaapi', deinterlacer='vaapi_bob'), user='admin')[0], 200)
            self.assertEqual(playback.call_args.kwargs['deinterlacer'], 'vaapi_bob')

    def test_encoding_check_failure_still_allows_explicit_intel_play_request(self):
        hardware = dict(available=False, selectable=True, bob_available=False, reason='Fixture encode check failed')
        device = Path(self.temp.name) / 'renderD128'; device.touch()
        with patch.object(app, 'VAAPI_DEVICE', str(device)), patch.object(app, 'intel_bob_capability', return_value=hardware), patch.object(app, 'Playback') as playback:
            playback.return_value.id = CHANNEL
            self.assertEqual(self.request('/api/play', dict(channel=CHANNEL, mode='vaapi', deinterlacer='bwdif'), user='admin')[0], 200)
            self.assertEqual(playback.call_args.args[1], 'vaapi')

if __name__ == '__main__': unittest.main()
