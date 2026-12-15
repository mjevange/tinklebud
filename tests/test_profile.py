import unittest

from tinklebud.profile import CRC_OFFSET, Profile, ProfileError, crc16_xmodem, is_profile_path
from tests.fixtures import make_profile


class Crc(unittest.TestCase):
    def test_standard_check_value(self):
        # The CRC catalogue's check value for CRC-16/XMODEM.
        self.assertEqual(crc16_xmodem(b"123456789"), 0x31C3)

    def test_empty(self):
        self.assertEqual(crc16_xmodem(b""), 0)


class Container(unittest.TestCase):
    def test_round_trip_keeps_bytes(self):
        p = make_profile()
        data = p.to_bytes()
        self.assertEqual(Profile.parse(data).to_bytes(), data)
        self.assertTrue(Profile.parse(data).crc_ok)

    def test_edit_updates_crc_only_in_header(self):
        p = make_profile()
        p.header[40] = 0x55  # scratch header byte must survive
        before = p.to_bytes()
        p.body[592] = 1
        after = p.to_bytes()
        changed = [i for i in range(len(before)) if before[i] != after[i]]
        self.assertTrue(set(changed) <= {CRC_OFFSET, CRC_OFFSET + 1, 128 + 592})
        self.assertEqual(after[40], 0x55)
        self.assertTrue(Profile.parse(after).crc_ok)

    def test_detects_bad_crc(self):
        data = bytearray(make_profile().to_bytes())
        data[200] ^= 0xFF
        self.assertFalse(Profile.parse(bytes(data)).crc_ok)

    def test_rejects_non_profile(self):
        with self.assertRaises(ProfileError):
            Profile.parse(b"not a profile" * 20)

    def test_profile_paths(self):
        self.assertTrue(is_profile_path("a/b.rt6"))
        self.assertTrue(is_profile_path("x.RT4"))
        self.assertFalse(is_profile_path("._x.rt4"))  # macOS AppleDouble junk
        self.assertFalse(is_profile_path("prof.map"))


if __name__ == "__main__":
    unittest.main()
