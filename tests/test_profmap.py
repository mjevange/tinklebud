import unittest

from tinklebud.profmap import MAP_SIZE, POWER_ON, SLOT_SIZE, ProfMap, ProfMapError, slot_for


class ProfMapTests(unittest.TestCase):
    def test_empty_map(self):
        m = ProfMap()
        self.assertEqual(len(m.to_bytes()), MAP_SIZE)
        self.assertEqual([p for _, p in m.entries()], [""] * 13)

    def test_set_and_get(self):
        m = ProfMap()
        m.set(0, "Folder/A Profile.rt6")
        m.set(POWER_ON, "Folder/A Profile.rt6")
        again = ProfMap(m.to_bytes())
        self.assertEqual(again.get(0), "Folder/A Profile.rt6")
        self.assertEqual(again.entries()[-1], ("power-on", "Folder/A Profile.rt6"))

    def test_leftover_bytes_are_ignored_and_cleaned(self):
        data = bytearray(MAP_SIZE)
        junk = b"short.rt6\0x"  # junk after the NUL, as the device can leave
        data[0:len(junk)] = junk
        m = ProfMap(bytes(data))
        self.assertEqual(m.get(0), "short.rt6")
        m.set(0, "b.rt6")
        self.assertEqual(bytes(m.data[5:SLOT_SIZE]), bytes(SLOT_SIZE - 5))

    def test_clear(self):
        m = ProfMap()
        m.set(3, "x.rt6")
        m.clear(3)
        self.assertEqual(m.get(3), "")

    def test_backslashes_become_slashes(self):
        m = ProfMap()
        m.set(1, "a\\b.rt6")
        self.assertEqual(m.get(1), "a/b.rt6")

    def test_rejects_bad_input(self):
        with self.assertRaises(ProfMapError):
            ProfMap(b"\0" * 10)
        with self.assertRaises(ProfMapError):
            ProfMap().set(0, "x" * SLOT_SIZE)

    def test_slot_names(self):
        self.assertEqual(slot_for("1"), 0)
        self.assertEqual(slot_for("12"), 11)
        self.assertEqual(slot_for("power-on"), POWER_ON)
        for bad in ("0", "13", "two"):
            with self.assertRaises(ProfMapError):
                slot_for(bad)


if __name__ == "__main__":
    unittest.main()
