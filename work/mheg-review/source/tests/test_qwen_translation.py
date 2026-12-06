"""Official China Qwen-MT wire format; synthetic keys/text, no paid requests."""
import io,json,tempfile,unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import Mock,patch
from urllib.error import HTTPError,URLError
from translation import (DEFAULT_TRANSLATION,TranslationConfig,TranslationRuntime,ProviderError,
                         QWEN_ENDPOINT,QWEN_MODEL,qwen_endpoint,qwen_translate,NoRedirect)

WORKSPACE='https://fixture-space.cn-beijing.maas.aliyuncs.com/compatible-mode/v1'
def settings(**changes):
 return {**DEFAULT_TRANSLATION,'provider':'qwen_mt','api_key':'sk-synthetic-fixture','enabled':True,'timeout_seconds':3,'target_language':'zh-Hans',**changes}
def reply(content='中文',finish='stop'):
 return json.dumps({'choices':[{'message':{'role':'assistant','content':content},'finish_reason':finish}]}).encode()
class QwenTests(unittest.TestCase):
 def setUp(self):
  self.opencc=patch('translation.OpenCC',lambda mode:SimpleNamespace(convert=lambda text:text));self.opencc.start();self.addCleanup(self.opencc.stop)
 def test_official_china_endpoints_only_and_normalized(self):
  for url in ('',QWEN_ENDPOINT,'https://dashscope.aliyuncs.com/compatible-mode/v1/',WORKSPACE,WORKSPACE+'/chat/completions'):
   self.assertTrue(qwen_endpoint(url).endswith('/compatible-mode/v1/chat/completions'))
  for url in (None,['bad'],{},'http://dashscope.aliyuncs.com','https://dashscope-intl.aliyuncs.com/compatible-mode/v1','https://dashscope.aliyuncs.com.evil.example','https://user:secret@dashscope.aliyuncs.com','https://dashscope.aliyuncs.com:8443','https://dashscope.aliyuncs.com/?token=secret','https://dashscope.aliyuncs.com/#secret','https://dashscope.aliyuncs.com/other','https://127.0.0.1','file:///etc/passwd','https://space.cn-beijing.maas.aliyuncs.com.evil.example','https://dashscope.aliyuncs.com\\@evil.example','https://dashscope.aliyuncs.com/\n'):
   with self.subTest(url=url),self.assertRaises(ValueError):qwen_endpoint(url)
 def test_request_single_user_translation_options_and_bearer(self):
  for source,expected in [('ja','Japanese'),('en','English')]:
   with patch('translation.build_opener') as opener:
    response=opener.return_value.open.return_value.__enter__.return_value;response.status=200;response.read.return_value=reply()
    self.assertEqual(qwen_translate('字幕',settings(source_language=source)),'中文')
    request=opener.return_value.open.call_args.args[0];body=json.loads(request.data)
    self.assertEqual(request.full_url,QWEN_ENDPOINT);self.assertEqual(request.get_header('Authorization'),'Bearer sk-synthetic-fixture')
    self.assertEqual(body,{'model':QWEN_MODEL,'messages':[{'role':'user','content':'字幕'}],'translation_options':{'source_lang':expected,'target_lang':'Chinese'},'stream':False})
    self.assertIs(opener.call_args.args[0],NoRedirect);self.assertEqual(opener.return_value.open.call_args.kwargs['timeout'],3)
    response.read.assert_called_once_with(65537)
 def test_invalid_oversized_or_truncated_responses_never_return_provider_details(self):
  for raw in (b'not JSON sk-synthetic-fixture',b'x'*65537,reply('', 'stop'),reply('x','length'),reply(['bad']),b'{"choices":[]}',b'{"error":{"message":"sk-synthetic-fixture"}}',reply('x'*10001)):
   with self.subTest(raw=raw[:15]),patch('translation.build_opener') as opener:
    response=opener.return_value.open.return_value.__enter__.return_value;response.status=200;response.read.return_value=raw
    with self.assertRaises(ProviderError) as caught:qwen_translate('字幕',settings())
    self.assertNotIn('sk-synthetic-fixture',str(caught.exception));self.assertNotIn('字幕',str(caught.exception))
 def test_http_errors_and_redirects_use_fixed_sanitized_messages(self):
  for status in (302,400,401,403,404,429,500):
   with self.subTest(status=status),patch('translation.build_opener') as opener:
    opener.return_value.open.side_effect=HTTPError(QWEN_ENDPOINT,status,'sk-synthetic-fixture',{'Location':'https://evil.example'},io.BytesIO(b'{"error":{"message":"sk-synthetic-fixture"}}'))
    with self.assertRaises(ProviderError) as caught:qwen_translate('字幕',settings())
    self.assertIn('HTTP '+str(status),str(caught.exception));self.assertNotIn('sk-synthetic-fixture',str(caught.exception));self.assertNotIn('evil.example',str(caught.exception));self.assertEqual(opener.return_value.open.call_count,1)
 def test_timeout_and_network_errors_do_not_leak_secrets(self):
  for error in (TimeoutError('sk-synthetic-fixture'),URLError('sk-synthetic-fixture')):
   with patch('translation.build_opener') as opener:
    opener.return_value.open.side_effect=error
    with self.assertRaises(ProviderError) as caught:qwen_translate('字幕',settings())
    self.assertNotIn('sk-synthetic-fixture',str(caught.exception))
 def test_config_defaults_key_only_and_no_network_on_save(self):
  with tempfile.TemporaryDirectory() as folder,patch('socket.create_connection') as connect:
   store=TranslationConfig(folder);saved=store.save({'revision':0,'settings':settings()})
   self.assertTrue(saved['runtime_available']);self.assertTrue(saved['active']);self.assertEqual(saved['settings']['model'],QWEN_MODEL);self.assertEqual(saved['settings']['endpoint'],QWEN_ENDPOINT);self.assertFalse(saved['has_access_key_id'])
   public=store.snapshot();self.assertNotIn('endpoint',public['settings']);self.assertNotIn('model',public['settings']);self.assertNotIn('sk-synthetic-fixture',json.dumps(public));connect.assert_not_called()
   self.assertEqual(store.path.stat().st_mode&0o777,0o600)
 def test_service_changes_never_reuse_credentials_silently(self):
  with tempfile.TemporaryDirectory() as folder:
   store=TranslationConfig(folder);store.save({'revision':0,'settings':{**settings(),'provider':'aliyun','api_key':'fixture-ali-secret','access_key_id':'fixture-id'}})
   before=store.path.read_bytes()
   with self.assertRaises(ValueError):store.save({'revision':1,'settings':settings(api_key='')})
   self.assertEqual(store.path.read_bytes(),before)
   store.save({'revision':1,'settings':settings()});self.assertEqual(store.private()[1]['access_key_id'],'')
   with self.assertRaises(ValueError):store.save({'revision':2,'settings':settings(api_key='',endpoint=WORKSPACE)})
   store.save({'revision':2,'settings':settings(api_key='new-fixture-key',endpoint=WORKSPACE)})
   kept=store.save({'revision':3,'settings':settings(api_key='',endpoint=WORKSPACE+'/chat/completions')});self.assertTrue(kept['has_api_key'])
   with self.assertRaises(ValueError):store.save({'revision':4,'settings':{**settings(api_key=''),'provider':'aliyun','access_key_id':'fixture-id'}})
 def test_bad_host_or_model_or_source_rejected_before_open(self):
  for overrides in ({'endpoint':'https://evil.example'},{'model':'qwen-plus'},{'source_language':'xx'},{'api_key':'key\r\ninjected'}):
   with patch('translation.build_opener') as opener,self.assertRaises(ProviderError):
    try:qwen_translate('字幕',settings(**overrides))
    finally:opener.assert_not_called()
 def test_runtime_routes_qwen_and_preserves_singleflight_budget_and_appearance(self):
  with tempfile.TemporaryDirectory() as folder,patch('translation.qwen_translate',return_value='中文') as provider:
   store=TranslationConfig(folder);store.save({'revision':0,'settings':settings()});runtime=TranslationRuntime(store)
   try:
    revision,_=store.runtime_private();first=runtime.submit('字幕',revision);self.assertEqual(first.result(2),'中文');self.assertIs(runtime.submit('字幕',revision),first)
    saved=store.snapshot(True);store.save({'revision':saved['revision'],'settings':{**saved['settings'],'font':'wenkai','size':75,'api_key':''}})
    self.assertEqual(store.runtime_private()[0],revision);self.assertIs(runtime.submit('字幕',revision),first);self.assertEqual(provider.call_count,1)
    self.assertEqual(runtime.submit('字幕',revision,'en').result(2),'中文');self.assertEqual(provider.call_args.args[1]['source_language'],'en');self.assertEqual(runtime.usage()['requests'],2)
    store.save({'revision':store.private()[0],'settings':{**store.snapshot(True)['settings'],'enabled':False,'api_key':''}})
    with self.assertRaises(RuntimeError):runtime.submit('new caption',revision)
   finally:runtime.close()
 def test_cantonese_uses_native_language_and_traditional_script(self):
  from translation import validate_translation
  from hls_captions import master
  with patch('translation.build_opener') as opener:
   response=opener.return_value.open.return_value.__enter__.return_value;response.status=200;response.read.return_value=reply('今晚一齐睇电视啦。')
   qwen_translate('今夜もテレビを見よう',settings(target_language='yue'))
   body=json.loads(opener.return_value.open.call_args.args[0].data);self.assertEqual(body['translation_options']['target_lang'],'Cantonese');self.assertEqual(body['model'],'qwen-mt-flash')
  with self.assertRaisesRegex(ValueError,'requires Qwen'):validate_translation(settings(provider='aliyun',target_language='yue'))
  self.assertIn(b'Japanese + Cantonese',master(b'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\na.m3u8\n',target_language='yue'))
  with tempfile.TemporaryDirectory() as folder,patch('translation.OpenCC') as converter,patch('translation.qwen_translate',return_value='一齐睇电视'):
   converter.return_value.convert.return_value='一齊睇電視';store=TranslationConfig(folder);store.save({'revision':0,'settings':settings(target_language='yue')});runtime=TranslationRuntime(store)
   try:self.assertEqual(runtime.submit('字幕',1).result(2),'一齊睇電視');converter.assert_called_once_with('s2t')
   finally:runtime.close()
 def test_simplified_conversion_and_missing_opencc_status(self):
  with tempfile.TemporaryDirectory() as folder,patch('translation.OpenCC') as converter,patch('translation.qwen_translate',return_value='電視'):
   converter.return_value.convert.return_value='电视';store=TranslationConfig(folder);store.save({'revision':0,'settings':settings()});runtime=TranslationRuntime(store)
   try:self.assertEqual(runtime.submit('字幕',1).result(2),'电视');converter.assert_called_once_with('t2s')
   finally:runtime.close()
   with patch('translation.OpenCC',None):self.assertFalse(store.snapshot()['active'])
 def test_traditional_conversion_uses_existing_local_pipeline(self):
  converter=Mock();converter.return_value.convert.return_value='繁體'
  with tempfile.TemporaryDirectory() as folder,patch('translation.OpenCC',converter),patch('translation.qwen_translate',return_value='简体'):
   store=TranslationConfig(folder);store.save({'revision':0,'settings':settings(target_language='zh-Hant')});runtime=TranslationRuntime(store)
   try:self.assertEqual(runtime.submit('字幕',1).result(2),'繁體');converter.assert_called_once_with('s2t')
   finally:runtime.close()
