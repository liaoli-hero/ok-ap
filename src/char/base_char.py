from __future__ import annotations

from enum import IntEnum
from typing import TYPE_CHECKING

from ok import Logger

from src.image.combat_hud import skill_ready

if TYPE_CHECKING:
    from src.combat.combat import Combat
    from src.combat.combat_state import CombatState
    from src.core.base_game_task import BaseGameTask


class SwitchPriority(IntEnum):
    """默认调度器的切人优先级，可用 HIGH + 1 等数值细调。"""

    NO = 0
    LOW = 100
    NORMAL = 200
    HIGH = 300
    MUST = 400


class BaseChar:
    """角色的身份和专属动作。战斗信息从所属 Combat 的共享状态读取。"""

    display_name = "默认"
    defer_opening = False

    def __init__(
        self,
        combat: Combat,
        index: int,
        char_name: str | None = None,
        confidence: float = 1.0,
    ) -> None:
        self.combat = combat
        self.index = index
        self.char_name = char_name or self.__class__.__name__
        self.confidence = float(confidence)
        self.logger = Logger.get_logger(self.name)

    @property
    def task(self) -> BaseGameTask:
        return self.combat.task

    @property
    def state(self) -> CombatState:
        return self.combat.state

    @property
    def is_current_char(self) -> bool:
        return self.combat.get_current_char() is self

    @property
    def last_switch_time(self) -> float:
        return self.combat.slot_state(self).last_switch_time

    @property
    def last_switch_in_time(self) -> float:
        return self.combat.slot_state(self).last_switch_in_time

    @property
    def last_perform(self) -> float:
        return self.combat.slot_state(self).last_perform

    @property
    def last_perform_end(self) -> float:
        return self.combat.slot_state(self).last_perform_end

    @property
    def name(self) -> str:
        return self.__class__.__name__

    def __repr__(self) -> str:
        return self.name

    def __str__(self) -> str:
        return self.name

    def __eq__(self, other: object) -> bool:
        if isinstance(other, BaseChar):
            return self.char_name == other.char_name and self.name == other.name and self.index == other.index
        return False

    def perform(self) -> None:
        """记录行动起点，仍在场且完整执行专属动作时再记录终点。"""
        self.combat.record_perform(self)
        self.do_perform()
        if self.state.active and self.is_current_char:
            self.combat.slot_state(self).last_perform_end = self.task.active_time()
        self.logger.debug(f"perform finished char={self.name} index={self.index}")

    def do_perform(self) -> None:
        """用完本轮可用的技能后交回调度器。"""
        self.cast_rotation()

    def action_frames(self, time_out: float):
        """只在本角色的 HUD 可见时交付新帧。手动换人或脱战即可中断动作。"""
        for frame in self.task.loop(time_out=time_out, raise_if_time_out=False):
            self.check_combat()
            observed = self.combat.update_state(frame)
            if not self.is_current_char or not self.state.active:
                return
            if observed is self and not self.combat.handle_frame_action():
                yield frame
            self.sleep(0.06)

    def cast_skill(self, key: str) -> bool:
        """在前一段演出结束后施放，读到充能环熄灭或冷却数字才确认成功。"""
        last_press = None
        for frame in self.action_frames(5.0):
            if not skill_ready(frame, key):
                return last_press is not None
            now = self.task.active_time()
            if last_press is None or now - last_press >= 0.22:
                self.task.send_key(key)
                last_press = now
        return False

    def cast_rotation(self) -> bool:
        burst_cast = self.cast_skill("r")
        self.cast_skill("e")
        self.cast_skill("q")
        return burst_cast

    def sleep(self, sec: float, check_combat: bool = True) -> None:
        self.combat.sleep(sec, check_combat=check_combat)

    def check_combat(self) -> None:
        self.combat.check_combat()

    def add_freeze_duration(self, start: float, duration: float = -1.0, freeze_time: float = 0.1) -> None:
        self.combat.add_freeze_duration(start, duration=duration, freeze_time=freeze_time)

    def time_elapsed_accounting_for_freeze(self, start: float) -> float:
        return self.combat.time_elapsed_accounting_for_freeze(start)

    def on_combat_end(self, chars: list[BaseChar]) -> None:
        """战斗正常结束时，当前出战角色可以在共享状态清理前执行收尾动作。"""

    def skip_combat_check(self) -> bool:
        return False

    def get_switch_priority(self, current_char: BaseChar | None = None) -> int:
        return SwitchPriority.NORMAL

    def wait_switch(self) -> bool:
        """返回 True 表示当前暂缓向该角色发送切入按键。"""
        return False
