"""Desktop tarantula pet - PySide6.

Behaviour:
  * stalks across the screen: smooth turns, speeds up / slows down, stops to rest
  * left-drag to pick it up; it goes limp (idle) while carried
  * double-click: threat display ('rear' animation)
  * right-click: it dies (fades out), then respawns somewhere else
  * Esc quits when the window has focus; closing the console also quits

Run:  run.bat (Windows)
Deps: PySide6 (see requirements.txt)
"""
from __future__ import annotations

import math
import os
import random
import sys
from dataclasses import dataclass
from pathlib import Path

if os.name == "nt" and "--use-angle=swiftshader" not in os.environ.get(
    "QTWEBENGINE_CHROMIUM_FLAGS", ""
):
    sys.exit("Start the spider with run.bat so WebGL is configured before Qt starts.")

from PySide6.QtCore import QElapsedTimer, QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QWidget

from server import PetServer
from view import PetView

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "spider.glb"


@dataclass
class Config:
    pet_size: int = 300                  # logical px (window is a square)
    camera_tilt: float = 68.0            # 90 = straight down on the screen, lower = from the side
    speed_range: tuple = (55.0, 105.0)   # px/sec, picked anew for each walk
    accel: float = 160.0                 # px/sec^2 speeding up / slowing down
    turn_rate: float = 110.0             # deg/sec, how fast it can turn
    wander_every_s: tuple = (1.5, 4.0)   # how often it picks a slightly new direction
    wander_angle: float = 65.0           # max deg change per direction pick
    edge_margin: int = 80                # px from screen edge where it starts turning back
    idle_range_s: tuple = (1.5, 4.0)     # how long a rest lasts
    idle_every_s: tuple = (5.0, 12.0)    # walking time between rests
    rear_duration_ms: int = 2400
    die_fade_ms: int = 900
    respawn_delay_ms: int = 4000
    tick_ms: int = 16
    model_rot_x: float = 0.0
    model_rot_y: float = 0.0             # set 180 if it walks backwards


def wrap(a: float) -> float:
    """Wrap an angle to [-pi, pi]."""
    return math.atan2(math.sin(a), math.cos(a))


