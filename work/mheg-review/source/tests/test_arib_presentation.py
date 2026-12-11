import unittest,tempfile
from pathlib import Path
from types import SimpleNamespace
import hls_captions

class AribPresentationTests(unittest.TestCase):
    def test_vtt_font_size_order_markup_and_original_deadlines(self):
        for order in ('ja-zh','zh-ja'):
            with self.subTest(order=order),tempfile.TemporaryDirectory() as directory:
                folder=Path(directory);(folder/'index.m3u8').write_text('#EXTM3U\nseg00000001.m4s\n')
                snapshot={'source_language':'ja','layout':order,'translated':True,'events':[{'id':1,'start':1,'end':2,'japanese':'日<本>\n字幕','chinese':'中<文>'}]}
                item=SimpleNamespace(folder=folder,captions=SimpleNamespace(snapshot=lambda:snapshot))
                vtt=hls_captions.media(item,'captions.vtt',translation_settings={'font':'wenkai','size':75}).decode()
                self.assertIn('Tao-wenkai-cjk',vtt);self.assertIn('font-size:75%',vtt)
                self.assertIn('00:00:01.000 --> 00:00:02.000',vtt);self.assertIn('<c.tao-translation>中&lt;文&gt;</c>',vtt)
                self.assertLess(vtt.index('日&lt;本&gt; 字幕') if order=='ja-zh' else vtt.index('中&lt;文&gt;'),vtt.index('中&lt;文&gt;') if order=='ja-zh' else vtt.index('日&lt;本&gt; 字幕'))

    def test_background_and_position_are_sanitized_and_vtt_has_requested_anchor(self):
        from translation import presentation
        self.assertEqual(presentation({})['background_opacity'],65)
        self.assertEqual(presentation({'position_x':True,'position_y':-2,'background_opacity':999})['position_x'],50)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'index.m3u8').write_text('#EXTM3U\nseg00000001.m4s\n')
            item=SimpleNamespace(folder=root,captions=SimpleNamespace(snapshot=lambda:{'source_language':'ja','events':[{'id':1,'start':1,'end':2,'japanese':'JP','chinese':'ZH'}]}))
            result=hls_captions.media(item,'captions.vtt',translation_settings={'background_opacity':40,'position_x':20,'position_y':30}).decode()
            self.assertIn('::cue(.tao-original) { font-family:Tao-noto-jp-',result);self.assertIn('<c.tao-original>JP</c>',result);self.assertIn('rgba(0,0,0,0.4)',result);self.assertIn('line:70%,end position:20%,auto',result)

    def test_atsc_bilingual_uses_same_font_size_background_position_and_deadline_as_arib(self):
        for source in ('ja','en'):
            with self.subTest(source=source),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);(root/'index.m3u8').write_text('#EXTM3U\nseg00000001.m4s\n')
                event={'id':1,'start':2,'end':3,'original':'Original <text>','chinese':'譯文','screen':[{'text':'Original <text>','x':5,'y':80,'width':50,'color':'#ffffff'}]}
                item=SimpleNamespace(folder=root,captions=SimpleNamespace(snapshot=lambda:{'source_language':source,'translated':True,'events':[event]}))
                result=hls_captions.media(item,'captions.vtt',translation_settings={'font':'wenkai','size':75,'background_opacity':40,'position_x':20,'position_y':30}).decode()
                self.assertIn('Tao-wenkai-cjk',result);self.assertIn('font-size:75%',result);self.assertIn('rgba(0,0,0,0.4)',result)
                self.assertIn('line:70%,end position:20%,auto',result);self.assertNotIn('line-left',result)
                self.assertIn('00:00:02.000 --> 00:00:03.000',result);self.assertIn('<c.tao-original>Original &lt;text&gt;</c>',result);self.assertIn('<c.tao-translation>譯文</c>',result)
