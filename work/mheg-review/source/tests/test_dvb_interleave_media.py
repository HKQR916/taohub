"""Own synthetic DVB packets with deliberate TS skew; no private source or GPU."""
import array,hashlib,json,math,re,shutil,struct,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from test_access import app

FF=shutil.which('ffmpeg')
def run(args,data=None):
 r=subprocess.run(args,input=data,capture_output=True,timeout=25)
 if r.returncode:raise AssertionError(r.stderr.decode(errors='replace')[-1500:])
 return r.stdout

def make_fixture(folder):
 # Self-authored solid PGS rectangles, never copied broadcast subtitles.
 segments=[]
 def seg(t,kind,payload):segments.append(b'PG'+struct.pack('>IIBH',round(t*90000),round(t*90000),kind,len(payload))+payload)
 for n,(t,on) in enumerate(((.7,True),(1.6,False),(3.1,True),(4.2,False),(5.3,True),(6.5,False),(7.1,True),(8.,False))):
  pcs=struct.pack('>HHBHBBB',320,180,0x10,n,0x80 if n==0 else 0,0,0)+bytes([int(on)])
  if on:pcs+=struct.pack('>HBBHH',0,0,0,100,130)
  seg(t,0x16,pcs)
  if on:
   seg(t,0x17,bytes([1,0])+struct.pack('>HHHH',100,130,32,16))
   seg(t,0x14,bytes([0,n,0,16,128,128,0,1,235,128,128,255]))
   rle=bytes([0,0x80|32,1,0,0])*16
   seg(t,0x15,struct.pack('>HBB',0,n,0xc0)+(len(rle)+4).to_bytes(3,'big')+struct.pack('>HH',32,16)+rle)
  seg(t,0x80,b'')
 (folder/'caption.sup').write_bytes(b''.join(segments))
 with (folder/'video.nv12').open('wb') as f:
  for n in range(450):f.write(bytes([235 if n%50<6 else 16])*(320*180)+bytes([128])*(320*180//2))
 audio=array.array('f',(0.7*math.sin(2*math.pi*1000*n/48000) if n%48000<5760 else 0. for n in range(9*48000)))
 (folder/'audio.f32').write_bytes(audio.tobytes())
 run([FF,'-v','error','-f','rawvideo','-pixel_format','nv12','-video_size','320x180','-framerate','50','-i',str(folder/'video.nv12'),'-f','f32le','-ar','48000','-ac','1','-i',str(folder/'audio.f32'),'-fix_sub_duration','-i',str(folder/'caption.sup'),'-map','0:v:0','-map','1:a:0','-map','2:s:0','-vf','tinterlace=interleave_top','-c:v','libx264','-preset','ultrafast','-flags','+ilme+ildct','-x264-params','tff=1','-c:a','ac3','-c:s','dvbsub','-f','mpegts',str(folder/'clock.ts')])
 raw=(folder/'clock.ts').read_bytes();probe=json.loads(run(['ffprobe','-v','error','-show_streams','-of','json',str(folder/'clock.ts')]))
 pid=int(next(s['id'] for s in probe['streams'] if s['codec_type']=='subtitle'),16)
 packets=[raw[i:i+188] for i in range(0,len(raw),188)];queue=[];out=[];delay=round(len(packets)/9*.9)
 for n,p in enumerate(packets):
  if ((p[1]&31)<<8|p[2])==pid:queue.append((n+delay,p))
  else:out.append(p)
  while queue and queue[0][0]<=n:out.append(queue.pop(0)[1])
 out.extend(p for _,p in queue);return b''.join(out)

@unittest.skipUnless(FF and shutil.which('ffprobe'),'FFmpeg / FFprobe are required')
class DvbInterleaveMediaTests(unittest.TestCase):
 def test_late_dvb_show_and_clear_follow_original_pts_after_stream_copy(self):
  encoders=run([FF,'-hide_banner','-encoders']).decode()
  if not all(x in encoders for x in ('libx264','ac3','dvbsub')):self.skipTest('Synthetic fixture encoders unavailable')
  with tempfile.TemporaryDirectory(prefix='dvb-skew-test-') as td:
   late=make_fixture(Path(td))
   with patch.object(app,'FFMPEG',FF):ordered=run(app.dvb_interleave_command(),late)
   meta=json.loads(run(['ffprobe','-v','error','-select_streams','s:0','-show_frames','-show_format','-show_entries','format=start_time:subtitle=pts_time,start_display_time,num_rects','-of','json','pipe:0'],ordered))
   origin=float(meta['format']['start_time']);expected=[(float(f['pts_time'])+float(f.get('start_display_time',0))/1000-origin,bool(f['num_rects'])) for f in meta['frames'] if 'pts_time' in f]
   graph='[0:v]bwdif=mode=send_field:deint=all,scale=128:96,lutyuv=y=64:u=128:v=128[base];[0:s:0]scale=128:96[sub];[base][sub]overlay=eof_action=pass:repeatlast=0:shortest=0,format=gray,showinfo[out]'
   r=subprocess.run([FF,'-hide_banner','-loglevel','info','-i','pipe:0','-filter_complex',graph,'-map','[out]','-fps_mode','passthrough','-f','rawvideo','pipe:1'],input=ordered,capture_output=True,timeout=25)
   self.assertEqual(r.returncode,0,r.stderr.decode()[-1200:]);times=[float(x) for x in re.findall(r'\bn:\s*\d+\s+pts:.*?pts_time:([0-9.e+-]+)',r.stderr.decode())]
   self.assertEqual(len(r.stdout),len(times)*128*96);changes=[];previous=None
   for n,t in enumerate(times):
    frame=r.stdout[n*128*96:(n+1)*128*96];digest=hashlib.sha256(frame).digest();on=sum(v>128 for v in frame)>2
    if digest!=previous and (changes or on):changes.append((t,on))
    previous=digest
   self.assertEqual(len(expected),8);self.assertEqual(len(changes),8)
   for (wanted,on),(actual,visible) in zip(expected,changes):self.assertEqual(on,visible);self.assertLessEqual(abs(wanted-actual),.045,(wanted,actual))

   # Real two-process encode: copy staging must not delay sound versus picture.
   folder=Path(td)/'hls';folder.mkdir()
   with patch.object(app,'FFMPEG',FF):args=app.command(folder,'cpu',subtitle=0,canvas=(320,180),subtitle_canvas=(320,180),frame_rate='50',max_height=180,bitrate_kbps=1000)
   with (Path(td)/'encoder.log').open('wb') as log:
    main=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log)
    with patch.object(app,'FFMPEG',FF):copy=subprocess.Popen(app.dvb_interleave_command(),stdin=subprocess.PIPE,stdout=main.stdin,stderr=log)
    main.stdin.close()
    try:
     copy.communicate(late,timeout=25);main.wait(timeout=25)
     self.assertEqual(copy.returncode,0);self.assertEqual(main.returncode,0)
    finally:
     app.terminate_encoder(copy);app.terminate_encoder(main)
   path=str(folder/'index.m3u8');frames=json.loads(run(['ffprobe','-v','error','-show_frames','-show_entries','frame=media_type,best_effort_timestamp_time','-of','json',path]))['frames']
   vt=[float(f['best_effort_timestamp_time']) for f in frames if f['media_type']=='video'];at=next(float(f['best_effort_timestamp_time']) for f in frames if f['media_type']=='audio')
   video=run([FF,'-v','error','-i',path,'-map','0:v:0','-vf','crop=8:8:0:0,scale=1:1,format=gray','-fps_mode','passthrough','-f','rawvideo','pipe:1'])
   audio=array.array('f');audio.frombytes(run([FF,'-v','error','-i',path,'-map','0:a:0','-ac','1','-ar','48000','-f','f32le','pipe:1']))
   flashes=[];beeps=[];previous=False
   for ts,pixel in zip(vt,video):
    on=pixel>180
    if on and not previous:flashes.append(ts)
    previous=on
   previous=False
   for n in range(0,len(audio)-480,480):
    on=math.sqrt(sum(x*x for x in audio[n:n+480])/480)>.1
    if on and not previous:beeps.append(at+n/48000)
    previous=on
   self.assertGreaterEqual(len(flashes),7);self.assertGreaterEqual(len(beeps),7)
   for ts in flashes[1:-1]:self.assertLess(abs(min(beeps,key=lambda a:abs(a-ts))-ts),.08)

 def test_late_hd_dvb_without_forced_canvas_renders_and_recording_interleave_syncs(self):
  encoders=run([FF,'-hide_banner','-encoders']).decode()
  if not all(x in encoders for x in ('libx264','ac3','dvbsub')):self.skipTest('Synthetic fixture encoders unavailable')
  with tempfile.TemporaryDirectory(prefix='dvb-hd-rec-test-') as td:
   folder=Path(td)
   # 1. Recording-style file input interleaving preserves subtitle timing and A/V sync.
   late=make_fixture(folder)
   late_file=folder/'late_rec.ts';late_file.write_bytes(late)
   with patch.object(app,'FFMPEG',FF):ordered=run(app.dvb_interleave_command(str(late_file),('-readrate','0','-ss','0')))
   meta=json.loads(run(['ffprobe','-v','error','-select_streams','s:0','-show_frames','-show_format','-show_entries','format=start_time:subtitle=pts_time,start_display_time,num_rects','-of','json','pipe:0'],ordered))
   origin=float(meta['format']['start_time']);expected=[(float(f['pts_time'])+float(f.get('start_display_time',0))/1000-origin,bool(f['num_rects'])) for f in meta['frames'] if 'pts_time' in f]
   graph='[0:v]bwdif=mode=send_field:deint=all,scale=128:96,lutyuv=y=64:u=128:v=128[base];[0:s:0]scale=128:96[sub];[base][sub]overlay=eof_action=pass:repeatlast=0:shortest=0,format=gray,showinfo[out]'
   r=subprocess.run([FF,'-hide_banner','-loglevel','info','-i','pipe:0','-filter_complex',graph,'-map','[out]','-fps_mode','passthrough','-f','rawvideo','pipe:1'],input=ordered,capture_output=True,timeout=25)
   self.assertEqual(r.returncode,0,r.stderr.decode()[-1200:])
   times=[float(x) for x in re.findall(r'\bn:\s*\d+\s+pts:.*?pts_time:([0-9.e+-]+)',r.stderr.decode())]
   changes=[];previous=None
   for n,t in enumerate(times):
    frame=r.stdout[n*128*96:(n+1)*128*96];digest=hashlib.sha256(frame).digest();on=sum(v>128 for v in frame)>2
    if digest!=previous and (changes or on):changes.append((t,on))
    previous=digest
   self.assertEqual(len(expected),8);self.assertEqual(len(changes),8)
   for (wanted,on),(actual,visible) in zip(expected,changes):
    self.assertEqual(on,visible);self.assertLessEqual(abs(wanted-actual),.045,(wanted,actual))

   # 2. Late-arriving 1920x1080 HD DVB subtitle (past analyzeduration) renders when canvas is omitted.
   segs=[]
   def seg(t,kind,payload):segs.append(b'PG'+struct.pack('>IIBH',round(t*90000),round(t*90000),kind,len(payload))+payload)
   for n,(t,on) in enumerate(((4.5,True),(5.5,False))):
    pcs=struct.pack('>HHBHBBB',1920,1080,0x10,n,0x80 if n==0 else 0,0,0)+bytes([int(on)])
    if on:pcs+=struct.pack('>HBBHH',0,0,0,960,920)
    seg(t,0x16,pcs)
    if on:
     seg(t,0x17,bytes([1,0])+struct.pack('>HHHH',960,920,32,32))
     seg(t,0x14,bytes([0,n,0,16,128,128,0,1,235,128,128,255]))
     rle=bytes([0,0x80|32,1,0,0])*32
     seg(t,0x15,struct.pack('>HBB',0,n,0xc0)+(len(rle)+4).to_bytes(3,'big')+struct.pack('>HH',32,32)+rle)
    seg(t,0x80,b'')
   sup=folder/'hd_late.sup';sup.write_bytes(b''.join(segs))
   hd_ts=folder/'hd_late.ts'
   blank=bytes([16])*(320*180)+bytes([128])*(320*180//2)
   subprocess.run([FF,'-v','error','-f','rawvideo','-pixel_format','nv12','-video_size','320x180','-framerate','25','-i','pipe:0',
    '-fix_sub_duration','-i',str(sup),'-map','0:v:0','-map','1:s:0','-vf','scale=1920:1080',
    '-c:v','libx264','-preset','ultrafast','-c:s','dvbsub','-f','mpegts',str(hd_ts)],input=blank*165,check=True,timeout=25)
   with patch.object(app,'FFMPEG',FF):
    auto_args=app.command(folder/'hls','cpu',subtitle=0,canvas=(1920,1080),subtitle_canvas=None,frame_rate='25',max_height=180)
   self.assertNotIn('-canvas_size:s:0',auto_args)
   g='[0:v:0]scale=160:90,lutyuv=y=64:u=128:v=128[base];[0:s:0]scale=160:90[sub];[base][sub]overlay=x=0:y=0:eof_action=pass:repeatlast=0:shortest=0,format=gray[out]'
   raw=run([FF,'-hide_banner','-loglevel','error','-fflags','+genpts+discardcorrupt','-analyzeduration','3000000','-probesize','5000000',
    '-i','pipe:0','-filter_complex',g,'-map','[out]','-fps_mode','passthrough','-f','rawvideo','pipe:1'],hd_ts.read_bytes())
   visible_frames=sum(1 for i in range(len(raw)//(160*90)) if any(abs(v-64)>10 for v in raw[i*14400:(i+1)*14400]))
   self.assertGreaterEqual(visible_frames,20)

 def test_late_sd_dvb_prescaled_bgra_matches_explicit_canvas_geometry(self):
  encoders=run([FF,'-hide_banner','-encoders']).decode()
  if not all(x in encoders for x in ('libx264','dvbsub')):self.skipTest('Synthetic fixture encoders unavailable')
  with tempfile.TemporaryDirectory(prefix='dvb-sd-dyn-test-') as td:
   folder=Path(td)
   segs=[]
   def seg(t,kind,payload):segs.append(b'PG'+struct.pack('>IIBH',round(t*90000),round(t*90000),kind,len(payload))+payload)
   for n,(t,on) in enumerate(((4.5,True),(5.7,False))):
    pcs=struct.pack('>HHBHBBB',720,576,0x10,n,0x80 if n==0 else 0,0,0)+bytes([int(on)])
    if on:pcs+=struct.pack('>HBBHH',0,0,0,336,480)
    seg(t,0x16,pcs)
    if on:
     seg(t,0x17,bytes([1,0])+struct.pack('>HHHH',336,480,48,32))
     seg(t,0x14,bytes([0,n,0,16,128,128,0,1,235,128,128,255]))
     rle=bytes([0,0x80|48,1,0,0])*32
     seg(t,0x15,struct.pack('>HBB',0,n,0xc0)+(len(rle)+4).to_bytes(3,'big')+struct.pack('>HH',48,32)+rle)
    seg(t,0x80,b'')
   sup=folder/'sd_late.sup';sup.write_bytes(b''.join(segs))
   sd_ts=folder/'sd_late.ts'
   blank=bytes([16])*(320*180)+bytes([128])*(320*180//2)
   subprocess.run([FF,'-v','error','-f','rawvideo','-pixel_format','nv12','-video_size','320x180','-framerate','25','-i','pipe:0',
    '-fix_sub_duration','-i',str(sup),'-map','0:v:0','-map','1:s:0','-vf','scale=1920:1080',
    '-c:v','libx264','-preset','ultrafast','-c:s','dvbsub','-f','mpegts',str(sd_ts)],input=blank*175,check=True,timeout=25)
   data=sd_ts.read_bytes()
   def bbox(canvas_arg):
    args=[FF,'-hide_banner','-loglevel','error','-fflags','+genpts+discardcorrupt','-analyzeduration','3000000','-probesize','5000000']
    if canvas_arg:args+=['-canvas_size:s:0',canvas_arg]
    g='[0:v:0]scale=160:90,lutyuv=y=64:u=128:v=128[base];[0:s:0]scale=160:90:flags=bilinear,setsar=1,format=bgra[sub];[base][sub]overlay=x=0:y=0:eof_action=pass:repeatlast=0:shortest=0,format=gray[out]'
    raw=run(args+['-i','pipe:0','-filter_complex',g,'-map','[out]','-fps_mode','passthrough','-f','rawvideo','pipe:1'],data)
    boxes=[]
    for i in range(len(raw)//14400):
     frame=raw[i*14400:(i+1)*14400]
     xs,ys=[],[]
     for y in range(90):
      row=frame[y*160:(y+1)*160]
      for x,v in enumerate(row):
       if v>120:xs.append(x);ys.append(y)
     if xs:boxes.append((min(xs),min(ys),max(xs),max(ys)))
    return len(boxes),(boxes[0] if boxes else None)
   auto_count,auto_box=bbox(None)
   explicit_count,explicit_box=bbox('720x576')
   self.assertGreaterEqual(auto_count,20)
   self.assertEqual(auto_count,explicit_count)
   self.assertEqual(auto_box,explicit_box)
   # Bottom-center on 160x90 (not shrunken into top-left ~28,40).
   self.assertGreaterEqual(auto_box[0],65)
   self.assertGreaterEqual(auto_box[1],68)
