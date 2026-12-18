# -*- coding: utf-8 -*-
"""
《南孔医晓 YiXiao》两分钟舞台浓缩版 1080p Demo（~01:55，专为“3分钟演讲 + 2分钟视频”打造）
============================================================================================
- 完全独立新增，绝不影响或覆盖任何已有视频与文档！
- 输出文件：《南孔医晓YiXiao_两分钟舞台浓缩版Demo_1080p.mp4》（原生 1920x1080 @ 30fps 丝滑无卡顿）
- 严格遵循用户定制顺序与高能清晰度要求：
  1) 宣纸朱红印章开场（~9s，精简疾速定格）
  2) 【主角 · ~58s】8-Agent 临床推理工作台（流程完整清晰：输入分诊 → 两轮信息差追问 → 584鉴别与837目录过滤/人工录入
     → 实拍红章「驳回」→ 主治修订 → 绿章「通过」→ 报告与底部 SSE 审计时间线「逐步回放」）
  3) 【辅助一 · ~18s】三衢康养学堂（胡柚茶/杨继洲针灸/降压药禁忌问答 → 误问胸闷冷汗毫秒砸出红章「熔断」）
  4) 【辅助二 · ~21s】深夜急救分诊（PVA 自供能水凝胶 133bpm 特写破张大伯硬扛锁死 120 → 民宿游客追问只升不降升级极高危）
  5) 宣纸朱红印章片尾（~9s，网易智企生态 + 水凝胶路线 + 愿做三衢万家灯火身边的深夜安全哨）
"""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import edge_tts
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ultimate_demo_v5 as v5

ROOT = Path(__file__).resolve().parents[2]
REC_DIR = ROOT / "assets" / "generated" / "_live_recordings_1080p"
WORK_DIR = ROOT / "assets" / "generated" / "_video_condensed_2min"
WORK_DIR.mkdir(parents=True, exist_ok=True)

OUT_MP4 = ROOT / "南孔医晓YiXiao_两分钟舞台浓缩版Demo_1080p.mp4"
OUT_MIRROR = Path(r"D:\黑客松素材\网易帝王蟹\E-医晓YiXiao-Leaf\南孔医晓YiXiao_两分钟舞台浓缩版Demo_1080p.mp4")

W, H, FPS = 1920, 1080, 30
VOICE_NAME = "zh-CN-YunxiNeural"
VOICE_RATE = "+18%"  # 舞台紧凑高燃节奏，清晰干练不拖沓


async def _tts_one(text: str, mp3_path: Path) -> None:
    comm = edge_tts.Communicate(text=text, voice=VOICE_NAME, rate=VOICE_RATE)
    await comm.save(str(mp3_path))


