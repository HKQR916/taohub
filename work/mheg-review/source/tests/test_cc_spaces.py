"""Blank cells between words share the CC background without moving the text."""
import json,tempfile,unittest
import atsc
from tv_settings import TVSettings,CC_DEFAULTS
class SpacesTests(unittest.TestCase):
 def test_608_gaps_and_style_boundaries_keep_grid_width(self):
  raw=dict(tao_cc=1,rows=15,cols=32,start=1000,end=4000,cells=[[2,1,'A','ffffff',0,0],[2,3,'B','ffffff',0,0],[2,5,'C','00ff00',0,0]])
  e=atsc.screen_event(json.dumps(raw));self.assertEqual(e['screen'][0]['text'],'A B ');self.assertEqual(e['screen'][1]['text'],'C');self.assertAlmostEqual(e['screen'][0]['x']+e['screen'][0]['width'],e['screen'][1]['x'],places=3)
  raw['cells']=[[2,1,'A','ffffff',0,0],[2,20,'B','ffffff',0,0]];e=atsc.screen_event(json.dumps(raw));self.assertEqual(len(e['screen']),2)
 def test_opacity_supports_full_range_and_rejects_invalid_values(self):
  with tempfile.TemporaryDirectory() as d:
   store=TVSettings(d,'cc');self.assertEqual(store.snapshot()['settings']['opacity'],100)
   for opacity in [0,37,100]:
    current=store.snapshot();saved=store.save(dict(revision=current['revision'],settings={**CC_DEFAULTS,'opacity':opacity}));self.assertEqual(saved['settings']['opacity'],opacity)
   for opacity in [-1,101,True]:
    with self.assertRaises(ValueError):store.save(dict(revision=store.snapshot()['revision'],settings={**CC_DEFAULTS,'opacity':opacity}))
