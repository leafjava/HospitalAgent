# -*- coding: utf-8 -*-
"""
《南孔医晓 YiXiao》原生 1920x1080 @ 30fps 丝滑无卡顿实机录屏器（CDP Screencast 版）
==================================================================================
彻底根治 Playwright 默认 record_video 的四大卡顿源：
1. 放弃 25fps 低码率 VP9 WebM，改用 Chromium CDP Page.startScreencast（实测 80+ fps 采帧），
   按墙钟精确映射到锁定 30.000 fps CFR 的 1920x1080 H.264（CRF 15），零 25->30 抽帧卡顿；
2. 视口采用 1280x720 + device_scale_factor=1.5 => 原生 1920x1080 Retina 锐利大字，投屏清晰；
3. 光标移动与页面滚动 100% 下沉至浏览器内部 requestAnimationFrame（60fps 三次贝塞尔曲线与缓动），
   彻底消灭 Python-CDP 往返导致的步进抖动；
4. 精确打点 marks_1080p.json，严格区分「真实交互/动画段（1.0x 原速）」与「大模型等待段（后期平滑加速）」。
"""

from __future__ import annotations

import base64
import json
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import imageio_ffmpeg
from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
REC_DIR = ROOT / "assets" / "generated" / "_live_recordings_1080p"
REC_DIR.mkdir(parents=True, exist_ok=True)
BASE_URL = "http://127.0.0.1:8096/patient_ui"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FPS = 30

