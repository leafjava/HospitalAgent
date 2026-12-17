# -*- coding: utf-8 -*-
"""
使用 Playwright 驱动本地真实 Chrome，录制 1280x720 动态实机操作视频（带可见平滑鼠标指针与点击涟漪），
并记录每个关键交互节点的精确时间戳 marks.json，供后期精准加速等待段、叠加特效与配音合成。
"""

from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any, Dict

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parents[2]
REC_DIR = ROOT / "assets" / "generated" / "_live_recordings"
REC_DIR.mkdir(parents=True, exist_ok=True)
BASE_URL = "http://127.0.0.1:8095/patient_ui"

CURSOR_JS = """
(() => {
  if (document.getElementById('__demo_cursor')) return;
  const cur = document.createElement('div');
  cur.id = '__demo_cursor';
  cur.innerHTML = `<svg width="26" height="32" viewBox="0 0 26 32" fill="none" xmlns="http://www.w3.org/2000/svg">
    <path d="M3 2L3 26L9.5 19.8L14.2 29.5L18.2 27.6L13.5 18L22.5 18L3 2Z" fill="#ffffff" stroke="#0f172a" stroke-width="2" stroke-linejoin="round"/>
  </svg>`;
  Object.assign(cur.style, {
    position: 'fixed', left: '640px', top: '360px', zIndex: '999999',
    pointerEvents: 'none', transform: 'translate(-3px, -2px)',
    transition: 'left 0.08s linear, top 0.08s linear',
    filter: 'drop-shadow(0 3px 6px rgba(0,0,0,0.45))'
  });
  document.documentElement.appendChild(cur);

  window.__moveDemoCursor = (x, y) => {
    cur.style.left = x + 'px';
    cur.style.top = y + 'px';
  };
  window.__clickDemoRipple = (x, y) => {
    const r = document.createElement('div');
    Object.assign(r.style, {
      position: 'fixed', left: (x - 18) + 'px', top: (y - 18) + 'px',
      width: '36px', height: '36px', borderRadius: '50%',
      border: '2.5px solid #22d3ee', background: 'rgba(34,211,238,0.18)',
      zIndex: '999998', pointerEvents: 'none',
      transform: 'scale(0.3)', opacity: '1',
      transition: 'transform 0.42s cubic-bezier(.16,1,.3,1), opacity 0.42s ease-out'
    });
    document.documentElement.appendChild(r);
    requestAnimationFrame(() => {
      r.style.transform = 'scale(1.85)';
      r.style.opacity = '0';
    });
    setTimeout(() => r.remove(), 460);
  };
})();
"""


def inject_cursor(page: Page) -> None:
    page.evaluate(CURSOR_JS)


def glide_and_click(page: Page, locator_str: str, steps: int = 14) -> None:
    loc = page.locator(locator_str).first
    loc.scroll_into_view_if_needed()
    time.sleep(0.15)
    box = loc.bounding_box()
    if not box:
        loc.click()
        return
    tx = box["x"] + box["width"] * 0.5
    ty = box["y"] + box["height"] * 0.5
    # 读取当前光标位置做平滑滑动
    cur = page.evaluate("""() => {
      const c = document.getElementById('__demo_cursor');
      if (!c) return {x: 640, y: 360};
      return {x: parseFloat(c.style.left) || 640, y: parseFloat(c.style.top) || 360};
    }""")
    sx, sy = cur["x"], cur["y"]
    for i in range(1, steps + 1):
        u = i / float(steps)
        e = 3 * u * u - 2 * u * u * u
        nx, ny = sx + (tx - sx) * e, sy + (ty - sy) * e
        page.evaluate("([x, y]) => window.__moveDemoCursor && window.__moveDemoCursor(x, y)", [nx, ny])
        time.sleep(0.025)
    page.evaluate("([x, y]) => window.__clickDemoRipple && window.__clickDemoRipple(x, y)", [tx, ty])
    time.sleep(0.08)
    loc.click()


def smooth_scroll_to(page: Page, target_y: int, duration: float = 1.1) -> None:
    start_y = page.evaluate("() => window.scrollY")
    steps = max(12, int(duration * 30))
    for i in range(1, steps + 1):
        u = i / float(steps)
        e = 3 * u * u - 2 * u * u * u
        y = int(start_y + (target_y - start_y) * e)
        page.evaluate(f"window.scrollTo(0, {y})")
        time.sleep(duration / steps)


