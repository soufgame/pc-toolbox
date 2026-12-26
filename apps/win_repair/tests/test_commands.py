import unittest

from win_repair.repair.commands import COMMANDS


class TestCommands(unittest.TestCase):
    def test_not_empty(self):
        self.assertTrue(COMMANDS)

    def test_unique_ids(self):
        ids = [c.id for c in COMMANDS]
        self.assertEqual(len(ids), len(set(ids)))

    def test_no_reboot_command(self):
        for command in COMMANDS:
            tokens = [a.lower() for a in command.args]
            with self.subTest(command=command.id):
                self.assertNotIn("shutdown", " ".join(tokens))
                self.assertNotIn("restart-computer", " ".join(tokens))
                self.assertNotIn("/r", tokens)
                self.assertNotIn("-r", tokens)

    def test_dism_never_restarts(self):
        for command in COMMANDS:
            if command.args[0] == "DISM.exe":
                self.assertIn("/NoRestart", command.args)


if __name__ == "__main__":
    unittest.main()
