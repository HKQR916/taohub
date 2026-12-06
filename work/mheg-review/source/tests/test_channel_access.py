"""Channel permissions exercised at HTTP boundaries with independent accounts."""
import importlib.util
import json
from pathlib import Path
import tempfile
from unittest.mock import Mock, patch

# Reuse the authenticated HTTP fixture, without inheriting its test methods.
import test_access as base
from test_access import app, CHANNEL
from access import channel_access, channel_allowed, default_channel_access
import unittest

JADE=CHANNEL
NHK='b'*32
TBS='c'*32
RADIO='d'*32


def rule(scope,mode='selected',tags=None,channels=None,excluded=None):
    return dict(mode=mode,scope=scope,tags=tags or [],channels=channels or [],excluded=excluded or [])


class ChannelAccessTests(unittest.TestCase):
    setUpClass=classmethod(base.AccessTests.setUpClass.__func__)
    tearDownClass=classmethod(base.AccessTests.tearDownClass.__func__)
    request=base.AccessTests.request

    def setUp(self):
        base.AccessTests.setUp(self)
        self.items=[dict(id=JADE,name='Jade',number=81,tags=['hk','news']),
                    dict(id=NHK,name='NHK',number=101,tags=['jp','news']),
                    dict(id=TBS,name='TBS',number=106,tags=['jp']),
                    dict(id=RADIO,name='Radio',number=1,tags=[])]
        self.patches.append(patch.object(app,'channels',side_effect=lambda:list(self.items)));self.patches[-1].start()
        self.patches.append(patch.object(app,'channel_tags',return_value=[dict(id='hk',name='Hong Kong'),dict(id='jp',name='Japan'),dict(id='news',name='News'),dict(id='unused',name='Unused')]));self.patches[-1].start()
        self.scope=app.visibility_scope()
        self.access.config['accounts'][1]['channel_access']=rule(self.scope,tags=['hk'],channels=[NHK])

    tearDown=base.AccessTests.tearDown

    def test_tags_and_manual_grants_are_a_union_and_exclusions_win(self):
        permission=rule(self.scope,tags=['hk'],channels=[NHK],excluded=[JADE,NHK])
        self.assertEqual([channel_allowed(permission,c,self.scope) for c in self.items],[False,False,False,False])
        permission['excluded']=[]
        self.assertEqual([channel_allowed(permission,c,self.scope) for c in self.items],[True,True,False,False])
        self.assertFalse(channel_allowed(permission,self.items[0],'f'*64))
        self.assertTrue(channel_allowed(default_channel_access(),self.items[0],'f'*64))

    def test_channel_list_tags_and_programme_feed_only_include_allowed_channels(self):
        code,data,_=self.request('/api/channels',user='viewer');data=json.loads(data)
        self.assertEqual(code,200);self.assertEqual([c['id'] for c in data['channels']],[JADE,NHK])
        self.assertEqual({t['id'] for t in data['tags']},{'hk','jp','news'})
        entries=[dict(channelUuid=c['id'],title=c['name'],start=1,stop=2) for c in self.items]
        with patch.object(app,'tvh_json',return_value={'entries':entries}):
            code,data,_=self.request('/api/now',user='viewer')
        self.assertEqual(code,200);self.assertEqual({e['channelUuid'] for e in json.loads(data)['events']},{JADE,NHK})

    def test_play_tracks_epg_and_preferences_cannot_bypass_permissions(self):
        with patch.object(app,'Playback') as playback,patch.object(app,'track_info') as tracks,patch.object(app,'tvh_json') as tvh:
            for path in ['/api/tracks?channel='+TBS,'/api/epg?channel='+TBS,'/api/preferences?channel='+TBS]:
                self.assertEqual(self.request(path,user='viewer')[0],403,path)
            for path,body in [('/api/play',{'channel':TBS,'mode':'cpu'}),('/api/preferences',{'channel':TBS,'settings':{'audio':0}})]:
                self.assertEqual(self.request(path,body,user='viewer')[0],403,path)
            playback.assert_not_called();tracks.assert_not_called();tvh.assert_not_called()
        self.assertFalse(self.access.preferences_path.exists())

    def test_allowed_manual_channel_can_play_and_hidden_lists_do_not_become_permissions(self):
        # Global visibility is a presentation setting; permissions are independent.
        with patch.object(app,'Playback') as playback:
            playback.return_value.id=RADIO
            self.assertEqual(self.request('/api/play',{'channel':NHK,'mode':'cpu'},user='viewer')[0],200)
            self.assertEqual(playback.call_args.args[0],NHK)
        with patch.object(app,'visibility_snapshot',return_value={'scope':self.scope,'revision':3,'hidden':[JADE,TBS]}):
            data=json.loads(self.request('/api/channel-visibility',user='viewer')[1])
            self.assertEqual(data['hidden'],[JADE])
            self.assertEqual(json.loads(self.request('/api/channel-visibility',user='admin')[1])['hidden'],[JADE,TBS])

    def test_tag_changes_automatically_add_new_members_and_remove_old_members(self):
        self.access.config['accounts'][1]['channel_access']=rule(self.scope,tags=['hk'])
        self.items[1]['tags'].append('hk')
        allowed=json.loads(self.request('/api/channels',user='viewer')[1])['channels']
        self.assertEqual({c['id'] for c in allowed},{JADE,NHK})
        self.items[0]['tags']=[]
        self.assertEqual(self.request('/api/tracks?channel='+JADE,user='viewer')[0],403)
        self.assertEqual([c['id'] for c in json.loads(self.request('/api/channels',user='viewer')[1])['channels']],[NHK])

    def test_explicit_block_overrides_selected_tag_and_manual_allow(self):
        policy=self.access.config['accounts'][1]['channel_access'];policy['excluded']=[JADE,NHK]
        self.assertEqual(json.loads(self.request('/api/channels',user='viewer')[1])['channels'],[])
        self.assertEqual(self.request('/api/play',{'channel':JADE,'mode':'cpu'},user='viewer')[0],403)
        self.assertEqual(self.request('/api/play',{'channel':NHK,'mode':'cpu'},user='viewer')[0],403)

    def test_all_mode_can_block_individual_channels_and_empty_selection_blocks_all(self):
        self.access.config['accounts'][1]['channel_access']=rule(self.scope,mode='all',excluded=[TBS])
        self.assertEqual({c['id'] for c in json.loads(self.request('/api/channels',user='viewer')[1])['channels']},{JADE,NHK,RADIO})
        self.access.config['accounts'][1]['channel_access']=rule(self.scope)
        self.assertEqual(json.loads(self.request('/api/channels',user='viewer')[1])['channels'],[])
        self.assertEqual(self.request('/api/play',{'channel':RADIO},user='viewer')[0],403)

    def test_guest_network_has_separate_channel_rules_and_cannot_fetch_admin_catalogue(self):
        self.access.config['trusted_cidrs']=['127.0.0.1/32']
        self.access.config['guest_channel_access']=rule(self.scope,channels=[RADIO])
        self.assertEqual([c['id'] for c in json.loads(self.request('/api/channels')[1])['channels']],[RADIO])
        self.assertEqual(self.request('/api/play',{'channel':JADE,'mode':'cpu'})[0],403)
        self.assertEqual(self.request('/api/access/catalog')[0],403)
        self.assertEqual(self.request('/api/access/catalog',user='viewer')[0],403)
        data=json.loads(self.request('/api/access/catalog',user='admin')[1]);self.assertEqual(len(data['channels']),4);self.assertEqual(data['scope'],self.scope)

    def test_admin_playback_obeys_rules_but_can_edit_full_catalogue(self):
        self.access.config['accounts'][0]['channel_access']=rule(self.scope,channels=[JADE])
        self.assertEqual(len(json.loads(self.request('/api/access/catalog',user='admin')[1])['channels']),4)
        self.assertEqual(self.request('/api/play',{'channel':TBS,'mode':'cpu'},user='admin')[0],403)
        self.assertEqual([c['id'] for c in json.loads(self.request('/api/channels',user='admin')[1])['channels']],[JADE])

    def test_save_persists_rules_and_older_payloads_do_not_remove_restrictions(self):
        snapshot=self.access.snapshot();snapshot['guest_channel_access']=rule(self.scope,channels=[RADIO])
        self.assertEqual(self.request('/api/access',snapshot,user='admin')[0],200)
        restored=app.Access(self.temp.name)
        self.assertEqual(restored.config['accounts'][1]['channel_access'],snapshot['accounts'][1]['channel_access'])
        old_client=self.access.snapshot();old_client.pop('guest_channel_access')
        for a in old_client['accounts']:a.pop('channel_access')
        self.assertEqual(self.request('/api/access',old_client,user='admin')[0],200)
        self.assertEqual(self.access.config['accounts'][1]['channel_access'],snapshot['accounts'][1]['channel_access'])
        self.assertEqual(self.access.config['guest_channel_access'],snapshot['guest_channel_access'])

    def test_switching_tvh_server_fails_closed_for_restricted_rules(self):
        app.CONFIG['url']='http://another-fixture.test:9981'
        self.assertEqual(json.loads(self.request('/api/channels',user='viewer')[1])['channels'],[])
        self.assertEqual(self.request('/api/tracks?channel='+JADE,user='viewer')[0],403)
        self.assertEqual(len(json.loads(self.request('/api/channels',user='other')[1])['channels']),4)

    def test_invalid_rules_cannot_be_saved(self):
        bad=[None,{},rule(None),rule(self.scope,mode='bogus'),rule(self.scope,tags=['']),rule(self.scope,channels=['file:///etc/passwd']),rule(self.scope,excluded=[True]),rule(self.scope,tags=[{}]),rule(self.scope,tags=['bad\nheader'])]
        for permission in bad:
            with self.subTest(permission=permission):
                snapshot=self.access.snapshot();snapshot['accounts'][1]['channel_access']=permission
                self.assertEqual(self.request('/api/access',snapshot,user='admin')[0],400)
        self.assertFalse(self.access.path.exists())

    def test_tag_revocation_blocks_active_native_hls_and_status_and_plain_hls(self):
        self.access.config['accounts'][1]['channel_access']=rule(self.scope,tags=['hk'])
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory);(folder/'index.m3u8').write_text('#EXTM3U')
            item=Mock(folder=folder,owner='account:viewer',channel=JADE,media_token='e'*48)
            item.status.return_value={'id':TBS,'ready':True};app.SESSIONS[TBS]=item
            path='/hls/'+TBS+'/'+'e'*48+'/index.m3u8'
            self.assertEqual(self.request(path)[0],200)
            self.items[0]['tags']=[]
            self.assertEqual(self.request(path)[0],404)
            self.assertEqual(self.request('/hls/'+TBS+'/index.m3u8',user='viewer')[0],404)
            self.assertEqual(self.request('/api/session/'+TBS,user='viewer')[0],404)
            self.assertEqual(self.request('/api/stop',{'id':TBS},user='viewer')[0],200)

    def test_channel_membership_is_checked_again_after_source_probe(self):
        def probe(*args):
            self.items[0]['tags']=[]
            return dict(audio_tracks=1,source_frame_rate='25',scan_known=True,interlaced=True,subtitles=[])
        self.access.config['accounts'][1]['channel_access']=rule(self.scope,tags=['hk'])
        with patch.object(app,'track_info',side_effect=probe),patch.object(app,'Playback') as playback:
            self.assertEqual(self.request('/api/play',{'channel':JADE,'mode':'cpu'},user='viewer')[0],403)
            playback.assert_not_called()

    def test_signed_artwork_is_bound_to_channel_and_cannot_be_relabelled(self):
        from email.message import Message
        response=Mock();response.headers=Message();response.headers['Content-Type']='image/png';response.read.return_value=b'fixture-image';response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
        allowed=app.artwork_reference('imagecache/12',JADE);blocked=app.artwork_reference('imagecache/42',TBS)
        with patch.object(app,'upstream',return_value=response) as upstream:
            self.assertEqual(self.request(allowed,user='viewer')[0],200)
            self.assertEqual(self.request(blocked,user='viewer')[0],403)
            self.assertEqual(self.request(blocked.replace(TBS,JADE),user='viewer')[0],404)
            self.assertEqual(self.request(allowed.rsplit('/',1)[0]+'/42',user='viewer')[0],404)
            self.assertEqual(self.request(app.artwork_reference('imagecache/42'),user='viewer')[0],403)
            self.assertEqual(upstream.call_count,1)

    def test_online_channel_logo_obeys_the_same_channel_grants(self):
        allowed=app.logos.reference('https://cdn.example/jade.png',JADE,app.connection_snapshot(),app.ARTWORK_SECRET)
        blocked=app.logos.reference('https://cdn.example/tbs.png',TBS,app.connection_snapshot(),app.ARTWORK_SECRET)
        with patch.object(app.logos,'read',return_value=(b'fixture-image','image/png')) as read:
            self.assertEqual(self.request(allowed)[0],401)
            self.assertEqual(self.request(allowed,user='viewer')[0],200)
            self.assertEqual(self.request(blocked,user='viewer')[0],403)
            self.assertEqual(read.call_count,1)

    def test_next_epg_event_from_another_channel_is_not_returned(self):
        def epg(path,params):
            if path.endswith('/grid'):return {'entries':[{'channelUuid':JADE,'title':'Allowed','nextEventId':44}]}
            return {'entries':[{'channelUuid':TBS,'title':'Blocked'}]}
        with patch.object(app,'tvh_json',side_effect=epg):
            code,data,_=self.request('/api/epg?channel='+JADE,user='viewer')
        self.assertEqual(code,200);self.assertEqual([e['title'] for e in json.loads(data)['events']],['Allowed'])

    def test_malformed_persisted_permissions_fail_closed_at_startup(self):
        invalid=self.access.config.copy();invalid['guest_channel_access']={'mode':'selected'}
        from access import atomic_json
        atomic_json(self.access.path,invalid)
        with self.assertRaises(ValueError):app.Access(self.temp.name)

    def test_background_revision_changes_only_when_the_permitted_catalogue_changes(self):
        before=json.loads(self.request('/api/channel-visibility',user='viewer')[1])['catalog_revision']
        self.assertEqual(before,json.loads(self.request('/api/channels',user='viewer')[1])['catalog_revision'])
        # Changes to a blocked channel must not leak through counts or revisions.
        self.items[2]['name']='Private renamed programme source'
        self.items.append(dict(id='e'*32,name='Private channel',number=900,tags=['private']))
        self.assertEqual(before,json.loads(self.request('/api/channel-visibility',user='viewer')[1])['catalog_revision'])
        self.items[0]['tags']=[]
        after=json.loads(self.request('/api/channel-visibility',user='viewer')[1])['catalog_revision']
        self.assertNotEqual(before,after)
        self.assertEqual([c['id'] for c in json.loads(self.request('/api/channels',user='viewer')[1])['channels']],[NHK])

    def test_old_accounts_upgrade_to_all_channels_and_off_mode_keeps_existing_access(self):
        old=self.access.config['accounts'][2];self.assertNotIn('channel_access',old)
        self.assertEqual(len(json.loads(self.request('/api/channels',user='other')[1])['channels']),4)
        self.access.config['enabled']=False
        self.assertEqual(len(json.loads(self.request('/api/channels',user='viewer')[1])['channels']),4)
        me=json.loads(self.request('/api/me',user='viewer')[1]);self.assertFalse(me['channel_access_restricted']);self.assertNotIn('channel_access',me)
