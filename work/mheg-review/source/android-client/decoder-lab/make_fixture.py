"""Original PSI/DSM-CC/ARIB fixture; no captured broadcast or video stream."""
import base64,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tests'))
from arib_fixture import crc_mpeg,caption_packet

def section(table,body):
    n=len(body)+4
    raw=bytes([table,0xb0|(n>>8),n&255])+body
    return raw+crc_mpeg(raw)
def packets(pid,data):
    data=b'\0'+data;out=b'';cc=0
    while data:
        piece,data=data[:184],data[184:]
        out+=bytes([0x47,(0x40 if cc==0 else 0)|(pid>>8),pid&255,0x10|(cc%16)])+piece.ljust(184,b'\xff');cc+=1
    return out
pat=section(0,bytes.fromhex('0001 c1 00 00 0001 f000'))
desc=bytes.fromhex('52 01 40 fd 04 000c 33 30')
caption=bytes.fromhex('06 e101 f008 520130 fd03000800')
pmt=section(2,bytes.fromhex('0001 c1 0000 e100 f000')+caption+bytes([0x0d,0xe1,0x20,0xf0,len(desc)])+desc)
xml=b'<?xml version="1.0" encoding="UTF-8"?><bml><head><title>Local BML</title></head><body style="background-color:#13243a;color:#ffffff;font-size:36px"><p>BML DECODED ON THIS DEVICE</p></body></bml>'
module=b'Content-Type: multipart/mixed; boundary=taolab\r\n\r\n--taolab\r\nContent-Type: application/X-arib-bml; charset=UTF-8\r\nContent-Location: startup.bml\r\n\r\n'+xml+b'\r\n--taolab--\r\n'
def header(message,payload):return bytes.fromhex('1103')+message.to_bytes(2,'big')+(1).to_bytes(4,'big')+b'\xff\0'+len(payload).to_bytes(2,'big')+payload
info=(1).to_bytes(4,'big')+(4066).to_bytes(2,'big')+bytes(10)+b'\0\0'+b'\0\1'+b'\0\0'+len(module).to_bytes(4,'big')+b'\1\0'+b'\0\0'
dii=section(0x3b,bytes.fromhex('0001 c1 0000')+header(0x1002,info))
ddb=section(0x3c,bytes.fromhex('0000 c3 0000')+header(0x1003,b'\0\0\1\xff\0\0'+module))
statement=b'\x0c\x1c\x44\x42\x0f'+ '日本語字幕'.encode('iso2022_jp')[3:-3]
sdt=section(0x42,bytes.fromhex('0001 c1 0000 0001 ff 0001 fc 8000'))
stream=packets(0,pat)+packets(4096,pmt)+packets(17,sdt)+packets(288,dii)+packets(288,ddb)
stream+=caption_packet(.1,b'',0,True)+caption_packet(.5,statement,1)+caption_packet(1.5,b'\x0c',2)
# Final null packets flush TS/PES assemblers.
stream+=(b'\x47\x1f\xff\x10'+b'\xff'*184)*3
out={'serviceId':1,'expected':'日本語字幕','transport':base64.b64encode(stream).decode(),'description':'Original synthetic ARIB caption and BML carousel; no video/audio'}
Path(__file__).with_name('fixture.json').write_text(json.dumps(out,ensure_ascii=False)+'\n')
