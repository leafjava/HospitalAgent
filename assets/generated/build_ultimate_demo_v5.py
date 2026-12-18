# -*- coding: utf-8 -*-
"""
《南孔医晓 YiXiao》终极融合版 1080p Demo 合成器（v5.0 Ultimate Neo-Chinese Edition）
====================================================================================
融合两大版本全部优势（绝不删除任何旧视频，输出全新文件《南孔医晓YiXiao_终极融合版Demo_1080p.mp4》）：
1. 视觉美学全面升级为新中式宣纸印章风（与 v3.1 前端和队友版片头片尾浑然一体）：
   - 1920x1080 原生宣纸片头（朱红「南孔医晓」双框印章 + 宋体「老者安之，少者怀之」+ 8/19/584/837 滚动计数 + 底部水波细线）
   - 极简左下角朱红竖线章节标 + 随语音逐句翻页的单行胶囊字幕（绝不遮挡网页顶栏与核心交互）
   - 右上角仅在大模型等待加速段浮现极简「» 等待处已加速」提示
   - 1920x1080 原生宣纸片尾（网易智企生态 + PVA 自供能水凝胶 6 个月 MVP / 1 年小试报告 + 太原理工大学·团队 DeX）
2. 叙事结构严格「临床 8-Agent 主讲前置（~52%）+ 患者端 PVA 水凝胶软硬联动与只升不降（~22%）+ 三衢康养与熔断（~15%）」：
   - 临床工作台实拍全流程：56岁胸痛自由输入 -> ①分诊 -> ②信息差追问 -> ③584鉴别与④837目录过滤/人工录入
     -> ⑤双专科并行 & ⑥主治 -> ⑦ Safety Gate 实拍真红「驳回」大印章 + 修订后真绿「通过」大印章
     -> ⑤⑥⑧ 并排意见与可验收报告 -> ⑧ 实机点击审计时间线「逐步回放」
   - 患者端实拍：张大伯嘴上硬扛 + PVA 双离子通道自供能水凝胶（Fe3+/Fe2+ 压电/摩擦电/热电自供能）测出 132bpm 锁死 120
     -> 民宿游客磕头「高风险 → 追问头晕想吐 → 只升不降秒升极高危」
   - 康养端实拍：常山胡柚茶与杨继洲针灸问答 + 降压药禁忌提醒 -> 误问胸闷冷汗砸出红色「熔断」大印章
3. 彻底根治卡顿掉帧：
   - 源素材为原生 1920x1080 @ 30.000fps CFR CDP 录屏（1:1 帧率对齐，零 25->30 抽帧）
   - 分段时序映射：所有交互/打字/滚动/盖章/心电波/回放段保持 1.0x 原生顺滑流速，仅对死等大模型区间平滑 5x 加速！
"""

from __future__ import annotations

import asyncio
import json
import math
import re
import shutil
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import edge_tts
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
REC_DIR = ROOT / "assets" / "generated" / "_live_recordings_1080p"
WORK_DIR = ROOT / "assets" / "generated" / "_video_v5_ultimate_1080p"
WORK_DIR.mkdir(parents=True, exist_ok=True)

OUT_MP4 = ROOT / "南孔医晓YiXiao_终极融合版Demo_1080p.mp4"
OUT_MIRROR = Path(r"D:\黑客松素材\网易帝王蟹\E-医晓YiXiao-Leaf\南孔医晓YiXiao_终极融合版Demo_1080p.mp4")

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
W, H, FPS = 1920, 1080, 30
VOICE_NAME = "zh-CN-YunxiNeural"
VOICE_RATE = "+16%"

# 精选新中式字体（STZHONGS / NotoSerifSC 全字库无缺字，杜绝空格/标点豆腐块）
FONT_SERIF_HEAVY = r"C:\Windows\Fonts\NotoSerifSC-VF.ttf"
FONT_SERIF_REG = r"C:\Windows\Fonts\STZHONGS.TTF"
FONT_SERIF_VF = r"C:\Windows\Fonts\NotoSerifSC-VF.ttf"
FONT_SANS_BOLD = r"C:\Windows\Fonts\Noto Sans SC Bold (TrueType).otf"
FONT_SANS_MED = r"C:\Windows\Fonts\Noto Sans SC Medium (TrueType).otf"
FONT_SANS_REG = r"C:\Windows\Fonts\Noto Sans SC (TrueType).otf"

