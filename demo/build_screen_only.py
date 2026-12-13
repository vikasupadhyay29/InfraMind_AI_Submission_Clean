import shutil
import subprocess
import time
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:3980"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT_DIR = Path(r"d:\Vikas-Personal\v---personal\hackathon-submission\demo")
FRAME_DIR = OUT_DIR / "_screen_frames"
OUT_MP4 = OUT_DIR / "InfraMind_AI_ScreenOnly.mp4"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FPS = 12


class CleanRecorder:
    def __init__(self, page, frame_dir: Path, fps: int = FPS):
        self.page = page
        self.frame_dir = frame_dir
        self.frame_dir.mkdir(parents=True, exist_ok=True)
        self.fps = fps
        self.idx = 0

    def snap(self, repeat: int = 1):
        first = self.frame_dir / f"frame_{self.idx:05d}.png"
        self.page.screenshot(path=str(first), type="png")
        self.idx += 1
        for _ in range(repeat - 1):
            dup = self.frame_dir / f"frame_{self.idx:05d}.png"
            shutil.copyfile(first, dup)
            self.idx += 1

    def hold(self, seconds: float):
        step = 0.25
        elapsed = 0.0
        while elapsed < seconds:
            chunk = min(step, seconds - elapsed)
            self.snap(max(1, int(round(chunk * self.fps))))
            time.sleep(max(0.01, chunk))
            elapsed += step

    def click(self, selector: str, pause_after: float = 1.0):
        loc = self.page.locator(selector).first
        loc.scroll_into_view_if_needed()
        self.hold(0.4)
        loc.click()
        self.hold(pause_after)


def main():
    if FRAME_DIR.exists():
        shutil.rmtree(FRAME_DIR)
    FRAME_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/2] Recording clean 1080p browser session (no overlays, no fake cursor)...")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME_PATH, headless=True)
        context = browser.new_context(viewport={"width": 1920, "height": 1080})
        page = context.new_page()
        page.goto(BASE_URL, wait_until="networkidle")
        rec = CleanRecorder(page, FRAME_DIR, fps=FPS)

        # Scene 1 (0:00 - 0:18): Dashboard & Live Voice Console
        rec.hold(4.5)
        rec.click("#nav-voice", 1.5)
        rec.click("button[onclick='sendTestVoice()']", 6.5)
        rec.click("#nav-dashboard", 3.5)

        # Scene 2 (0:18 - 0:42): Incident RCA Triage & Citations
        rec.click("#nav-incident", 2.0)
        rec.click("button[onclick='triggerIncidentAnalysis()']", 1.5)
        for _ in range(32):
            rec.snap(3)
            txt = page.locator("#incidentRcaOutput").inner_text()
            if "Run triage above" not in txt and "Running" not in txt and len(txt.strip()) > 40:
                break
            time.sleep(0.4)
        rec.hold(10.0)

        # Scene 3 (0:42 - 0:62): Zero-Trust RBAC SQL ACL + Hybrid Search
        rec.click("#nav-search", 3.0)
        loc = page.locator("#roleSelect")
        loc.select_option("VIEWER")
        rec.hold(5.0)
        loc.select_option("SRE_APPROVER")
        rec.hold(2.0)
        page.fill("#searchInput", "rds connection saturation")
        rec.click("button[onclick='runKnowledgeSearch()']", 6.0)

        # Scene 4 (0:62 - 0:82): 2-Phase MFA Gatekeeper + Audit Trail
        rec.click("#nav-approval", 4.5)
        approve_btn = page.locator("button:has-text('Approve + MFA')").first
        if approve_btn.count() > 0:
            approve_btn.click()
            rec.hold(4.0)
        rec.click("#nav-dashboard", 7.5)

        context.close()
        browser.close()

    print("[2/2] Encoding clean 1080p 30fps MP4...")
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-framerate",
            str(FPS),
            "-i",
            str(FRAME_DIR / "frame_%05d.png"),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-movflags",
            "+faststart",
            str(OUT_MP4),
        ],
        check=True,
        capture_output=True,
    )

    shutil.rmtree(FRAME_DIR, ignore_errors=True)
    size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"DONE: {OUT_MP4} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
