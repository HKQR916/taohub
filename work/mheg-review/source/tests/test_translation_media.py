"""Optional real ARIB media regression: ARIB_FFMPEG=/path/to/patched/ffmpeg."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch
from arib_fixture import make_arib_fixture
from test_access import app
from translation import TranslationConfig, TranslationRuntime, CaptionSession, DEFAULT_TRANSLATION, OpenCC


class MediaTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv('ARIB_FFMPEG') and shutil.which('ffmpeg') and OpenCC,
                         'Set ARIB_FFMPEG to the patched build and install requirements.txt')
    def test_live_arib_same_clock_clear_and_local_traditional_conversion(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder);source=folder/'fixture.ts'
            make_arib_fixture(source,'ffmpeg')
            config=TranslationConfig(folder/'data')
            config.save(dict(revision=0,settings={**DEFAULT_TRANSLATION,'provider':'aliyun','enabled':True,'access_key_id':'fixture-id','api_key':'fixture-secret'}))
            revision,settings=config.private();calls=[]
            def provider(text,settings):calls.append(text);return '电视测试字幕'
            runtime=TranslationRuntime(config,provider=provider)
            with patch.object(app,'FFMPEG',os.environ['ARIB_FFMPEG']):
                args=app.command(folder,'cpu',frame_rate=50,subtitle=0,canvas=(640,360),subtitle_codec='arib_caption',bitrate_kbps=500,translation=(revision,settings))
            args[args.index('-i'):args.index('-i')]=['-re']
            args[args.index('pipe:0')]=str(source)
            proc=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            session=CaptionSession(folder/'captions.ass',runtime,revision,settings)
            early=False;started=time.monotonic()
            try:
                while proc.poll() is None and time.monotonic()-started<20:
                    early |= any(e['chinese'] for e in session.snapshot()['events'])
                    time.sleep(.1)
                error=proc.communicate(timeout=5)[1].decode()
                self.assertEqual(proc.returncode,0,error)
                time.sleep(.3);events=session.snapshot()['events']
                self.assertTrue(early,'Text output must be available before EOF')
                self.assertEqual([e['japanese'] for e in events],['ＦＩＲＳＴ','','ＴＩＭＥＤ','ＬＡＳＴ',''])
                self.assertAlmostEqual(events[0]['end'],1.46,places=2)
                self.assertAlmostEqual(events[2]['end'],3.96,places=2)
                self.assertEqual([e['chinese'] for e in events if e['japanese']],['電視測試字幕']*3)
                self.assertEqual(len(calls),3)
                data=json.loads(subprocess.check_output(['ffprobe','-v','error','-read_intervals','%+0.1','-show_frames','-select_streams','v','-show_entries','frame=pts_time,interlaced_frame','-of','json',str(folder/'index.m3u8')]))
                self.assertAlmostEqual(float(data['frames'][0]['pts_time']),0,places=2)
                stream=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=avg_frame_rate','-select_streams','v','-of','json',str(folder/'index.m3u8')]))
                self.assertEqual(stream['streams'][0]['avg_frame_rate'],'50/1')
            finally:
                session.close();runtime.close()
                if proc.poll() is None:proc.kill();proc.wait()


class RecordingMediaTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv('ARIB_FFMPEG') and shutil.which('ffmpeg') and OpenCC,
                         'Set ARIB_FFMPEG to the patched build and install requirements.txt')
    def test_seeked_recording_keeps_bilingual_captions_on_video_clock(self):
        import io,recordings
        from access import Access,DEFAULT_LIMITS
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'recording.ts';make_arib_fixture(source,'ffmpeg');payload=source.read_bytes()
            config=TranslationConfig(root/'translation');config.save(dict(revision=0,settings={**DEFAULT_TRANSLATION,'provider':'aliyun','enabled':True,'access_key_id':'fixture-id','api_key':'fixture-secret'}))
            runtime=TranslationRuntime(config,provider=lambda *args:'电视测试字幕')
            access=Access(root/'access');handler=app.Handler.__new__(app.Handler);handler.headers={'User-Agent':'Test'};handler.principal={'owner':'recording-test','revision':0,'limits':DEFAULT_LIMITS}
            raw=dict(uuid='e'*32,channel=None,channelname='Test',disp_title='ARIB recording',start_real=100,stop_real=108,filesize=len(payload),sched_status='completed')
            class Response(io.BytesIO):pass
            def upstream(path,headers=None,method=None,**kwargs):
                begin,end=0,len(payload)-1;requested=(headers or {}).get('Range')
                if requested:
                    left,right=requested[6:].split('-');begin=int(left);end=min(end,int(right)) if right else end
                response=Response(payload[begin:end+1]);response.status=206 if requested else 200
                response.headers={'Content-Length':str(max(0,end-begin+1)),'Accept-Ranges':'bytes','Content-Range':f'bytes {begin}-{end}/{len(payload)}'}
                return response
            try:
                with patch.object(app,'WORK',root),patch.object(app,'ACCESS',access),patch.object(app,'TRANSLATION',config),patch.object(app,'TRANSLATOR',runtime),patch.object(app,'FFMPEG',os.environ['ARIB_FFMPEG']),patch.object(app,'CPU_PRESET','ultrafast'),patch.object(app,'intel_bob_capability',return_value={'available':False}),patch.object(app,'upstream',side_effect=upstream),patch.object(app,'tvh_json',return_value={'entries':[raw],'total':1}):
                    result=recordings.start(app,handler,dict(recording=raw['uuid'],offset=2,mode='cpu',deinterlacer='bwdif',bitrate_kbps=500,subtitle=0,subtitle_translation='bilingual'))
                    item=app.SESSIONS[result['id']]
                    try:
                        item.proc.wait(timeout=20);time.sleep(.5)
                        self.assertIsNone(item.status()['error']);events=item.captions.snapshot()['events']
                        timed=next(e for e in events if e['japanese']=='ＴＩＭＥＤ')
                        self.assertEqual(timed['chinese'],'電視測試字幕');self.assertAlmostEqual(timed['start'],.96,places=2)
                        frames=json.loads(subprocess.check_output(['ffprobe','-v','error','-read_intervals','%+0.1','-show_frames','-select_streams','v','-show_entries','frame=pts_time','-of','json',str(item.folder/'index.m3u8')]))['frames']
                        self.assertAlmostEqual(float(frames[0]['pts_time']),0,places=2)
                    finally:app.dispose(item.id)
            finally:runtime.close()
