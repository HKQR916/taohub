"""Keep the legacy DRA pipeline while routing explicit ARIB composition safely."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROUTER = Path(__file__).resolve().parents[1] / 'system-ffmpeg' / 'arib-router'


class AribRouterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = dict(os.environ, LIBVA_DRIVERS_PATH='/legacy/driver',
                        TAOHUB_ARIB_VAAPI_DRIVERS='/container/driver')
        for name in ('legacy', 'arib'):
            file = self.root / name
            file.write_text(f'#!{sys.executable}\n' + '''import json,os,sys
name=os.path.basename(sys.argv[0])
if '-decoders' in sys.argv:
    if os.getenv(name.upper()+'_FAIL'): sys.exit(7)
    print(' V..... cavs AVS1-P16, Guangdian' if name=='legacy' else ' V....D cavs JiZhun')
    print(' A....D libdra DRA' if name=='legacy' else ' S..... libaribcaption ARIB')
else:
    print(json.dumps({'engine':name,'arguments':sys.argv[1:],'driver':os.environ.get('LIBVA_DRIVERS_PATH')}))
''')
            file.chmod(0o700)
            self.env['TAOHUB_' + ('LEGACY' if name == 'legacy' else 'ARIB') + '_FFMPEG'] = str(file)

    def run_router(self, *args):
        return subprocess.run(['sh', str(ROUTER), *args], env=self.env, text=True, capture_output=True, timeout=5)

    def test_decoder_query_keeps_legacy_and_adds_only_arib(self):
        result = self.run_router('-hide_banner', '-decoders')
        self.assertEqual(result.returncode, 0)
        self.assertIn('libdra', result.stdout)
        self.assertIn('AVS1-P16', result.stdout)
        self.assertIn('libaribcaption', result.stdout)
        self.assertEqual(result.stdout.count('cavs'), 1)

    def test_unavailable_arib_keeps_legacy_capabilities(self):
        self.env['ARIB_FAIL'] = '1'
        result = self.run_router('-hide_banner', '-decoders')
        self.assertEqual(result.returncode, 0)
        self.assertIn('libdra', result.stdout)
        self.assertNotIn('libaribcaption', result.stdout)

    def test_failed_legacy_query_is_not_hidden(self):
        self.env['LEGACY_FAIL'] = '1'
        result = self.run_router('-hide_banner', '-decoders')
        self.assertEqual(result.returncode, 7)
        self.assertNotIn('libaribcaption', result.stdout)

    def test_arib_composition_uses_container_driver(self):
        arguments = ['-c:s:0', 'libaribcaption', '-i', 'pipe:0', '-f', 'null', '-']
        result = self.run_router(*arguments)
        data = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(data, {'engine': 'arib', 'arguments': arguments, 'driver': '/container/driver'})
        self.assertEqual(json.loads(self.run_router('-h', 'decoder=libaribcaption').stdout)['engine'], 'arib')

    def test_other_work_keeps_legacy_arguments_and_driver(self):
        arguments = ['-i', 'file with spaces;$(not-a-command).ts', '-c:v', 'h264_vaapi']
        result = self.run_router(*arguments)
        data = json.loads(result.stdout)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(data, {'engine': 'legacy', 'arguments': arguments, 'driver': '/legacy/driver'})


if __name__ == '__main__':
    unittest.main()