# 注入浏览器原生 60fps 光标、点击涟漪、丝滑滚动与微心跳画布（保证 Chromium 合成器持续满帧吐帧）
SMOOTH_HELPER_JS = """
(() => {
  if (window.__yxDemoReady) return;
  window.__yxDemoReady = true;

  // 1. 极微弱 2x2 心跳像素画布，确保静态停留瞬间 Chromium 仍稳定维持 30+ fps 合成
  const hb = document.createElement('canvas');
  hb.width = 2; hb.height = 2;
  Object.assign(hb.style, {
    position: 'fixed', left: '0px', top: '0px', width: '2px', height: '2px',
    opacity: '0.02', pointerEvents: 'none', zIndex: '999990'
  });
  document.documentElement.appendChild(hb);
  const hctx = hb.getContext('2d');
  let hbt = 0;
  function tickHb() {
    hbt = (hbt + 1) & 255;
    if (hctx) {
      hctx.fillStyle = `rgb(${hbt},${(hbt * 3) & 255},128)`;
      hctx.fillRect(0, 0, 2, 2);
    }
    requestAnimationFrame(tickHb);
  }
  requestAnimationFrame(tickHb);

  // 2. 高清矢量指针（无 CSS transition 拖拽延迟，纯 rAF 60fps 驱动）
  const cur = document.createElement('div');
  cur.id = '__demo_cursor';
  cur.innerHTML = `<svg width="26" height="32" viewBox="0 0 26 32" fill="none" xmlns="http://www.w3.org/2000/svg">
    <path d="M3 2L3 26L9.4 19.8L14.1 29.4L18.1 27.5L13.4 18L22.2 18L3 2Z" fill="#ffffff" stroke="#1c1917" stroke-width="2.2" stroke-linejoin="round"/>
  </svg>`;
  Object.assign(cur.style, {
    position: 'fixed', left: '0px', top: '0px', zIndex: '999999',
    pointerEvents: 'none', willChange: 'transform',
    transform: 'translate3d(640px, 360px, 0)',
    filter: 'drop-shadow(0 3px 6px rgba(0,0,0,0.42))'
  });
  document.documentElement.appendChild(cur);
  window.__curX = 640;
  window.__curY = 360;

  window.__glideCursor = (tx, ty, durationMs = 420) => new Promise(resolve => {
    const sx = window.__curX, sy = window.__curY;
    const dx = tx - sx, dy = ty - sy;
    const dist = Math.hypot(dx, dy);
    if (dist < 2) {
      window.__curX = tx; window.__curY = ty;
      cur.style.transform = `translate3d(${tx - 3}px, ${ty - 2}px, 0)`;
      resolve();
      return;
    }
    // 轻微弧线控制点，呈现自然人手轨迹
    const mx = (sx + tx) * 0.5 + (dy * 0.08);
    const my = (sy + ty) * 0.5 - (dx * 0.06);
    const dur = Math.max(180, Math.min(620, durationMs));
    const t0 = performance.now();
    function step(now) {
      const p = Math.min(1, (now - t0) / dur);
      // quintic easeInOut
      const e = p < 0.5 ? 16 * p * p * p * p * p : 1 - Math.pow(-2 * p + 2, 5) / 2;
      const omt = 1 - e;
      const x = omt * omt * sx + 2 * omt * e * mx + e * e * tx;
      const y = omt * omt * sy + 2 * omt * e * my + e * e * ty;
      window.__curX = x; window.__curY = y;
      cur.style.transform = `translate3d(${x - 3}px, ${y - 2}px, 0)`;
      if (p < 1) requestAnimationFrame(step);
      else resolve();
    }
    requestAnimationFrame(step);
  });

  window.__clickPulse = (x, y) => {
    cur.style.transform = `translate3d(${x - 3}px, ${y - 2}px, 0) scale(0.86)`;
    setTimeout(() => {
      cur.style.transform = `translate3d(${x - 3}px, ${y - 2}px, 0) scale(1)`;
    }, 110);
    const r = document.createElement('div');
    Object.assign(r.style, {
      position: 'fixed', left: (x - 18) + 'px', top: (y - 18) + 'px',
      width: '36px', height: '36px', borderRadius: '50%',
      border: '2.5px solid #b83b28', background: 'rgba(184, 59, 40, 0.16)',
      zIndex: '999998', pointerEvents: 'none',
      transform: 'scale(0.32)', opacity: '1',
      transition: 'transform 0.42s cubic-bezier(.16,1,.3,1), opacity 0.42s ease-out'
    });
    document.documentElement.appendChild(r);
    requestAnimationFrame(() => {
      r.style.transform = 'scale(1.9)';
      r.style.opacity = '0';
    });
    setTimeout(() => r.remove(), 460);
  };

  window.__smoothScrollY = (targetY, durationMs = 780) => new Promise(resolve => {
    const startY = window.scrollY || document.documentElement.scrollTop || 0;
    const maxY = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
    const dstY = Math.max(0, Math.min(maxY, targetY));
    if (Math.abs(dstY - startY) < 2) { resolve(); return; }
    const t0 = performance.now();
    const dur = Math.max(200, durationMs);
    function step(now) {
      const p = Math.min(1, (now - t0) / dur);
      const e = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
      window.scrollTo(0, startY + (dstY - startY) * e);
      if (p < 1) requestAnimationFrame(step);
      else resolve();
    }
    requestAnimationFrame(step);
  });

  window.__smoothScrollEl = (selector, targetTop, durationMs = 700) => new Promise(resolve => {
    const el = document.querySelector(selector);
    if (!el) { resolve(); return; }
    const startTop = el.scrollTop;
    const maxTop = Math.max(0, el.scrollHeight - el.clientHeight);
    const dstTop = Math.max(0, Math.min(maxTop, targetTop));
    if (Math.abs(dstTop - startTop) < 2) { resolve(); return; }
    const t0 = performance.now();
    const dur = Math.max(180, durationMs);
    function step(now) {
      const p = Math.min(1, (now - t0) / dur);
      const e = p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;
      el.scrollTop = startTop + (dstTop - startTop) * e;
      if (p < 1) requestAnimationFrame(step);
      else resolve();
    }
    requestAnimationFrame(step);
  });
})();
"""