def record_triage_clip(browser) -> Dict[str, Any]:
    print("[REC 1/3] 录制 triage.html 动态软硬联动分诊...", flush=True)
    ctx = browser.new_context(
        viewport={"width": 1280, "height": 720},
        record_video_dir=str(REC_DIR),
        record_video_size={"width": 1280, "height": 720},
    )
    page = ctx.new_page()
    t0 = time.perf_counter()
    marks: Dict[str, float] = {}

    page.goto(f"{BASE_URL}/triage.html", wait_until="networkidle")
    inject_cursor(page)
    time.sleep(0.5)

    # 通过 PIPL 同意门
    if page.locator("#agreeBtn").is_visible():
        glide_and_click(page, "#agreeBtn")
        time.sleep(0.5)

    marks["start_live"] = round(time.perf_counter() - t0, 2)
    # 点击水凝胶「老人心率飙升＋冷汗」触发实时心电波跳动
    glide_and_click(page, "button:has-text('老人心率飙升')")
    time.sleep(1.2)  # 展示实时跳动的心电波形与 133 bpm！

    # 点击「我父亲72岁，心口窝堵得慌，直冒冷汗」示例并启动联合分诊
    if page.locator("button:has-text('心口窝堵得慌')").count() > 0:
        glide_and_click(page, "button:has-text('心口窝堵得慌')")
        time.sleep(0.5)
    marks["click_assess"] = round(time.perf_counter() - t0, 2)
    glide_and_click(page, "button:has-text('用当前体征一起分诊')")

    # 等待红色极高危横幅 + DeepSeek 回复加载完毕
    for _ in range(45):
        txt = page.locator("#rbWord").inner_text()
        if "极高危" in txt or "EMERGENCY" in txt:
            break
        time.sleep(0.3)
    time.sleep(2.0)  # 等 DeepSeek 护理建议渲染
    marks["result_ready"] = round(time.perf_counter() - t0, 2)
    smooth_scroll_to(page, 0, 0.5)
    time.sleep(1.8)
    smooth_scroll_to(page, 380, 1.4)
    time.sleep(1.5)
    marks["end"] = round(time.perf_counter() - t0, 2)

    vid_path = page.video.path()
    ctx.close()
    dst = REC_DIR / "clip_triage.webm"
    shutil.move(vid_path, dst)
    print(f"  -> saved {dst.name} ({marks['end']}s)", flush=True)
    return {"video": str(dst), "marks": marks}


def record_wellness_clip(browser) -> Dict[str, Any]:
    print("[REC 2/3] 录制 wellness.html 动态康养问答 + 0.06ms 急症熔断...", flush=True)
    ctx = browser.new_context(
        viewport={"width": 1280, "height": 720},
        record_video_dir=str(REC_DIR),
        record_video_size={"width": 1280, "height": 720},
    )
    page = ctx.new_page()
    t0 = time.perf_counter()
    marks: Dict[str, float] = {}

    page.goto(f"{BASE_URL}/wellness.html", wait_until="networkidle")
    inject_cursor(page)
    smooth_scroll_to(page, 210, 0.7)
    marks["start_live"] = round(time.perf_counter() - t0, 2)

    # 1. 点击养生茶问答
    glide_and_click(page, "button:has-text('老人冬天适合喝哪些衢州养生茶')")
    marks["wait_tea_start"] = round(time.perf_counter() - t0, 2)
    for _ in range(45):
        if page.locator("#qaStream .rec-card").count() >= 1:
            break
        time.sleep(0.3)
    marks["tea_ready"] = round(time.perf_counter() - t0, 2)
    time.sleep(2.4)

    # 2. 点击红色熔断测试按钮，录下真实熔断印章砸出！
    marks["click_fuse"] = round(time.perf_counter() - t0, 2)
    glide_and_click(page, "button:has-text('熔断测试')")
    time.sleep(1.0)
    page.evaluate("() => { const s = document.getElementById('qaStream'); if (s) s.scrollTop = s.scrollHeight; }")
    time.sleep(2.4)
    marks["end"] = round(time.perf_counter() - t0, 2)

    vid_path = page.video.path()
    ctx.close()
    dst = REC_DIR / "clip_wellness.webm"
    shutil.move(vid_path, dst)
    print(f"  -> saved {dst.name} ({marks['end']}s)", flush=True)
    return {"video": str(dst), "marks": marks}


