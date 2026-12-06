import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from stf_usb import LocalScene
from theme import default
from visor_player import Animation, Playback, Profile


class PlaybackTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        (self.root / 'temas').mkdir()
        (self.root / 'temas/monitor.json').write_text(json.dumps(default()), encoding='utf-8')
        self.now = 0
        self.profile = Profile('monitor.json', 15, 8)

    def test_two_cycles_only_send_images_during_information(self):
        playback = Playback(self.root, self.profile, clock=lambda: self.now)
        for self.now, expected in ((0, 0), (14.99, 0), (15, 1), (22.99, 1),
                                   (23, 2), (38, 3), (45.99, 3), (46, 4)):
            content = playback.next_frame()
            self.assertEqual(playback.phase, expected)
            if expected % 2:
                self.assertEqual(content, LocalScene(expected))
            else:
                self.assertIsInstance(content, Image.Image)
            playback.acknowledge_display()

    def test_duration_starts_at_confirmation_even_after_retry(self):
        playback = Playback(self.root, self.profile, clock=lambda: self.now)
        playback.next_frame()
        self.now = 20
        self.assertTrue(playback.acknowledge_display())
        self.now = 34
        self.assertEqual(playback.wait_budget(1), 1)
        self.now = 35
        self.assertEqual(playback.next_frame(), LocalScene(1))
        self.now = 45
        self.assertEqual(playback.next_frame(), LocalScene(1))
        self.assertTrue(playback.acknowledge_display())
        self.now = 48
        self.assertFalse(playback.acknowledge_display())
        self.assertEqual(playback.wait_budget(1), 5)
        self.now = 53
        self.assertIsInstance(playback.next_frame(), Image.Image)
        self.assertEqual(playback.phase, 2)

    def test_missing_animation_keeps_info_until_a_clip_is_available(self):
        playback = Playback(self.root, self.profile, clock=lambda: self.now)
        playback.set_local_animation(False)
        playback.next_frame()
        self.assertTrue(playback.acknowledge_display())
        self.now = 20
        self.assertIsInstance(playback.next_frame(), Image.Image)
        self.assertEqual(playback.wait_budget(1), 1)

        playback.set_local_animation(True)
        playback.next_frame()
        self.assertTrue(playback.acknowledge_display())
        self.now = 35
        self.assertEqual(playback.next_frame(), LocalScene(1))

    def test_reserves_measured_frame_latency_before_animation(self):
        playback = Playback(self.root, self.profile, clock=lambda: self.now)
        playback.next_frame()
        self.now = 1
        playback.acknowledge_display()
        self.now = 12.5
        playback.next_frame()
        self.now = 14.25
        playback.acknowledge_display()
        self.assertEqual(playback.wait_budget(1), 1.75)
        self.now = 16
        self.assertEqual(playback.next_frame(), LocalScene(1))

    def test_profile_rejects_files_outside_library(self):
        with self.assertRaisesRegex(ValueError, 'inválido'):
            Profile('../monitor.json').validate(self.root)

    def test_static_image_is_not_valid_for_local_animation_pack(self):
        path = self.root / 'static.gif'
        Image.new('RGB', (40, 40)).save(path)
        with self.assertRaisesRegex(ValueError, 'não contém animação'):
            Animation(path)
