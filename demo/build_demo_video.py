import asyncio
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:3980"
CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT_DIR = Path(r"d:\Vikas-Personal\v---personal\hackathon-submission\demo")
WORK_DIR = OUT_DIR / "_build"
FINAL_MP4 = OUT_DIR / "InfraMind_AI_Demo.mp4"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

SCENES = [
    {
        "id": "scene1",
        "title": "01 | Enterprise Command Dashboard & Live Voice",
        "caption": "InfraMind AI: Voice-powered enterprise incident & knowledge agent built on Google Gemini.",
        "narration": (
            "Enterprise downtime costs five thousand six hundred dollars every single minute. "
            "On-call engineers spend seventy percent of recovery time just hunting through scattered runbooks, git diffs, and raw logs. "
            "Meet InfraMind AI — a voice-powered enterprise knowledge and decision agent, built on Google Gemini."
        ),
    },
    {
        "id": "scene2",
        "title": "02 | Grounded Incident RCA Triage & Citations",
        "caption": "DLP scrubs secrets before Gemini analyzes production logs & cites exact RDS runbooks.",
        "narration": (
            "Let's trigger root-cause triage on a simulated Kubernetes SEV-1 checkout outage. "
            "First, our DLP scrubber automatically redacts secrets. Then Gemini correlates PostgreSQL pool exhaustion logs "
            "with commit 4 f 9 8 1 a b, citing our exact RDS connection saturation runbook and staging a safe rollback."
        ),
    },
    {
        "id": "scene3",
        "title": "03 | Zero-Trust Security: SQL ACL RBAC + DLP",
        "caption": "Switching to VIEWER filters restricted post-mortems in SQL ACL before any chunk reaches Gemini.",
        "narration": (
            "Enterprise AI cannot work without zero-trust guardrails. "
            "When we switch the caller role from SRE Approver to Viewer, restricted post-mortems are filtered out "
            "right inside our SQL ACL layer before any chunk ever reaches Gemini, blocking cross-role data leaks."
        ),
    },
    {
        "id": "scene4",
        "title": "04 | 2-Phase MFA Human Gatekeeper & Audit Trail",
        "caption": "Read-only by default: sensitive rollbacks require MFA 482917 + immutable SQLite audit log.",
        "narration": (
            "Finally, InfraMind AI stays read-only by default, so AI never mutates production directly. "
            "Sensitive rollbacks pause at our two-phase MFA Human Gatekeeper and log to an immutable SQLite audit trail. "
            "Built with Google Gemini. Thank you."
        ),
    },
]


