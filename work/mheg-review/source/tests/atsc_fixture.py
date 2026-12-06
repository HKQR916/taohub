"""Generate original synthetic A/53 captions; no broadcaster samples included."""
from pathlib import Path
import re
import subprocess


def odd(value):
    return value | (0 if value.bit_count() % 2 else 0x80)


def analog(pairs):
    return [(0xfc,odd(a),odd(b)) for a,b in pairs]


def digital(payload, sequence=0):
    block=bytes([0x20|len(payload)])+bytes(payload)
    if len(block)%2==0:block+=b'\0'
    result=[(0xff,(sequence<<6)|((len(block)+1)//2),block[0])]
    result += [(0xfe,block[i],block[i+1]) for i in range(1,len(block),2)]
    return result


def user_data(tuples):
    return b'\0\0\x01\xb2GA94\x03'+bytes([0xc0|len(tuples),0xff])+b''.join(bytes(t) for t in tuples)+b'\xff'


def make_fixture(ffmpeg, folder, kind='608', position=None):
    folder=Path(folder);raw=folder/'synthetic.m2v'
    subprocess.run([str(ffmpeg),'-v','error','-f','lavfi','-i','color=c=navy:s=320x180:r=30000/1001',
        '-t','7','-c:v','mpeg2video','-g','15','-bf','0','-f','mpeg2video','-y',str(raw)],check=True)
    data=raw.read_bytes();frames=list(re.finditer(b'\0\0\x01\x00',data))
    text=b'TAOHUB CC608'
    if len(text)%2:text+=b' '
    if kind=='608':
        pac=(0x11,0x42) if position=='top' else (0x14,0x40)
        show=analog([(0x14,0x20),(0x14,0x2e),pac]+list(zip(text[::2],text[1::2]))+[(0x14,0x2f)])
        clear=analog([(0x14,0x2c)])
    else:
        window=[0x98,0x20,0xb2,75,0x40,0x0f,0] if position=='center' else [0x98,0x20,0,0,0x0e,0x1f,0]
        show=digital(window+[0x92,0,0]+list(b'TAOHUB CC708'))
        clear=digital([0x88,1],1)
    chunks=[];last=0
    for i,frame in enumerate(frames):
        if i in (30,120):
            # User data is attached to the preceding coded picture. Its PTS is
            # asserted against the observed fixture time, not assumed exact.
            chunks += [data[last:frame.start()],user_data(show if i==30 else clear)]
            last=frame.start()
    chunks.append(data[last:]);raw.write_bytes(b''.join(chunks))
    target=folder/('synthetic-'+kind+'.ts')
    subprocess.run([str(ffmpeg),'-v','error','-fflags','+genpts','-r','30000/1001','-i',str(raw),
        '-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-c:v','copy','-c:a','aac',
        '-t','7','-muxdelay','0','-f','mpegts','-y',str(target)],check=True)
    return target