class CDPSilkyRecorder:
    """基于 CDP Page.startScreencast 的 1920x1080 @ 30fps CFR 录屏器。"""

    def __init__(self, ctx: BrowserContext, page: Page, fps: int = FPS) -> None:
        self.ctx = ctx
        self.page = page
        self.fps = fps
        self.cdp = ctx.new_cdp_session(page)
        self.t0: float = 0.0
        self.running = False
        self.slots: Dict[int, bytes] = {}
        self.raw_count = 0
        self.last_slot = -1

    def start(self) -> float:
        self.slots.clear()
        self.raw_count = 0
        self.last_slot = -1
        self.t0 = time.perf_counter()
        self.running = True

        def _on_frame(ev: Dict[str, Any]) -> None:
            if not self.running:
                return
            t_rel = time.perf_counter() - self.t0
            slot = int(t_rel * self.fps)
            jpg = base64.b64decode(ev["data"])
            self.slots[slot] = jpg
            if slot > self.last_slot:
                self.last_slot = slot
            self.raw_count += 1
            try:
                self.cdp.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
            except Exception:
                pass

        self.cdp.on("Page.screencastFrame", _on_frame)
        self.cdp.send(
            "Page.startScreencast",
            {
                "format": "jpeg",
                "quality": 93,
                "maxWidth": 1920,
                "maxHeight": 1080,
                "everyNthFrame": 1,
            },
        )
        return self.t0

    def now(self) -> float:
        return round(time.perf_counter() - self.t0, 3)

    def stop_and_encode(self, out_mp4: Path) -> Dict[str, Any]:
        dur = time.perf_counter() - self.t0
        self.running = False
        try:
            self.cdp.send("Page.stopScreencast")
        except Exception:
            pass
        total_frames = max(1, int(round(dur * self.fps)))
        if not self.slots:
            raise RuntimeError("CDP screencast 未采集到任何画面帧！")

        first_key = min(self.slots.keys())
        cur_jpg = self.slots[first_key]

        cmd = [
            FFMPEG, "-y",
            "-f", "image2pipe",
            "-vcodec", "mjpeg",
            "-framerate", str(self.fps),
            "-i", "-",
            "-vf", "scale=1920:1080:flags=lanczos",
            "-c:v", "libx264",
            "-preset", "fast",
            "-crf", "15",
            "-g", "15",
            "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(out_mp4),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert proc.stdin is not None
        for idx in range(total_frames):
            if idx in self.slots:
                cur_jpg = self.slots[idx]
            proc.stdin.write(cur_jpg)
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg 编码失败 (code={ret}): {out_mp4}")

        real_fps = self.raw_count / max(0.1, dur)
        unique_slots = len(self.slots)
        self.slots.clear()
        return {
            "duration": round(dur, 3),
            "frames": total_frames,
            "captured_raw": self.raw_count,
            "unique_30fps_slots": unique_slots,
            "capture_fps": round(real_fps, 1),
        }


def inject_helpers(page: Page) -> None:
    page.evaluate(SMOOTH_HELPER_JS)
    page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")


def smooth_scroll_y(page: Page, target_y: int, duration_ms: int = 750) -> None:
    page.evaluate("([y, d]) => window.__smoothScrollY(y, d)", [int(target_y), int(duration_ms)])


def smooth_scroll_el(page: Page, selector: str, target_top: int, duration_ms: int = 650) -> None:
    page.evaluate("([s, t, d]) => window.__smoothScrollEl(s, t, d)", [selector, int(target_top), int(duration_ms)])


def glide_and_click(page: Page, selector: str, duration_ms: int = 380, pause_after: float = 0.08) -> None:
    loc = page.locator(selector).first
    loc.scroll_into_view_if_needed()
    page.wait_for_timeout(80)
    box = loc.bounding_box()
    if not box:
        loc.click()
        return
    tx = box["x"] + box["width"] * 0.5
    ty = box["y"] + box["height"] * 0.5
    page.evaluate("([x, y, d]) => window.__glideCursor(x, y, d)", [tx, ty, duration_ms])
    page.evaluate("([x, y]) => window.__clickPulse(x, y)", [tx, ty])
    page.wait_for_timeout(65)
    loc.click()
    if pause_after > 0:
        page.wait_for_timeout(int(pause_after * 1000))


def wait_poll(page: Page, pred, timeout_s: float = 55.0, interval_ms: int = 120) -> bool:
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        if pred():
            return True
        page.wait_for_timeout(interval_ms)
    return False


# ---------------------------------------------------------------------------
# 1. 录制主角：clinical.html 8-Agent 完整实机接力 + Safety Gate 真驳回/真通过 + 审计回放
# ---------------------------------------------------------------------------
def record_clinical(browser: Browser) -> Dict[str, Any]:
    print("[REC 1/3] 录制 clinical.html（1920x1080 @ 30fps，含真驳回→真通过双印章 + 审计回放）...", flush=True)
    ctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5)
    page = ctx.new_page()
    page.goto(f"{BASE_URL}/clinical.html", wait_until="networkidle")
    inject_helpers(page)
    page.wait_for_timeout(450)

    rec = CDPSilkyRecorder(ctx, page)
    rec.start()
    marks: Dict[str, float] = {}

    marks["intake_start"] = rec.now()
    page.wait_for_timeout(350)

    # 丝滑划过 3 个预设病例并选中「高危胸痛」
    for txt in ["婴幼高热", "银发跌倒", "高危胸痛"]:
        loc = page.locator(f"#presetList button:has-text('{txt}')").first
        if loc.count() > 0:
            box = loc.bounding_box()
            if box:
                page.evaluate("([x, y, d]) => window.__glideCursor(x, y, d)", [box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5, 280])
                page.wait_for_timeout(160)
    glide_and_click(page, "#presetList button:has-text('高危胸痛')", duration_ms=220, pause_after=0.2)

    # 清空主诉并真实流畅逐字打字
    glide_and_click(page, "#inChief", duration_ms=300, pause_after=0.05)
    page.locator("#inChief").fill("")
    page.locator("#inChief").type("胸口疼并伴有呼吸困难，持续半小时", delay=40)
    page.wait_for_timeout(250)

    # 点击启动八智能体
    marks["click_start"] = rec.now()
    glide_and_click(page, "#btnStart", duration_ms=340, pause_after=0.05)

    # 等待 ① 分诊完成 & ② 问诊第 1 轮出现
    marks["wait_r1_start"] = rec.now()
    page.wait_for_selector("[data-q-id='r1_q1']", timeout=50000)
    page.wait_for_timeout(350)
    marks["r1_ready"] = rec.now()

    # 停留展示 ① 分诊结果与第 1 轮 3 个信息差问题，再流畅填答提交
    page.wait_for_timeout(900)
    glide_and_click(page, "[data-q-id='r1_q1']", duration_ms=360, pause_after=0.05)
    page.locator("[data-q-id='r1_q1']").type("压榨样，像石头压着，往左肩左臂串，伴大汗恶心。", delay=24)
    page.wait_for_timeout(220)
    glide_and_click(page, "button:has-text('填入演示回答')", duration_ms=320, pause_after=0.35)
    marks["r1_submit"] = rec.now()
    glide_and_click(page, "button:has-text('提交本轮回答')", duration_ms=280, pause_after=0.05)

    # 等待第 2 轮问诊
    marks["wait_r2_start"] = rec.now()
    page.wait_for_selector("[data-q-id='r2_q1']", timeout=50000)
    page.wait_for_timeout(350)
    marks["r2_ready"] = rec.now()

    # 第 2 轮简短停留 -> 一键填入演示回答 -> 提交
    page.wait_for_timeout(700)
    glide_and_click(page, "button:has-text('填入演示回答')", duration_ms=340, pause_after=0.4)
    marks["r2_submit"] = rec.now()
    glide_and_click(page, "button:has-text('提交本轮回答')", duration_ms=260, pause_after=0.05)

    # 等待 ③ 鉴别 (584 疾病) + ④ 检查规划 (837 标准目录过滤)
    marks["wait_exam_start"] = rec.now()
    page.wait_for_selector("[data-exam-name]", timeout=60000)
    page.wait_for_timeout(450)
    marks["exam_ready"] = rec.now()

    # 平滑下滚完整展示「③ 584 疾病鉴别」和「④ 837 目录守门过滤 + 人工录入」
    diff_el = page.locator("[data-sec='differential']").first
    if diff_el.count() > 0:
        box = diff_el.bounding_box()
        if box:
            cur_y = page.evaluate("() => window.scrollY")
            smooth_scroll_y(page, int(cur_y + box["y"] - 105), duration_ms=700)
            page.wait_for_timeout(1200)

    exam_el = page.locator("[data-sec='examination']").first
    if exam_el.count() > 0:
        box = exam_el.bounding_box()
        if box:
            cur_y = page.evaluate("() => window.scrollY")
            smooth_scroll_y(page, int(cur_y + box["y"] - 105), duration_ms=750)
            page.wait_for_timeout(1100)

    marks["exam_input_start"] = rec.now()
    glide_and_click(page, "[data-exam-name]", duration_ms=320, pause_after=0.05)
    page.locator("[data-exam-name]").first.type("左室前壁节段性运动减弱，LVEF 52%", delay=26)
    page.wait_for_timeout(200)
    glide_and_click(page, "button:has-text('填入演示结果')", duration_ms=300, pause_after=0.55)
    marks["exam_submit"] = rec.now()
    glide_and_click(page, "button:has-text('提交检查结果')", duration_ms=280, pause_after=0.05)

    # 立刻 60fps 滚回顶部盯住编排器 ⑤⑥⑦⑧ + Safety Gate 大印章！
    smooth_scroll_y(page, 0, duration_ms=650)
    marks["watch_relay_start"] = rec.now()

    rej_captured = False
    app_captured = False
    deadline = time.perf_counter() + 120.0
    while time.perf_counter() < deadline:
        toast_cls = page.locator("#stampToast").get_attribute("class") or ""
        badge_txt = page.locator("#sgBadge").inner_text()
        orch_txt = page.locator("#orchStatusText").inner_text()

        if (not rej_captured) and ("show" in toast_cls and "rej" in toast_cls):
            rej_captured = True
            marks["stamp_reject_start"] = rec.now()
            print(f"  [LIVE] 捕获红色「驳回」大印章 @ {marks['stamp_reject_start']}s!", flush=True)

        if (not app_captured) and ("show" in toast_cls and "app" in toast_cls):
            app_captured = True
            marks["stamp_approve_start"] = rec.now()
            print(f"  [LIVE] 捕获绿色「通过」大印章 @ {marks['stamp_approve_start']}s!", flush=True)

        # 等双印章播完 + 8-Agent 全部完成
        if ("全部完成" in orch_txt or "接力完成" in orch_txt or ("APPROVED" in badge_txt and "第 2 轮" in badge_txt)):
            if app_captured and ("show" not in toast_cls):
                marks["all_done_clear"] = rec.now()
                break
            elif (not rej_captured) and ("APPROVED" in badge_txt) and ("show" not in toast_cls):
                # 万一模型第1轮就直接通过，也安全退出
                marks["all_done_clear"] = rec.now()
                break
        page.wait_for_timeout(80)

    # 顶部停留 1.8s 展示 8 个「成」字印章 + 右侧两轮安全审查记录
    page.wait_for_timeout(1800)

    # ⑤ 双专科并排意见
    marks["scroll_spec_start"] = rec.now()
    spec_loc = page.locator(".spec-grid").first
    if spec_loc.count() > 0:
        box = spec_loc.bounding_box()
        if box:
            cur_y = page.evaluate("() => window.scrollY")
            smooth_scroll_y(page, int(cur_y + box["y"] - 120), duration_ms=900)
    page.wait_for_timeout(2400)

    # ⑧ 可验收临床协作报告
    marks["scroll_report_start"] = rec.now()
    rpt_loc = page.locator("[data-sec='report']").first
    if rpt_loc.count() > 0:
        box = rpt_loc.bounding_box()
        if box:
            cur_y = page.evaluate("() => window.scrollY")
            smooth_scroll_y(page, int(cur_y + box["y"] - 110), duration_ms=950)
    page.wait_for_timeout(2600)

    # 滚至底部「审计时间线」并点击「逐步回放」
    marks["scroll_audit_start"] = rec.now()
    max_y = page.evaluate("() => document.documentElement.scrollHeight")
    smooth_scroll_y(page, int(max_y), duration_ms=900)
    page.wait_for_timeout(450)
    marks["audit_replay_click"] = rec.now()
    glide_and_click(page, "#btnReplay", duration_ms=360, pause_after=0.05)
    # 录下 5.8s 实时 SSE 审计事件逐条动态刷出！
    page.wait_for_timeout(5800)
    marks["end"] = rec.now()

    out_mp4 = REC_DIR / "clip_clinical_1080p.mp4"
    stats = rec.stop_and_encode(out_mp4)
    ctx.close()
    print(f"  -> saved {out_mp4.name}: {stats} | rej={rej_captured} app={app_captured}", flush=True)
    return {"video": str(out_mp4), "marks": marks, "stats": stats, "veto_captured": rej_captured}