def get_font(size: int, bold: bool = False):
    candidates = [
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def probe_duration(media_path: Path) -> float:
    proc = subprocess.run(
        [FFMPEG, "-i", str(media_path)],
        capture_output=True,
        text=True,
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        return 10.0
    h, mn, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return h * 3600 + mn * 60 + s


async def synth_edge_tts(text: str, out_mp3: Path):
    import edge_tts

    for attempt in range(4):
        try:
            comm = edge_tts.Communicate(text, voice="en-IN-PrabhatNeural", rate="+0%")
            await comm.save(str(out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 1000:
                return
        except Exception:
            if attempt == 3:
                raise
        await asyncio.sleep(2.0 * (attempt + 1))


def synth_sapi_fallback(text: str, out_wav: Path):
    safe = text.replace("'", "''")
    ps = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.Rate = 1; "
        f"$s.SetOutputToWaveFile('{out_wav}'); "
        f"$s.Speak('{safe}'); "
        "$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def generate_audio_clips():
    print("[1/4] Generating neural voiceover clips...")
    audio_files = []
    for sc in SCENES:
        mp3_path = WORK_DIR / f"{sc['id']}.mp3"
        wav_path = WORK_DIR / f"{sc['id']}.wav"
        try:
            asyncio.run(synth_edge_tts(sc["narration"], mp3_path))
            subprocess.run(
                [FFMPEG, "-y", "-i", str(mp3_path), "-ar", "44100", "-ac", "2", str(wav_path)],
                check=True,
                capture_output=True,
            )
        except Exception as exc:
            print(f"  edge-tts failed ({exc}), using Windows SAPI fallback...")
            synth_sapi_fallback(sc["narration"], wav_path)
            subprocess.run(
                [FFMPEG, "-y", "-i", str(wav_path), "-ar", "44100", "-ac", "2", str(wav_path.with_suffix(".norm.wav"))],
                check=True,
                capture_output=True,
            )
            shutil.move(str(wav_path.with_suffix(".norm.wav")), str(wav_path))
        dur = probe_duration(wav_path)
        print(f"  {sc['id']}: {dur:.2f}s")
        audio_files.append((wav_path, dur))
    return audio_files


def make_card_video(out_mp4: Path, heading: str, subheading: str, footer: str, duration: float = 3.5):
    img = Image.new("RGB", (1920, 1080), (11, 15, 25))
    draw = ImageDraw.Draw(img)
    # Subtle accent bar
    draw.rectangle([(120, 320), (132, 740)], fill=(59, 130, 246))
    draw.rounded_rectangle([(170, 320), (470, 368)], radius=10, fill=(30, 58, 138))
    draw.text((190, 331), "BUILD WITH GOOGLE GEMINI", font=get_font(22, True), fill=(147, 197, 253))
    draw.text((170, 395), heading, font=get_font(76, True), fill=(248, 250, 252))
    draw.text((170, 505), subheading, font=get_font(34, False), fill=(148, 163, 184))
    draw.text((170, 660), footer, font=get_font(26, True), fill=(52, 211, 153))

    png_path = out_mp4.with_suffix(".png")
    img.save(png_path)
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-loop",
            "1",
            "-i",
            str(png_path),
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-t",
            f"{duration:.2f}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-shortest",
            str(out_mp4),
        ],
        check=True,
        capture_output=True,
    )


def inject_cursor_helper(page):
    page.evaluate(
        """() => {
            if (document.getElementById('demo-cursor')) return;
            const c = document.createElement('div');
            c.id = 'demo-cursor';
            c.style.cssText = 'position:fixed;width:22px;height:22px;border-radius:50%;border:3px solid #38bdf8;background:rgba(56,189,248,0.28);pointer-events:none;z-index:99999;transform:translate(-50%,-50%);transition:left 0.25s ease, top 0.25s ease, transform 0.12s ease;left:960px;top:540px;box-shadow:0 0 14px rgba(56,189,248,0.8);';
            document.body.appendChild(c);
            window.__moveDemoCursor = (x, y, click=false) => {
                c.style.left = x + 'px';
                c.style.top = y + 'px';
                if (click) {
                    c.style.transform = 'translate(-50%,-50%) scale(1.6)';
                    setTimeout(() => c.style.transform = 'translate(-50%,-50%) scale(1)', 180);
                }
            };
        }"""
    )


class FrameRecorder:
    def __init__(self, page, frame_dir: Path, fps: int = 12):
        self.page = page
        self.frame_dir = frame_dir
        self.frame_dir.mkdir(parents=True, exist_ok=True)
        self.fps = fps
        self.idx = 0

    def snap(self, repeat: int = 1):
        first_path = self.frame_dir / f"frame_{self.idx:05d}.png"
        self.page.screenshot(path=str(first_path), type="png")
        self.idx += 1
        for _ in range(repeat - 1):
            dup_path = self.frame_dir / f"frame_{self.idx:05d}.png"
            shutil.copyfile(first_path, dup_path)
            self.idx += 1

    def hold(self, seconds: float):
        count = max(1, int(round(seconds * self.fps)))
        # Re-snap periodically so CSS animations (waveform, pulse) animate smoothly
        step_interval = 0.25
        elapsed = 0.0
        while elapsed < seconds:
            self.snap(max(1, int(round(min(step_interval, seconds - elapsed) * self.fps))))
            time.sleep(min(step_interval, max(0.01, seconds - elapsed)))
            elapsed += step_interval

    def smooth_click(self, selector: str, pause_after: float = 0.8):
        loc = self.page.locator(selector).first
        loc.scroll_into_view_if_needed()
        box = loc.bounding_box()
        if box:
            cx = box["x"] + box["width"] / 2
            cy = box["y"] + box["height"] / 2
            self.page.evaluate(f"window.__moveDemoCursor && window.__moveDemoCursor({cx:.1f}, {cy:.1f}, false)")
            self.hold(0.35)
            self.page.evaluate(f"window.__moveDemoCursor && window.__moveDemoCursor({cx:.1f}, {cy:.1f}, true)")
            self.snap(2)
        loc.click()
        self.hold(pause_after)


def record_scene_browser(scene_idx: int, target_dur: float) -> Path:
    frame_dir = WORK_DIR / f"frames_{scene_idx}"
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME_PATH, headless=True)
        context = browser.new_context(viewport={"width": 1920, "height": 1080})
        page = context.new_page()
        page.goto(BASE_URL, wait_until="networkidle")
        inject_cursor_helper(page)
        rec = FrameRecorder(page, frame_dir, fps=12)
        rec.hold(1.0)

        if scene_idx == 0:
            # Scene 1: Dashboard overview + quick prompt + Live Voice Console
            rec.hold(2.5)
            rec.smooth_click("#nav-voice", 1.2)
            rec.smooth_click("button[onclick='sendTestVoice()']", 4.0)
            rec.smooth_click("#nav-dashboard", 2.5)

        elif scene_idx == 1:
            # Scene 2: Incident RCA Triage
            rec.smooth_click("#nav-incident", 1.2)
            rec.smooth_click("button[onclick='triggerIncidentAnalysis()']", 1.5)
            for _ in range(30):
                rec.snap(3)
                txt = page.locator("#incidentRcaOutput").inner_text()
                if "Run triage above" not in txt and "Running" not in txt and len(txt.strip()) > 40:
                    break
                time.sleep(0.4)
            rec.hold(5.0)

        elif scene_idx == 2:
            # Scene 3: RBAC SQL ACL isolation + Knowledge RAG Search
            rec.smooth_click("#nav-search", 1.5)
            loc = page.locator("#roleSelect")
            box = loc.bounding_box()
            if box:
                page.evaluate(f"window.__moveDemoCursor({box['x']+box['width']/2:.1f}, {box['y']+box['height']/2:.1f}, true)")
                rec.snap(3)
            loc.select_option("VIEWER")
            rec.hold(3.0)
            loc.select_option("SRE_APPROVER")
            rec.hold(1.8)
            page.fill("#searchInput", "rds connection saturation")
            rec.smooth_click("button[onclick='runKnowledgeSearch()']", 3.5)

        elif scene_idx == 3:
            # Scene 4: Trigger triage (silent wait) if needed, then Approve + MFA & show Audit Trail
            page.evaluate("switchTab('incident'); triggerIncidentAnalysis();")
            for _ in range(30):
                txt = page.locator("#incidentRcaOutput").inner_text()
                if "Run triage above" not in txt and "Running" not in txt and len(txt.strip()) > 40:
                    break
                time.sleep(0.4)
            rec.smooth_click("#nav-approval", 2.5)
            approve_btn = page.locator("button:has-text('Approve + MFA')").first
            if approve_btn.count() > 0:
                box = approve_btn.bounding_box()
                if box:
                    page.evaluate(f"window.__moveDemoCursor({box['x']+box['width']/2:.1f}, {box['y']+box['height']/2:.1f}, true)")
                    rec.snap(3)
                approve_btn.click()
                rec.hold(2.8)
            rec.smooth_click("#nav-dashboard", 3.5)

        context.close()
        browser.close()

    # Encode PNG sequence to raw lossless/high-quality mp4 at 12fps
    raw_mp4 = WORK_DIR / f"raw_{scene_idx}.mp4"
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-framerate",
            "12",
            "-i",
            str(frame_dir / "frame_%05d.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            str(raw_mp4),
        ],
        check=True,
        capture_output=True,
    )
    return raw_mp4


