import io
import unittest

from tinklebud.ui import UI, Quit


def ui(*answers):
    out = io.StringIO()
    return UI(answers=list(answers), out=out), out


class UITests(unittest.TestCase):
    def test_menu_number_default_and_retry(self):
        u, out = ui("", "9", "2")
        self.assertEqual(u.menu("Pick", ["a", ("b", "the b one")], default=1), 0)
        self.assertEqual(u.menu("Pick", ["a", "b"]), 1)
        self.assertIn("pick one of the numbers", out.getvalue())
        self.assertIn("the b one", out.getvalue())

    def test_menu_quit(self):
        u, _ = ui("q")
        with self.assertRaises(Quit):
            u.menu("Pick", ["a"])

    def test_yes_no(self):
        u, _ = ui("", "n", "maybe", "y")
        self.assertTrue(u.yes_no("ok?"))
        self.assertFalse(u.yes_no("ok?"))
        self.assertTrue(u.yes_no("ok?", default=False))

    def test_text_default_and_required(self):
        u, out = ui("", "", "hello")
        self.assertEqual(u.text("name", default="LG C8"), "LG C8")
        self.assertEqual(u.text("name"), "hello")
        self.assertIn("please type an answer", out.getvalue())

    def test_no_colour_when_scripted(self):
        u, out = ui()
        u.heading("Hi")
        self.assertNotIn("\033[", out.getvalue())

    def test_banner_spells_the_name(self):
        from tinklebud.ui import BANNER
        rows = BANNER.strip("\n").splitlines()
        self.assertEqual(len(rows), 4)
        # the lowercase l sits between K and e: "| |" columns right after K's "/ /"
        self.assertIn("| |/ / | |  ___", rows[1])

    def test_arrow_keys(self):
        from tinklebud.ui import menu_key
        self.assertEqual(menu_key("\x1b[B", 0, 3), ("move", 1))
        self.assertEqual(menu_key("\x1b[A", 0, 3), ("move", 2))   # wraps around
        self.assertEqual(menu_key("\r", 2, 3), ("choose", 2))
        self.assertEqual(menu_key("2", 0, 3), ("choose", 1))       # small menu: number picks
        self.assertEqual(menu_key("2", 0, 12), ("move", 1))        # big menu: number jumps
        self.assertEqual(menu_key("q", 1, 3)[0], "quit")
        self.assertEqual(menu_key("x", 1, 3), ("move", 1))

    def test_download_progress_prints_final_line(self):
        u, out = ui()
        show = u.download("firmware 1.99.30")
        show(1_000_000, 2_500_000, False)
        show(2_500_000, 2_500_000, True)
        self.assertIn("firmware 1.99.30  2.5 / 2.5 MB", out.getvalue())
        self.assertEqual(out.getvalue().count("firmware 1.99.30"), 1)  # not a TTY: one line

    def test_menu_rows_never_wider_than_terminal(self):
        from tinklebud.ui import menu_rows
        long = "A dozen-or-so different CRT looks, one per button, all in 4:3 fill so only the look " * 2
        rows = menu_rows([("Taster: try them all", long), ("Short", "")], 0, 40)
        self.assertTrue(all(len(text) <= 40 for _, text in rows))
        self.assertGreater(len(rows), 5)              # the long description wrapped
        self.assertEqual(rows[0], ("current", " › 1. Taster: try them all"))

    def test_running_out_of_answers_quits(self):
        u, _ = ui()
        with self.assertRaises(Quit):
            u.text("anything")


if __name__ == "__main__":
    unittest.main()
