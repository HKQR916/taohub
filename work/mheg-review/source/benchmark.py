#!/usr/bin/env python3
"""Measure this host's real CPU video/audio-to-HLS throughput from a local TS file."""
import argparse
import atexit
import json
from pathlib import Path
import subprocess
import tempfile
import time
import server
atexit.register(server.cleanup)

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('sample',type=Path,help='Local representative transport-stream sample (30+ seconds recommended)')
parser.add_argument('--deinterlacer',choices=['bwdif','yadif','bob'],default='bob')
parser.add_argument('--height',type=int,choices=[360,480,576,720,1080],default=720)
parser.add_argument('--seconds',type=int,default=30)
parser.add_argument('--preset',choices=['ultrafast','superfast','veryfast'],default='ultrafast')
parser.add_argument('--fps',choices=['auto','50','60000/1001','60','25','30'],default='auto')
args=parser.parse_args()
if not args.sample.is_file() or not 1<=args.seconds<=300:parser.error('Provide a local file and --seconds from 1 to 300.')
metadata=subprocess.run([server.FFPROBE,'-v','error','-read_intervals','%+1','-show_frames','-show_streams','-of','json',str(args.sample.resolve())],capture_output=True,check=True,timeout=30)
info=server.describe_tracks(json.loads(metadata.stdout));processing=server.resolve_processing(info,args.fps)
server.CPU_PRESET=args.preset
with tempfile.TemporaryDirectory(prefix='taohub-benchmark-') as directory:
    cmd=server.command(Path(directory),'cpu',frame_rate=processing['frame_rate'],processing=processing,
                       deinterlacer=args.deinterlacer,max_height=args.height,bitrate_kbps=2000)
    cmd[cmd.index('pipe:0')]=str(args.sample.resolve())
    cmd[-1:-1]=['-t',str(args.seconds),'-progress','pipe:1','-nostats']
    began=time.monotonic()
    result=subprocess.run(cmd,capture_output=True,text=True,timeout=max(120,args.seconds*15))
    elapsed=time.monotonic()-began
    if result.returncode:raise SystemExit(result.stderr[-3000:])
    progress=dict(line.split('=',1) for line in result.stdout.splitlines() if '=' in line)
    media=float(progress.get('out_time_us',0))/1000000
    print(json.dumps(dict(architecture=__import__('platform').machine(),deinterlacer=args.deinterlacer,
                          preset=args.preset,max_height=args.height,source_interlaced=info['interlaced'],output_fps=processing['frame_rate'],
                          media_seconds=round(media,2),wall_seconds=round(elapsed,2),
                          realtime_factor=round(media/elapsed,2),subtitles='off'),indent=2))
    print('1.0x is the minimum for one real-time stream; leave headroom. This test excludes subtitle rendering and network delays.')
