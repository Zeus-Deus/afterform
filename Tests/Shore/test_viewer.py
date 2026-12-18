"""Exercise the packaged Waterline file, never a development server. Requires Playwright."""

import argparse
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright


def first_frame(page):
    page.wait_for_function("""() => {
      const v = document.querySelector('video');
      return v && v.readyState >= 2 && !v.seeking && v.videoWidth > 0 && document.querySelector('#notice').hidden &&
             v.getVideoPlaybackQuality().totalVideoFrames > 0;
    }""")
    video = page.locator("video")
    assert video.is_visible()
    assert video.evaluate("v => v.paused && v.currentTime === 0 && !v.autoplay && !v.error")
    assert video.evaluate("v => v.currentSrc.startsWith('blob:') || v.currentSrc.startsWith('data:')")


def scrub(page, touch):
    slider = page.get_by_role("slider", name="Playback position")
    slider.scroll_into_view_if_needed()
    box = slider.bounding_box()
    assert box["width"] >= 145, box
    y = box["y"] + box["height"] / 2
    x = box["x"] + 2
    if touch:
        cdp = page.context.new_cdp_session(page)
        for action, fraction in [
            ("touchStart", 0),
            ("touchMove", 0.27),
            ("touchMove", 0.5),
            ("touchEnd", None),
        ]:
            points = [] if fraction is None else [{"x": box["x"] + max(2, fraction * box["width"]), "y": y}]
            cdp.send("Input.dispatchTouchEvent", {"type": action, "touchPoints": points})
        cdp.detach()
    else:
        page.mouse.move(x, y)
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] / 2, y, steps=6)
        page.mouse.up()
    page.wait_for_function("""() => {
      const v = document.querySelector('video');
      return !v.seeking && v.paused && Math.abs(v.currentTime/v.duration - .5) < .04;
    }""")
    for fraction in (1, 0):
        (page.touchscreen.tap if touch else page.mouse.click)(x + fraction * (box["width"] - 4), y)
        page.wait_for_function(
            """f => {
          const v = document.querySelector('video');
          return !v.seeking && Math.abs(v.currentTime/v.duration - f) < .001;
        }""",
            arg=fraction,
        )


def layout(page, width, height):
    page.set_viewport_size({"width": width, "height": height})
    assert page.evaluate("innerWidth === document.documentElement.scrollWidth && innerWidth") == width, width
    defects = page.evaluate("""() => Array.from(document.querySelectorAll('button, input, select, video, aside, code'))
      .filter(el => {
        const r = el.getBoundingClientRect();
        return !el.hidden && (r.left < 0 || r.right > innerWidth || r.width < 44 ||
          (el.matches('button,input,select') && (r.height < 44 || el.scrollWidth > el.clientWidth + 1)));
      }).map(el => el.id || el.innerText)""")
    assert not defects, (width, defects)
    if height > width or width >= 1024:
        assert page.locator(".controls").evaluate(
            "(el) => el.getBoundingClientRect().bottom <= innerHeight"
        ), width