def build_condensed_scenes(meta: Dict[str, Any]) -> List[Dict[str, Any]]:
    cm = meta["clinical"]["marks"]
    tm = meta["triage"]["marks"]
    wm = meta["wellness"]["marks"]

    c_vid = Path(meta["clinical"]["video"])
    t_vid = Path(meta["triage"]["video"])
    w_vid = Path(meta["wellness"]["video"])

    c_in0 = cm["intake_start"]
    c_w1 = cm["wait_r1_start"]
    c_r1 = cm["r1_ready"]
    c_w2 = cm["wait_r2_start"]
    c_r2 = cm["r2_ready"]
    c_we = cm["wait_exam_start"]
    c_ex = cm["exam_ready"]
    c_exs = cm["exam_submit"]
    c_wr = cm["watch_relay_start"]
    c_rej = cm["stamp_reject_start"]
    c_app = cm["stamp_approve_start"]
    c_done = cm["all_done_clear"]
    c_spec = cm["scroll_spec_start"]
    c_rpt = cm["scroll_report_start"]
    c_aud = cm["scroll_audit_start"]
    c_end = cm["end"]

    w_0 = wm["start_live"]
    w_wt = wm["wait_tea_start"]
    w_tr = wm["tea_ready"]
    w_cf = wm["click_fuse"]
    w_end = wm["end"]

    t_c1_0 = tm["case1_start"]
    t_c1_w = tm["case1_wait_start"]
    t_c1_r = tm["case1_ready"]
    t_c2_0 = tm["case2_start"]
    t_c2_wh = tm["case2_wait_high"]
    t_c2_hr = tm["case2_high_ready"]
    t_c2_we = tm["case2_wait_escalate"]
    t_c2_esc = tm["case2_escalated"]
    t_end = tm["end"]

    return [
        # 1. 新中式宣纸片头 (~9s)
        {
            "id": "c2_01_intro",
            "kind": "intro",
            "chapter": "",
            "dark_ui": False,
            "pad": 0.70,
            "voice": "这是南孔医晓——承论语老者安之、少者怀之，打造医生端八智能体协同，与患者端康养急救的一核双端平台。",
        },
        # 2. 【主角 1】8-Agent：自由输入 + ① 分诊锁急症 (~11s)
        {
            "id": "c2_02_clin_intake",
            "kind": "live",
            "video": c_vid,
            "spans": [
                ("action", c_in0 + 0.5, c_w1),
                ("wait", c_w1, c_r1),
                ("action", c_r1, c_r1 + 0.9),
            ],
            "chapter": "核心主体 · 8-Agent 临床推理工作台",
            "dark_ui": True,
            "voice": "先看核心主体：8-Agent 临床工作台。输入五十六岁高血压男胸痛半小时，分诊智能体立刻锁定急症，路由心内科与呼吸内科。",
        },
        # 3. 【主角 2】② 信息差两轮追问，收齐即停 (~9s)
        {
            "id": "c2_03_clin_interview",
            "kind": "live",
            "video": c_vid,
            "spans": [
                ("action", c_r1 + 0.9, c_w2),
                ("wait", c_w2, c_r2),
                ("action", c_r2, c_we),
            ],
            "chapter": "② 信息差驱动追问 · 收齐即停",
            "dark_ui": True,
            "voice": "问诊智能体按信息差发问，每轮两到三个关键问题，收齐放射痛、大汗与心梗家族史后收齐即停。",
        },
        # 4. 【主角 3】③ 584 鉴别 + ④ 837 目录守门过滤 + 人工录入不伪造 (~10s)
        {
            "id": "c2_04_clin_exam",
            "kind": "live",
            "video": c_vid,
            "spans": [
                ("wait", c_we, c_ex),
                ("action", c_ex, c_exs + 0.35),
            ],
            "chapter": "③④ 584 疾病鉴别 · 837 标准目录守门",
            "dark_ui": True,
            "voice": "鉴别检索五百八十四种疾病，检查受八百三十七项标准目录约束、过滤过度检查，结果必须人工录入，绝不伪造数据。",
        },
        # 5. 【主角 4 · 最高潮】⑤ 双专科并行 → ⑥ 主治 → ⑦ Safety Gate 真红章「驳回」→ 真绿章「通过」(~18s，完整看清双印章！)
        {
            "id": "c2_05_clin_safety",
            "kind": "live",
            "video": c_vid,
            "spans": [
                ("wait", c_wr, max(c_wr + 0.4, c_rej - 0.35)),
                ("action", max(c_wr, c_rej - 0.35), c_done + 1.4),
            ],
            "chapter": "⑤⑥⑦ 双专科并行 · Safety Gate 真驳回与复审通过",
            "dark_ui": True,
            "voice": (
                "心内与呼吸双专科并行会诊，主治出草案后，Safety Gate 行使真实驳回权：第一轮红章驳回，抓出硝酸酯未排除 PDE 5 抑制剂致命禁忌。"
                "主治修订后第二轮绿章通过——安全不是提示，是结论前的强制流程。"
            ),
        },
        # 6. 【主角 5】⑧ 可验收报告 + 底部 SSE 审计时间线「逐步回放」(~11s)
        {
            "id": "c2_06_clin_audit",
            "kind": "live",
            "video": c_vid,
            "spans": [
                ("action", c_rpt, c_rpt + 2.2),
                ("action", c_aud, c_end),
            ],
            "chapter": "⑧ 可验收报告 · SSE 审计时间线逐步回放",
            "dark_ui": True,
            "caption_top": True,
            "voice": "输出对接衢州胸痛中心的可验收报告；点击底部审计时间线逐步回放，每一次交接、目录过滤与安全驳回全程留痕可复盘。",
        },
        # 7. 【辅助一 · 排在临床后】三衢康养学堂：日常茶饮针灸问答 + 0.06ms 红色「熔断」(~18s)
        {
            "id": "c2_07_wellness",
            "kind": "live",
            "video": w_vid,
            "spans": [
                ("action", w_0, w_wt),
                ("wait", w_wt, min(w_tr, w_wt + 7.2)),
                ("action", min(w_tr, w_wt + 7.2), min(w_end, w_cf + 3.6)),
            ],
            "chapter": "三衢康养学堂 · 日常促消费，急症秒熔断",
            "dark_ui": False,
            "voice": (
                "再看三衢康养学堂：非急症时可问常山胡柚茶、杨继洲针灸与居家防跌倒，并提醒降压药与胡柚禁忌；"
                "一旦误问胸闷冷汗喝什么茶，熔断器毫秒砸出熔断印章，叫停一切推荐切回一二零。"
            ),
        },
        # 8. 【辅助二 · 压轴硬件闭环】深夜急救分诊：PVA 自供能水凝胶 133bpm 破硬扛 + 游客追问只升不降 (~21s)
        {
            "id": "c2_08_triage",
            "kind": "live",
            "video": t_vid,
            "spans": [
                ("action", t_c1_0, t_c1_w),
                ("wait", t_c1_w, min(t_c1_r, t_c1_w + 7.2)),
                ("action", min(t_c1_r, t_c1_w + 7.2), min(t_c1_r, t_c1_w + 9.2)),
                ("action", t_c2_hr + 2.2, t_c2_we),
                ("wait", t_c2_we, t_c2_esc),
                ("action", t_c2_esc, t_end),
            ],
            "cam_keyframes": [
                (0.00, 0.50, 0.50, 1.00),
                (0.06, 0.76, 0.56, 0.66),
                (0.18, 0.76, 0.56, 0.66),
                (0.25, 0.50, 0.50, 1.00),
                (1.00, 0.50, 0.50, 1.00),
            ],
            "chapter": "深夜急救分诊 · PVA 自供能水凝胶 × 只升不降",
            "dark_ui": False,
            "voice": (
                "最后看深夜急救分诊：PVA 双离子通道自供能水凝胶免充电监测，张大伯硬扛只说有点累，贴片测出心率一百三十二伴冷汗，引擎毫秒转红锁死一二零且零商业；"
                "民宿游客磕头补充头晕想吐后，引擎坚持只升不降，毫秒升级极高危。"
            ),
        },
        # 9. 新中式宣纸片尾 (~9s)
        {
            "id": "c2_09_outro",
            "kind": "outro",
            "chapter": "",
            "dark_ui": False,
            "pad": 1.15,
            "voice": "半年冲刺水凝胶硬件原型，一年取得小试报告，全面对接网易智企生态。老者安之，少者怀之——南孔医晓，愿做三衢深夜安全哨！",
        },
    ]


