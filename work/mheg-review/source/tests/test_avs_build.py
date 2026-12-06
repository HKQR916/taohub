"""Optional media build provenance and real private AVS+ fixture checks."""
import hashlib
import io
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_access import app

ROOT = Path(__file__).resolve().parents[1]


class AVSBuildTests(unittest.TestCase):
    def test_avs2_linux_patch_matches_provenance(self):
        record = json.loads((ROOT / 'patches/avs2-SOURCE.json').read_text())
        patch_data = (ROOT / 'patches/davs2-linux-10bit.patch').read_bytes()
        self.assertEqual(hashlib.sha256(patch_data).hexdigest(), record['local_patch_sha256'])

    def test_pinned_patch_and_complete_added_sources_match_record(self):
        record = json.loads((ROOT / 'patches/avs-plus-SOURCE.json').read_text())
        data = (ROOT / 'patches' / record['local_patch']).read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(), record['local_patch_sha256'])
        sections = re.split(r'(?m)^--- ', data.decode())
        added = {}
        for section in sections:
            if not section.startswith('/dev/null\n+++ b/'):
                continue
            name = section.splitlines()[1].removeprefix('+++ b/')
            lines = section.splitlines(keepends=True)[3:]
            content = ''.join(line[1:] for line in lines if line.startswith('+'))
            added[name] = hashlib.sha256(content.encode()).hexdigest()
        self.assertEqual(added, record['files_sha256'])
        self.assertNotIn('libavcodec/libdradec.c', added)

    def test_invalid_build_flag_stops_before_download_or_build(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(['sh', str(ROOT / 'build-media.sh')], cwd=directory,
                env={**os.environ, 'ENABLE_AVS_PLUS': 'unexpected'},
                capture_output=True, text=True, timeout=3)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('ENABLE_AVS_PLUS must be 0 or 1', result.stderr)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_invalid_avs2_flag_stops_before_download_or_build(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(['sh', str(ROOT / 'build-media.sh')], cwd=directory,
                env={**os.environ, 'ENABLE_AVS_PLUS': '0', 'ENABLE_AVS2': 'unexpected'},
                capture_output=True, text=True, timeout=3)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('ENABLE_AVS2 must be 0 or 1', result.stderr)
            self.assertEqual(list(Path(directory).iterdir()), [])

    @unittest.skipUnless(os.getenv('AVS_FFMPEG') and os.getenv('AVS_TEST_SAMPLE'),
                         'Set AVS_FFMPEG and AVS_TEST_SAMPLE for a private AVS+ fixture')
    def test_real_broadcast_probe_and_50p_transcode_keep_arib(self):
        executable = Path(os.environ['AVS_FFMPEG'])
        probe = executable.with_name('ffprobe')
        sample = Path(os.environ['AVS_TEST_SAMPLE'])
        self.assertLessEqual(sample.stat().st_size, 6 * 1024 * 1024)
        data = sample.read_bytes()
        capabilities = app.broadcast_decoder_capabilities(str(executable))
        self.assertTrue(capabilities['avs_plus_advertised'])
        self.assertTrue(app.arib_decoder_available(str(executable)))
        with patch.object(app, 'FFMPEG', str(executable)), \
             patch.object(app, 'FFPROBE', str(probe)), \
             patch.object(app, 'upstream', return_value=io.BytesIO(data)):
            info = app.probe_tracks('a' * 32, {})
        self.assertEqual(info['video_profile'], 'Guangdian')
        self.assertTrue(info['scan_known'])
        self.assertTrue(info['interlaced'])
        self.assertEqual(info['source_frame_rate'], '25')
        self.assertGreater(info['width'], 0)
        self.assertGreater(info['height'], 0)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'output.mp4'
            subprocess.run([str(executable), '-v', 'error', '-i', str(sample), '-t', '1',
                '-vf', 'bwdif=mode=send_field:parity=auto:deint=all,scale=1024:576,setsar=1',
                '-c:v', 'libx264', '-preset', 'veryfast', '-c:a', 'aac', str(output)],
                check=True, capture_output=True, timeout=25)
            result = subprocess.run([str(probe), '-v', 'error', '-show_entries',
                'stream=codec_name,codec_type,width,height,r_frame_rate,field_order',
                '-of', 'json', str(output)], check=True, capture_output=True, timeout=5)
            streams = json.loads(result.stdout)['streams']
            video = next(item for item in streams if item['codec_type'] == 'video')
            self.assertEqual((video['codec_name'], video['width'], video['height'],
                              video['r_frame_rate'], video['field_order']),
                             ('h264', 1024, 576, '50/1', 'progressive'))
            self.assertTrue(any(item['codec_name'] == 'aac' for item in streams))


if __name__ == '__main__':
    unittest.main()
