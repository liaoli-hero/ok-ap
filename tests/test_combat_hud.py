import unittest
from pathlib import Path

import cv2
import numpy as np

from src.image.combat_hud import battle_visible, skill_ready
from src.image.xiaoyu_fan import read_xiaoyu_fan


FIXTURES = Path(__file__).parent / "fixtures" / "combat"


def hud_frames(name, count, x, y):
    # 实机裁图按时间顺序纵向排列，保留测试所需的 HUD，不包含玩家信息。
    samples = np.vsplit(cv2.imread(str(FIXTURES / name)), count)
    for sample in samples:
        frame = np.zeros((1080, 1920, 3), np.uint8)
        h, w = sample.shape[:2]
        frame[y:y + h, x:x + w] = sample
        yield frame


class TestCombatHud(unittest.TestCase):
    def test_energy_rings_and_skill_cooldown(self):
        keys = ("r", "e", "q")
        states = [(True, True, True), (False, False, True), (False, True, False), (False, False, False)]
        for frame, expected in zip(hud_frames("skills.png", 4, 1584, 938), states, strict=True):
            for size in [(1280, 720), (1920, 1080), (2560, 1440)]:
                with self.subTest(expected=expected, size=size):
                    resized = cv2.resize(frame, size)
                    self.assertEqual(tuple(skill_ready(resized, key) for key in keys), expected)

    def test_partially_filled_fan_and_bonded_fan(self):
        for index, frame in enumerate(hud_frames("fan_states.png", 4, 1100, 650)):
            for size in [(1280, 720), (1920, 1080), (2560, 1440)]:
                with self.subTest(index=index, size=size):
                    # WGC 的 BGRA 与 BitBlt 的 BGR 使用同一套判据。
                    reading = read_xiaoyu_fan(cv2.cvtColor(cv2.resize(frame, size), cv2.COLOR_BGR2BGRA))
                    self.assertIsNotNone(reading)
                    self.assertEqual(reading.bonded, index >= 2)
                    if index == 3:
                        self.assertLess(reading.angle, 30)
        self.assertIsNone(read_xiaoyu_fan(None))

    def test_timer_with_narrow_digits_and_absent_hud(self):
        for frame in hud_frames("timers.png", 3, 835, 146):
            self.assertTrue(battle_visible(frame))
            self.assertTrue(battle_visible(cv2.resize(frame, (1280, 720))))
        self.assertFalse(battle_visible(np.zeros((1080, 1920, 3), np.uint8)))
        self.assertFalse(battle_visible(None))

    def test_enemy_and_boss_health_bars_without_timer(self):
        for name, x, y in [("enemy_bar.png", 936, 440), ("boss_bar.png", 643, 82)]:
            with self.subTest(name=name):
                frame, = hud_frames(name, 1, x, y)
                self.assertTrue(battle_visible(frame))
                self.assertTrue(battle_visible(cv2.resize(frame, (1280, 720))))