_FONT_CACHE: Dict[Tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    mapping = {
        "serif_heavy": FONT_SERIF_HEAVY,
        "serif": FONT_SERIF_REG,
        "serif_vf": FONT_SERIF_VF,
        "sans_bold": FONT_SANS_BOLD,
        "sans_med": FONT_SANS_MED,
        "sans": FONT_SANS_REG,
    }
    p = mapping.get(kind, FONT_SANS_MED)
    if not Path(p).exists():
        p = r"C:\Windows\Fonts\msyh.ttc"
    key = (p, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(p, size)
    return _FONT_CACHE[key]


# ---------------------------------------------------------------------------
# 缓动函数
# ---------------------------------------------------------------------------
def clamp01(x: float) -> float:
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def ease_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def ease_out_expo(t: float) -> float:
    t = clamp01(t)
    return 1.0 if t >= 1.0 else 1.0 - (2.0 ** (-10.0 * t))


def ease_out_back(t: float, s: float = 1.4) -> float:
    t = clamp01(t)
    u = t - 1.0
    return 1.0 + (s + 1.0) * (u ** 3) + s * (u ** 2)


# ---------------------------------------------------------------------------
# 1. 新中式宣纸画布、朱红印章、片头与片尾渲染（1920x1080 Retina）
# ---------------------------------------------------------------------------
def make_xuan_paper_bg() -> np.ndarray:
    """生成细腻的温润宣纸底纹（RGB -> BGR）。"""
    rng = np.random.default_rng(20261218)
    base = np.zeros((H, W, 3), dtype=np.float32)
    # 宣纸暖色：#f6f2ea (RGB 246, 242, 234)
    base[:, :, 0] = 234.0  # B
    base[:, :, 1] = 242.0  # G
    base[:, :, 2] = 246.0  # R
    # 中心极柔和聚光，四角极轻暖暗角
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W * 0.5) / (W * 0.65)
    ny = (yy - H * 0.45) / (H * 0.65)
    rad = np.clip(nx * nx + ny * ny, 0.0, 1.5)
    base[:, :, 0] -= rad * 9.0
    base[:, :, 1] -= rad * 8.0
    base[:, :, 2] -= rad * 6.0
    # 极细宣纸纤维微噪
    grain = rng.normal(0.0, 1.15, (H // 2, W // 2, 1)).astype(np.float32)
    grain = cv2.resize(grain, (W, H), interpolation=cv2.INTER_LINEAR)[:, :, None]
    base = np.clip(base + grain, 0, 255).astype(np.uint8)
    return base


def build_vermilion_seal_sprite(size: int = 168) -> np.ndarray:
    """绘制与新版界面/队友片头一致的双框朱红印章「南孔医晓」（RGBA）。"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = int(size * 0.11)
    vermilion = (174, 76, 36, 255)  # #ae4c24 古雅印泥朱赭红
    paper = (246, 242, 234, 245)

    # 外框填充
    d.rounded_rectangle([2, 2, size - 3, size - 3], radius=r, fill=vermilion)
    # 内白线双框
    pad = int(size * 0.075)
    d.rounded_rectangle([pad, pad, size - 1 - pad, size - 1 - pad], radius=max(4, r - 4), outline=paper, width=max(2, size // 54))

    # 传统竖排右起：右上「南」右下「孔」，左上「医」左下「晓」
    f = get_font("serif", int(size * 0.32))
    glyphs = [
        ("医", 0.30, 0.29),
        ("南", 0.70, 0.29),
        ("晓", 0.30, 0.69),
        ("孔", 0.70, 0.69),
    ]
    for ch, fx, fy in glyphs:
        bbox = d.textbbox((0, 0), ch, font=f)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        x = int(size * fx - tw * 0.5 - bbox[0])
        y = int(size * fy - th * 0.5 - bbox[1])
        d.text((x, y), ch, font=f, fill=paper)

    return np.array(img)


def composite_rgba(bg_bgr: np.ndarray, rgba: np.ndarray, x: int, y: int, alpha_mul: float = 1.0) -> None:
    """高效就地 Alpha 混合（越界安全）。"""
    sh, sw = rgba.shape[:2]
    bh, bw = bg_bgr.shape[:2]
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(bw, x + sw), min(bh, y + sh)
    if x1 <= x0 or y1 <= y0:
        return
    sx0, sy0 = x0 - x, y0 - y
    crop = rgba[sy0 : sy0 + (y1 - y0), sx0 : sx0 + (x1 - x0)]
    a = (crop[:, :, 3:4].astype(np.float32) / 255.0) * alpha_mul
    fg_bgr = crop[:, :, [2, 1, 0]].astype(np.float32)
    dst = bg_bgr[y0:y1, x0:x1].astype(np.float32)
    bg_bgr[y0:y1, x0:x1] = np.clip(dst * (1.0 - a) + fg_bgr * a, 0, 255).astype(np.uint8)


def draw_xuan_bottom_waves(frame_bgr: np.ndarray, t_sec: float) -> None:
    """在宣纸底面下方绘制缓慢流动的淡金/淡墨水纹与微脉搏曲线（30fps 丝滑抗锯齿）。"""
    xs = np.linspace(0, W - 1, 320)
    # 两条轻柔山水水波线
    for idx, (amp, freq, speed, y0, col_bgr) in enumerate([
        (16.0, 0.0042, 0.55, H - 118, (206, 214, 224)),
        (11.0, 0.0061, -0.42, H - 92, (214, 221, 230)),
    ]):
        ys = y0 + amp * np.sin(xs * freq + t_sec * speed + idx * 1.4) + 5.0 * np.cos(xs * freq * 1.7 - t_sec * 0.3)
        pts = np.stack([xs, ys], axis=1).astype(np.int32).reshape(-1, 1, 2)
        cv2.polylines(frame_bgr, [pts], False, col_bgr, 2, cv2.LINE_AA)

    # 一枚沿波纹缓行的淡朱红小圆环（呼应队友片尾韵味）
    cx = int(W * 0.62 + 120 * math.sin(t_sec * 0.35))
    cy = int(H - 118 + 16.0 * math.sin(cx * 0.0042 + t_sec * 0.55))
    cv2.circle(frame_bgr, (cx, cy), 13, (172, 184, 214), 2, cv2.LINE_AA)


_STATIC_SLATE_CACHE: Dict[str, np.ndarray] = {}


def render_intro_frame(paper_bg: np.ndarray, seal_rgba: np.ndarray, t_sec: float, total_sec: float) -> np.ndarray:
    """渲染 1920x1080 新中式宣纸片头（印章落印 -> 宋体大字 -> 8/19/584/837 滚动计数）。"""
    if t_sec >= 4.65 and "intro_settled" in _STATIC_SLATE_CACHE:
        frame = _STATIC_SLATE_CACHE["intro_settled"].copy()
        draw_xuan_bottom_waves(frame, t_sec)
        return frame

    frame = paper_bg.copy()
    if t_sec < 4.65:
        draw_xuan_bottom_waves(frame, t_sec)

    # 1. 朱红印章优雅落印（0.15s -> 0.85s）
    p_seal = clamp01((t_sec - 0.15) / 0.65)
    if p_seal > 0:
        sc = 1.32 - 0.32 * ease_out_back(p_seal, 1.1)
        sz = max(16, int(164 * sc))
        resized = cv2.resize(seal_rgba, (sz, sz), interpolation=cv2.INTER_AREA if sz < seal_rgba.shape[0] else cv2.INTER_CUBIC)
        composite_rgba(frame, resized, W // 2 - sz // 2, 196 - sz // 2, alpha_mul=ease_out_cubic(p_seal))

    # 2. 用 PIL 渲染高精度中文宋体与动态滚动数字层
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # 主标题「南孔医晓」（0.65s -> 1.4s，逐字控制字距，绝不用空格避免缺字）
    p_title = clamp01((t_sec - 0.65) / 0.75)
    if p_title > 0:
        a = int(255 * ease_out_cubic(p_title))
        dy = int(20 * (1.0 - ease_out_cubic(p_title)))
        f_main = get_font("serif", 118)
        chars = list("南孔医晓")
        gap = 28
        widths = [int(d.textlength(ch, font=f_main)) for ch in chars]
        total_tw = sum(widths) + gap * (len(chars) - 1)
        xc = W // 2 - total_tw // 2
        for ch, cw in zip(chars, widths):
            # 轻描边加粗呈现稳重雕版宋体质感
            d.text((xc, 316 + dy), ch, font=f_main, fill=(28, 25, 23, a), stroke_width=2, stroke_fill=(28, 25, 23, a))
            xc += cw + gap

    # 副标题「老者安之，少者怀之」（1.25s -> 2.0s）
    p_sub = clamp01((t_sec - 1.25) / 0.70)
    if p_sub > 0:
        a = int(235 * ease_out_cubic(p_sub))
        dy = int(14 * (1.0 - ease_out_cubic(p_sub)))
        f_sub = get_font("serif", 42)
        chars_sub = list("老者安之，少者怀之")
        gap_s = 12
        ws = [int(d.textlength(ch, font=f_sub)) for ch in chars_sub]
        tw_s = sum(ws) + gap_s * (len(chars_sub) - 1)
        xc = W // 2 - tw_s // 2
        for ch, cw in zip(chars_sub, ws):
            d.text((xc, 470 + dy), ch, font=f_sub, fill=(87, 81, 73, a))
            xc += cw + gap_s

    # 中间淡雅宣纸分割细线由中向外展开（1.85s -> 2.6s）
    p_line = ease_out_cubic((t_sec - 1.85) / 0.75)
    if p_line > 0:
        half_w = int(490 * p_line)
        d.line([(W // 2 - half_w, 558), (W // 2 + half_w, 558)], fill=(212, 202, 186, 230), width=2)

    # 五大硬核工程指标滚动计数（2.3s -> 4.5s）
    p_num = clamp01((t_sec - 2.3) / 2.2)
    if p_num > 0:
        a = int(255 * ease_out_cubic(clamp01((t_sec - 2.3) / 0.6)))
        val_prog = ease_out_expo(p_num)
        metrics = [
            (str(max(1, int(round(8 * val_prog)))), "独立智能体"),
            (str(max(1, int(round(19 * val_prog)))), "临床科室"),
            (str(max(12, int(round(584 * val_prog)))), "疾病 Skill"),
            (str(max(18, int(round(837 * val_prog)))), "标准检查目录"),
            ("0.06ms" if p_num > 0.72 else f"{0.06 + (1.0 - val_prog) * 0.8:.2f}ms", "确定性生命护栏"),
        ]
        f_num = get_font("sans_bold", 58)
        f_lbl = get_font("sans_med", 22)
        xs = [W // 2 - 480, W // 2 - 240, W // 2, W // 2 + 240, W // 2 + 480]
        for (num_s, lbl_s), cx in zip(metrics, xs):
            bb1 = d.textbbox((0, 0), num_s, font=f_num)
            bb2 = d.textbbox((0, 0), lbl_s, font=f_lbl)
            col_num = (174, 76, 36, a) if "ms" in num_s else (28, 25, 23, a)
            d.text((cx - (bb1[2] - bb1[0]) // 2, 594), num_s, font=f_num, fill=col_num)
            d.text((cx - (bb2[2] - bb2[0]) // 2, 672), lbl_s, font=f_lbl, fill=(120, 113, 102, a))

    # 一核双端极简说明（3.6s 后浮现）
    p_tag = clamp01((t_sec - 3.6) / 0.7)
    if p_tag > 0:
        a = int(225 * ease_out_cubic(p_tag))
        f_tag = get_font("sans_med", 24)
        tag = "一核双端：医生端 8-Agent 临床推理工作台  ×  患者端 PVA 自供能水凝胶分诊与三衢康养"
        bb = d.textbbox((0, 0), tag, font=f_tag)
        d.text((W // 2 - (bb[2] - bb[0]) // 2, 742), tag, font=f_tag, fill=(104, 96, 86, a))

    composite_rgba(frame, np.array(overlay), 0, 0)
    if t_sec >= 4.65:
        _STATIC_SLATE_CACHE["intro_settled"] = frame.copy()
        draw_xuan_bottom_waves(frame, t_sec)
    return frame


def render_outro_frame(paper_bg: np.ndarray, seal_rgba: np.ndarray, t_sec: float, total_sec: float) -> np.ndarray:
    """渲染 1920x1080 新中式宣纸片尾（复刻并高清升级队友版高雅片尾 + PVA 自供能水凝胶路线）。"""
    if t_sec >= 4.0 and "outro_settled" in _STATIC_SLATE_CACHE:
        frame = _STATIC_SLATE_CACHE["outro_settled"].copy()
        draw_xuan_bottom_waves(frame, t_sec + 3.0)
        return frame

    frame = paper_bg.copy()
    if t_sec < 4.0:
        draw_xuan_bottom_waves(frame, t_sec + 3.0)

    # 1. 朱红印章
    p_seal = clamp01((t_sec - 0.1) / 0.55)
    if p_seal > 0:
        sz = 148
        resized = cv2.resize(seal_rgba, (sz, sz), interpolation=cv2.INTER_AREA)
        composite_rgba(frame, resized, W // 2 - sz // 2, 118, alpha_mul=ease_out_cubic(p_seal))

    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)

    # 2. 逐字显现「老者安之，少者怀之。」（0.45s -> 1.85s，使用全字库华文中宋加精微描边，绝无缺字！）
    headline = "老者安之，少者怀之。"
    f_h = get_font("serif", 92)
    bb_full = d.textbbox((0, 0), headline, font=f_h)
    full_w = bb_full[2] - bb_full[0]
    x_cursor = W // 2 - full_w // 2
    for idx, ch in enumerate(headline):
        cp = clamp01((t_sec - (0.45 + idx * 0.12)) / 0.42)
        if cp > 0:
            ca = int(255 * ease_out_cubic(cp))
            dy = int(12 * (1.0 - ease_out_cubic(cp)))
            d.text((x_cursor, 304 + dy), ch, font=f_h, fill=(28, 25, 23, ca), stroke_width=2, stroke_fill=(28, 25, 23, ca))
        x_cursor += int(d.textlength(ch, font=f_h))

    # 3. 副题「愿做三衢万家灯火身边的深夜安全哨」（1.6s -> 2.4s）
    p_s = clamp01((t_sec - 1.6) / 0.7)
    if p_s > 0:
        a = int(235 * ease_out_cubic(p_s))
        f_s = get_font("serif", 36)
        sub = "愿做三衢万家灯火身边的深夜安全哨"
        bb = d.textbbox((0, 0), sub, font=f_s)
        d.text((W // 2 - (bb[2] - bb[0]) // 2, 434), sub, font=f_s, fill=(84, 77, 69, a))

    # 4. 两栏生态与硬件转化路线（2.3s -> 3.2s）
    p_cols = clamp01((t_sec - 2.3) / 0.8)
    if p_cols > 0:
        a = int(255 * ease_out_cubic(p_cols))
        dy = int(16 * (1.0 - ease_out_cubic(p_cols)))
        y_line = 540 + dy
        lx0, lx1 = 360, 880
        rx0, rx1 = 1040, 1560
        d.line([(lx0, y_line), (lx1, y_line)], fill=(214, 204, 188, a), width=2)
        d.line([(rx0, y_line), (rx1, y_line)], fill=(214, 204, 188, a), width=2)

        f_kicker = get_font("sans_med", 22)
        f_body = get_font("sans_med", 30)
        f_small = get_font("sans", 24)

        d.text((lx0, y_line + 24), "网易智企生态对接", font=f_kicker, fill=(174, 76, 36, a))
        d.text((lx0, y_line + 64), "云信 · CodeWave · 易盾", font=f_body, fill=(32, 29, 26, a))
        d.text((lx0, y_line + 114), "标准 API 与 JSON 契约已就绪", font=f_small, fill=(92, 85, 76, a))

        d.text((rx0, y_line + 24), "PVA 双离子通道自供能水凝胶路线", font=f_kicker, fill=(174, 76, 36, a))
        d.text((rx0, y_line + 64), "6 个月完成硬件 MVP 研发", font=f_body, fill=(32, 29, 26, a))
        d.text((rx0, y_line + 114), "1 年内取得可穿戴医疗设备小试报告", font=f_small, fill=(92, 85, 76, a))

    # 5. 团队与高校落款（3.1s -> 3.8s）
    p_team = clamp01((t_sec - 3.1) / 0.7)
    if p_team > 0:
        a = int(225 * ease_out_cubic(p_team))
        f_t = get_font("sans_med", 26)
        team_s = "太原理工大学 · 团队 DeX　｜　顾问：张虎林教授（集成电路学院）　指导：刘雪宇副教授（人工智能学院）"
        bb = d.textbbox((0, 0), team_s, font=f_t)
        d.text((W // 2 - (bb[2] - bb[0]) // 2, 774), team_s, font=f_t, fill=(112, 105, 96, a))

    composite_rgba(frame, np.array(overlay), 0, 0)
    if t_sec >= 4.0:
        _STATIC_SLATE_CACHE["outro_settled"] = frame.copy()
        draw_xuan_bottom_waves(frame, t_sec + 3.0)
    return frame


# ---------------------------------------------------------------------------
# 2. 极简新中式章节标、动态单行胶囊字幕 & 加速指示徽章（零多余遮挡！）
# ---------------------------------------------------------------------------
def build_chapter_badge(text: str, dark_ui: bool = True) -> np.ndarray:
    """左下角极简新中式章节标：朱红竖线 + 清爽文字，零厚重科技框。"""
    f = get_font("sans_med", 26)
    tmp = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    bb = td.textbbox((0, 0), text, font=f)
    tw = bb[2] - bb[0]
    bw = tw + 56
    bh = 48
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    bg = (22, 20, 17, 215) if dark_ui else (248, 244, 237, 232)
    fg = (244, 240, 232, 255) if dark_ui else (32, 29, 25, 255)
    border = (255, 255, 255, 28) if dark_ui else (174, 76, 36, 48)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=8, fill=bg, outline=border, width=1)
    # 左侧朱红印泥竖线
    d.rounded_rectangle([14, 10, 20, bh - 10], radius=3, fill=(192, 62, 42, 255))
    d.text((34, 8), text, font=f, fill=fg)
    return np.array(img)


def build_subtitle_pill(text: str) -> np.ndarray:
    """居中单行小胶囊字幕，字号大、行长克制（12~24字），礼堂大屏极易阅读。"""
    f = get_font("sans_med", 31)
    tmp = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    bb = td.textbbox((0, 0), text, font=f)
    tw = bb[2] - bb[0]
    bw = tw + 52
    bh = 56
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=12, fill=(18, 17, 15, 212), outline=(255, 255, 255, 32), width=1)
    d.text((26, 9), text, font=f, fill=(250, 248, 244, 255))
    return np.array(img)


def build_speedup_pill() -> np.ndarray:
    """右上角极简「» 等待处已加速」标签，仅在压缩模型等待段浮现。"""
    txt = "» 等待模型响应处已加速"
    f = get_font("sans_med", 22)
    tmp = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    tw = int(td.textlength(txt, font=f))
    bw, bh = tw + 36, 40
    img = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=20, fill=(20, 19, 16, 205), outline=(217, 160, 91, 130), width=1)
    d.text((18, 6), txt, font=f, fill=(246, 224, 184, 255))
    return np.array(img)


def split_caption_beats(voice_text: str, total_dur: float) -> List[Tuple[float, float, str]]:
    """把整段口播按标点智能切分为 10~22 字的单行字幕节拍，按字数精准分配起止时间。"""
    # 先按句末及停顿标点切分，保留自然语义
    raw_parts = [p.strip() for p in re.split(r"[。！？；，、：—]+", voice_text) if p.strip()]
    merged: List[str] = []
    for part in raw_parts:
        if merged and len(merged[-1]) + len(part) <= 21:
            merged[-1] = merged[-1] + "，" + part
        elif len(part) > 25:
            # 过长单句折半
            mid = len(part) // 2
            merged.append(part[:mid])
            merged.append(part[mid:])
        else:
            merged.append(part)
    if not merged:
        return [(0.0, total_dur, voice_text)]

    weights = [max(4, len(s)) + 2.2 for s in merged]
    wsum = sum(weights)
    out: List[Tuple[float, float, str]] = []
    cur = 0.05
    usable = max(0.5, total_dur - 0.15)
    for s, w in zip(merged, weights):
        dt = usable * (w / wsum)
        out.append((cur, cur + dt, s))
        cur += dt
    return out


# ---------------------------------------------------------------------------
# 3. 精准 1:1 30fps 视频读取与分段时序映射（核心零卡顿引擎！）
# ---------------------------------------------------------------------------
class NativeClipBank:
    """直接读取原生 1920x1080 @ 30fps CFR 录屏，无需任何转码/抽帧重采样。"""

    def __init__(self) -> None:
        self._caps: Dict[str, Tuple[cv2.VideoCapture, float, int]] = {}

    def open(self, path: Path) -> Tuple[cv2.VideoCapture, float, int]:
        key = str(path)
        if key not in self._caps:
            cap = cv2.VideoCapture(str(path))
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            fc = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            self._caps[key] = (cap, fps, fc)
        return self._caps[key]

    def read_range(self, path: Path, t0: float, t1: float) -> List[np.ndarray]:
        cap, fps, fc = self.open(path)
        f0 = max(0, min(fc - 1, int(round(t0 * fps))))
        f1 = max(f0 + 1, min(fc - 1, int(round(t1 * fps))))
        cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
        buf: List[np.ndarray] = []
        for _ in range(f1 - f0 + 1):
            ok, fr = cap.read()
            if not ok:
                break
            if fr.shape[1] != W or fr.shape[0] != H:
                fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_CUBIC)
            buf.append(fr)
        return buf if buf else [np.zeros((H, W, 3), dtype=np.uint8)]

    def build_piecewise_frames(
        self,
        path: Path,
        spans: List[Tuple[str, float, float]],
        n_out: int,
    ) -> Tuple[List[np.ndarray], List[bool]]:
        """
        分段精准映射：
        - kind == 'action'：严格优先保持 1.0x 原速（绝不慢放卡顿！），必要时仅在尾帧平滑微留白或轻加速 <= 1.25x；
        - kind == 'wait'  ：智能压缩大模型死等区间（3x~9x 顺滑快进），并标记 speedup_flags[i] = True。
        """
        loaded: List[Tuple[str, List[np.ndarray]]] = []
        for kind, s0, s1 in spans:
            if s1 <= s0 + 0.03:
                continue
            loaded.append((kind, self.read_range(path, s0, s1)))

        if not loaded:
            return [np.zeros((H, W, 3), dtype=np.uint8)] * n_out, [False] * n_out

        # 计算各段分配的目标帧数
        act_frames = sum(len(fr) for k, fr in loaded if k == "action")
        wait_frames = sum(len(fr) for k, fr in loaded if k == "wait")

        # 理想策略：action 段尽量 1:1 原速；wait 段压缩到约 0.7s~1.4s（每段最多 42 帧）
        alloc: List[int] = []
        if act_frames <= n_out:
            rem = n_out - act_frames
            wait_indices = [i for i, (k, _) in enumerate(loaded) if k == "wait"]
            # 先给 wait 段分配合理快进时长（每段 18~45 帧，既看得出在等待又不拖沓）
            wait_budget_per = {}
            if wait_indices and rem > 0:
                total_w_src = max(1, wait_frames)
                for idx in wait_indices:
                    w_len = len(loaded[idx][1])
                    # 至少 4x 加速，且不超过 48 帧（1.6s）
                    desired = max(14, min(45, int(round(w_len / 5.5))))
                    wait_budget_per[idx] = desired
                sum_wb = sum(wait_budget_per.values())
                if sum_wb > rem:
                    scale = rem / float(sum_wb)
                    for idx in wait_indices:
                        wait_budget_per[idx] = max(6, int(round(wait_budget_per[idx] * scale)))
            used_wait = sum(wait_budget_per.values())
            extra_hold = max(0, rem - used_wait)

            for i, (k, fr) in enumerate(loaded):
                if k == "wait":
                    alloc.append(wait_budget_per.get(i, 0))
                else:
                    alloc.append(len(fr))
            # 如果总帧数仍少于配音时长，优先把余量作为最后一段的平滑自然停留（绝不把前面打字慢放卡顿！）
            if extra_hold > 0:
                # 最后一个 action 段拿到余量，在后面做真实尾帧静定（页面本身已有实时心电或印章，或轻柔微推进）
                last_act = max([i for i, (k, _) in enumerate(loaded) if k == "action"], default=len(alloc) - 1)
                alloc[last_act] += extra_hold
        else:
            # action 原生时长略长于配音：先把 wait 段压到极短（12帧=0.4s），再轻微均匀提速 action 段（1.05x~1.35x 反而更利落！）
            wait_indices = [i for i, (k, _) in enumerate(loaded) if k == "wait"]
            wait_alloc_each = 12 if wait_indices else 0
            budget_act = max(len(loaded), n_out - wait_alloc_each * len(wait_indices))
            scale = budget_act / float(max(1, act_frames))
            for k, fr in loaded:
                if k == "wait":
                    alloc.append(wait_alloc_each)
                else:
                    alloc.append(max(1, int(round(len(fr) * scale))))

        # 精确校正总帧数 == n_out
        diff = n_out - sum(alloc)
        if diff != 0:
            target_idx = max(range(len(alloc)), key=lambda i: alloc[i])
            alloc[target_idx] = max(1, alloc[target_idx] + diff)

        out_frames: List[np.ndarray] = []
        speedup_flags: List[bool] = []
        for (kind, frs), cnt in zip(loaded, alloc):
            if cnt <= 0:
                continue
            m = len(frs)
            if kind == "action" and cnt > m:
                # 关键：action 原速 1:1 播完（每一帧 100% 丝滑！），多出来的少量帧自然停留在最后一个定格状态，绝不拉伸中间动作！
                out_frames.extend(frs)
                speedup_flags.extend([False] * m)
                tail_cnt = cnt - m
                out_frames.extend([frs[-1]] * tail_cnt)
                speedup_flags.extend([False] * tail_cnt)
            else:
                is_fast = (kind == "wait") and (m / max(1, cnt) >= 1.8)
                for j in range(cnt):
                    idx = int(round((j / max(1, cnt - 1)) * (m - 1))) if cnt > 1 else 0
                    out_frames.append(frs[min(m - 1, max(0, idx))])
                    speedup_flags.append(is_fast)

        return out_frames[:n_out], speedup_flags[:n_out]

    def close(self) -> None:
        for cap, _, _ in self._caps.values():
            cap.release()


def apply_subpixel_camera(frame: np.ndarray, cx: float, cy: float, zoom_w: float) -> np.ndarray:
    """亚像素浮点仿射缩放（INTER_CUBIC），彻底杜绝整像素裁切导致的 1px 阶梯抖动！"""
    if abs(zoom_w - 1.0) < 1e-4 and abs(cx - 0.5) < 1e-4 and abs(cy - 0.5) < 1e-4:
        return frame
    scale = 1.0 / zoom_w
    crop_w = W * zoom_w
    crop_h = H * zoom_w
    x0 = max(0.0, min(W - crop_w, cx * W - crop_w * 0.5))
    y0 = max(0.0, min(H - crop_h, cy * H - crop_h * 0.5))
    M = np.array([[scale, 0.0, -x0 * scale], [0.0, scale, -y0 * scale]], dtype=np.float64)
    return cv2.warpAffine(frame, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


# ---------------------------------------------------------------------------
# 4. 立体声播音级混音（清晰人声 + 极轻柔温暖新中式钢琴氛围底乐）
# ---------------------------------------------------------------------------
async def _tts_one(text: str, mp3_path: Path) -> None:
    comm = edge_tts.Communicate(text=text, voice=VOICE_NAME, rate=VOICE_RATE)
    await comm.save(str(mp3_path))


def build_warm_bgm_stereo(total_sec: float, sr: int = 44100) -> np.ndarray:
    """合成柔和温暖的氛围钢琴和声铺底（Fmaj7 -> Cmaj7 -> Am7 -> G6，-26dB 温柔烘托，绝不抢人声）。"""
    n = int(round(total_sec * sr))
    t = np.arange(n, dtype=np.float32) / float(sr)
    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    chords = [
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [130.81, 196.00, 246.94, 329.63],  # Cmaj7
        [110.00, 164.81, 220.00, 261.63],  # Am7
        [196.00, 246.94, 293.66, 329.63],  # G6
    ]
    bar_sec = 4.0
    n_bars = int(math.ceil(total_sec / bar_sec))

    for b in range(n_bars):
        t0 = b * bar_sec
        t1 = min(total_sec, (b + 1) * bar_sec)
        i0, i1 = int(t0 * sr), int(t1 * sr)
        if i1 <= i0:
            continue
        tb = t[i0:i1] - t0
        # 柔缓包络（0.6s 淡入，1.2s 缓释）
        env = np.minimum(1.0, tb / 0.65) * np.exp(-tb * 0.22)
        notes = chords[b % len(chords)]
        for k, freq in enumerate(notes):
            # 轻柔钢琴泛音（基频 + 少量二次泛音）
            wave_k = (0.78 * np.sin(2.0 * np.pi * freq * tb) + 0.18 * np.sin(4.0 * np.pi * freq * tb)) * env
            pan = 0.35 + 0.3 * (k / max(1, len(notes) - 1))  # 立体声微分散
            left[i0:i1] += wave_k * (1.0 - pan) * 0.055
            right[i0:i1] += wave_k * pan * 0.055

    # 片头 1.5s 淡入、片尾 2.5s 淡出
    fi = min(n, int(1.5 * sr))
    fo = min(n, int(2.5 * sr))
    left[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    right[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    left[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    right[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

    return np.stack([left, right], axis=1)


def mix_stereo_master(
    voice_tracks: List[Tuple[Path, float]],
    scene_durs: List[float],
    out_wav: Path,
    sr: int = 44100,
) -> None:
    total_sec = sum(scene_durs)
    n_total = int(round(total_sec * sr))
    bgm = build_warm_bgm_stereo(total_sec, sr)

    voice_mono = np.zeros(n_total, dtype=np.float32)
    voice_env = np.zeros(n_total, dtype=np.float32)

    cursor_sec = 0.0
    for (wav_p, _), sdur in zip(voice_tracks, scene_durs):
        with wave.open(str(wav_p), "rb") as wf:
            raw = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        # 略留 0.14s 呼吸起音
        start_i = int(round((cursor_sec + 0.14) * sr))
        end_i = min(n_total, start_i + len(raw))
        seg = raw[: max(0, end_i - start_i)]
        if len(seg) > 0:
            # 峰值轻归一化到 -2.5dB，听感清晰饱满
            peak = float(np.max(np.abs(seg))) or 1.0
            seg = seg * min(1.35, 0.78 / peak)
            voice_mono[start_i:end_i] += seg
            voice_env[start_i:end_i] = 1.0
        cursor_sec += sdur

    # 平滑侧链闪避（人声说话时底乐自动压低到 0.36，停顿处自然浮起）
    kernel = max(1, int(0.28 * sr))
    smooth_env = np.convolve(voice_env, np.ones(kernel, dtype=np.float32) / kernel, mode="same")
    duck = 1.0 - 0.62 * np.clip(smooth_env, 0.0, 1.0)

    out_l = voice_mono + bgm[:, 0] * duck * 0.55
    out_r = voice_mono + bgm[:, 1] * duck * 0.55
    stereo = np.stack([out_l, out_r], axis=1)
    # 柔和限幅防爆音
    stereo = np.tanh(stereo * 0.96) * 0.94
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


# ---------------------------------------------------------------------------
# 5. 构建终极融合版 11 幕分镜（临床 8-Agent 主讲前置 -> 患者端 PVA 水凝胶 -> 康养熔断）
# ---------------------------------------------------------------------------
def build_scenes(meta: Dict[str, Any]) -> List[Dict[str, Any]]:
    cm = meta["clinical"]["marks"]
    tm = meta["triage"]["marks"]
    wm = meta["wellness"]["marks"]

    c_vid = Path(meta["clinical"]["video"])
    t_vid = Path(meta["triage"]["video"])
    w_vid = Path(meta["wellness"]["video"])

    # 安全读取 clinical 精确时间戳
    c_in0 = cm.get("intake_start", 0.0)
    c_w1 = cm.get("wait_r1_start", c_in0 + 4.0)
    c_r1 = cm.get("r1_ready", c_w1 + 5.0)
    c_r1s = cm.get("r1_submit", c_r1 + 3.5)
    c_w2 = cm.get("wait_r2_start", c_r1s + 0.4)
    c_r2 = cm.get("r2_ready", c_w2 + 4.0)
    c_r2s = cm.get("r2_submit", c_r2 + 2.0)
    c_we = cm.get("wait_exam_start", c_r2s + 0.4)
    c_ex = cm.get("exam_ready", c_we + 5.0)
    c_exs = cm.get("exam_submit", c_ex + 5.0)
    c_wr = cm.get("watch_relay_start", c_exs + 1.0)
    c_rej = cm.get("stamp_reject_start")
    c_app = cm.get("stamp_approve_start")
    c_done = cm.get("all_done_clear", cm.get("scroll_spec_start", c_wr + 12.0) - 1.5)
    c_spec = cm.get("scroll_spec_start", c_done + 1.2)
    c_rpt = cm.get("scroll_report_start", c_spec + 3.0)
    c_aud = cm.get("scroll_audit_start", c_rpt + 3.0)
    c_end = cm.get("end", c_aud + 6.5)

    # 若录屏捕获到真实红色「驳回」与绿色「通过」大印章，精确卡点原速呈现！
    if c_rej is not None and c_app is not None:
        rej_spans = [
            ("wait", c_wr, max(c_wr + 0.4, c_rej - 0.35)),
            ("action", max(c_wr, c_rej - 0.35), min(c_app - 0.15, c_rej + 4.0)),
        ]
        app_spans = [
            ("action", max(c_rej + 3.5, c_app - 0.2), min(c_spec, c_done + 1.7)),
        ]
    else:
        mid = (c_wr + c_done) * 0.5
        rej_spans = [("wait", c_wr, mid), ("action", mid, min(c_done, mid + 3.0))]
        app_spans = [("action", max(mid, c_done - 3.5), c_spec)]

    # triage 精确时间戳
    t_c1_0 = tm.get("case1_start", 0.0)
    t_c1_hw = tm.get("case1_hw_active", t_c1_0 + 0.8)
    t_c1_w = tm.get("case1_wait_start", t_c1_hw + 3.0)
    t_c1_r = tm.get("case1_ready", t_c1_w + 3.0)
    t_c1_end = tm.get("case1_end", t_c1_r + 4.0)

    t_c2_0 = tm.get("case2_start", t_c1_end + 1.0)
    t_c2_wh = tm.get("case2_wait_high", t_c2_0 + 1.5)
    t_c2_hr = tm.get("case2_high_ready", t_c2_wh + 3.0)
    t_c2_fs = tm.get("case2_followup_send", t_c2_hr + 4.0)
    t_c2_we = tm.get("case2_wait_escalate", t_c2_fs + 0.3)
    t_c2_esc = tm.get("case2_escalated", t_c2_we + 2.0)
    t_end = tm.get("end", t_c2_esc + 3.0)

    # wellness 精确时间戳
    w_0 = wm.get("start_live", 0.0)
    w_wt = wm.get("wait_tea_start", w_0 + 0.9)
    w_tr = wm.get("tea_ready", w_wt + 4.0)
    w_cf = wm.get("click_fuse", w_tr + 3.2)
    w_end = wm.get("end", w_cf + 3.5)

    return [
        # 1. 新中式宣纸片头（紧凑 12~14s，迅速切入主角 8-Agent！）
        {
            "id": "v5_01_intro",
            "kind": "intro",
            "chapter": "",
            "dark_ui": False,
            "voice": (
                "凌晨两点，老人突发胸闷、孩子突发高烧，通用大模型容易把急症聊降级，纯软件又看不到真实体征。"
                "这是南孔医晓——承论语老者安之、少者怀之，打造医生端八智能体协同，与患者端分诊康养的一核双端平台。"
            ),
        },
        # 2. 【主角 1】医生端：自由输入与 ① 分诊智能体
        {
            "id": "v5_02_clinical_intake",
            "kind": "live",
            "video": c_vid,
            "spans": [
                ("action", c_in0, c_w1),
                ("wait", c_w1, c_r1),
                ("action", c_r1, min(c_r1s, c_r1 + 1.0)),
            ],
            "chapter": "核心主体 · 医生端八智能体接力",
            "dark_ui": True,
            "voice": (
                "先看核心主体——医生端八智能体临床工作台。左侧支持自由输入主诉，也覆盖高危胸痛、银发跌倒与婴幼高热。"
                "输入五十六岁高血压男性胸痛伴呼吸困难半小时，分诊智能体毫秒锁定急症，路由心内科与呼吸内科。"
            ),
        },
        # 3. 【主角 2】② 信息差驱动追问（两轮收齐即停）
        {
            "id": "v5_03_clinical_interview",
            "kind": "live",
            "video": c_vid,
            "spans": [
                ("action", c_r1 + 0.6, c_w2),
                ("wait", c_w2, c_r2),
                ("action", c_r2, c_we),
            ],
            "chapter": "信息差驱动追问 · 收齐即停",
            "dark_ui": True,
            "voice": (
                "问诊智能体按信息差发问，每轮只问两到三个关键问题并说明依据。"
                "两轮收齐压榨样放射痛、大汗、吸烟与早发心梗家族史后，收齐即停、立刻交接。"
            ),
        },
        # 4. 【主角 3】③ 584 疾病鉴别 + ④ 837 目录守门过滤 + 人工录入不伪造
        {
            "id": "v5_04_clinical_exam",
            "kind": "live",
            "video": c_vid,
            "spans": [
                ("wait", c_we, c_ex),
                ("action", c_ex, c_exs + 0.4),
            ],
            "chapter": "584 疾病鉴别 · 837 项标准目录守门",
            "dark_ui": True,
            "voice": (
                "鉴别智能体检索五百八十四种疾病，检查规划受八百三十七项标准目录约束，目录外过度检查直接过滤。"
                "检查结果必须由人录入，系统绝不伪造数据。"
            ),
        },
        # 5. 【主角 4 · 最高光】⑤ 双专科并行 → ⑥ 主治 → ⑦ Safety Gate 真驳回大印章！
        {
            "id": "v5_05_safety_reject",
            "kind": "live",
            "video": c_vid,
            "spans": rej_spans,
            "chapter": "Safety Gate 拥有真实驳回权",
            "dark_ui": True,
            "voice": (
                "心内科与呼吸内科双线程并行会诊，主治形成草案后，进入最关键一关：Safety Gate 拥有真实驳回权。"
                "第一轮它直接驳回主治方案：用了硝酸酯却未排除 PDE 5 抑制剂，联用可致致命低血压。"
            ),
        },
        # 6. 【主角 5】主治修订 → 第 2 轮安全复审「通过」大印章！
        {
            "id": "v5_06_safety_approve",
            "kind": "live",
            "video": c_vid,
            "spans": app_spans,
            "chapter": "第二轮复审通过 · 安全是流程，不是提示",
            "dark_ui": True,
            "voice": (
                "主治补齐前置排除条件，第二轮安全复审通过。"
                "安全不是事后提示，而是结论形成前的强制流程。"
            ),
        },
        # 7. 【主角 6】⑤ 双专科并排意见 + ⑧ 可验收临床协作报告
        {
            "id": "v5_07_spec_report",
            "kind": "live",
            "video": c_vid,
            "spans": [
                ("action", c_spec, c_aud),
            ],
            "chapter": "双专科并排会诊 · 可验收临床报告",
            "dark_ui": True,
            "voice": (
                "向下滚动可看到双专科独立并排会诊意见，与结构化可验收临床报告，"
                "落实安全修订条款，直连衢州市人民医院胸痛中心绿色通道。"
            ),
        },
        # 8. 【主角 7】⑧ 底部审计时间线实机「逐步回放」
        {
            "id": "v5_08_audit_replay",
            "kind": "live",
            "video": c_vid,
            "spans": [
                ("action", c_aud, c_end),
            ],
            "chapter": "审计时间线 · 全程 SSE 逐步回放",
            "dark_ui": True,
            "caption_top": True,
            "voice": (
                "点击底部审计时间线逐步回放，事件流将每一次交接、目录过滤与安全驳回逐行还原，全程留痕、可追溯可复盘。"
            ),
        },
        # 9. 【辅助一】患者端：PVA 双离子通道自供能水凝胶破解老人硬扛
        {
            "id": "v5_09_triage_hydrogel",
            "kind": "live",
            "video": t_vid,
            "spans": [
                ("action", t_c1_0, t_c1_w),
                ("wait", t_c1_w, min(t_c1_r, t_c1_w + 7.2)),
                ("action", min(t_c1_r, t_c1_w + 7.2), min(t_c1_r, t_c1_w + 8.8)),
                ("action", max(t_c1_r, tm.get("case1_summary", t_c1_r) - 0.9), t_c1_end),
            ],
            "cam_keyframes": [
                # 精准卡在水凝胶 133bpm 心电波狂跳期（前 22%）特写右侧贴片卡，在转红极高危前完整拉回全屏！
                (0.00, 0.50, 0.50, 1.00),
                (0.06, 0.76, 0.56, 0.66),
                (0.18, 0.76, 0.56, 0.66),
                (0.25, 0.50, 0.50, 1.00),
                (1.00, 0.50, 0.50, 1.00),
            ],
            "chapter": "患者端 · PVA 自供能水凝胶破老人硬扛",
            "dark_ui": False,
            "voice": (
                "再看家庭患者端。依托张虎林教授课题组 PVA 双离子通道水凝胶，融合压电、摩擦电与塞贝克热电自供能驱动单片机，老人不充电也能测。"
                "张大伯硬扛只说有点累，贴片测出心率一百三十二伴冷汗，引擎毫秒转红锁死一二零，零商业推荐并生成十秒急诊摘要。"
            ),
        },
        # 10. 【辅助一续】患者端：多轮追问「风险只升不降：高风险 → 极高危」
        {
            "id": "v5_10_triage_escalate",
            "kind": "live",
            "video": t_vid,
            "spans": [
                ("action", t_c2_0, t_c2_wh),
                ("wait", t_c2_wh, min(t_c2_hr, t_c2_wh + 7.0)),
                ("action", min(t_c2_hr, t_c2_wh + 7.0), min(t_c2_hr, t_c2_wh + 9.2)),
                ("action", t_c2_hr, t_c2_we),
                ("wait", t_c2_we, t_c2_esc),
                ("action", t_c2_esc, t_end),
            ],
            "chapter": "多轮追问 · 风险只升不降（高风险 → 极高危）",
            "dark_ui": False,
            "voice": (
                "再看民宿游客磕了头、人还清醒，初判高风险并给出冷敷与四十八小时观察。"
                "当她补充头晕想吐，引擎坚持只升不降，毫秒升级极高危。"
            ),
        },
        # 11. 【辅助二】文化康养端：三衢康养智能顾问 + 0.06ms 急症跨栏熔断
        {
            "id": "v5_11_wellness_fuse",
            "kind": "live",
            "video": w_vid,
            "spans": [
                ("action", w_0, w_wt),
                ("wait", w_wt, min(w_tr, w_wt + 7.2)),
                ("action", min(w_tr, w_wt + 7.2), min(w_end, w_cf + 3.8)),
            ],
            "chapter": "三衢康养学堂 · 日常促消费，急症秒熔断",
            "dark_ui": False,
            "voice": (
                "不急时，可在三衢康养学堂问常山胡柚茶、杨继洲针灸与居家防跌倒，系统也会提醒降压药与胡柚禁忌。"
                "若老人误问胸闷冷汗喝什么茶，熔断器毫秒砸出熔断印章，叫停一切推荐，切回一二零。"
            ),
        },
        # 12. 新中式宣纸片尾
        {
            "id": "v5_12_outro",
            "kind": "outro",
            "chapter": "",
            "dark_ui": False,
            "voice": (
                "半年冲刺自供能水凝胶硬件原型，一年取得小试报告，全面对接网易智企生态。"
                "老者安之，少者怀之。南孔医晓，愿做三衢万家灯火身边的深夜安全哨。"
            ),
        },
    ]


def interp_cam(keyframes: List[Tuple[float, float, float, float]], p: float) -> Tuple[float, float, float]:
    if not keyframes:
        return 0.5, 0.5, 1.0
    if p <= keyframes[0][0]:
        return keyframes[0][1], keyframes[0][2], keyframes[0][3]
    for i in range(len(keyframes) - 1):
        p0, x0, y0, z0 = keyframes[i]
        p1, x1, y1, z1 = keyframes[i + 1]
        if p0 <= p <= p1:
            u = ease_in_out_cubic((p - p0) / max(1e-6, p1 - p0))
            return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, z0 + (z1 - z0) * u
    return keyframes[-1][1], keyframes[-1][2], keyframes[-1][3]


def main() -> None:
    marks_path = REC_DIR / "marks_1080p.json"
    if not marks_path.exists():
        raise FileNotFoundError(f"请先运行 record_live_1080p.py 生成原生 1080p 录屏：{marks_path}")

    meta = json.loads(marks_path.read_text(encoding="utf-8"))
    scenes = build_scenes(meta)

    # 1-2. 若当前 12 幕配音与立体声母带已存在，直接复用（零重复等待）；否则并发生成
    master_wav = WORK_DIR / "master_stereo_v5.wav"
    voice_tracks: List[Tuple[Path, float]] = []
    if master_wav.exists() and all((WORK_DIR / f"{sc['id']}.wav").exists() for sc in scenes):
        print(f"Step 1-2/4: 复用已生成的 {len(scenes)} 幕播音级配音与立体声母带...", flush=True)
        for sc in scenes:
            wav_p = WORK_DIR / f"{sc['id']}.wav"
            with wave.open(str(wav_p), "rb") as wf:
                dur = wf.getnframes() / float(wf.getframerate())
            voice_tracks.append((wav_p, dur))
        scene_durs = [round(vdur + (0.85 if sc["kind"] in ("intro", "outro") else 0.36), 2) for sc, (_, vdur) in zip(scenes, voice_tracks)]
        total_dur = sum(scene_durs)
    else:
        print(f"Step 1/4: 并发生成 {len(scenes)} 幕神经网络中文配音 ({VOICE_NAME}, {VOICE_RATE})...", flush=True)

        async def _tts_all() -> None:
            await asyncio.gather(*[_tts_one(sc["voice"], WORK_DIR / f"{sc['id']}.mp3") for sc in scenes])

        asyncio.run(_tts_all())

        for sc in scenes:
            mp3_p = WORK_DIR / f"{sc['id']}.mp3"
            wav_p = WORK_DIR / f"{sc['id']}.wav"
            subprocess.run(
                [FFMPEG, "-y", "-i", str(mp3_p), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(wav_p)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            with wave.open(str(wav_p), "rb") as wf:
                dur = wf.getnframes() / float(wf.getframerate())
            voice_tracks.append((wav_p, dur))

        scene_durs = [round(vdur + (0.85 if sc["kind"] in ("intro", "outro") else 0.36), 2) for sc, (_, vdur) in zip(scenes, voice_tracks)]
        total_dur = sum(scene_durs)
        print(f"  -> 配音完成，总时长 {total_dur:.2f}s ({int(total_dur//60):02d}:{int(total_dur%60):02d})", flush=True)

        print("Step 2/4: 合成播音级立体声母带（侧链闪避暖钢琴底乐）...", flush=True)
        mix_stereo_master(voice_tracks, scene_durs, master_wav)

    # 3. 逐幕以 1920x1080 @ 30fps 零卡顿合成，直接流式喂入 H.264 编码器（省盘、无二次有损压缩！）
    print("Step 3/4: 流式合成 1920x1080 @ 30fps 高清视频并封装立体声音轨...", flush=True)
    paper_bg = make_xuan_paper_bg()
    seal_rgba = build_vermilion_seal_sprite(176)
    speedup_rgba = build_speedup_pill()
    bank = NativeClipBank()

    # 直接 rawvideo BGR24 管道送给 libx264（CRF 17，High Profile，BT.709，大屏投影超锐利！）
    cmd = [
        FFMPEG, "-y",
        "-f", "rawvideo",
        "-vcodec", "rawvideo",
        "-pix_fmt", "bgr24",
        "-s", f"{W}x{H}",
        "-r", str(FPS),
        "-i", "-",
        "-i", str(master_wav),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "17",
        "-profile:v", "high",
        "-pix_fmt", "yuv420p",
        "-colorspace", "bt709",
        "-color_primaries", "bt709",
        "-color_trc", "bt709",
        "-c:a", "aac",
        "-b:a", "192k",
        "-ar", "44100",
        "-movflags", "+faststart",
        "-shortest",
        str(OUT_MP4),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    fade_frames = 10  # 0.33s 丝滑交叉淡化转场
    prev_tail: Optional[np.ndarray] = None

    for s_idx, (sc, sdur) in enumerate(zip(scenes, scene_durs)):
        n_frames = int(round(sdur * FPS))
        print(f"  [{s_idx+1:02d}/{len(scenes)}] {sc['id']} ({sdur:.2f}s, {n_frames}f)...", flush=True)

        chap_rgba = build_chapter_badge(sc["chapter"], dark_ui=sc.get("dark_ui", True)) if sc.get("chapter") else None
        beats = split_caption_beats(sc["voice"], sdur)
        beat_sprites = [(t0, t1, build_subtitle_pill(txt)) for t0, t1, txt in beats]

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
                frame = render_intro_frame(paper_bg, seal_rgba, t_sec, sdur)
            elif sc["kind"] == "outro":
                frame = render_outro_frame(paper_bg, seal_rgba, t_sec, sdur)
            else:
                frame = live_frames[fi].copy()
                if cam_kfs:
                    cx, cy, zw = interp_cam(cam_kfs, p_scene)
                    frame = apply_subpixel_camera(frame, cx, cy, zw)

                # 左下角极简朱红竖线章节标（丝滑渐入）
                if chap_rgba is not None:
                    a_ch = ease_out_cubic(clamp01(t_sec / 0.35))
                    ch_h = chap_rgba.shape[0]
                    ch_y = 104 if caption_top else (H - 126 - ch_h // 2)
                    composite_rgba(frame, chap_rgba, 36, ch_y, alpha_mul=a_ch)

                # 右上角极简加速徽章（仅在压缩死等段亮起！）
                if speed_flags[fi]:
                    sw = speedup_rgba.shape[1]
                    composite_rgba(frame, speedup_rgba, W - sw - 28, 72, alpha_mul=0.95)

            # 同步单行胶囊字幕（所有幕均贴合语音逐句翻页）
            for bt0, bt1, b_spr in beat_sprites:
                if bt0 <= t_sec <= bt1:
                    # 字幕微柔和淡入淡出
                    a_sub = min(1.0, (t_sec - bt0) / 0.12, (bt1 - t_sec) / 0.12)
                    a_sub = clamp01(a_sub)
                    sw, sh = b_spr.shape[1], b_spr.shape[0]
                    sy = 152 if caption_top else (H - sh - 34)
                    composite_rgba(frame, b_spr, W // 2 - sw // 2, sy, alpha_mul=a_sub)
                    break

            # 幕间丝滑交叉淡化
            if prev_tail is not None and fi < fade_frames:
                alpha = ease_in_out_cubic((fi + 1) / float(fade_frames + 1))
                frame = cv2.addWeighted(frame, alpha, prev_tail, 1.0 - alpha, 0.0)

            # 片尾最后 0.6s 柔和沉稳微定格
            last_frame_copy = frame
            proc.stdin.write(frame.tobytes())

        prev_tail = last_frame_copy

    proc.stdin.close()
    err_txt = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    ret = proc.wait()
    bank.close()
    if ret != 0:
        raise RuntimeError(f"FFmpeg 封装失败 (code={ret}):\n{err_txt[-1200:]}")

    # 4. 镜像复制到决赛素材目录（旧视频全部保留！）
    if OUT_MIRROR.parent.exists():
        shutil.copy2(OUT_MP4, OUT_MIRROR)
        print(f"Step 4/4: 已同步镜像至 {OUT_MIRROR}", flush=True)

    size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"\n[OK] 终极融合版 1080p Demo 生成完毕：{OUT_MP4} ({size_mb:.2f} MB, {total_dur:.2f}s @ 1920x1080 30fps)", flush=True)


if __name__ == "__main__":
    main()
