"""WebVTT rendition for the iPhone native HLS player (same zero-based media clock)."""
import html
import re
from tv_settings import CC_DEFAULTS
from translation import presentation, PRESENTATION_FONTS


def cc_css(settings):
    colours=dict(white='255,255,255',black='0,0,0',yellow='255,255,0',green='0,255,0',
                 cyan='0,255,255',blue='0,0,255',magenta='255,0,255',red='255,0,0')
    bg='transparent' if settings['background']=='transparent' else 'rgba('+colours[settings['background']]+','+str(settings['opacity']/100)+')'
    fg='' if settings['foreground']=='broadcast' else 'color:rgb('+colours[settings['foreground']]+');'
    edge=dict(none='none',shadow='0 2px 3px black',outline='1px 0 black,-1px 0 black,0 1px black,0 -1px black')[settings['edge']]
    return ['STYLE',f"::cue {{ {fg}background-color:{bg};font-family:{settings['font']};font-size:{settings['size']}%;text-shadow:{edge}; }}",'']


def rendition(name):
    return name in ('captions.m3u8', 'captions.vtt') or bool(re.fullmatch(r'caption\d{8}\.vtt', name))


def timestamp(value):
    millis = max(0, round(float(value) * 1000))
    seconds, ms = divmod(millis, 1000)
    minutes, sec = divmod(seconds, 60)
    hours, minute = divmod(minutes, 60)
    return f'{hours:02}:{minute:02}:{sec:02}.{ms:03}'


def media(item, name, cc_settings=None, translation_settings=None):
    if not item.captions:
        raise FileNotFoundError(name)
    playlist = (item.folder / 'index.m3u8').read_text()
    # Only expose subtitles for the current media window, with identical durations/sequences.
    names = re.findall(r'^seg(\d{8})\.(?:m4s|ts)$', playlist, re.M)
    if name == 'captions.m3u8':
        playlist = re.sub(r'^#EXT-X-MAP:.*\n', '', playlist, flags=re.M)
        playlist = re.sub(r'^#EXT-X-INDEPENDENT-SEGMENTS\n', '', playlist, flags=re.M)
        return re.sub(r'^seg(\d{8})\.(?:m4s|ts)$', r'caption\1.vtt', playlist, flags=re.M).encode()
    if name != 'captions.vtt' and name[7:15] not in names:
        raise FileNotFoundError(name)
    snapshot = item.captions.snapshot()
    cues = ['WEBVTT', 'X-TIMESTAMP-MAP=LOCAL:00:00:00.000,MPEGTS:0', '']
    cc_settings={**CC_DEFAULTS,**(cc_settings or {})}
    if snapshot.get('source_language')=='en':
        rules=cc_css(cc_settings)
        if cc_settings['foreground']=='broadcast':
            colours={r['color'] for e in snapshot.get('events',[]) for r in e.get('screen',[])}
            rules[-1:-1]=[f'::cue(.cc{c[1:]}) {{ color:{c}; }}' for c in sorted(colours) if re.fullmatch(r'#[a-f0-9]{6}',c)]
        cues+=rules
    arib=snapshot.get('source_language','ja')=='ja' and snapshot.get('translated',True)
    if arib:
        style=presentation(translation_settings or snapshot.get('translation_style',{}))
        cues+=['STYLE',f"::cue(.tao-original) {{ background-color:rgba(0,0,0,{style['background_opacity']/100}); }}",f"::cue(.tao-translation) {{ font-family:{PRESENTATION_FONTS[style['font']]};font-size:{style['size']}%;background-color:rgba(0,0,0,{style['background_opacity']/100}); }}",'']
    for event in snapshot.get('events', []):
        if event['end'] <= event['start']:
            continue
        if isinstance(event.get('screen'),list) and cc_settings['position']=='broadcast':
            for i,row in enumerate(event['screen']):
                content=html.escape(row['text'].replace(' ','\u00a0'),quote=False)
                if cc_settings['foreground']=='broadcast':content='<c.cc'+row['color'][1:]+'>'+content+'</c>'
                if row.get('italic'):content='<i>'+content+'</i>'
                if row.get('underline'):content='<u>'+content+'</u>'
                width=min(100-row['x'],row['width']*cc_settings['size']/100)
                cues += [f"{event['id']}-{i}",f"{timestamp(event['start'])} --> {timestamp(event['end'])} line:{row['y']}% position:{row['x']}%,line-left size:{width:.4f}% align:start",content,'']
            if event.get('chinese'):
                lower=[r['y'] for r in event['screen'] if r['y']>=70]
                y=max(5,min(lower)-8*cc_settings['size']/100) if lower else 88
                cues += [f"{event['id']}-zh",f"{timestamp(event['start'])} --> {timestamp(event['end'])} line:{y:g}% align:center",html.escape(event['chinese'],quote=False),'']
            continue
        values = [event.get('original', event.get('japanese', '')), event.get('chinese', '')]
        if snapshot.get('layout') == 'zh-ja':
            values.reverse()
        if snapshot.get('translated', True):
            values = [re.sub(r'\s*[\r\n\u2028\u2029]+\s*', ' ', value).strip() for value in values]
        if arib:
            original=event.get('original',event.get('japanese',''));translated=event.get('chinese','')
            values=[(original,False),(translated,True)]
            if snapshot.get('layout')=='zh-ja':values.reverse()
            escaped=[]
            for value,is_translation in values:
                value=re.sub(r'\s*[\r\n\u2028\u2029]+\s*',' ',value).strip()
                if value:escaped.append(('<c.tao-translation>'+html.escape(value,quote=False)+'</c>') if is_translation else '<c.tao-original>'+html.escape(value,quote=False)+'</c>')
            content='\n'.join(escaped)
        else:content = '\n'.join(html.escape(value, quote=False) for value in values if value)
        if content:
            cues += [str(event['id']), f"{timestamp(event['start'])} --> {timestamp(event['end'])} "+(f"line:{100-style['position_y']}%,end position:{style['position_x']}%,auto align:center" if arib else 'line:85% align:center'), content, '']
    return ('\n'.join(cues) + '\n').encode()


def master(data, source_language='ja', translated=True, target_language='zh-Hant'):
    text = data.decode()
    source_language = 'en' if source_language == 'en' else 'ja'
    label = ('English' if source_language == 'en' else 'Japanese') + (' + Cantonese' if target_language=='yue' else ' + Chinese') if translated else ('English' if source_language=='en' else 'Japanese')+' CC'
    text = text.replace('#EXTM3U\n', f'#EXTM3U\n#EXT-X-MEDIA:TYPE=SUBTITLES,GROUP-ID="tao-captions",NAME="{label}",LANGUAGE="{source_language}",DEFAULT=YES,AUTOSELECT=YES,FORCED=NO,URI="captions.m3u8"\n', 1)
    return re.sub(r'^(#EXT-X-STREAM-INF:.*)$', r'\1,SUBTITLES="tao-captions"', text, flags=re.M).encode()
