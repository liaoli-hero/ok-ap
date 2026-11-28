from math import inf

from src.char.base_char import BaseChar, SwitchPriority
from src.image.combat_hud import skill_ready
from src.image.xiaoyu_fan import read_xiaoyu_fan


class TushanXiaoyu(BaseChar):
    display_name = "涂山小玉"
    defer_opening = True
    BOND_DURATION = 10.0

    def get_switch_priority(self, current_char: BaseChar | None = None) -> int:
        """队友各完成一次行动后轮到小玉，下一轮从她这次行动结束重新计起。"""
        last_turn = self.last_perform_end
        if any(ally.last_perform_end <= last_turn for ally in self.combat.chars if ally is not self):
            return SwitchPriority.LOW
        return SwitchPriority.HIGH

    def do_perform(self) -> None:
        burst_cast = self.cast_rotation()
        now = self.task.active_time()
        burst_until = now + 6.0 if burst_cast else -inf
        next_heavy = now + 0.45
        next_attack = next_burst = now
        saw_bond = False
        frames = self.action_frames(inf)
        for frame in frames:
            now = self.task.active_time()
            fan = read_xiaoyu_fan(frame)
            # 星决技触发后，扇面刚亮起时也可能完全展开。自然蓄满要看到扇面合拢。
            bonded = fan is not None and (fan.bonded or (now < burst_until and fan.lit))
            if bonded and saw_bond:
                self._finish_bond(frames, fan, burst_until)
                return
            saw_bond = bonded

            charging = not bonded and now >= burst_until
            if charging and now >= next_burst and skill_ready(frame, "r"):
                if self.cast_skill("r"):
                    burst_until = self.task.active_time() + 6.0
                next_burst = self.task.active_time() + 2.0
                continue
            if now >= next_attack:
                if charging and now >= next_heavy:
                    # 重击每次命中积攒缘结值，两次长按之间衔接普通攻击。
                    self.task.click(down_time=0.65)
                    next_heavy = now + 1.6
                else:
                    self.task.click(down_time=0.045)
                next_attack = self.task.active_time() + 0.15

    def _finish_bond(self, frames, fan, burst_until: float) -> None:
        """持续普攻至折扇复位。扇面被遮挡时，从确认结缘起等满一次效果时长。"""
        now = self.task.active_time()
        obscured_until = now + self.BOND_DURATION
        expected_end = now + self.BOND_DURATION * fan.angle / 60
        next_attack = now
        empty_frames = 0
        for frame in frames:
            now = self.task.active_time()
            fan = read_xiaoyu_fan(frame)
            if fan is not None and (fan.bonded or (now < burst_until and fan.lit)):
                expected_end = now + self.BOND_DURATION * fan.angle / 60
                empty_frames = 0
            else:
                empty = fan is not None and not fan.lit and fan.angle >= 58
                empty_frames = empty_frames + 1 if empty else 0
                if now >= expected_end and (empty_frames >= 2 or now >= obscured_until):
                    return

            if now >= next_attack:
                self.task.click(down_time=0.045)
                next_attack = self.task.active_time() + 0.15