# ---------------------------------------------------------------------------
# 2. 录制辅助一：triage.html 软硬联动（张大伯硬扛+贴片132bpm）+ 只升不降（游客磕头高风险→极高危）
# ---------------------------------------------------------------------------
def record_triage(browser: Browser) -> Dict[str, Any]:
    print("[REC 2/3] 录制 triage.html（1920x1080 @ 30fps，水凝胶破硬扛 + 追问只升不降）...", flush=True)
    ctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5)
    page = ctx.new_page()
    page.goto(f"{BASE_URL}/triage.html", wait_until="networkidle")
    inject_helpers(page)
    page.wait_for_timeout(300)

    # 先通过 PIPL 同意门再开始录屏，直入高能画面
    if page.locator("#agreeBtn").is_visible():
        page.locator("#agreeBtn").click()
        page.wait_for_timeout(350)
    # 清空初始主诉，让点击「老人心率飙升＋冷汗」自动填入「今晚觉得有点累，没太大劲」
    page.locator("#complaint").fill("")
    page.wait_for_timeout(200)

    rec = CDPSilkyRecorder(ctx, page)
    rec.start()
    marks: Dict[str, float] = {}

    marks["case1_start"] = rec.now()
    page.wait_for_timeout(400)

    # 点击水凝胶「老人心率飙升＋冷汗」，触发 132bpm 心电波形狂跳 + 冷汗异常 + 自动填入“觉得有点累”
    glide_and_click(page, "button:has-text('老人心率飙升')", duration_ms=400, pause_after=0.05)
    marks["case1_hw_active"] = rec.now()
    page.wait_for_timeout(2600)  # 留足 2.6s 实时跳动的红色 132bpm 心电波形特写！

    # 点击「用当前体征一起分诊」
    marks["case1_assess"] = rec.now()
    glide_and_click(page, "#hwTriggerBtn", duration_ms=340, pause_after=0.05)

    # 等待红色极高危横幅 + DeepSeek 护理建议
    marks["case1_wait_start"] = rec.now()
    wait_poll(page, lambda: "极高危" in page.locator("#rbWord").inner_text(), timeout_s=20.0)
    wait_poll(
        page,
        lambda: page.locator("#chatThread .chat-bubble").count() >= 1 and "正在" not in page.locator("#chatThread").inner_text(),
        timeout_s=25.0,
    )
    page.wait_for_timeout(300)
    marks["case1_ready"] = rec.now()
    smooth_scroll_y(page, 0, duration_ms=420)
    page.wait_for_timeout(1900)

    # 点击「急诊 10 秒病史摘要」展示交接单
    marks["case1_summary"] = rec.now()
    glide_and_click(page, "#summaryBtn", duration_ms=360, pause_after=0.05)
    smooth_scroll_y(page, 210, duration_ms=650)
    page.wait_for_timeout(2000)
    marks["case1_end"] = rec.now()

    # 切到第二例：民宿游客磕头「高风险」→ 补充「头晕想吐」→ 只升不降升级「极高危」！
    page.locator("#restartBtn").click()
    page.wait_for_timeout(300)
    page.locator("button:has-text('平稳基线')").first.click()
    page.locator("#complaint").fill("")
    page.locator("#memChips button:has-text('林女士')").first.click()
    page.wait_for_timeout(300)
    smooth_scroll_y(page, 0, duration_ms=300)

    marks["case2_start"] = rec.now()
    page.wait_for_timeout(550)
    glide_and_click(page, "#nextBtn", duration_ms=360, pause_after=0.25)
    glide_and_click(page, "#assessBtn", duration_ms=360, pause_after=0.05)

    marks["case2_wait_high"] = rec.now()
    wait_poll(page, lambda: "高风险" in page.locator("#rbWord").inner_text(), timeout_s=20.0)
    wait_poll(
        page,
        lambda: page.locator("#chatThread .chat-bubble").count() >= 1 and "正在" not in page.locator("#chatThread").inner_text(),
        timeout_s=25.0,
    )
    page.wait_for_timeout(300)
    marks["case2_high_ready"] = rec.now()
    smooth_scroll_y(page, 0, duration_ms=400)
    page.wait_for_timeout(1900)

    # 下滑到多轮追问框，实时打字「刚才开始有点头晕，还有点想吐」并发送！
    chat_box = page.locator("#chatInput").bounding_box()
    if chat_box:
        cur_y = page.evaluate("() => window.scrollY")
        smooth_scroll_y(page, int(cur_y + chat_box["y"] - 420), duration_ms=700)
    page.wait_for_timeout(400)
    glide_and_click(page, "#chatInput", duration_ms=340, pause_after=0.05)
    page.locator("#chatInput").type("刚才开始有点头晕，还有点想吐", delay=38)
    page.wait_for_timeout(250)
    marks["case2_followup_send"] = rec.now()
    glide_and_click(page, "#chatSendBtn", duration_ms=300, pause_after=0.05)

    marks["case2_wait_escalate"] = rec.now()
    wait_poll(page, lambda: "极高危" in page.locator("#rbWord").inner_text(), timeout_s=25.0)
    page.wait_for_timeout(250)
    marks["case2_escalated"] = rec.now()
    smooth_scroll_y(page, 0, duration_ms=520)
    page.wait_for_timeout(2800)
    marks["end"] = rec.now()

    out_mp4 = REC_DIR / "clip_triage_1080p.mp4"
    stats = rec.stop_and_encode(out_mp4)
    ctx.close()
    print(f"  -> saved {out_mp4.name}: {stats}", flush=True)
    return {"video": str(out_mp4), "marks": marks, "stats": stats}


