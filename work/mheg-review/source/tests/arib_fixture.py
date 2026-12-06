"""Generate an original black-video TS with deterministic ARIB test statements."""
import subprocess


def crc_mpeg(data):
    crc = 0xffffffff
    for value in data:
        crc ^= value << 24
        for _ in range(8):
            crc = ((crc << 1) ^ (0x04c11db7 if crc & 0x80000000 else 0)) & 0xffffffff
    return crc.to_bytes(4, 'big')


def ts_packet(pid, payload, counter):
    assert len(payload) <= 182
    padding = 183 - len(payload)
    return (bytes([0x47, 0x40 | (pid >> 8), pid & 255, 0x30 | counter])
            + bytes([padding, 0]) + b'\xff' * (padding - 1) + payload)


def caption_packet(seconds, statement, counter, management=False):
    if management:
        body = bytes.fromhex('00 01 00 6a 70 6e 80 00 00 00')
    else:
        unit = b'\x1f\x20' + len(statement).to_bytes(3, 'big') + statement
        body = b'\x00' + len(unit).to_bytes(3, 'big') + unit
    group = bytes([0 if management else 4, 0, 0]) + len(body).to_bytes(2, 'big') + body
    # Data-group CRC-16/CCITT, initial value 0.
    crc = 0
    for value in group:
        crc ^= value << 8
        for _ in range(8):
            crc = ((crc << 1) ^ (0x1021 if crc & 0x8000 else 0)) & 0xffff
    payload = b'\x80\xff\xf0' + group + crc.to_bytes(2, 'big')
    pts = round(seconds * 90000)
    timestamp = bytes([0x21 | ((pts >> 29) & 14), (pts >> 22) & 255,
                       ((pts >> 14) & 254) | 1, (pts >> 7) & 255, ((pts << 1) & 254) | 1])
    pes = b'\x00\x00\x01\xbd' + (len(payload) + 8).to_bytes(2, 'big') + b'\x80\x80\x05' + timestamp + payload
    return ts_packet(257, pes, counter % 16)


def make_arib_fixture(path, ffmpeg):
    base = subprocess.check_output([ffmpeg, '-v', 'error', '-f', 'lavfi', '-i',
        'color=black:size=640x360:rate=25:duration=7', '-c:v', 'mpeg2video', '-bf', '0',
        '-muxdelay', '0', '-muxpreload', '0', '-mpegts_pmt_start_pid', '4096',
        '-streamid', '0:256', '-f', 'mpegts', '-'], timeout=20)
    # Present, wait without a clear, explicit clear, timed present, present, clear.
    position = b'\x0c\x1c\x44\x42\x0e'
    events = [(0.1, b'', True), (0.5, position + b'FIRST', False),
              (1.0, b'\x9d\x20\x45', False), (1.5, b'\x0c', False),
              (3.0, position + b'TIMED\x9d\x20\x4a', False),
              (5.0, position + b'LAST', False), (6.0, b'\x0c', False)]
    output, next_event = bytearray(), 0
    for offset in range(0, len(base), 188):
        packet = base[offset:offset + 188]
        pid = ((packet[1] & 31) << 8) | packet[2]
        adaptation = (packet[3] >> 4) & 3
        start = 5 + packet[4] if adaptation == 3 else 4
        if pid == 4096:
            position = start + 1 + packet[start]
            size = 3 + (((packet[position + 1] & 15) << 8) | packet[position + 2])
            section = bytearray(packet[position:position + size - 4])
            section.extend(bytes.fromhex('06 e1 01 f0 08 52 01 30 fd 03 00 08 00'))
            length = len(section) + 1
            section[1] = (section[1] & 0xf0) | (length >> 8)
            section[2] = length & 255
            packet = ts_packet(4096, b'\x00' + section + crc_mpeg(section), packet[3] & 15)
        if pid == 256 and adaptation in (2, 3) and packet[4] >= 7 and packet[5] & 0x10:
            pcr = int.from_bytes(packet[6:10], 'big') * 2 + (packet[10] >> 7)
            while next_event < len(events) and pcr / 90000 >= events[next_event][0]:
                seconds, statement, management = events[next_event]
                output.extend(caption_packet(seconds, statement, next_event, management))
                next_event += 1
        output.extend(packet)
    assert next_event == len(events)
    path.write_bytes(output)