def record_clinical_clip(browser) -> Dict[str, Any]:
    print("[REC 3/3] 录制 clinical.html 完整 8-Agent 实时打字、接力、Safety 驳回/通过与审计回放...", flush=True)
    ctx = browser.new_context(
        viewport={"width": 1280, "height": 720},
        record_video_dir=str(REC_DIR),
        record_video_size={"width": 1280, "height": 720},
    )
    page = ctx.new_page()
    t0 = time.perf_counter()
    marks: Dict[str, float] = {}

    page.goto(f"{BASE_URL}/clinical.html", wait_until="networkidle")
    inject_cursor(page)
    time.sleep(0.8)
    marks["start_intake"] = round(time.perf_counter() - t0, 2)

    # 1. 悬停浏览 3 个预设病例（高危胸痛 56岁男 / 银发跌倒 74岁女 / 婴幼高热 4岁男童）
    for txt in ["婴幼高热", "银发跌倒", "高危胸痛"]:
        loc = page.locator(f"#presetList button:has-text('{txt}')").first
        if loc.count() > 0:
            box = loc.bounding_box()
            if box:
                page.evaluate("([x, y]) => window.__moveDemoCursor(x, y)", [box["x"] + 90, box["y"] + 16])
                time.sleep(0.45)

    # 清空主诉并真实逐字打字（完全复刻医晓.mp4 的真实输入质感！）
    glide_and_click(page, "#inChief")
    page.locator("#inChief").fill("")
    page.locator("#inChief").type("胸口疼并伴有呼吸困难，持续半小时", delay=55)
    time.sleep(0.4)

    # 点击「创建病例，启动八个智能体」
    marks["click_start_8agent"] = round(time.perf_counter() - t0, 2)
    glide_and_click(page, "#btnStart")

    # 等待 ① 分诊完成 & 第 1 轮问诊出现
    marks["wait_r1_start"] = round(time.perf_counter() - t0, 2)
    page.wait_for_selector("[data-q-id='r1_q1']", timeout=45000)
    time.sleep(0.8)
    marks["r1_ready"] = round(time.perf_counter() - t0, 2)

    # 2. 第 1 轮追问：真实逐字打第一条回答，再一键补齐后两条并提交
    glide_and_click(page, "[data-q-id='r1_q1']")
    page.locator("[data-q-id='r1_q1']").type("压榨样，像石头压着，往左肩左臂串，伴大汗恶心气短。", delay=32)
    time.sleep(0.35)
    glide_and_click(page, "button:has-text('填入演示回答')")
    time.sleep(0.4)
    marks["click_r1_submit"] = round(time.perf_counter() - t0, 2)
    glide_and_click(page, "button:has-text('提交本轮回答')")

    # 等待第 2 轮问诊出现
    page.wait_for_selector("[data-q-id='r2_q1']", timeout=45000)
    time.sleep(0.6)
    marks["r2_ready"] = round(time.perf_counter() - t0, 2)

    # 第 2 轮追问：逐字打第一条再补齐提交
    glide_and_click(page, "[data-q-id='r2_q1']")
    page.locator("[data-q-id='r2_q1']").type("还持续着，半小时前爬楼梯时突然疼，一直没缓解。", delay=30)
    time.sleep(0.3)
    glide_and_click(page, "button:has-text('填入演示回答')")
    time.sleep(0.35)
    marks["click_r2_submit"] = round(time.perf_counter() - t0, 2)
    glide_and_click(page, "button:has-text('提交本轮回答')")

    # 3. 等待 ③ 鉴别 + ④ 检查规划（837 目录守门过滤）出现
    page.wait_for_selector("[data-exam-name]", timeout=55000)
    time.sleep(0.8)
    marks["exam_ready"] = round(time.perf_counter() - t0, 2)

    # 滚动对准 ④ 检查规划与目录外过滤日志
    first_exam = page.locator("[data-exam-name]").first
    first_exam.scroll_into_view_if_needed()
    time.sleep(0.9)
    glide_and_click(page, "[data-exam-name]")
    first_exam.type("左室前壁节段性运动减弱，LVEF 52%", delay=35)
    time.sleep(0.35)
    glide_and_click(page, "button:has-text('填入演示结果')")
    time.sleep(0.6)
    marks["click_exam_submit"] = round(time.perf_counter() - t0, 2)
    glide_and_click(page, "button:has-text('提交检查结果')")

    # 4. 立刻滚回顶部盯住 ⑤ 双专科 → ⑥ 主治 → ⑦ Safety Gate 实时驳回→通过！
    smooth_scroll_to(page, 0, 0.8)
    marks["watch_relay_start"] = round(time.perf_counter() - t0, 2)

    rejected_seen = False
    for _ in range(240):
        sg_txt = page.locator("#sgBody").inner_text()
        badge_txt = page.locator("#sgBadge").inner_text()
        orch_txt = page.locator("#orchStatusText").inner_text()
        if (not rejected_seen) and ("驳回" in sg_txt or "REJECTED" in badge_txt):
            rejected_seen = True
            marks["safety_rejected_live"] = round(time.perf_counter() - t0, 2)
            print(f"  [LIVE] Safety Gate 第1轮驳回被录屏捕获 @ {marks['safety_rejected_live']}s!", flush=True)
        if "全部完成" in orch_txt or "接力完成" in orch_txt or ("第 2 轮" in badge_txt and "APPROVED" in badge_txt):
            time.sleep(1.4)
            marks["all_8_done"] = round(time.perf_counter() - t0, 2)
            print(f"  [LIVE] 8-Agent 全部完成 + Safety Gate 通过 @ {marks['all_8_done']}s!", flush=True)
            break
        time.sleep(0.35)

    # 在顶部停留展示 8 个「成」印章 + 右侧 Safety Gate 第 1 轮驳回 & 第 2 轮通过全貌
    time.sleep(2.2)

    # 5. 平滑下滚展示 ⑤ 双专科并行会诊卡片
    marks["scroll_dual_spec"] = round(time.perf_counter() - t0, 2)
    spec_loc = page.locator(".spec-grid").first
    if spec_loc.count() > 0:
        box = spec_loc.bounding_box()
        if box:
            target_y = max(0, int(page.evaluate("() => window.scrollY") + box["y"] - 140))
            smooth_scroll_to(page, target_y, 1.3)
    time.sleep(2.5)

    # 6. 平滑下滚展示 ⑧ 完整可验收临床协作报告
    marks["scroll_report"] = round(time.perf_counter() - t0, 2)
    rpt_loc = page.locator(".report-list").first
    if rpt_loc.count() > 0:
        box = rpt_loc.bounding_box()
        if box:
            target_y = max(0, int(page.evaluate("() => window.scrollY") + box["y"] - 180))
            smooth_scroll_to(page, target_y, 1.4)
    time.sleep(2.2)

    # 7. 滚到最底部审计时间线，并真正点击「逐步回放」录下 SSE 事件逐条刷出！
    marks["scroll_audit"] = round(time.perf_counter() - t0, 2)
    max_y = page.evaluate("() => document.body.scrollHeight")
    smooth_scroll_to(page, max_y, 1.2)
    time.sleep(0.5)
    glide_and_click(page, "#btnReplay")
    marks["audit_replay_start"] = round(time.perf_counter() - t0, 2)
    time.sleep(5.5)  # 录下 SSE 审计事件逐条动态回放！
    marks["end"] = round(time.perf_counter() - t0, 2)

    vid_path = page.video.path()
    ctx.close()
    dst = REC_DIR / "clip_clinical.webm"
    shutil.move(vid_path, dst)
    print(f"  -> saved {dst.name} ({marks['end']}s)", flush=True)
    return {"video": str(dst), "marks": marks}


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        meta = {
            "triage": record_triage_clip(browser),
            "wellness": record_wellness_clip(browser),
            "clinical": record_clinical_clip(browser),
        }
        browser.close()
    out_json = REC_DIR / "marks.json"
    out_json.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ALL 3 LIVE RECORDINGS COMPLETED ->", out_json, flush=True)


if __name__ == "__main__":
    main()