class PetWindow(QWidget):
    WALK, STOPPING, IDLE, REAR, DRAGGED, DEAD = (
        "walk", "stopping", "idle", "rear", "dragged", "dead")

    def __init__(self, cfg: Config, server: PetServer):
        super().__init__()
        self.cfg = cfg
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(cfg.pet_size, cfg.pet_size)

        self.view = PetView(self)
        self.view.resize(self.size())
        q = (f"{server.url}?size={cfg.pet_size}&model=/spider.glb"
             f"&tilt={cfg.camera_tilt}&rotx={cfg.model_rot_x}&roty={cfg.model_rot_y}")
        self.view.setUrl(QUrl(q))

        # movement state (floats for smooth dt-based motion)
        self.state = self.WALK
        self.heading = random.uniform(-math.pi, math.pi)   # radians, 0 = right, +90deg = down
        self.target_heading = self.heading
        self.speed = 0.0
        self.target_speed = 0.0
        self._avoiding = False
        self._wander_left = 0.0
        self._px = self._py = 0.0
        self._paused_left = 0.0
        self._rear_left = 0.0
        self._idle_countdown = 0.0
        self._drag_offset: QPoint | None = None
        self._sent_h = 99.0
        self._sent_s = -1.0
        self._sent_t = -1.0

        # fade state
        self._opacity = 1.0
        self._fade_timer: QTimer | None = None
        self._fade_steps_left = 0
        self._fade_step_delta = 0.0
        self._fade_target = 1.0
        self._fade_on_done = None

        # timing
        self._elapsed = QElapsedTimer()
        self._elapsed.start()
        self._prev_s = 0.0

        # wire the mouse bridge
        self.view.leftPressed.connect(self._on_left_press)
        self.view.dragged.connect(self._on_drag)
        self.view.leftReleased.connect(self._on_left_release)
        self.view.rightClicked.connect(self._on_right_click)
        self.view.doubleLeftClicked.connect(self._on_double_click)

        QShortcut(QKeySequence(Qt.Key_Escape), self,
                  activated=QApplication.instance().quit)

        self._place_randomly()
        self._begin_walk(first=True)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(cfg.tick_ms)

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _screen_area(self):
        screen = (QGuiApplication.screenAt(self.frameGeometry().center())
                  or QGuiApplication.primaryScreen())
        return screen.availableGeometry()

    def _place_randomly(self):
        area = self._screen_area()
        x = random.randint(area.left(), max(area.left(), area.right() - self.width()))
        y = random.randint(area.top(), max(area.top(), area.bottom() - self.height()))
        self._px, self._py = float(x), float(y)
        self.move(x, y)

    def _js_state(self, name: str):
        self.view.call(f"window.pet && pet.setState('{name}')")

    def _sync_js(self, force: bool = False):
        """Send heading + speed to the page (throttled to ~30 Hz, only on change)."""
        moving = self.state in (self.WALK, self.STOPPING)
        s = self.speed if moving else 0.0
        h = self.heading
        now = self._prev_s
        if not force:
            if now - self._sent_t < 0.033:
                return
            if abs(wrap(h - self._sent_h)) < 0.01 and abs(s - self._sent_s) < 1.0:
                return
        self._sent_h, self._sent_s, self._sent_t = h, s, now
        self.view.call(f"window.pet && pet.set({h:.4f}, {s:.1f})")

    def _begin_walk(self, first: bool = False):
        """Start a walking spell: new speed, new (nearby) direction, then a rest later."""
        self.state = self.WALK
        self._idle_countdown = random.uniform(*self.cfg.idle_every_s)
        self.target_speed = random.uniform(*self.cfg.speed_range)
        self._wander_left = random.uniform(*self.cfg.wander_every_s)
        if not first:
            spread = math.radians(120)
            self.target_heading = self.heading + random.uniform(-spread, spread)
        if first:
            self.speed = 0.0
        self._js_state("walk")
        self._sync_js(force=True)

    # ------------------------------------------------------------------
    # main loop - dt based
    # ------------------------------------------------------------------
    def _tick(self):
        now = self._elapsed.elapsed() / 1000.0
        dt = min(now - self._prev_s, 0.05)
        self._prev_s = now

        if self.state in (self.WALK, self.STOPPING):
            self._steer(dt)
            self._update_speed(dt)
            self._move(dt)
            if self.state == self.WALK:
                self._idle_countdown -= dt
                self._wander_left -= dt
                if self._wander_left <= 0 and not self._avoiding:
                    self._wander_left = random.uniform(*self.cfg.wander_every_s)
                    a = math.radians(self.cfg.wander_angle)
                    self.target_heading = self.heading + random.uniform(-a, a)
                if self._idle_countdown <= 0:
                    self.state = self.STOPPING
                    self.target_speed = 0.0
            elif self.speed <= 2.0:          # STOPPING finished -> rest
                self.speed = 0.0
                self.state = self.IDLE
                self._paused_left = random.uniform(*self.cfg.idle_range_s)
                self._js_state("idle")
                self._sync_js(force=True)
        elif self.state == self.IDLE:
            self._paused_left -= dt
            if self._paused_left <= 0:
                self._begin_walk()
        elif self.state == self.REAR:
            self._rear_left -= dt
            if self._rear_left <= 0:
                self._begin_walk()
        # DRAGGED / DEAD: hold still

        self._sync_js()

    def _steer(self, dt):
        diff = wrap(self.target_heading - self.heading)
        step = math.radians(self.cfg.turn_rate) * dt
        self.heading = wrap(self.heading + max(-step, min(step, diff)))

    def _update_speed(self, dt):
        # sharp turns slow it down a little, like a real spider placing its legs
        turn_pen = 1.0 - 0.4 * min(1.0, abs(wrap(self.target_heading - self.heading)) / 1.2)
        goal = self.target_speed * turn_pen
        step = self.cfg.accel * dt
        if self.speed < goal:
            self.speed = min(goal, self.speed + step)
        else:
            self.speed = max(goal, self.speed - step)

    def _move(self, dt):
        c, s = math.cos(self.heading), math.sin(self.heading)
        self._px += c * self.speed * dt
        self._py += s * self.speed * dt

        area = self._screen_area()
        min_x, max_x = area.left(), area.right() - self.width() + 1
        min_y, max_y = area.top(), area.bottom() - self.height() + 1
        m = self.cfg.edge_margin

        outward = ((self._px < min_x + m and c < 0) or (self._px > max_x - m and c > 0) or
                   (self._py < min_y + m and s < 0) or (self._py > max_y - m and s > 0))
        if outward and not self._avoiding:
            # curve back toward the middle of the screen instead of bouncing
            cx = (min_x + max_x) / 2 - self._px
            cy = (min_y + max_y) / 2 - self._py
            self.target_heading = math.atan2(cy, cx) + random.uniform(-0.5, 0.5)
            self._avoiding = True
        elif not outward:
            self._avoiding = False

        self._px = max(min_x, min(max_x, self._px))
        self._py = max(min_y, min(max_y, self._py))
        self.move(round(self._px), round(self._py))

    # ------------------------------------------------------------------
    # fade (via canvas CSS opacity - safe with translucent window)
    # ------------------------------------------------------------------
    def _fade_to(self, target, duration_ms, on_done=None):
        self._fade_target = target
        steps = max(1, int(duration_ms / 30))
        self._fade_step_delta = (target - self._opacity) / steps
        self._fade_steps_left = steps
        self._fade_on_done = on_done
        if self._fade_timer is None:
            self._fade_timer = QTimer(self)
            self._fade_timer.timeout.connect(self._fade_tick)
        if not self._fade_timer.isActive():
            self._fade_timer.start(30)

    def _fade_tick(self):
        self._opacity += self._fade_step_delta
        self._fade_steps_left -= 1
        if self._fade_steps_left <= 0:
            self._opacity = self._fade_target
            self._fade_timer.stop()
            cb, self._fade_on_done = self._fade_on_done, None
            if cb:
                cb()
        self.view.call(f"window.pet && pet.setOpacity({self._opacity:.3f})")

    # ------------------------------------------------------------------
    # interaction
    # ------------------------------------------------------------------
    def _on_left_press(self, gpos: QPoint):
        if self.state == self.DEAD:
            return
        self._drag_offset = gpos - self.pos()
        self.state = self.DRAGGED
        self.speed = 0.0
        self._js_state("idle")
        self._sync_js(force=True)

    def _on_drag(self, gpos: QPoint):
        if self._drag_offset is not None:
            self.move(gpos - self._drag_offset)
            self._px, self._py = float(self.x()), float(self.y())

    def _on_left_release(self):
        if self.state != self.DRAGGED:
            return
        self._drag_offset = None
        self._begin_walk()

    def _on_right_click(self):
        if self.state == self.DEAD:
            return
        self._drag_offset = None
        self.state = self.DEAD
        self.speed = 0.0
        self._js_state("die")
        self._sync_js(force=True)
        self._fade_to(0.0, self.cfg.die_fade_ms,
                      on_done=lambda: QTimer.singleShot(
                          self.cfg.respawn_delay_ms, self._respawn))

    def _respawn(self):
        self._place_randomly()
        self.heading = random.uniform(-math.pi, math.pi)
        self.target_heading = self.heading
        self.speed = 0.0
        self._begin_walk(first=True)
        self._fade_to(1.0, self.cfg.die_fade_ms)

    def _on_double_click(self):
        if self.state not in (self.WALK, self.STOPPING, self.IDLE):
            return
        self.state = self.REAR
        self.speed = 0.0
        self._rear_left = self.cfg.rear_duration_ms / 1000.0
        self._js_state("rear")
        self._sync_js(force=True)

    # ------------------------------------------------------------------
    def resizeEvent(self, event):
        self.view.resize(self.size())
        super().resizeEvent(event)


def main():
    if not MODEL_PATH.exists():
        sys.exit(f"ERROR: {MODEL_PATH.name} not found next to main.py")

    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    app = QApplication(sys.argv)

    server = PetServer(BASE_DIR)
    window = PetWindow(Config(), server)
    app.aboutToQuit.connect(server.shutdown)

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()