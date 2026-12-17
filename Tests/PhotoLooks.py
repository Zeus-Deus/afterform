"""Private display script. Run from Tests/Desktop.py, not on a personal X display."""

import time


def run(subset, key, mouse, click, snap):
    def picture(name):
        mouse(1110, 345)
        time.sleep(0.53)
        snap("look" + name)

    def cycle(steps):
        # Distinct key presses need a visible release. With X11, two edges
        # at the same timestamp are one auto-repeat, not two physical taps.
        for _ in range(steps):
            key("F6", 0.11)
            time.sleep(0.095)

    key("4")
    key("p")
    if subset == "looks":
        click(1505, 722)
        key("F2")
        picture("Start")
        key("F6")
        picture("Window")
        key("F9")
        time.sleep(0.77)
        click(278, 202)
        picture("Dusk")
        key("F9")
        time.sleep(0.77)
        key("F6")
        picture("Rim")
        key("F6")
        picture("Back")
        key("F6")
        picture("Window2")
        click(276, 503)
        picture("Edit")
        cycle(4)
        picture("Copy")
        key("p")
        time.sleep(0.37)
        key("e")
        time.sleep(0.33)
        key("m")
        picture("Other")
        click(1505, 722)
        picture("Return")
    else:
        assert subset == "looks_restore"
        key("F2")
        picture("Restore")
        click(103, 564)
        picture("Reset")
        cycle(3)
        picture("Origin")
        key("p")
        time.sleep(0.41)
        key("e")
        time.sleep(0.41)
