# -*- coding: utf-8 -*-
"""
《南孔医晓 YiXiao》30 秒颁奖视频生成器（1920x1080 @ 30fps 荣耀高光版）
==========================================================================
专为「网易智企帝王蟹黑客松（衢州站）」决赛颁奖礼大屏定制：
- 严格卡死 30.00 秒（900 帧 @ 30fps），绝不超时；
- 复用刚录制的原生 1920x1080 @ 30fps 实机高光素材（97+ fps 采集），全程丝滑零卡顿；
- 5 大高燃快节奏切片：
  1) 00:00-04.5s  新中式宣纸朱红印章开场 + 8/19/584/837/0.06ms 疾速定格
  2) 04.5-10.5s   8-Agent 临床工作台实机快切（分诊 → 追问 → 837 过滤 → 审计回放）
  3) 10.5-16.5s   最燃暴击：Safety Gate 实拍巨大红章「驳回」→ 巨大绿章「通过」
  4) 16.5-22.5s   PVA 自供能水凝胶 133bpm 心电波特写 → 整屏转红 120 → 三衢康养红章「熔断」
  5) 22.5-30.0s   宣纸荣耀尾版（老者安之，少者怀之 · 太原理工大学 团队 DeX · 网易智企生态）
- 音频：激昂温暖的颁奖礼钢琴+弦乐脉冲底乐 + 沉稳有力的简短播音旁白，大礼堂外放极具感染力！
"""

from __future__ import annotations

import asyncio
import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import edge_tts
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_ultimate_demo_v5 as v5  # 复用宣纸底纹、朱红印章、全字库字体、亚像素缩放与 1080p 读帧器

ROOT = Path(__file__).resolve().parents[2]
REC_DIR = ROOT / "assets" / "generated" / "_live_recordings_1080p"
WORK_DIR = ROOT / "assets" / "generated" / "_video_award_30s"
WORK_DIR.mkdir(parents=True, exist_ok=True)

OUT_MP4 = ROOT / "南孔医晓YiXiao_30秒颁奖视频_1080p.mp4"
OUT_MIRROR = Path(r"D:\黑客松素材\网易帝王蟹\E-医晓YiXiao-Leaf\南孔医晓YiXiao_30秒颁奖视频_1080p.mp4")

W, H, FPS = 1920, 1080, 30
TOTAL_SEC = 30.0
TOTAL_FRAMES = int(round(TOTAL_SEC * FPS))  # 精确 900 帧 = 30.00s!
VOICE_NAME = "zh-CN-YunxiNeural"
VOICE_RATE = "+15%"


