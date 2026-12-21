"""Exercise only a private X display we create; never connect to the user's display."""

from pathlib import Path
import subprocess, os, secrets, time, sys, signal, shutil
from PIL import ImageGrab
from Xlib import X, display, XK
from Xlib.ext import xtest

BASE = Path(__file__).resolve().parents[1]
dest = BASE / "Saved/Lab" / os.environ.get("AF_QA", "Desktop")
dest.mkdir(parents=True, exist_ok=True)
BIN = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else BASE / "Saved/Build/Linux/Afterform.sh"
xv = Path(os.environ.get("XVFB", shutil.which("Xvfb") or BASE / "Saved/Lab/X/usr/bin/Xvfb"))
server = None
game = None
idno = next(i for i in range(183, 225) if not Path("/tmp/.X11-unix/X" + str(i)).exists())
newdisplay = f":{idno}"
auth = dest / "local.auth"
auth.touch(mode=0o600)
auth.chmod(0o600)
subprocess.run(
    ["xauth", "-f", str(auth)],
    input="add " + newdisplay + " . " + secrets.token_hex(16) + "\n",
    text=True,
    check=True,
)
env = dict(
    os.environ, DISPLAY=newdisplay, XAUTHORITY=str(auth), SDL_VIDEODRIVER="x11", SDL_VIDEO_DRIVER="x11"
)
env.pop("WAYLAND_DISPLAY", None)
# Deliberately lower the room admission ceiling, never allocate dummy GPU memory.
room_case = os.getenv("AF_ROOM_TEST", "")
room_flags = {"": [], "light": ["-AFRoomBudgetMiB=1024"], "wait": ["-AFRoomBudgetMiB=128"], "lite": ["--lite"],
              "missing": ["-AFRoomLite"], "repair": ["-AFRoomLite"]}
assert room_case in room_flags and (not room_case or os.getenv("AF_TEST") == "shoal_entry")
launch = os.getenv("AF_TEST_LAUNCH", "forced")
if launch != "forced":
    assert launch in ("standard", "compact", "fullscreen")
    env["XDG_DATA_HOME"] = str(dest / "Writable Folder")
    env.pop("AF_USER_DIR", None)
