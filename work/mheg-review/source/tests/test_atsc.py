from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import io
import tempfile
import unittest
import os
import subprocess
import json
import time
from urllib.parse import parse_qs
import atsc
import hls_captions
from translation import CaptionSession, signed_request, TranslationRuntime, TranslationConfig, DEFAULT_TRANSLATION
from test_access import app


class ClosedCaptionTests(unittest.TestCase):
    def test_probe_requires_decoded_cc_evidence_and_offers_bounded_services(self):
        video=dict(codec_type='video',closed_captions=1)
        data={'closed_caption_services':{'608':[], '708':[3]}}
        tracks=atsc.tracks(data,video,0)
        self.assertEqual((tracks[0]['codec'],tracks[0]['cc_service']),('cea_708',3))
        self.assertEqual(len(atsc.tracks(data,video,30)),2)
        self.assertEqual(atsc.tracks(data,{},0),[])
        self.assertTrue(atsc.tracks({'frames':[{'side_data_list':[{'side_data_type':'ATSC A53 Part 4 Closed Captions'}]}]}, {},0))
        baseline={(t['codec'],t['cc_service']):t['index'] for t in atsc.tracks({},video,2)}
        later={(t['codec'],t['cc_service']):t['index'] for t in atsc.tracks(data,video,2)}
        self.assertEqual(baseline,later)

    def test_tuple_detection_distinguishes_active_608_and_708_services(self):
        analog=b'GA94\x03\x41\xff\xfc\x94\x20\xff'
        # One DTVCC packet: service 1, one byte of text, zero padding.
        digital=b'GA94\x03\x42\xff\xff\x02\x21\xfeA\0\xff'
        self.assertEqual(atsc.services(analog)['608'],[1])
        self.assertEqual(atsc.services(digital)['708'],[1])
        self.assertEqual(atsc.services(b'GA94\x03\x41\xff\xfc\x80\x80\xff')['608'],[])
        padding=atsc.services(b'GA94\x03\x41\xff\xf8\x80\x80\xff')
        self.assertTrue(padding['present'])
        self.assertTrue(atsc.tracks({'closed_caption_services':padding},{'codec_name':'mpeg2video'},0))
        self.assertFalse(atsc.services(b'GA94\x03\x41\xff\x00\x80\x80\xff')['present'])

    def test_service_arguments_are_validated_and_cannot_accept_paths_or_options(self):
        for codec,service in [('eia_608',1),('eia_608',4),('cea_708',63)]:
            cmd=atsc.command(dict(codec=codec,cc_service=service))
            self.assertIn('--stdin',cmd);self.assertIn('--stdout',cmd)
            if codec=='cea_708':self.assertEqual(cmd[-2:],['--service',str(service)])
        for codec,service in [('cea_708',0),('cea_708',64),('eia_608',5),('eia_608',True),('eia_608','--sendto'),('http://source.example/',1)]:
            with self.subTest(codec=codec,service=service),self.assertRaises(ValueError):atsc.command(dict(codec=codec,cc_service=service))

    def test_srt_uses_finite_broadcast_times_preserves_lines_and_bounded_text(self):
        e=atsc.srt_event(['1','00:00:01,001 --> 00:00:04,004','HELLO','WORLD'])
        self.assertEqual((e['start'],e['end'],e['original']),(1.001,4.004,'HELLO\nWORLD'))
        for lines in [[],['1','00:00:04,000 --> 00:00:01,000'],['1','00:60:00,000 --> 00:61:00,000'],['1','junk --> path']]:
            self.assertIsNone(atsc.srt_event(lines))
        self.assertEqual(len(atsc.srt_event(['1','00:00:01,000 --> 00:00:02,000','x'*9000])['original']),5000)

    def test_english_provider_signing_does_not_change_legacy_japanese(self):
        for language in ['en','ja']:
            r=signed_request('A caption','fixture-id','fixture-secret',source_language=language)
            self.assertEqual(parse_qs(r.data.decode())['SourceLanguage'],[language])
        with self.assertRaises(ValueError):signed_request('x','a','b',source_language='file:///secret')

    def test_translation_cache_separates_languages_and_counts_real_requests(self):
        with tempfile.TemporaryDirectory() as folder:
            config=TranslationConfig(folder)
            config.save(dict(revision=0,settings={**DEFAULT_TRANSLATION,'provider':'aliyun','target_language':'zh-Hans',
                'api_key':'fixture-secret','access_key_id':'fixture-id','enabled':True}))
            provider=Mock(side_effect=lambda text,settings:settings['source_language']+':'+text)
            runtime=TranslationRuntime(config,provider=provider)
            try:
                self.assertEqual(runtime.submit('SAME',1,'en').result(2),'en:SAME')
                self.assertEqual(runtime.submit('SAME',1,'ja').result(2),'ja:SAME')
                self.assertEqual(runtime.submit('SAME',1,'en').result(2),'en:SAME')
                self.assertEqual(provider.call_count,2)
                self.assertEqual(runtime.usage()['requests'],2)
            finally:runtime.close()

    def test_original_only_never_translates_and_late_translation_does_not_extend_expiry(self):
        settings={'layout':'ja-zh','target_language':'zh-Hant'}
        original=CaptionSession(None,None,0,settings,source_language='en')
        try:
            original.accept(dict(start=1,end=4,japanese='HELLO',original='HELLO'))
            self.assertFalse(original.snapshot()['translated'])
            self.assertEqual(original.snapshot()['source_language'],'en')
        finally:original.close()
        future=Future();runtime=Mock();runtime.submit.return_value=future
        session=CaptionSession(None,runtime,3,settings,source_language='en')
        try:
            session.accept(dict(start=1,end=4,japanese='HELLO',original='HELLO'))
            runtime.submit.assert_called_once_with('HELLO',3,'en')
            session.accept(dict(start=4,end=4.04,japanese='',original=''))
            future.set_result('你好')
            self.assertEqual(session.snapshot()['events'][0]['end'],4)
        finally:session.close()

    def test_hls_metadata_and_plain_original_cues_work_without_translation(self):
        data=hls_captions.master(b'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nindex.m3u8\n','en',False)
        self.assertIn(b'NAME="English CC",LANGUAGE="en"',data)
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);(folder/'index.m3u8').write_text('#EXTM3U\n#EXTINF:2,\nseg00000000.m4s\n')
            caption=Mock();caption.snapshot.return_value=dict(translated=False,events=[dict(id=1,start=0,end=2,original='A < B\nSECOND',chinese='')])
            text=hls_captions.media(SimpleNamespace(folder=folder,captions=caption),'captions.vtt').decode()
            self.assertIn('A &lt; B\nSECOND',text)

    def test_gpu_bob_remains_in_main_pipeline_and_cc_is_a_video_copy_output(self):
        with tempfile.TemporaryDirectory() as folder:
            args=app.command(Path(folder),'vaapi',subtitle=0,canvas=(1920,1080),subtitle_codec='eia_608',
                deinterlacer='vaapi_bob',frame_rate='60000/1001',closed_caption=dict(codec='eia_608',cc_service=1),translation=(1,{}))
            self.assertIn('vaapi',args)
            self.assertIn('deinterlace_vaapi=mode=bob:rate=field:auto=1',','.join(args))
            self.assertEqual(args.count('-i'),1)
            self.assertEqual(args[-1],'pipe:1')
            self.assertNotIn('captions.ass',','.join(args))
            self.assertNotIn('libaribcaption',args)
            self.assertEqual(args[args.index('-sei:v')+1],'-a53_cc')
            args=app.command(Path(folder),'cpu',closed_caption=dict(codec='cea_708',cc_service=1))
            self.assertEqual(args[args.index('-a53cc')+1],'0')

    def test_decoder_reader_has_bounded_output_and_original_payload_is_never_interpreted(self):
        worker=atsc.ClosedCaptionSession.__new__(atsc.ClosedCaptionSession)
        import threading
        worker.closed=threading.Event();worker.proc=Mock(stdout=io.BytesIO(b'x'*8193+b'\n'))
        worker.fail=Mock();worker.accept=Mock()
        worker._read();worker.fail.assert_called_once();worker.accept.assert_not_called()

    @unittest.skipUnless(os.getenv('ATSC_TEST_ENGINE'),'ATSC_TEST_ENGINE must select the built CCExtractor for real 608/708 fixtures')
    def test_actual_608_and_708_decoders_clear_at_the_finite_fixture_time(self):
        from atsc_fixture import make_fixture
        with tempfile.TemporaryDirectory() as folder,patch.object(atsc,'ENGINE',os.environ['ATSC_TEST_ENGINE']):
            for kind,codec in [('608','eia_608'),('708','cea_708')]:
                with self.subTest(kind=kind):
                    path=make_fixture(os.getenv('FIXTURE_FFMPEG','ffmpeg'),folder,kind)
                    result=subprocess.run(atsc.command(dict(codec=codec,cc_service=1)),input=path.read_bytes(),capture_output=True,timeout=20)
                    self.assertEqual(result.returncode,0)
                    blocks=result.stdout.decode('utf-8-sig').replace('\r\n','\n').split('\n\n')
                    events=[event for block in blocks if (event:=atsc.srt_event(block.splitlines()))]
                    event=next(e for e in events if 'TAOHUB CC'+kind in e['original'])
                    self.assertAlmostEqual(event['start'],1,delta=.2)
                    self.assertAlmostEqual(event['end'],4,delta=.2)

    @unittest.skipUnless(os.getenv('ATSC_TEST_ENGINE'),'ATSC_TEST_ENGINE must select the built CCExtractor for the media-clock fixture')
    def test_actual_video_copy_caption_clock_and_mock_bilingual_native_rendition(self):
        from atsc_fixture import make_fixture
        with tempfile.TemporaryDirectory() as folder,patch.object(atsc,'ENGINE',os.environ['ATSC_TEST_ENGINE']):
            folder=Path(folder)
            source=make_fixture(os.getenv('FIXTURE_FFMPEG','ffmpeg'),folder,'708')
            future=Future();future.set_result('合成字幕測試')
            runtime=Mock();runtime.submit.return_value=future
            cmd=app.command(folder,'cpu',frame_rate='60000/1001',bitrate_kbps=2000,
                closed_caption=dict(codec='cea_708',cc_service=1))
            with (folder/'encoder.log').open('wb') as log:
                proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log)
                session=atsc.ClosedCaptionSession(proc.stdout,folder,dict(codec='cea_708',cc_service=1),runtime,1,
                    {'layout':'ja-zh','target_language':'zh-Hant'})
                try:
                    proc.stdin.write(source.read_bytes());proc.stdin.close();proc.wait(timeout=40)
                    deadline=time.monotonic()+3
                    while time.monotonic()<deadline and any(t.is_alive() for t in session.workers):time.sleep(.05)
                    self.assertEqual(proc.returncode,0)
                    self.assertIsNone(session.snapshot()['error'])
                    event=next(e for e in session.snapshot()['events'] if 'TAOHUB CC708' in e['original'])
                    self.assertAlmostEqual(event['start'],1,delta=.2)
                    self.assertAlmostEqual(event['end'],4,delta=.2)
                    runtime.submit.assert_called_once_with('TAOHUB CC708',1,'en')
                    native=hls_captions.media(SimpleNamespace(folder=folder,captions=session),'captions.vtt').decode()
                    self.assertIn('TAOHUB',native);self.assertIn('CC708',native)
                    self.assertIn('合成字幕測試',native);self.assertIn('position:5.0%,line-left',native)
                    self.assertIn('line:88%',native)
                    output=subprocess.run([app.FFPROBE,'-v','error','-show_entries','stream=r_frame_rate',
                        '-select_streams','v:0','-of','json',str(folder/'index.m3u8')],capture_output=True,check=True,timeout=10)
                    self.assertEqual(json.loads(output.stdout)['streams'][0]['r_frame_rate'],'60000/1001')
                finally:
                    session.close()
                    if proc.poll() is None:proc.kill();proc.wait(timeout=5)
                    try:proc.stdin.close()
                    except (OSError,ValueError):pass


if __name__=='__main__':unittest.main()