def build_celebratory_bgm_stereo(total_sec: float = TOTAL_SEC, sr: int = 44100) -> np.ndarray:
    """合成温暖昂扬、带柔和心跳/荣耀脉冲的颁奖礼立体声配乐（C大调上行和弦：C -> G -> Am -> F -> C）。"""
    n = int(round(total_sec * sr))
    t = np.arange(n, dtype=np.float32) / float(sr)
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    # 120 BPM（每拍 0.5s，每 2.0s 换一个大调荣耀和弦）
    chords = [
        [261.63, 329.63, 392.00, 523.25],  # C major
        [196.00, 293.66, 392.00, 493.88],  # G major
        [220.00, 261.63, 329.63, 440.00],  # Am7
        [174.61, 261.63, 349.23, 440.00],  # F major
    ]
    bar = 2.0
    for b in range(int(math.ceil(total_sec / bar))):
        t0 = b * bar
        t1 = min(total_sec, (b + 1) * bar)
        i0, i1 = int(t0 * sr), int(t1 * sr)
        if i1 <= i0:
            continue
        tb = t[i0:i1] - t0
        # 温暖饱满弦乐铺底 + 清脆分解钢琴琶音
        pad_env = np.minimum(1.0, tb / 0.25) * np.exp(-tb * 0.22)
        notes = chords[b % len(chords)]
        # 低音根音托底（更有颁奖典礼大气感）
        bass_f = notes[0] * 0.5
        bass = np.sin(2.0 * np.pi * bass_f * tb) * pad_env * 0.11
        left[i0:i1] += bass
        right[i0:i1] += bass

        for k, freq in enumerate(notes):
            # 轻暖和弦
            w_pad = (0.72 * np.sin(2.0 * np.pi * freq * tb) + 0.18 * np.sin(4.0 * np.pi * freq * tb)) * pad_env
            pan = 0.28 + 0.44 * (k / 3.0)
            left[i0:i1] += w_pad * (1.0 - pan) * 0.085
            right[i0:i1] += w_pad * pan * 0.085

            # 每 0.5s 轻跳钢琴琶音粒（提升庆典节奏感）
            arp_start = k * 0.5
            mask = tb >= arp_start
            if np.any(mask):
                ta = tb[mask] - arp_start
                a_env = np.minimum(1.0, ta / 0.015) * np.exp(-ta * 3.2)
                arp = (0.8 * np.sin(2.0 * np.pi * freq * 2.0 * ta) + 0.2 * np.sin(2.0 * np.pi * freq * 4.0 * ta)) * a_env
                left[i0:i1][mask] += arp * (1.0 - pan) * 0.055
                right[i0:i1][mask] += arp * pan * 0.055

    # 在 0.25s（开场印章）、10.7s（驳回印章）、13.8s（通过印章）、22.6s（荣耀尾版）叠加温和低频定音鼓点
    for hit_t, gain in [(0.25, 0.24), (10.7, 0.28), (13.8, 0.24), (20.1, 0.24), (22.6, 0.30)]:
        hi0 = int(hit_t * sr)
        hl = min(n - hi0, int(0.45 * sr))
        if hl > 0:
            th = np.arange(hl, dtype=np.float32) / float(sr)
            freq_sweep = 95.0 * np.exp(-th * 5.0) + 42.0
            boom = np.sin(2.0 * np.pi * freq_sweep * th) * np.exp(-th * 6.5) * gain
            left[hi0 : hi0 + hl] += boom
            right[hi0 : hi0 + hl] += boom

    # 开场 0.6s 淡入，末尾 1.8s 宏大淡出
    fi = min(n, int(0.6 * sr))
    fo = min(n, int(1.8 * sr))
    left[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    right[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    left[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    right[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

    return np.stack([left, right], axis=1)


def render_award_intro(paper_bg: np.ndarray, seal_rgba: np.ndarray, t_sec: float) -> np.ndarray:
    """00:00-04.5s 疾速高燃宣纸开场（印章落印 + 宋体大字 + 五大数字快滚定格）。"""
    frame = paper_bg.copy()
    v5.draw_xuan_bottom_waves(frame, t_sec * 1.4)

    # 印章落印 0.08s -> 0.55s
    p_s = v5.clamp01((t_sec - 0.08) / 0.45)
    if p_s > 0:
        sc = 1.38 - 0.38 * v5.ease_out_back(p_s, 1.2)
        sz = max(16, int(172 * sc))
        res = cv2.resize(seal_rgba, (sz, sz), interpolation=cv2.INTER_AREA if sz < seal_rgba.shape[0] else cv2.INTER_CUBIC)
        v5.composite_rgba(frame, res, W // 2 - sz // 2, 186 - sz // 2, alpha_mul=v5.ease_out_cubic(p_s))

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # 主标题「南孔医晓」0.40s -> 0.95s
    p_t = v5.clamp01((t_sec - 0.40) / 0.55)
    if p_t > 0:
        a = int(255 * v5.ease_out_cubic(p_t))
        dy = int(18 * (1.0 - v5.ease_out_cubic(p_t)))
        f_m = v5.get_font("serif", 122)
        chars = list("南孔医晓")
        gap = 30
        ws = [int(d.textlength(ch, font=f_m)) for ch in chars]
        xc = W // 2 - (sum(ws) + gap * 3) // 2
        for ch, cw in zip(chars, ws):
            d.text((xc, 314 + dy), ch, font=f_m, fill=(28, 25, 23, a), stroke_width=2, stroke_fill=(28, 25, 23, a))
            xc += cw + gap

    # 副标题「老者安之，少者怀之」0.80s -> 1.35s
    p_sub = v5.clamp01((t_sec - 0.80) / 0.55)
    if p_sub > 0:
        a = int(235 * v5.ease_out_cubic(p_sub))
        f_sub = v5.get_font("serif", 42)
        cs = list("老者安之，少者怀之")
        gap_s = 12
        ws = [int(d.textlength(ch, font=f_sub)) for ch in cs]
        xc = W // 2 - (sum(ws) + gap_s * (len(cs) - 1)) // 2
        for ch, cw in zip(cs, ws):
            d.text((xc, 472), ch, font=f_sub, fill=(87, 81, 73, a))
            xc += cw + gap_s

    # 中间细线与疾速指标 1.25s -> 2.75s
    p_l = v5.ease_out_cubic((t_sec - 1.15) / 0.50)
    if p_l > 0:
        hw = int(500 * p_l)
        d.line([(W // 2 - hw, 558), (W // 2 + hw, 558)], fill=(210, 200, 184, 235), width=2)

    p_n = v5.clamp01((t_sec - 1.35) / 1.45)
    if p_n > 0:
        a = int(255 * v5.ease_out_cubic(v5.clamp01((t_sec - 1.35) / 0.35)))
        vp = v5.ease_out_expo(p_n)
        metrics = [
            (str(max(1, int(round(8 * vp)))), "独立智能体"),
            (str(max(1, int(round(19 * vp)))), "临床科室"),
            (str(max(12, int(round(584 * vp)))), "疾病 Skill"),
            (str(max(18, int(round(837 * vp)))), "标准检查目录"),
            ("0.06ms" if p_n > 0.7 else f"{0.06 + (1.0 - vp) * 0.8:.2f}ms", "确定性护栏"),
        ]
        f_num = v5.get_font("sans_bold", 60)
        f_lbl = v5.get_font("sans_med", 22)
        xs = [W // 2 - 480, W // 2 - 240, W // 2, W // 2 + 240, W // 2 + 480]
        for (ns, ls), cx in zip(metrics, xs):
            bb1 = d.textbbox((0, 0), ns, font=f_num)
            bb2 = d.textbbox((0, 0), ls, font=f_lbl)
            col = (174, 76, 36, a) if "ms" in ns else (28, 25, 23, a)
            d.text((cx - (bb1[2] - bb1[0]) // 2, 594), ns, font=f_num, fill=col)
            d.text((cx - (bb2[2] - bb2[0]) // 2, 676), ls, font=f_lbl, fill=(120, 113, 102, a))

    # 赛事角标
    p_ev = v5.clamp01((t_sec - 1.8) / 0.5)
    if p_ev > 0:
        a = int(215 * v5.ease_out_cubic(p_ev))
        f_ev = v5.get_font("sans_med", 24)
        ev_s = "网易智企帝王蟹黑客松（衢州站） · 赛道 E 决赛作品"
        bb = d.textbbox((0, 0), ev_s, font=f_ev)
        d.text((W // 2 - (bb[2] - bb[0]) // 2, 752), ev_s, font=f_ev, fill=(140, 126, 108, a))

    v5.composite_rgba(frame, np.array(ov), 0, 0)
    return frame


def render_award_outro(paper_bg: np.ndarray, seal_rgba: np.ndarray, t_sec: float) -> np.ndarray:
    """22.5-30.0s 颁奖礼大屏荣耀定格尾版（大气醒目、留白高雅）。"""
    frame = paper_bg.copy()
    v5.draw_xuan_bottom_waves(frame, t_sec * 1.1 + 5.0)

    # 朱红印章落印
    p_s = v5.clamp01((t_sec - 0.08) / 0.45)
    if p_s > 0:
        sc = 1.24 - 0.24 * v5.ease_out_back(p_s, 1.1)
        sz = max(16, int(156 * sc))
        res = cv2.resize(seal_rgba, (sz, sz), interpolation=cv2.INTER_AREA if sz < seal_rgba.shape[0] else cv2.INTER_CUBIC)
        v5.composite_rgba(frame, res, W // 2 - sz // 2, 112 - (sz - 156) // 2, alpha_mul=v5.ease_out_cubic(p_s))

    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)

    # 逐字显现「老者安之，少者怀之。」
    headline = "老者安之，少者怀之。"
    f_h = v5.get_font("serif", 96)
    bb_f = d.textbbox((0, 0), headline, font=f_h)
    xc = W // 2 - (bb_f[2] - bb_f[0]) // 2
    for idx, ch in enumerate(headline):
        cp = v5.clamp01((t_sec - (0.30 + idx * 0.09)) / 0.35)
        if cp > 0:
            ca = int(255 * v5.ease_out_cubic(cp))
            dy = int(12 * (1.0 - v5.ease_out_cubic(cp)))
            d.text((xc, 300 + dy), ch, font=f_h, fill=(28, 25, 23, ca), stroke_width=2, stroke_fill=(28, 25, 23, ca))
        xc += int(d.textlength(ch, font=f_h))

    # 副标
    p_sub = v5.clamp01((t_sec - 1.15) / 0.55)
    if p_sub > 0:
        a = int(240 * v5.ease_out_cubic(p_sub))
        f_s = v5.get_font("serif", 38)
        sub = "南孔医晓 YiXiao · 愿做三衢万家灯火身边的深夜安全哨"
        bb = d.textbbox((0, 0), sub, font=f_s)
        d.text((W // 2 - (bb[2] - bb[0]) // 2, 434), sub, font=f_s, fill=(174, 76, 36, a))

    # 双栏生态与硬件路线
    p_c = v5.clamp01((t_sec - 1.65) / 0.65)
    if p_c > 0:
        a = int(255 * v5.ease_out_cubic(p_c))
        y_l = 534
        d.line([(340, y_l), (880, y_l)], fill=(212, 202, 186, a), width=2)
        d.line([(1040, y_l), (1580, y_l)], fill=(212, 202, 186, a), width=2)
        f_k = v5.get_font("sans_med", 22)
        f_b = v5.get_font("sans_bold", 30)
        f_sm = v5.get_font("sans", 24)

        d.text((340, y_l + 22), "网易智企生态对接", font=f_k, fill=(174, 76, 36, a))
        d.text((340, y_l + 60), "云信 · CodeWave · 易盾", font=f_b, fill=(30, 27, 24, a))
        d.text((340, y_l + 110), "8-Agent 临床协同 × 0.06ms 规则护栏", font=f_sm, fill=(92, 85, 76, a))

        d.text((1040, y_l + 22), "太原理工大学产学研底座", font=f_k, fill=(174, 76, 36, a))
        d.text((1040, y_l + 60), "PVA 自供能水凝胶 × 顶会 AI", font=f_b, fill=(30, 27, 24, a))
        d.text((1040, y_l + 110), "6 个月硬件 MVP · 1 年医疗设备小试报告", font=f_sm, fill=(92, 85, 76, a))

    # 团队与导师荣耀落款
    p_tm = v5.clamp01((t_sec - 2.2) / 0.6)
    if p_tm > 0:
        a = int(245 * v5.ease_out_cubic(p_tm))
        f_t1 = v5.get_font("sans_bold", 30)
        f_t2 = v5.get_font("sans_med", 23)
        t1 = "太原理工大学 · 团队 DeX（刘宇轩 · 林燊 · 张云策）"
        t2 = "顾问：张虎林教授（集成电路学院）　｜　指导老师：刘雪宇副教授（人工智能学院）　｜　网易智企帝王蟹黑客松 · 衢州站"
        bb1 = d.textbbox((0, 0), t1, font=f_t1)
        bb2 = d.textbbox((0, 0), t2, font=f_t2)
        d.text((W // 2 - (bb1[2] - bb1[0]) // 2, 756), t1, font=f_t1, fill=(28, 25, 23, a))
        d.text((W // 2 - (bb2[2] - bb2[0]) // 2, 808), t2, font=f_t2, fill=(112, 104, 94, a))

    v5.composite_rgba(frame, np.array(ov), 0, 0)
    return frame


def build_award_hero_tag(title: str, sub: str, dark_ui: bool = True) -> np.ndarray:
    """颁奖大屏专用高对比度左下角高光标题条（字大醒目、后排观众一眼看清）。"""
    f1 = v5.get_font("sans_bold", 34)
    f2 = v5.get_font("sans_med", 22)
    tmp = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    w1 = int(td.textlength(title, font=f1))
    w2 = int(td.textlength(sub, font=f2))
    bw = max(w1, w2) + 64
    bh = 94
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    bg = (18, 17, 14, 226) if dark_ui else (248, 244, 237, 238)
    fg1 = (250, 248, 244, 255) if dark_ui else (28, 25, 23, 255)
    fg2 = (212, 198, 178, 240) if dark_ui else (112, 102, 90, 255)
    bd = (255, 255, 255, 34) if dark_ui else (174, 76, 36, 65)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=12, fill=bg, outline=bd, width=1)
    d.rounded_rectangle([16, 16, 23, bh - 16], radius=3, fill=(192, 62, 42, 255))
    d.text((40, 13), title, font=f1, fill=fg1)
    d.text((40, 56), sub, font=f2, fill=fg2)
    return np.array(img)


async def _tts_one(text: str, out_mp3: Path) -> None:
    comm = edge_tts.Communicate(text=text, voice=VOICE_NAME, rate=VOICE_RATE)
    await comm.save(str(out_mp3))


def main() -> None:
    marks_path = REC_DIR / "marks_1080p.json"
    meta = json.loads(marks_path.read_text(encoding="utf-8"))
    cm = meta["clinical"]["marks"]
    tm = meta["triage"]["marks"]
    wm = meta["wellness"]["marks"]
    c_vid = Path(meta["clinical"]["video"])
    t_vid = Path(meta["triage"]["video"])
    w_vid = Path(meta["wellness"]["video"])

    # 精确规划 5 段共 30.00 秒（900 帧）的声画时间轴！
    # 每段起始时间与旁白精确对齐，绝不超时
    segments = [
        {
            "id": "aw_01_intro",
            "t0": 0.0, "t1": 4.5,
            "voice": "南孔医晓，老者安之，少者怀之。",
        },
        {
            "id": "aw_02_clinical",
            "t0": 4.5, "t1": 10.5,
            "voice": "医生端八个智能体接力推理，覆盖五百八十四种疾病与八百三十七项标准检查。",
        },
        {
            "id": "aw_03_safety",
            "t0": 10.5, "t1": 16.5,
            "voice": "Safety Gate 拥有真实驳回权，让安全成为结论形成前的强制流程。",
        },
        {
            "id": "aw_04_hw_fuse",
            "t0": 16.5, "t1": 22.5,
            "voice": "患者端融合自供能水凝胶传感与毫秒级急症熔断，急症守底线，日常促康养。",
        },
        {
            "id": "aw_05_outro",
            "t0": 22.5, "t1": 30.0,
            "voice": "太原理工大学团队 DeX，愿做三衢万家灯火身边的深夜安全哨！",
        },
    ]

    # 1. 并发生成 5 段精炼有力的颁奖礼旁白
    print("Step 1/3: 生成 30 秒颁奖视频旁白与荣耀立体声配乐...", flush=True)

    async def _gen_all() -> None:
        await asyncio.gather(*[_tts_one(seg["voice"], WORK_DIR / f"{seg['id']}.mp3") for seg in segments])

    asyncio.run(_gen_all())

    sr = 44100
    n_total = int(round(TOTAL_SEC * sr))
    bgm = build_celebratory_bgm_stereo(TOTAL_SEC, sr)
    voice_mono = np.zeros(n_total, dtype=np.float32)
    voice_env = np.zeros(n_total, dtype=np.float32)

    for seg in segments:
        mp3_p = WORK_DIR / f"{seg['id']}.mp3"
        wav_p = WORK_DIR / f"{seg['id']}.wav"
        subprocess.run(
            [v5.FFMPEG, "-y", "-i", str(mp3_p), "-ar", str(sr), "-ac", "1", "-c:a", "pcm_s16le", str(wav_p)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        with wave.open(str(wav_p), "rb") as wf:
            raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        seg_dur = seg["t1"] - seg["t0"]
        vdur = len(raw) / float(sr)
        # 若偶发单句语音超过该幕槽位（留 0.25s 余地），轻度时间压缩保证严丝合缝绝不串音！
        max_v = seg_dur - 0.28
        if vdur > max_v:
            ratio = min(1.35, vdur / max_v)
            wav_fast = WORK_DIR / f"{seg['id']}_fit.wav"
            subprocess.run(
                [v5.FFMPEG, "-y", "-i", str(wav_p), "-af", f"atempo={ratio:.3f}", "-ar", str(sr), "-ac", "1", str(wav_fast)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            with wave.open(str(wav_fast), "rb") as wf:
                raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            vdur = len(raw) / float(sr)

        # 在该幕偏前 0.25s 起音，最后收尾句留出 2.0s 纯音乐荣耀定格！
        offset = 0.35 if seg["id"] == "aw_01_intro" else 0.22
        i0 = int(round((seg["t0"] + offset) * sr))
        i1 = min(n_total, i0 + len(raw))
        cut = raw[: max(0, i1 - i0)]
        peak = float(np.max(np.abs(cut))) or 1.0
        cut = cut * min(1.35, 0.80 / peak)
        voice_mono[i0:i1] += cut
        voice_env[i0:i1] = 1.0
        print(f"  [TTS] {seg['id']}: {vdur:.2f}s / slot {seg_dur:.1f}s", flush=True)

    # 侧链闪避（人声出时配乐优雅退让，间隙与片尾自动抬升营造颁奖掌声氛围！）
    kernel = int(0.24 * sr)
    sm_env = np.convolve(voice_env, np.ones(kernel, dtype=np.float32) / kernel, mode="same")
    duck = 1.0 - 0.56 * np.clip(sm_env, 0.0, 1.0)
    stereo = np.stack([voice_mono + bgm[:, 0] * duck * 0.82, voice_mono + bgm[:, 1] * duck * 0.82], axis=1)
    stereo = np.tanh(stereo * 0.96) * 0.94
    master_wav = WORK_DIR / "award_30s_stereo.wav"
    with wave.open(str(master_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes((np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes())

    # 2. 准备 1080p 原生高光实机片段（1:1 30fps，零卡顿！）
    print("Step 2/3: 抽取原生 1920x1080 @ 30fps 实机最高光片段...", flush=True)
    bank = v5.NativeClipBank()

    # 段 2 (4.5-10.5s, 180f): 8-Agent 三连高光快切（自由输入启动 2.0s + 837 目录过滤 2.0s + 审计时间线回放 2.0s）
    f_c_intake = bank.build_piecewise_frames(c_vid, [("action", 1.2, 3.6)], 60)[0]
    f_c_exam = bank.build_piecewise_frames(c_vid, [("action", cm["exam_ready"] + 0.5, cm["exam_submit"] + 0.2)], 60)[0]
    f_c_audit = bank.build_piecewise_frames(c_vid, [("action", cm["audit_replay_click"] + 1.5, cm["audit_replay_click"] + 4.5)], 60)[0]
    seg2_frames = f_c_intake + f_c_exam + f_c_audit

    # 段 3 (10.5-16.5s, 180f): Safety Gate 真红章「驳回」(90f=3.0s) -> 真绿章「通过」(90f=3.0s)！
    t_rej = cm["stamp_reject_start"]
    t_app = cm["stamp_approve_start"]
    f_rej = bank.build_piecewise_frames(c_vid, [("action", max(0.0, t_rej - 0.15), t_rej + 2.85)], 90)[0]
    f_app = bank.build_piecewise_frames(c_vid, [("action", max(0.0, t_app - 0.15), t_app + 2.85)], 90)[0]
    seg3_frames = f_rej + f_app

    # 段 4 (16.5-22.5s, 180f): 水凝胶 133bpm 特写 (60f=2.0s) -> 整屏转红 120 (55f=1.83s) -> 三衢康养红章「熔断」砸出 (65f=2.17s)！
    f_hw = bank.build_piecewise_frames(t_vid, [("action", tm["case1_hw_active"], tm["case1_hw_active"] + 2.1)], 60)[0]
    f_red120 = bank.build_piecewise_frames(t_vid, [("action", tm["case1_wait_start"] + 7.5, tm["case1_wait_start"] + 9.4)], 55)[0]
    f_fuse = bank.build_piecewise_frames(w_vid, [("action", wm["click_fuse"] - 0.2, wm["click_fuse"] + 2.3)], 65)[0]

    # 对水凝胶 60 帧做亚像素平滑推近到 133bpm 心电波卡片！
    f_hw_zoomed = []
    for i, fr in enumerate(f_hw):
        p = v5.ease_in_out_cubic(i / max(1, len(f_hw) - 1))
        zw = 0.86 - 0.22 * p
        f_hw_zoomed.append(v5.apply_subpixel_camera(fr, 0.76, 0.56, zw))
    seg4_frames = f_hw_zoomed + f_red120 + f_fuse

    # 3. 流式编码精确 900 帧（30.00s）1920x1080 @ 30fps H.264 + AAC 192k！
    print("Step 3/3: 渲染 1920x1080 @ 30fps 精确 30.00 秒颁奖视频...", flush=True)
    paper_bg = v5.make_xuan_paper_bg()
    seal_rgba = v5.build_vermilion_seal_sprite(176)

    tag_s2 = build_award_hero_tag("8-Agent 临床推理协同工作台", "19 临床科室 · 584 疾病 Skill · 837 标准检查目录 · SSE 审计回放", dark_ui=True)
    tag_s3_rej = build_award_hero_tag("Safety Gate 真实驳回权", "第 1 轮真驳回：硝酸酯未排除 PDE-5 抑制剂，强制退回主治修订", dark_ui=True)
    tag_s3_app = build_award_hero_tag("安全不是事后提示，是强制流程", "第 2 轮安全复审通过 · 8 智能体全部盖章交付临床报告", dark_ui=True)
    tag_s4_hw = build_award_hero_tag("PVA 双离子通道自供能水凝胶", "压电/摩擦电/塞贝克热电自供能 · 133bpm 破老人硬扛，毫秒直通 120", dark_ui=False)
    tag_s4_fuse = build_award_hero_tag("三衢康养学堂 · 0.06ms 急症熔断", "日常胡柚茶/杨继洲针灸促消费 · 误问胸痛毫秒熔断切回 120", dark_ui=False)

    sub_sprites = [
        (0.30, 4.35, v5.build_subtitle_pill("南孔医晓 · 老者安之，少者怀之")),
        (4.65, 7.60, v5.build_subtitle_pill("医生端八个智能体接力推理")),
        (7.65, 10.35, v5.build_subtitle_pill("覆盖 584 种疾病与 837 项标准检查")),
        (10.65, 13.55, v5.build_subtitle_pill("Safety Gate 拥有真实驳回权")),
        (13.60, 16.35, v5.build_subtitle_pill("安全是结论形成前的强制流程")),
        (16.65, 19.85, v5.build_subtitle_pill("PVA 自供能水凝胶传感 · 毫秒锁死 120")),
        (19.90, 22.35, v5.build_subtitle_pill("急症守底线，日常促三衢康养消费")),
        (22.70, 28.60, v5.build_subtitle_pill("太原理工大学 团队 DeX · 愿做三衢万家灯火身边的深夜安全哨")),
    ]

    cmd = [
        v5.FFMPEG, "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(master_wav),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "libx264", "-preset", "fast", "-crf", "16",
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", str(sr),
        "-movflags", "+faststart",
        "-t", "30.00",
        str(OUT_MP4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    # 预先构建全 900 帧底画面，方便在切点做 6 帧丝滑交叉淡化
    raw_frames: List[np.ndarray] = []
    for fi in range(TOTAL_FRAMES):
        t = fi / float(FPS)
        if fi < 135:  # 0.0 - 4.5s
            fr = render_award_intro(paper_bg, seal_rgba, t)
        elif fi < 315:  # 4.5 - 10.5s
            fr = seg2_frames[fi - 135].copy()
            v5.composite_rgba(fr, tag_s2, 42, H - 196, alpha_mul=v5.ease_out_cubic(v5.clamp01((fi - 135) / 10.0)))
        elif fi < 495:  # 10.5 - 16.5s
            idx3 = fi - 315
            fr = seg3_frames[idx3].copy()
            if idx3 < 90:
                v5.composite_rgba(fr, tag_s3_rej, 42, H - 196, alpha_mul=v5.ease_out_cubic(v5.clamp01(idx3 / 8.0)))
            else:
                v5.composite_rgba(fr, tag_s3_app, 42, H - 196, alpha_mul=v5.ease_out_cubic(v5.clamp01((idx3 - 90) / 8.0)))
        elif fi < 675:  # 16.5 - 22.5s
            idx4 = fi - 495
            fr = seg4_frames[idx4].copy()
            if idx4 < 115:
                v5.composite_rgba(fr, tag_s4_hw, 42, H - 196, alpha_mul=v5.ease_out_cubic(v5.clamp01(idx4 / 8.0)))
            else:
                v5.composite_rgba(fr, tag_s4_fuse, 42, H - 196, alpha_mul=v5.ease_out_cubic(v5.clamp01((idx4 - 115) / 8.0)))
        else:  # 22.5 - 30.0s
            fr = render_award_outro(paper_bg, seal_rgba, (fi - 675) / float(FPS))
        raw_frames.append(fr)

    # 在各大幕转场点做 7 帧丝滑交叉淡化
    for cut in [135, 195, 255, 315, 405, 495, 555, 610, 675]:
        half = 4
        if cut - half >= 0 and cut + half < TOTAL_FRAMES:
            a_fr = raw_frames[cut - 1].copy()
            b_fr = raw_frames[cut].copy()
            for k in range(-half, half):
                al = v5.ease_in_out_cubic((k + half + 1) / float(2 * half + 1))
                raw_frames[cut + k] = cv2.addWeighted(b_fr, al, a_fr, 1.0 - al, 0.0)

    # 叠加上下同步单行胶囊字幕并送入 H.264 管道
    for fi in range(TOTAL_FRAMES):
        t = fi / float(FPS)
        fr = raw_frames[fi]
        for st0, st1, spr in sub_sprites:
            if st0 <= t <= st1:
                al = v5.clamp01(min(1.0, (t - st0) / 0.12, (st1 - t) / 0.12))
                sw, sh = spr.shape[1], spr.shape[0]
                v5.composite_rgba(fr, spr, W // 2 - sw // 2, H - sh - 28, alpha_mul=al)
                break
        proc.stdin.write(fr.tobytes())

    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    ret = proc.wait()
    bank.close()
    if ret != 0:
        raise RuntimeError(f"FFmpeg 编码失败 (code={ret}):\n{err[-1000:]}")

    if OUT_MIRROR.parent.exists():
        shutil.copy2(OUT_MP4, OUT_MIRROR)
        print(f"已同步镜像至 {OUT_MIRROR}", flush=True)

    mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"\n[OK] 30 秒颁奖视频生成完毕：{OUT_MP4} ({mb:.2f} MB, 30.00s @ 1920x1080 30fps)", flush=True)


if __name__ == "__main__":
    main()