# ---------------------------------------------------------------------------
# 3. 录制辅助二：wellness.html 三衢康养智能顾问 + 0.06ms 急症跨栏熔断
# ---------------------------------------------------------------------------
def record_wellness(browser: Browser) -> Dict[str, Any]:
    print("[REC 3/3] 录制 wellness.html（1920x1080 @ 30fps，康养茶饮针灸问答 + 红色熔断印章）...", flush=True)
    ctx = browser.new_context(viewport={"width": 1280, "height": 720}, device_scale_factor=1.5)
    page = ctx.new_page()
    page.goto(f"{BASE_URL}/wellness.html", wait_until="networkidle")
    inject_helpers(page)
    page.wait_for_timeout(350)
    smooth_scroll_y(page, 175, duration_ms=400)
    page.wait_for_timeout(250)

    rec = CDPSilkyRecorder(ctx, page)
    rec.start()
    marks: Dict[str, float] = {}

    marks["start_live"] = rec.now()
    page.wait_for_timeout(450)

    # 1. 点击「老人冬天适合喝哪些衢州养生茶？」
    glide_and_click(page, "button:has-text('老人冬天适合喝哪些衢州养生茶')", duration_ms=380, pause_after=0.05)
    marks["wait_tea_start"] = rec.now()
    wait_poll(page, lambda: page.locator("#qaStream .rec-card").count() >= 1, timeout_s=35.0)
    page.wait_for_timeout(350)
    marks["tea_ready"] = rec.now()

    # 丝滑滚动对话流，清晰展示常山胡柚茶/杨继洲医院推荐卡片 + 降压药与胡柚相互作用安全提醒
    max_s = page.evaluate("() => { const s = document.getElementById('qaStream'); return s ? s.scrollHeight : 0; }")
    smooth_scroll_el(page, "#qaStream", int(max_s), duration_ms=950)
    page.wait_for_timeout(2400)

    # 2. 点击右下角红色「熔断测试：胸闷冷汗，喝什么茶？」
    marks["click_fuse"] = rec.now()
    glide_and_click(page, "button:has-text('熔断测试')", duration_ms=400, pause_after=0.05)
    wait_poll(page, lambda: page.locator("#qaStream .fuse-card").count() >= 1, timeout_s=15.0)
    page.wait_for_timeout(250)
    max_s2 = page.evaluate("() => { const s = document.getElementById('qaStream'); return s ? s.scrollHeight : 0; }")
    smooth_scroll_el(page, "#qaStream", int(max_s2), duration_ms=650)
    marks["fuse_shown"] = rec.now()
    page.wait_for_timeout(3200)
    marks["end"] = rec.now()

    out_mp4 = REC_DIR / "clip_wellness_1080p.mp4"
    stats = rec.stop_and_encode(out_mp4)
    ctx.close()
    print(f"  -> saved {out_mp4.name}: {stats}", flush=True)
    return {"video": str(out_mp4), "marks": marks, "stats": stats}


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        meta = {
            "clinical": record_clinical(browser),
            "triage": record_triage(browser),
            "wellness": record_wellness(browser),
        }
        browser.close()
    out_meta = REC_DIR / "marks_1080p.json"
    out_meta.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[ALL 1080p RECORDINGS DONE] -> {out_meta}", flush=True)


if __name__ == "__main__":
    main()