os.environ["DISPLAY"] = newdisplay
os.environ["XAUTHORITY"] = str(auth)
try:
    server = subprocess.Popen(
        [
            str(xv),
            newdisplay,
            "-screen",
            "0",
            "1600x900x24",
            "-auth",
            str(auth),
            "-nolisten",
            "tcp",
            "-noreset",
        ],
        env=env,
    )
    for _ in range(80):
        if server.poll() is not None:
            raise RuntimeError("No private X server")
        if Path("/tmp/.X11-unix/X" + str(idno)).exists():
            break
        time.sleep(0.025)
    if server.poll() is not None or not Path("/tmp/.X11-unix/X" + str(idno)).exists():
        raise RuntimeError("Private display failed to initialize")
    if os.getenv("AF_TEST") in ("waterline", "waterline_live", "shoal", "shoal_entry", "shoal_live"):
        # Tools/view.sh emits WIDTH and HEIGHT before the forced -ResX/-ResY.
        # An inherited film resolution can be taller than our private display.
        env.update(WIDTH="1440", HEIGHT="810")
        layout=os.getenv("AF_LAYOUT","us");assert layout in ("us","be")
        subprocess.run(["setxkbmap","-display",newdisplay,"-model","pc105","-layout",layout],check=True,env=env)
    d = display.Display(newdisplay)
    root = d.screen().root
    with open(dest / "game.log", "w") as stream:
        game = subprocess.Popen(
            [
                "bash",
                str(BIN),
                *room_flags[room_case],
                *(["--shoal" if BIN.name == "Play.sh" else "-AFShoal=0"]
                  if os.getenv("AF_TEST") == "shoal_entry" else []),
                *(
                    [
                        "-UserDir=" + str(dest / "instance"),
                        "-Windowed",
                        "-NoSplash",
                        "-NoSound",
                        "-ResX=1440",
                        "-ResY=810",
                        "-ForceRes",
                        "-WinX=55",
                        "-WinY=35",
                        "-unattended",
                    ]
                    if launch == "forced"
                    else []
                    if launch == "standard"
                    else ["--" + launch]
                ),
            ],
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        t = time.monotonic()
        window = None
        for _ in range(180):
            if game.poll() is not None:
                raise RuntimeError("Premature game exit " + str(game.returncode))
            windows = [
                w
                for w in root.query_tree().children
                if w.get_attributes().map_state == X.IsViewable and w.get_geometry().width > 1250
            ]
            d.sync()
            if windows:
                window = max(windows, key=lambda w: w.get_geometry().width)
                break
            time.sleep(0.25)
        if not window:
            raise RuntimeError("No gameplay window")
        geo = window.get_geometry()
        print("X test", window.get_wm_name(), geo, "time", time.monotonic() - t, flush=True)
        window.set_input_focus(X.RevertToParent, X.CurrentTime)
        d.sync()
        left = geo.x
        top = geo.y
        w = geo.width
        h = geo.height

        def snap(label):
            d.sync()
            a = ImageGrab.grab(xdisplay=newdisplay).crop((left, top, left + w, top + h))
            # Synchronous high-compression snapshots during a held action can cost
            # several input frames and push the first gesture out of the CSV buffer.
            compression = 0 if os.getenv("AF_TEST") == "live_proof" else 6
            a.save(dest / (label + ".png"), compress_level=compression)
            at = window.query_pointer()
            print(
                label,
                round(time.monotonic() - t, 2),
                a.getpixel((int(w * 0.6), int(h * 0.4))),
                "pointer",
                at.win_x,
                at.win_y,
                flush=True,
            )
            return a

        def mouse(x, y):
            xtest.fake_input(d, X.MotionNotify, x=int(left + x * w / 1600), y=int(top + y * h / 900))
            d.sync()

        def key(k, tm=0.22):
            code = d.keysym_to_keycode(XK.string_to_keysym(k))
            xtest.fake_input(d, X.KeyPress, code)
            d.sync()
            time.sleep(tm)
            xtest.fake_input(d, X.KeyRelease, code)
            d.sync()

        def drag(x, y, x1, y1):
            mouse(x, y)
            time.sleep(0.12)
            xtest.fake_input(d, X.ButtonPress, 1)
            d.sync()
            time.sleep(0.1)
            for i in range(1, 17):
                mouse(x + (x1 - x) * i / 16, y + (y1 - y) * i / 16)
                time.sleep(0.026)
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            time.sleep(0.46)

        # A visible X window can precede UE's first rendered frame by tens of seconds on a cold cache.
        for i in range(60):
            if game.poll() is not None or server.poll() is not None:
                raise RuntimeError("Private player exited before first frame")
            time.sleep(1.0)
            screen = snap("load%02d" % i)
            avg = screen.crop((w // 3, 200, w - 230, h - 142)).resize((1, 1)).getpixel((0, 0))
            if sum(avg) > 160:
                break
        else:
            raise RuntimeError("No rendered player image; not sending inputs")
        time.sleep(1.25)
        if os.getenv("AF_TEST") in ("waterline", "waterline_live", "shoal", "shoal_entry", "shoal_live"):
            geo=window.get_geometry();left,top,w,h=geo.x,geo.y,geo.width,geo.height
            assert (w,h)==(1440,810) and left>=0 and top>=0 and left+w<=1600 and top+h<=900,geo
        snap("start")

        def click(x, y):
            mouse(x, y)
            time.sleep(0.12)
            xtest.fake_input(d, X.ButtonPress, 1)
            d.sync()
            time.sleep(0.12)
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            time.sleep(0.25)

        def hold(x, y, x1, y1, label, which=1):
            mouse(x, y)
            time.sleep(0.22)
            snap(label + "Over")
            xtest.fake_input(d, X.ButtonPress, which)
            d.sync()
            time.sleep(0.16)
            for i in range(1, 21):
                mouse(x + (x1 - x) * i / 20, y + (y1 - y) * i / 20)
                time.sleep(0.025)
            time.sleep(0.31)
            snap(label + "Hold")
            xtest.fake_input(d, X.ButtonRelease, which)
            d.sync()
            time.sleep(0.62)
            snap(label + "After")

        subset = os.getenv("AF_TEST", "all")
        if subset in ("shoal", "shoal_entry"):
            sys.path.insert(0,str(BASE / "Tests/Shore"))
            if room_case:
                import room_input
                room_input.exercise(room_case, d, window, game, dest, server, newdisplay, snap, key)
            else:
                from shoal_input import exercise
                exercise(d, window, game, dest, server, newdisplay, snap, mouse, click, key)
        if subset == "shoal_live":
            sys.path.insert(0, str(BASE / "Tests/Shore"))
            from shoal_live import record
            record(d, window, game, dest, server, newdisplay, BIN, mouse, key)
        if subset == "waterline_live":
            sys.path.insert(0, str(BASE / "Tests/Shore"))
            from live_input import record
            record(d, window, game, dest, server, newdisplay, BIN, mouse, key)
        if subset=="waterline":
            sys.path.insert(0,str(BASE/"Tests/Shore"))
            from player_input import exercise
            exercise(d,window,game,dest,w,h,snap,mouse,click,key,layout)
        if subset in ("halter", "halter_restore"):
            def photo_kit(label):
                mouse(1110,345)
                time.sleep(.31)
                snap(label)
            if subset == "halter":
                for i in range(1,6):
                    key("l",.141)
                    time.sleep(.22)
                    photo_kit("Cycle"+str(i))
                click(1526,396)
                key("4",.146)
                photo_kit("HalterFront")
                key("6",.143)
                photo_kit("HalterBack")
                key("7",.146)
                key("8",.156)
                photo_kit("HalterPool")
                key("Tab",.16)
                time.sleep(.50)
                for i in range(4):
                    key("l",.15)
                    time.sleep(.28)
                key("Tab",.16)
                time.sleep(.43)
                key("e",.17)
                key("c",.15)
                key("g",.16)
                mouse(870,386)
                time.sleep(.54)
                def hand_button(btn,on):
                    xtest.fake_input(d,X.ButtonPress if on else X.ButtonRelease,btn)
                    d.sync()
                hand_button(1,True)
                time.sleep(.29)
                for btn,num in [(4,4),(5,8)]:
                    for _ in range(num):
                        hand_button(btn,True); hand_button(btn,False); time.sleep(.108)
                    time.sleep(.26)
                    snap('HalterGrip' if btn==4 else 'HalterPress')
                hand_button(1,False);time.sleep(.86)
                key("e",.19);time.sleep(.45)
            else:
                photo_kit("HalterRestored")
                key("e",.18);time.sleep(.47)
        if subset == "side_profile":
            import SideProfile

            SideProfile.record(dest, BIN, server, newdisplay, window, d, mouse, key, snap)
        if subset == "live_proof":
            from LiveProof import record

            record(dest, BIN, server, newdisplay, window, d, mouse, key, click, snap)
        if subset == "step":
            # Freeze a pull in progress, let go and inspect the return. Report
            # snapshots are independent of wall time and the rendered frame rate.
            key("4")
            mouse(870, 386)
            time.sleep(0.45)
            xtest.fake_input(d, X.ButtonPress, 1)
            d.sync()
            time.sleep(0.33)
            for i in range(5):
                xtest.fake_input(d, X.ButtonPress, 4)
                xtest.fake_input(d, X.ButtonRelease, 4)
                d.sync()
                time.sleep(0.095)
            time.sleep(0.39)
            key("p")
            snap("frozenLoad")
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            mouse(1124, 354)
            time.sleep(0.33)
            key("e")
            time.sleep(0.42)
            snap("frozenAfterRelease")
            key("e")
            key("F5")
            time.sleep(0.26)
            key("e")
            snap("frameOne")
            click(206, 857)
            time.sleep(0.32)
            key("e")
            snap("frameTwo")
            key("t")
            key("F5")
            time.sleep(0.28)
            key("e")
            snap("frameThree")
            for i in range(6):
                key("F5", 0.105)
                time.sleep(0.082)
            key("e")
            time.sleep(0.48)
            snap("frameNine")
            key("p")
            time.sleep(0.85)
            key("e")
            time.sleep(0.28)
            snap("playingAgain")
        if subset == "sight":
            # Hold either Ctrl for a clear view while keeping the grab and its readout alive.
            key("4")
            key("g")
            key("p")
            mouse(870, 386)
            time.sleep(0.53)

            def sight(code, tag):
                index = d.keysym_to_keycode(XK.string_to_keysym(code))
                snap(tag + "Before")
                xtest.fake_input(d, X.KeyPress, index)
                d.sync()
                time.sleep(0.50)
                snap(tag + "Clear")
                xtest.fake_input(d, X.KeyRelease, index)
                d.sync()
                time.sleep(0.46)
                snap(tag + "Back")

            sight("Control_R", "glove")
            key("F3")
            time.sleep(0.62)
            sight("Control_L", "small")
            key("F3")
            time.sleep(0.62)
            xtest.fake_input(d, X.ButtonPress, 1)
            d.sync()
            time.sleep(0.32)
            mouse(918, 343)
            time.sleep(0.52)
            sight("Control_L", "hold")
            mouse(898, 374)
            time.sleep(0.4)
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            time.sleep(0.57)
            key("e")
            time.sleep(0.42)
        if subset == "glove":
            key("4")
            key("p")
            key("g")
            key("F3")
            mouse(870, 386)
            time.sleep(0.67)
            snap("flat")
            key("F3")
            time.sleep(0.65)
            snap("glove")
            key("F9")
            time.sleep(0.71)
            click(1531, 458)
            mouse(870, 386)
            time.sleep(0.62)
            snap("flatAgain")
            key("F3")
            time.sleep(0.44)
            xtest.fake_input(d, X.ButtonPress, 1)
            d.sync()
            time.sleep(0.28)
            mouse(936, 329)
            time.sleep(0.56)
            snap("gloveHold")
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            mouse(1212, 332)
            time.sleep(0.72)
            snap("offSurface")
            key("e")
            time.sleep(0.32)
        if subset == "glove_restore":
            key("4")
            mouse(870, 386)
            time.sleep(0.64)
            snap("restoredGlove")
        if subset in ("wet", "wet_restore"):
            mouse(1134, 288)
            key("4")
            key("p")

            def photo(label):
                mouse(1110, 346)
                time.sleep(0.88)
                snap(label)

            if subset == "wet":
                click(1379, 394)
                photo("miraDry")
                key("8")
                photo("miraWet")
                click(1423, 324)
                photo("miraDryBack")
                key("8")
                click(1502, 395)
                photo("miraPractice")
                click(1379, 394)
                photo("miraWetBack")
                key("Tab")
                key("4")
                key("p")
                click(1502, 395)
                photo("theoDry")
                click(1423, 324)
                photo("theoWet")
                key("g")
                mouse(851, 385)
                time.sleep(0.27)
                xtest.fake_input(d, X.ButtonPress, 1)
                d.sync()
                time.sleep(0.28)
                for _ in range(4):
                    xtest.fake_input(d, X.ButtonPress, 4)
                    xtest.fake_input(d, X.ButtonRelease, 4)
                    d.sync()
                    time.sleep(0.087)
                mouse(871, 356)
                key("8")
                time.sleep(0.22)
                snap("dryHolding")
                key("8")
                time.sleep(0.37)
                snap("wetHolding")
                xtest.fake_input(d, X.ButtonRelease, 1)
                d.sync()
                time.sleep(0.46)
                key("e")
                time.sleep(0.4)
            else:
                photo("theoRestored")
                key("8")
                photo("theoDryAgain")
                key("8")
        if subset in ("strands", "strands_restore"):
            mouse(1134, 288)
            key("4")
            key("p")
            key("F2")
            key("F8")
            time.sleep(1.09)
            if subset == "strands":
                snap("fibreOn")
                key("F4")
                time.sleep(0.91)
                snap("fibreOff")
                click(109, 610)
                mouse(1134, 288)
                time.sleep(0.91)
                snap("fibreBack")
                key("Tab")
                key("4")
                # Switching the athlete starts their idle preview. Pause that pose too.
                key("p")
                time.sleep(1.04)
                snap("fibreTheo")
                key("F4")
                time.sleep(0.91)
                snap("liteTheo")
                # Choose the actual Jammers tile. Two adjacent synthetic L events
                # can land in the same game frame, which is not two discrete taps.
                click(1388, 395)
                mouse(1134, 288)
                time.sleep(0.92)
                snap("coveredOff")
                key("F4")
                time.sleep(0.94)
                snap("withCap")
                key("Tab")
                key("F4")
            else:
                snap("resumeLite")
                key("F4")
                time.sleep(0.93)
                snap("resumeHigh")
                key("F4")
        if subset == "headshot":
            key("4")
            key("p")
            click(1505, 722)
            mouse(1080, 356)
            time.sleep(0.65)
            snap("wholeBody")
            key("F2")
            key("F8")
            mouse(1110, 345)
            time.sleep(0.99)
            snap("headMira")
            key("F9")
            time.sleep(0.73)
            click(295, 611)
            mouse(1110, 345)
            time.sleep(0.94)
            snap("wideAgain")
            click(295, 611)
            mouse(1110, 345)
            time.sleep(0.94)
            snap("headButton")
            key("Tab")
            key("4")
            time.sleep(0.95)
            snap("headTheo")
            key("5")
            time.sleep(0.59)
            snap("profileTheo")
            key("4")
            key("F9")
            time.sleep(0.65)
            key("x")
            time.sleep(0.92)
            snap("fullTheo")
            key("F8")
            time.sleep(0.83)
            key("v")
            time.sleep(0.91)
            snap("comparisonFromHead")
        if subset in ("looks", "looks_restore"):
            import PhotoLooks

            PhotoLooks.run(subset, key, mouse, click, snap)
        if subset == "moving_lights":
            key("4")
            key("g")
            for name in ("Mira", "Theo"):
                if name == "Theo":
                    key("Tab")
                key("1")
                mouse(870, 386)
                time.sleep(0.43)
                xtest.fake_input(d, X.ButtonPress, 1)
                d.sync()
                time.sleep(0.26)
                for _ in range(4):
                    xtest.fake_input(d, X.ButtonPress, 4)
                    xtest.fake_input(d, X.ButtonRelease, 4)
                    d.sync()
                    time.sleep(0.11)
                key("2")
                time.sleep(0.48)
                for slot in ("Window", "Dusk", "Rim", "Room"):
                    key("F6", 0.145)
                    time.sleep(0.34)
                    snap(name + slot)
                xtest.fake_input(d, X.ButtonRelease, 1)
                d.sync()
                mouse(1110, 345)
                time.sleep(0.88)
                snap(name + "Released")
            key("e")
            time.sleep(0.37)
        if subset == "light_stills":
            key("4")
            key("p")
            click(1505, 722)
            time.sleep(0.65)
            mouse(1110, 345)
            key("F2")
            time.sleep(0.35)
            snap("rigBase")
            key("F9")
            time.sleep(0.73)
            drag(223, 239, 278, 239)
            mouse(1110, 345)
            time.sleep(0.49)
            snap("rigTurn")
            key("F9")
            time.sleep(0.73)
            click(189, 283)
            click(201, 327)
            click(180, 371)
            click(262, 415)
            click(280, 459)
            mouse(1110, 345)
            time.sleep(0.43)
            snap("rigWarm")
            click(273, 503)
            mouse(1110, 345)
            time.sleep(0.47)
            snap("rigBright")
            click(263, 564)
            time.sleep(0.92)
            key("p")
            time.sleep(0.4)
            key("e")
            time.sleep(0.31)
            key("m")
            time.sleep(0.50)
            snap("lightElsewhere")
            click(1505, 722)
            time.sleep(0.65)
            snap("rigBack")
        if subset == "light_restore":
            key("4")
            click(286, 57)
            mouse(1110, 345)
            time.sleep(0.54)
            snap("rigRestored")
            click(104, 564)
            mouse(1110, 345)
            time.sleep(0.71)
            snap("rigZero")
            key("F2")
            time.sleep(0.31)
            snap("bodyBack")
        if subset == "orbit_grip":
            key("4")
            key("g")
            mouse(870, 386)
            time.sleep(0.33)
            xtest.fake_input(d, X.ButtonPress, 1)
            d.sync()
            time.sleep(0.17)
            for i in range(4):
                xtest.fake_input(d, X.ButtonPress, 4)
                xtest.fake_input(d, X.ButtonRelease, 4)
                d.sync()
                time.sleep(0.107)
            time.sleep(0.35)
            snap("grabFront")
            xtest.fake_input(d, X.ButtonPress, 3)
            d.sync()
            time.sleep(0.15)
            for j in range(20):
                mouse(870 - (j + 1) * 11, 386)
                time.sleep(0.037)
            xtest.fake_input(d, X.ButtonRelease, 3)
            d.sync()
            time.sleep(0.46)
            snap("heldSide")
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            time.sleep(0.68)
            snap("freeSide")
            key("e")
            time.sleep(0.4)
        if subset == "first_touch":
            key("4")
            mouse(1120, 382)
            time.sleep(0.45)
            snap("bare")
            mouse(870, 386)
            time.sleep(0.23)
            snap("previewGrab")
            xtest.fake_input(d, X.ButtonPress, 1)
            d.sync()
            time.sleep(0.2)
            for i in range(4):
                xtest.fake_input(d, X.ButtonPress, 4)
                xtest.fake_input(d, X.ButtonRelease, 4)
                d.sync()
                time.sleep(0.11)
            mouse(886, 378)
            time.sleep(0.35)
            snap("liveGrab")
            key("h")
            time.sleep(0.37)
            snap("cleanGrab")
            key("h")
            time.sleep(0.37)
            snap("panelBack")
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            time.sleep(0.84)
            mouse(870, 386)
            time.sleep(0.32)
            snap("previewAgain")
            mouse(1120, 382)
            time.sleep(0.25)
            snap("movedAway")
            key("e")
            time.sleep(0.34)
            key("o")
            time.sleep(0.35)
            snap("orbitSaved")
        if subset == "first_restore":
            mouse(1120, 382)
            time.sleep(0.34)
            snap("orbitRestored")
        if subset == "repeat":
            key("4")
            key("1")
            key("g")
            click(158, 505)
            time.sleep(0.4)
            mouse(870, 386)
            time.sleep(0.19)
            xtest.fake_input(d, X.ButtonPress, 1)
            d.sync()
            time.sleep(0.28)
            for i in range(5):
                mouse(870 + i * 3, 386 - i * 2)
                xtest.fake_input(d, X.ButtonPress, 4)
                xtest.fake_input(d, X.ButtonRelease, 4)
                d.sync()
                time.sleep(0.109)
            time.sleep(0.3)
            snap("firstHold")
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            time.sleep(0.82)
            snap("firstEnd")
            click(294, 505)
            key("5")
            time.sleep(0.32)
            # Keep pointer on the panel: repeat may not depend on re-picking at the pointer.
            mouse(211, 428)
            key("Return", 0.14)
            time.sleep(0.59)
            snap("rerun")
            time.sleep(0.96)
            snap("rerunEnd")
            click(158, 505)
            key("4")
            key("2")
            time.sleep(0.39)
            click(1516, 178)
            time.sleep(0.18)
            snap("rerunMouse")
            time.sleep(1.39)
            key("1")
            key("Tab")
            key("Return")
            time.sleep(0.35)
            snap("otherActor")
            key("Tab")
            time.sleep(0.29)
            key("Return")
            time.sleep(1.56)
            key("e")
            time.sleep(0.36)
        if subset == "impulses":
            key("4")
            key("1")
            time.sleep(0.4)
            for button in ("u", "i", "j", "k"):
                key(button)
                click(870, 386)
                time.sleep(0.37)
                key("Return")
                time.sleep(0.54)
                snap("repeated" + button)
            key("e")
            time.sleep(0.3)
        if subset == "caps":
            key("4")
            time.sleep(0.35)
            click(1377, 396)
            mouse(1080, 356)
            time.sleep(0.42)
            snap("MiraCap")
            key("7")
            time.sleep(0.34)
            snap("MiraFree")
            click(1499, 324)
            mouse(1080, 356)
            time.sleep(0.42)
            snap("MiraAgain")
            key("Tab")
            key("4")
            click(1377, 396)
            mouse(1080, 356)
            time.sleep(0.32)
            snap("TheoRaceCap")
            key("7")
            time.sleep(0.38)
            snap("TheoRaceFree")
            click(1505, 396)
            mouse(1080, 356)
            time.sleep(0.45)
            key("7")
            time.sleep(0.38)
            snap("TheoCap")
            click(1499, 324)
            mouse(1080, 356)
            time.sleep(0.38)
            snap("TheoFree")
            key("7")
            time.sleep(0.38)
            snap("TheoAgain")
            key("5")
            time.sleep(0.34)
            snap("capSide")
            key("6")
            time.sleep(0.34)
            snap("capRear")
            key("v")
            key("4")
            time.sleep(0.52)
            snap("bothCaps")
            key("v")
            key("e")
            time.sleep(0.45)
        if subset == "caps_restore":
            mouse(1080, 356)
            key("4")
            time.sleep(0.36)
            snap("TheoCapRestored")
            key("Tab")
            time.sleep(0.48)
            snap("MiraCapRestored")
        if subset == "depth":
            key("1")
            key("c")
            key("r")
            key("4")
            time.sleep(0.4)
            key("g")
            mouse(870, 386)
            time.sleep(0.2)
            snap("startDepth")
            xtest.fake_input(d, X.ButtonPress, 1)
            d.sync()
            time.sleep(0.45)
            for label, button, steps in [("Pull", 4, 4), ("Push", 5, 9), ("Return", 4, 5)]:
                for _ in range(steps):
                    xtest.fake_input(d, X.ButtonPress, button)
                    xtest.fake_input(d, X.ButtonRelease, button)
                    d.sync()
                    time.sleep(0.115)
                time.sleep(0.48)
                snap("depth" + label)
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            time.sleep(0.72)
            snap("endDepth")
            key("u")
            mouse(869, 389)
            time.sleep(0.15)
            for _ in range(2):
                xtest.fake_input(d, X.ButtonPress, 1)
                d.sync()
                time.sleep(0.112)
                xtest.fake_input(d, X.ButtonRelease, 1)
                d.sync()
                time.sleep(0.105)
            time.sleep(0.65)
            key("i")
            click(869, 389)
            time.sleep(0.55)
            key("3")
            time.sleep(1.0)
            key("1")
            time.sleep(1.2)
            key("e")
            time.sleep(0.28)
        if subset == "launcher":
            assert window.get_wm_name().startswith("Afterform")
            assert w >= 1200 and h >= 650 and 1.68 < w / h < 1.90, (w, h)
            key("4")
            time.sleep(0.4)
            key("g")
            hold(870, 386, 806, 329, "demo")
            key("e")
            time.sleep(0.45)
            snap("download")
            files = list((dest / "Writable Folder/Afterform/Saved/Measurements").glob("Afterform-*.csv"))
            assert files and ",grab," in files[-1].read_text(), "No grab in the default export folder"
        if subset == "camera":
            key("c")
            time.sleep(0.6)
            for label, k, u in [("front", "4", 1356), ("side", "5", 1409), ("rear", "6", 1469)]:
                print("KEY", k, d.keysym_to_keycode(XK.string_to_keysym(k)))
                key(k)
                snap(label + "Quick")
                time.sleep(0.73)
                snap(label)
            for label, x in [("front", 1356), ("side", 1409), ("rear", 1469)]:
                click(x, 792)
                time.sleep(0.4)
                snap(label + "Button")
        if subset in ("hand", "all"):
            key("F3")  # the compact, high-contrast hand for pixel tracking
            key("1")
            key("c")
            key("r")
            key("4")
            time.sleep(0.62)
            snap("front")
            key("5")
            time.sleep(0.62)
            snap("side")
            key("6")
            time.sleep(0.62)
            snap("rear")
            key("4")
            key("m")
            key("y")
            time.sleep(0.65)
            snap("indirect")
            key("y")
            time.sleep(0.52)
            snap("direct")
            key("j")
            mouse(872, 385)
            time.sleep(0.21)
            key("x")
            time.sleep(0.40)
            snap("focus")
            key("x")
            time.sleep(0.45)
            click(867, 385)
            key("t")
            click(1381, 595)
            snap("slapMode")
            mouse(868, 385)
            time.sleep(0.08)
            xtest.fake_input(d, X.ButtonPress, 1)
            d.sync()
            for i in range(10):
                mouse(868 - i * 5, 385 - i)
                time.sleep(0.012)
            snap("slapSwipe")
            xtest.fake_input(d, X.ButtonRelease, 1)
            d.sync()
            time.sleep(0.53)
            snap("slapSettle")
            key("i")
            click(872, 387)
            snap("punch")
            key("t")
            key("k")
            hold(869, 389, 869, 389, "pressure")
            key("g")
            hold(870, 386, 795, 337, "pull")
            key("e")
            snap("exported")
            # Test a middle-button pan and a wheel zoom, then restore the camera.
            key("o")
            hold(975, 432, 975, 545, "pan", 2)
            for i in range(4):
                xtest.fake_input(d, X.ButtonPress, 4)
                xtest.fake_input(d, X.ButtonRelease, 4)
                d.sync()
                time.sleep(0.07)
            time.sleep(0.47)
            snap("wheelZoom")
            key("c")
            click(1374, 682)
            time.sleep(0.65)
        if subset in ("contact", "all"):
            key("1")
            key("c")
            key("r")
            snap("neutral")
            click(1537, 493)
            snap("grabMode")
            hold(870, 386, 787, 298, "grab")
            click(1471, 495)
            hold(859, 386, 870, 393, "push")
            click(1412, 495)
            click(858, 386)
            snap("impact")
            drag(1494, 537, 1548, 537)
            snap("force")
            hold(900, 478, 1160, 455, "right", 3)
            key("o")
            key("c")
            snap("center")
            key("2")
            key("g")
            hold(871, 375, 945, 314, "moving")
            key("o")
            key("1")
            key("r")
            key("c")
        if subset in ("movement", "all"):
            drag(205, 232, 284, 232)
            snap("chest")
            click(267, 153)
            snap("swap")
            click(215, 710)
            snap("run")
            key("space")
            time.sleep(0.48)
            snap("jump")
            time.sleep(1.1)
            key("b")
            key("t")
            snap("off")
            key("b")
            key("t")
            key("Tab")
            snap("back")
            drag(845, 460, 1160, 456)
            snap("orbit")
            key("h")
            key("w", 1.0)
            snap("walk")
            key("h")
            key("c")
            key("r")
            snap("reset")
            key("1")
        if subset in ("wardrobe", "all"):
            for n in ("Mira", "Theo"):
                click(123 if n == "Mira" else 267, 153)
                for j, (xx, yy) in enumerate(((1376, 356), (1503, 351), (1379, 397), (1512, 397))):
                    click(xx, yy)
                    snap(n + str(j))
            click(1376, 356)
            key("v")
            key("3")
            time.sleep(0.68)
            snap("compare")
            key("n")
            snap("spring")
            key("n")
            key("v")
            key("1")
            click(123, 153)
            click(1376, 356)
        if subset == "save":
            click(123, 153)
            key("r")
            click(1505, 357)
            drag(206, 232, 267, 232)
            mouse(555, 366)
            time.sleep(0.35)
            snap("savedMira")
            click(267, 153)
            key("r")
            click(1377, 396)
            drag(210, 269, 250, 269)
            click(92, 815)
            mouse(555, 366)
            time.sleep(0.35)
            snap("savedTheo")
        if subset == "restore":
            mouse(555, 366)
            time.sleep(0.35)
            snap("restoredTheo")
            click(123, 153)
            mouse(555, 366)
            time.sleep(0.35)
            snap("restoredMira")
        key("Escape")
        try:
            result = game.wait(timeout=12)
            print("Return", result)
            if room_case:
                assert result == 0
                room_input.check_settings(room_case,dest)
        except subprocess.TimeoutExpired:
            print("Escape did not exit", flush=True)
            raise
finally:
    if game and game.poll() is None:
        os.killpg(game.pid, signal.SIGTERM)
        try:
            game.wait(6)
        except subprocess.TimeoutExpired:
            os.killpg(game.pid, signal.SIGKILL)
            game.wait()
    if server and server.poll() is None:
        server.terminate()
        server.wait(5)
    auth.unlink(missing_ok=True)
