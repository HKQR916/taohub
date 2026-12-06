"""AVS CPU decoding must retain GPU encoding; DRA must become AAC."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from test_access import app
from access import DEFAULT_LIMITS


class BroadcastCodecTests(unittest.TestCase):
    def info(self, video='cavs', audio=('dra',)):
        return app.describe_tracks({'streams': [
            {'codec_type': 'video', 'codec_name': video, 'profile': 'Guangdian',
             'width': 1920, 'height': 1080, 'avg_frame_rate': '25', 'field_order': 'tt'},
            *[{'codec_type': 'audio', 'codec_name': codec} for codec in audio]]})

    def options(self, info, **body):
        exists = Path.exists
        with patch.object(app, 'intel_bob_capability', return_value={'available': True, 'bob_available': True}), \
             patch.object(app.Path, 'exists', lambda path: True if str(path) == app.VAAPI_DEVICE else exists(path)):
            return app.playback_options({'mode': 'vaapi', 'subtitle': None, **body}, info,
                                        {'limits': DEFAULT_LIMITS}, {})

    def test_metadata_preserves_audio_order_and_profile(self):
        info = self.info(audio=('aac', 'dra'))
        self.assertEqual(info['video_codec'], 'cavs')
        self.assertEqual(info['video_profile'], 'Guangdian')
        self.assertEqual(info['audio_codecs'], ['aac', 'dra'])

    def test_avs_uses_software_decode_and_gpu_h264_or_hevc(self):
        with patch.object(app, 'broadcast_decoder_capabilities', return_value={'cavs': True, 'dra': True}):
            for codec, encoder in [('h264', 'h264_vaapi'), ('h265', 'hevc_vaapi')]:
                options = self.options(self.info(), codec=codec, deinterlacer='vaapi_bob')
                self.assertEqual(options['deinterlacer'], 'bwdif')
                self.assertEqual(options['mode'], 'vaapi')
                args = app.command(Path('/tmp/fixture'), **options)
                self.assertNotIn('-hwaccel', args)
                self.assertIn('hwupload', args[args.index('-vf') + 1])
                self.assertIn(encoder, args)
                self.assertEqual(args[args.index('-c:a') + 1], 'aac')

    def test_dra_only_changes_selected_audio_and_keeps_h264_gpu_decode(self):
        with patch.object(app, 'broadcast_decoder_capabilities', return_value={'cavs': True, 'dra': False}):
            info = self.info('h264', ('aac', 'dra'))
            options = self.options(info, audio=0)
            self.assertEqual(options['deinterlacer'], 'vaapi_bob')
            with self.assertRaisesRegex(app.PlaybackUnavailable, 'DRA'):
                self.options(info, audio=1)

    def test_missing_cavs_and_original_video_fail_clearly(self):
        with patch.object(app, 'broadcast_decoder_capabilities', return_value={'cavs': False, 'dra': True}):
            with self.assertRaisesRegex(app.PlaybackUnavailable, 'CAVS'):
                self.options(self.info())
            with self.assertRaisesRegex(ValueError, 'requires transcoding'):
                self.options(self.info(), mode='copy')

    def test_probe_distinguishes_stock_cavs_from_avs_plus(self):
        for description, advertised in [('JiZhun profile', False), ('AVS1-P16, Guangdian profile', True)]:
            app.broadcast_decoder_capabilities.cache_clear()
            output = f' V..... cavs Chinese AVS ({description})\n A....D libdra dra audio decoder\n'
            with patch.object(app.subprocess, 'run', return_value=SimpleNamespace(returncode=0, stdout=output)):
                self.assertEqual(app.broadcast_decoder_capabilities('fixture'),
                                 {'cavs': True, 'avs_plus_advertised': advertised, 'dra': True})
        app.broadcast_decoder_capabilities.cache_clear()

    def test_known_avs_plus_requires_advertised_guangdian_support(self):
        with patch.object(app,'broadcast_decoder_capabilities',return_value={'cavs':True,'dra':True,'avs_plus_advertised':False}):
            with self.assertRaisesRegex(app.PlaybackUnavailable,'AVS\\+ Guangdian'):
                self.options(self.info())
            info=self.info();info['video_profile']='JiZhun'
            self.assertEqual(self.options(info)['mode'],'vaapi')


if __name__ == '__main__':
    unittest.main()