def make_caption_overlay(title: str, caption: str, png_out: Path):
    img = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Top-center floating scene badge (clear of left title and right OIDC/mode controls)
    draw.rounded_rectangle([(680, 12), (1240, 52)], radius=10, fill=(15, 23, 42, 235), outline=(59, 130, 246, 220), width=2)
    draw.text((700, 21), title, font=get_font(20, True), fill=(147, 197, 253, 255))
    # Bottom lower-third subtitle bar (clear of 256px left sidebar)
    draw.rounded_rectangle([(280, 992), (1880, 1062)], radius=14, fill=(11, 15, 25, 238), outline=(51, 65, 85, 220), width=2)
    draw.text((312, 1012), caption, font=get_font(26, False), fill=(248, 250, 252, 255))
    img.save(png_out)


def compose_scene(webm_path: Path, wav_path: Path, audio_dur: float, title: str, caption: str, out_mp4: Path):
    raw_dur = probe_duration(webm_path)
    target_dur = audio_dur + 0.6
    # Fit raw_dur cleanly to target_dur (speed slightly if longer, pad last frame if shorter)
    if raw_dur > target_dur:
        pts_scale = target_dur / max(raw_dur, 0.1)
        vf_base = f"setpts={pts_scale:.4f}*PTS"
    else:
        pad = target_dur - raw_dur
        vf_base = f"tpad=stop_mode=clone:stop_duration={pad:.2f}"

    overlay_png = out_mp4.with_suffix(".overlay.png")
    make_caption_overlay(title, caption, overlay_png)

    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-i",
            str(webm_path),
            "-i",
            str(overlay_png),
            "-i",
            str(wav_path),
            "-filter_complex",
            f"[0:v]{vf_base},scale=1920:1080,fps=30[v0];[v0][1:v]overlay=0:0:format=auto[vout]",
            "-map",
            "[vout]",
            "-map",
            "2:a",
            "-t",
            f"{target_dur:.2f}",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(out_mp4),
        ],
        check=True,
        capture_output=True,
    )


