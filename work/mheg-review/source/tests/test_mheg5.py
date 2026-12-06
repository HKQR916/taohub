import base64
import unittest
from unittest.mock import Mock, patch
from mheg5 import CarouselTransport, MhegSession, KEYS


def section(table, body):
    length = len(body) + 4
    return bytes([table, 0xb0 | (length >> 8), length & 255]) + body + b'\0' * 4


def pat(services):
    return section(0, b'\0\x02\xc1\0\0' + b''.join(
        sid.to_bytes(2, 'big') + (0xe000 | pid).to_bytes(2, 'big') for sid, pid in services))


def pmt(sid=82, pid=1001, stream_type=11, broadcast=b'\x01\x06', tag=11, carousel=1):
    desc = b'\x52\x01' + bytes([tag]) + b'\x66\x02' + broadcast + b'\x13\x05' + carousel.to_bytes(4, 'big') + b'\0'
    body = sid.to_bytes(2, 'big') + b'\xc1\0\0\xe3\x35\xf0\0'
    body += bytes([stream_type]) + (0xe000 | pid).to_bytes(2, 'big') + (0xf000 | len(desc)).to_bytes(2, 'big') + desc
    return section(2, body)


def packet(pid, data, cc=0):
    payload = b'\0' + data
    assert len(payload) <= 184
    return bytes([0x47, 0x40 | (pid >> 8), pid & 255, 0x10 | cc]) + payload.ljust(184, b'\xff')


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.services, self.sections = [], []
        self.transport = CarouselTransport(lambda *args: self.services.append(args), self.sections.append, 82)

    def prime(self, **kwargs):
        self.transport.push(packet(0, pat([(83, 830), (82, 820)])) + packet(820, pmt(**kwargs)))

    def test_mheg_detection_fragmented_ts_and_service_scoping(self):
        data = packet(0, pat([(83, 830), (82, 820)])) + packet(830, pmt(83)) + packet(820, pmt())
        for start in range(0, len(data), 47):
            self.transport.push(data[start:start + 47])
        self.assertEqual(len(self.services), 1)
        service, components = self.services[0]
        self.assertEqual(service['serviceId'], 82)
        self.assertEqual(components, {1001: {'componentTag': 11, 'carouselId': 1}})
        payload = section(0x3b, b'\0' * 30)
        self.transport.push(packet(1002, payload) + packet(1001, payload))
        self.assertEqual(len(self.sections), 1)
        self.assertEqual(base64.b64decode(self.sections[0]['data']), payload)

    def test_bml_is_not_misidentified_and_pmt_changes_drop_stale_carousels(self):
        self.prime()
        self.transport.push(packet(820, pmt(stream_type=13, broadcast=b'\0\x0c'), 1))
        self.assertEqual(self.services[-1][1], {})
        self.transport.push(packet(1001, section(0x3b, b'\0' * 30)))
        self.assertEqual(self.sections, [])

    def test_component_changes_and_unrelated_stream_types(self):
        self.prime()
        self.transport.push(packet(820, pmt(pid=1002, tag=12, carousel=9), 1))
        self.assertEqual(self.transport.components, {1002: {'componentTag': 12, 'carouselId': 9}})
        self.transport.push(packet(820, pmt(stream_type=6), 2))
        self.assertEqual(self.transport.components, {})

    def test_duplicate_packets_and_incomplete_sections_are_not_forwarded(self):
        self.prime()
        data = packet(1001, section(0x3b, b'\0' * 30))
        self.transport.push(data + data)
        self.assertEqual(len(self.sections), 1)
        # Truncated section announces a size requiring additional TS packets.
        incomplete = bytes([0x3b, 0xbf, 0xfd]) + b'\0' * 20
        self.transport.push(packet(1001, incomplete, 1))
        self.assertEqual(len(self.sections), 1)
        self.transport.push(packet(1001, section(0x3b, b'\0' * 30), 3))
        self.assertEqual(len(self.sections), 2)

    def test_channel_pass_sid_is_selected_from_its_single_programme(self):
        transport = CarouselTransport(Mock(), Mock())
        transport.push(packet(0, pat([(1, 820)])) + packet(820, pmt(1)))
        self.assertEqual(transport.service_id, 1)
        self.assertIn(1001, transport.components)


class RemoteTests(unittest.TestCase):
    def test_arib_remote_keys_map_to_mheg_user_actions(self):
        self.assertEqual([KEYS[k] for k in (18, 19, 21, 22, 23, 24)], [15, 16, 103, 100, 101, 102])
        session = MhegSession.__new__(MhegSession)
        session.send = Mock()
        for key in (True, None, '22', 0, 99):
            with self.subTest(key=key), self.assertRaises(ValueError):
                session.key(key)
        session.key(22)
        session.send.assert_called_once_with({'type': 'key', 'key': 100})


if __name__ == '__main__':
    unittest.main()