def main() -> None:
    marks_path = REC_DIR / "marks_1080p.json"
    if not marks_path.exists():
        raise FileNotFoundError(f"缺少原生 1080p 录屏索引：{marks_path}")

    meta = json.loads(marks_path.read_text(encoding="utf-8"))
    scenes = build_condensed_scenes(meta)

    print(f"Step 1/4: 并发生成 {len(scenes)} 幕浓缩版播音配音 ({VOICE_NAME}, {VOICE_RATE})...", flush=True)

    async def _tts_all() -> None:
        await asyncio.gather(*[_tts_one(sc["voice"], WORK_DIR / f"{sc['id']}.mp3") for sc in scenes])

    asyncio.run(_tts_all())

    voice_tracks: List[Tuple[Path, float]] = []
    for sc in scenes:
        mp3_p = WORK_DIR / f"{sc['id']}.mp3"
        wav_p = WORK_DIR / f"{sc['id']}.wav"
        subprocess.run(
            [v5.FFMPEG, "-y", "-i", str(mp3_p), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(wav_p)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        with wave.open(str(wav_p), "rb") as wf:
            dur = wf.getnframes() / float(wf.getframerate())
        voice_tracks.append((wav_p, dur))

    scene_durs = [round(vdur + sc.get("pad", 0.30), 2) for sc, (_, vdur) in zip(scenes, voice_tracks)]
    total_dur = sum(scene_durs)
    print(f"  -> 浓缩版总时长：{total_dur:.2f}s ({int(total_dur//60):02d}:{int(total_dur%60):02d})", flush=True)

    print("Step 2/4: 合成播音级立体声母带（侧链闪避暖钢琴底乐）...", flush=True)
    master_wav = WORK_DIR / "master_stereo_condensed.wav"
    v5.mix_stereo_master(voice_tracks, scene_durs, master_wav)

    print("Step 3/4: 流式合成 1920x1080 @ 30fps 两分钟舞台浓缩版视频...", flush=True)
    v5._STATIC_SLATE_CACHE.clear()
    paper_bg = v5.make_xuan_paper_bg()
    seal_rgba = v5.build_vermilion_seal_sprite(176)
    speedup_rgba = v5.build_speedup_pill()
    bank = v5.NativeClipBank()

    cmd = [
        v5.FFMPEG, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(master_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "fast", "-crf", "17",
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-movflags", "+faststart", "-shortest",
        str(OUT_MP4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    fade_frames = 9
    prev_tail: Optional[np.ndarray] = None

    for s_idx, (sc, sdur) in enumerate(zip(scenes, scene_durs)):
        n_frames = int(round(sdur * FPS))
        print(f"  [{s_idx+1:02d}/{len(scenes)}] {sc['id']} ({sdur:.2f}s, {n_frames}f)...", flush=True)

        chap_rgba = v5.build_chapter_badge(sc["chapter"], dark_ui=sc.get("dark_ui", True)) if sc.get("chapter") else None
        beats = v5.split_caption_beats(sc["voice"], sdur)
        beat_sprites = [(t0, t1, v5.build_subtitle_pill(txt)) for t0, t1, txt in beats]

        live_frames: List[np.ndarray] = []
        speed_flags: List[bool] = []
        if sc["kind"] == "live":
            live_frames, speed_flags = bank.build_piecewise_frames(sc["video"], sc["spans"], n_frames)

        cam_kfs = sc.get("cam_keyframes") or []
        caption_top = bool(sc.get("caption_top"))
        last_frame_copy: Optional[np.ndarray] = None

        for fi in range(n_frames):
            t_sec = fi / float(FPS)
            p_scene = fi / max(1.0, float(n_frames - 1))

            if sc["kind"] == "intro":
                # 稍微加快片头动效 1.25x，让 9s 内印章/大字/滚动数字全部饱满展开！
                frame = v5.render_intro_frame(paper_bg, seal_rgba, t_sec * 1.25, sdur)
            elif sc["kind"] == "outro":
                frame = v5.render_outro_frame(paper_bg, seal_rgba, t_sec * 1.20, sdur)
            else:
                frame = live_frames[fi].copy()
                if cam_kfs:
                    cx, cy, zw = v5.interp_cam(cam_kfs, p_scene)
                    frame = v5.apply_subpixel_camera(frame, cx, cy, zw)
                if chap_rgba is not None:
                    a_ch = v5.ease_out_cubic(v5.clamp01(t_sec / 0.30))
                    ch_h = chap_rgba.shape[0]
                    ch_y = 104 if caption_top else (H - 126 - ch_h // 2)
                    v5.composite_rgba(frame, chap_rgba, 36, ch_y, alpha_mul=a_ch)
                if speed_flags[fi]:
                    sw = speedup_rgba.shape[1]
                    v5.composite_rgba(frame, speedup_rgba, W - sw - 28, 72, alpha_mul=0.95)

            for bt0, bt1, b_spr in beat_sprites:
                if bt0 <= t_sec <= bt1:
                    a_sub = v5.clamp01(min(1.0, (t_sec - bt0) / 0.10, (bt1 - t_sec) / 0.10))
                    sw, sh = b_spr.shape[1], b_spr.shape[0]
                    sy = 152 if caption_top else (H - sh - 34)
                    v5.composite_rgba(frame, b_spr, W // 2 - sw // 2, sy, alpha_mul=a_sub)
                    break

            if prev_tail is not None and fi < fade_frames:
                alpha = v5.ease_in_out_cubic((fi + 1) / float(fade_frames + 1))
                frame = cv2.addWeighted(frame, alpha, prev_tail, 1.0 - alpha, 0.0)

            last_frame_copy = frame
            proc.stdin.write(frame.tobytes())

        prev_tail = last_frame_copy

    proc.stdin.close()
    err_txt = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    ret = proc.wait()
    bank.close()
    if ret != 0:
        raise RuntimeError(f"FFmpeg 封装失败 (code={ret}):\n{err_txt[-1000:]}")

    if OUT_MIRROR.parent.exists():
        shutil.copy2(OUT_MP4, OUT_MIRROR)
        print(f"Step 4/4: 已同步镜像至 {OUT_MIRROR}", flush=True)

    mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"\n[OK] 两分钟舞台浓缩版 Demo 生成完毕：{OUT_MP4} ({mb:.2f} MB, {total_dur:.2f}s @ 1920x1080 30fps)", flush=True)


if __name__ == "__main__":
    main()