def main():
    if WORK_DIR.exists():
        shutil.rmtree(WORK_DIR)
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    audio_info = generate_audio_clips()

    parts = []
    intro_mp4 = WORK_DIR / "00_intro.mp4"
    print("[2/4] Rendering title card...")
    make_card_video(
        intro_mp4,
        "InfraMind AI",
        "Voice-Powered Enterprise Knowledge & Decision Agent",
        "Team InfraMind  |  Vikas Upadhyay  |  http://127.0.0.1:3980",
        duration=3.0,
    )
    parts.append(intro_mp4)

    print("[3/4] Recording live Chrome UI scenes & compositing voiceover...")
    for idx, sc in enumerate(SCENES):
        wav_path, dur = audio_info[idx]
        print(f"  Recording {sc['id']} (audio {dur:.2f}s)...")
        webm_path = record_scene_browser(idx, dur)
        scene_mp4 = WORK_DIR / f"{idx+1:02d}_{sc['id']}.mp4"
        compose_scene(webm_path, wav_path, dur, sc["title"], sc["caption"], scene_mp4)
        parts.append(scene_mp4)

    outro_mp4 = WORK_DIR / "99_outro.mp4"
    make_card_video(
        outro_mp4,
        "InfraMind AI",
        "Zero-Trust RAG  ·  Gemini Live + 4 Neon  ·  2-Phase MFA Gatekeeper",
        "Built for Google Gemini Hackathon  |  Thank You!",
        duration=3.0,
    )
    parts.append(outro_mp4)

    print("[4/4] Concatenating final 1080p MP4...")
    concat_txt = WORK_DIR / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in parts), encoding="utf-8")
    subprocess.run(
        [
            FFMPEG,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_txt),
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            str(FINAL_MP4),
        ],
        check=True,
        capture_output=True,
    )

    total_dur = probe_duration(FINAL_MP4)
    size_mb = FINAL_MP4.stat().st_size / (1024 * 1024)
    print(f"DONE: {FINAL_MP4} ({total_dur:.2f}s, {size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