def check(browser, url, out, touch):
    width, height = (390, 844) if touch else (1440, 900)
    page = browser.new_page(
        offline=True, viewport={"width": width, "height": height}, has_touch=touch, is_mobile=touch
    )
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on(
        "request",
        lambda r: (
            errors.append(r.url[:120]) if r.url != url and not r.url.startswith(("blob:", "data:")) else None
        ),
    )
    page.goto(url)
    first_frame(page)
    assert not page.locator("a[href]").count()
    buttons = page.locator("nav button")
    titles = buttons.all_inner_texts()
    assert titles[:4] == ["Pool exit", "Drawcord", "Zipper & seam", "Hair turn"], titles
    assert titles[4:] == ["Artist cape", "Hands-on", "Wet fabric", "Blender seam"], titles
    assert "not a Chaos comparison" in page.locator("aside").inner_text()
    assert "Linux" in page.locator("aside").inner_text()
    assert page.get_by_text("Space", exact=True).is_visible()
    if touch:
        assert page.get_by_text("Drag the timeline", exact=False).is_visible()
    view = "phone" if touch else "desktop"
    sizes = (
        [(320, 568), (360, 740), (430, 932), (721, 980), (768, 1024), (840, 1030), (844, 390)]
        if touch
        else [(1280, 720), (1024, 768)]
    )
    for w, h in sizes + [(width, height)]:
        layout(page, w, h)
    page.screenshot(path=out / f"{view}-start.png", full_page=True)

    def activate(item):
        item.tap() if touch else item.click()

    sources = set()
    for i, title in enumerate(titles):
        if i:
            activate(buttons.nth(i))
            first_frame(page)
        layout(page, width, height)
        scrub(page, touch)
        assert buttons.nth(i).get_attribute("aria-pressed") == "true"
        assert page.locator("h2").inner_text() == title
        if i == 2:
            assert (
                "stays open" in page.locator("aside").inner_text()
                and "held frame" not in page.locator("aside").inner_text()
            )
        if i == 6:
            assert "shell" in page.locator("aside").inner_text().lower()
        if i == 7:
            assert (
                "19" in page.locator("aside").inner_text() and "Zipper" in page.locator("aside").inner_text()
            )
        command = "--cape" if i in (4, 7) else "--fasteners" if i in (1, 2, 5) else "--waterline"
        assert page.locator("code").inner_text() == "bash Play.sh " + command
        video = page.locator("video")
        sources.add(video.evaluate("v => v.currentSrc"))
        assert video.get_attribute("aria-label") == title
        frames = video.evaluate("v => v.getVideoPlaybackQuality().totalVideoFrames")
        activate(page.get_by_role("button", name="Play", exact=True))
        page.wait_for_function(
            """n => {
            const v = document.querySelector('video');
            return !v.paused && v.currentTime > .18 && v.getVideoPlaybackQuality().totalVideoFrames > n;
        }""",
            arg=frames,
        )
        if touch:
            video.tap()
        else:
            page.keyboard.press("Space")
        assert video.evaluate("v => v.paused")
        page.get_by_role("combobox", name="Playback speed").select_option("0.5")
        assert video.evaluate("v => v.playbackRate === 0.5")
        activate(video)
        page.wait_for_function("() => !document.querySelector('video').paused")
        activate(page.get_by_role("button", name="Pause", exact=True))
        previous = video.evaluate("v => v.currentTime")
        page.keyboard.press("ArrowRight")
        assert video.evaluate("v => v.currentTime") > previous
        page.keyboard.press("ArrowLeft")
        assert abs(video.evaluate("v => v.currentTime") - previous) < 0.02
        video.evaluate("v => v.currentTime = v.duration * .45")
        page.wait_for_function("() => !document.querySelector('video').seeking")
        page.screenshot(path=out / (f"{view}.png" if not i else f"{view}-{i + 1}.png"), full_page=True)
        print(f"{view} · {title}: decoded and played, {video.evaluate('v => v.duration'):.3f} s")
    assert len(sources) == len(titles)
    page.evaluate("document.querySelectorAll('nav button').forEach(button => button.click())")
    first_frame(page)
    assert page.locator("h2").inner_text() == titles[-1]
    if not touch:
        page.get_by_role("button", name="Full screen").click()
        page.get_by_role("button", name="Exit full screen").click()
        page.wait_for_function("() => !document.fullscreenElement")
    assert not errors, errors
    page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path)
    parser.add_argument(
        "--out", type=Path, default=Path(__file__).resolve().parents[2] / "Saved/Shore/ViewerQA"
    )
    args = parser.parse_args()
    assert args.html.is_file(), f"Missing standalone viewer: {args.html}"
    assert args.html.stat().st_size < 88 * 1024**2
    args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        chromium = shutil.which("chromium") or shutil.which("google-chrome")
        browser = pw.chromium.launch(
            headless=True, executable_path=chromium, args=["--disable-background-networking"]
        )
        for touch in (True, False):
            check(browser, args.html.resolve().as_uri(), args.out, touch)
        print(f"PASS offline Chromium {browser.version} · {args.out}")
        browser.close()


if __name__ == "__main__":
    main()
