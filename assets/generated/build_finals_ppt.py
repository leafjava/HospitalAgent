# -*- coding: utf-8 -*-
"""
南孔医晓 YiXiao — 网易智企帝王蟹黑客松（衢州站）赛道 E 决赛 12 页路演 PPT 生成器
===================================================================================
- 16:9 高清宽屏（13.33 x 7.5 in），沿用高质感深海医疗青金科技底图
- 完整融入：南孔三典、4亿慢病/3亿银发权威数据、太原理工大学张虎林教授（顾问 · Nature Comm. 真实截图）
  与刘雪宇副教授（指导老师 · CVPR 2025 真实截图与头像）、0.06ms 105/105 确定性引擎、DeepSeek 多轮动态升级、
  家庭长期记忆 + HITL 临床受控自进化双飞轮、三衢医脉与地方经济消费闭环、网易智企全家桶映射、团队 DeX 与 6/12 月硬件转化路线图。
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import List, Tuple

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
ASSET_DIR = ROOT / "assets" / "generated"
BG_DIR = ASSET_DIR / "ppt_finals_backgrounds"
PAPER_DIR = ASSET_DIR / "papers"
UI_SHOT_DIR = ASSET_DIR / "ui_shots"

OUT_MAIN = ROOT / "南孔医晓YiXiao_衢州决赛路演PPT.pptx"
OUT_MIRROR = Path(r"D:\黑客松素材\网易帝王蟹\E-医晓YiXiao-Leaf\南孔医晓YiXiao_衢州决赛路演PPT.pptx")

SLIDE_W = Inches(13.333333)
SLIDE_H = Inches(7.5)
W_PX, H_PX = 1600, 900

# 色板：深海科技底 + 医疗安心青 + 南孔雅致金 + 生命警示红
TEAL = RGBColor(46, 230, 214)
PANEL = RGBColor(8, 28, 48)
PANEL_DARK = RGBColor(5, 20, 36)
SKY = RGBColor(96, 198, 255)
GOLD = RGBColor(255, 204, 92)
WHITE = RGBColor(246, 252, 255)
MUTED = RGBColor(190, 214, 232)
DIM = RGBColor(130, 162, 188)
RED = RGBColor(255, 96, 118)
GREEN = RGBColor(52, 211, 153)
ORANGE = RGBColor(255, 162, 76)
FONT = "Microsoft YaHei"

FOOTER = "网易智企帝王蟹黑客松（衢州站） · 赛道 E TOP25 决赛 · 南孔医晓 YiXiao（太原理工大学 · 团队 DeX）· 2026-12-18"

IMAGES = {
    "cover": ASSET_DIR / "cover_medtech_command_center.png",
    "paper": ASSET_DIR / "paper_to_product_bridge.png",
    "agents": ASSET_DIR / "eight_agent_architecture.png",
    "knowledge": ASSET_DIR / "knowledge_base_network.png",
    "safety": ASSET_DIR / "safety_gate_audit.png",
    "roadmap": ASSET_DIR / "competition_impact_roadmap.png",
}


def px_crop_16_9(img: Image.Image) -> Image.Image:
    src_w, src_h = img.size
    target = W_PX / H_PX
    ratio = src_w / src_h
    if ratio > target:
        new_w = int(src_h * target)
        left = (src_w - new_w) // 2
        img = img.crop((left, 0, left + new_w, src_h))
    else:
        new_h = int(src_w / target)
        top = (src_h - new_h) // 2
        img = img.crop((0, top, src_w, top + new_h))
    return img.resize((W_PX, H_PX), Image.Resampling.LANCZOS)


def make_bg(image_path: Path, out_path: Path, mode: str = "full_dark") -> None:
    img = px_crop_16_9(Image.open(image_path).convert("RGB"))
    img = ImageEnhance.Contrast(img).enhance(1.08)
    img = ImageEnhance.Color(img).enhance(0.95)
    img = ImageEnhance.Brightness(img).enhance(0.55 if mode == "full_dark" else 0.72)
    base = img.convert("RGBA")

    overlay_alpha = 148 if mode == "full_dark" else 88
    overlay = Image.new("RGBA", (W_PX, H_PX), (4, 15, 28, overlay_alpha))
    base.alpha_composite(overlay)

    grad = Image.new("RGBA", (W_PX, H_PX), (0, 0, 0, 0))
    draw = ImageDraw.Draw(grad)
    if mode == "left":
        for x in range(W_PX):
            t = max(0.0, 1.0 - x / (W_PX * 0.78))
            draw.line([(x, 0), (x, H_PX)], fill=(3, 14, 26, int(195 * min(1.0, t))))
    elif mode == "right":
        for x in range(W_PX):
            t = max(0.0, (x - W_PX * 0.24) / (W_PX * 0.76))
            draw.line([(x, 0), (x, H_PX)], fill=(3, 14, 26, int(195 * min(1.0, t))))
    else:
        for y in range(H_PX):
            t = max(0.0, 1.0 - y / (H_PX * 0.5))
            draw.line([(0, y), (W_PX, y)], fill=(3, 14, 26, int(105 * min(1.0, t))))

    base.alpha_composite(grad)
    base.save(out_path)


def add_full_bg(slide, path: Path) -> None:
    slide.shapes.add_picture(str(path), 0, 0, width=SLIDE_W, height=SLIDE_H)
    add_rect(slide, 0, 0, 13.333, 0.045, TEAL, 0.0)


def add_shape(slide, shape_type, x, y, w, h, fill_rgb, transparency=0.0, line_rgb=None, line_transparency=0.0, line_w=1.1):
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_rgb
    shape.fill.transparency = transparency
    if line_rgb is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_rgb
        shape.line.transparency = line_transparency
        shape.line.width = Pt(line_w)
    return shape


def add_rect(slide, x, y, w, h, color, transparency=0.0, line=None):
    return add_shape(slide, MSO_SHAPE.RECTANGLE, x, y, w, h, color, transparency, line)


def add_round(slide, x, y, w, h, color=PANEL, transparency=0.14, line=SKY, line_transparency=0.32, line_w=1.1):
    shape = add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, color, transparency, line, line_transparency, line_w)
    if h >= 2.2:
        shape.adjustments[0] = 0.04
    elif h >= 0.9:
        shape.adjustments[0] = 0.075
    else:
        shape.adjustments[0] = 0.16
    return shape


def add_text(slide, text, x, y, w, h, size=14, color=WHITE, bold=False, align=PP_ALIGN.LEFT, font=FONT, line_spacing=1.15):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP
    for idx, line_text in enumerate(str(text).split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        run = p.add_run()
        run.text = line_text
        run.font.name = font
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
    return box


def add_kicker(slide, text, x=0.58, y=0.38, w=4.4, accent=TEAL):
    add_round(slide, x, y, w, 0.34, RGBColor(6, 34, 56), 0.06, accent, 0.25)
    add_text(slide, text, x + 0.14, y + 0.065, w - 0.24, 0.22, size=9.2, color=accent, bold=True)


def add_header(slide, kicker, title, subtitle, accent=TEAL):
    add_kicker(slide, kicker, 0.58, 0.36, 4.5, accent)
    add_text(slide, title, 0.58, 0.80, 12.15, 0.58, size=24, color=WHITE, bold=True, line_spacing=1.06)
    add_text(slide, subtitle, 0.58, 1.40, 12.0, 0.38, size=11.5, color=MUTED, line_spacing=1.12)
    add_rect(slide, 0.58, 1.84, 1.4, 0.035, TEAL, 0.0)
    add_rect(slide, 2.06, 1.84, 0.65, 0.035, GOLD, 0.0)


def add_footer(slide, idx: int, total: int = 13):
    add_rect(slide, 0, 7.16, 13.333, 0.34, RGBColor(3, 15, 28), 0.08)
    add_text(slide, FOOTER, 0.42, 7.24, 10.6, 0.18, size=7.8, color=DIM)
    add_text(slide, f"{idx:02d} / {total:02d}", 12.10, 7.23, 0.85, 0.18, size=8.2, color=TEAL, bold=True, align=PP_ALIGN.RIGHT)


def add_chip(slide, text, x, y, w, color=GOLD):
    add_round(slide, x, y, w, 0.34, RGBColor(7, 28, 48), 0.06, color, 0.22)
    add_text(slide, text, x + 0.08, y + 0.065, w - 0.16, 0.22, size=8.8, color=color, bold=True, align=PP_ALIGN.CENTER)


def add_pic_fit(slide, img_path: Path, x: float, y: float, max_w: float, max_h: float):
    im = Image.open(img_path)
    iw, ih = im.size
    ratio = iw / ih
    box_ratio = max_w / max_h
    if ratio > box_ratio:
        w = max_w
        h = max_w / ratio
        dy = (max_h - h) / 2
        dx = 0.0
    else:
        h = max_h
        w = max_h * ratio
        dx = (max_w - w) / 2
        dy = 0.0
    slide.shapes.add_picture(str(img_path), Inches(x + dx), Inches(y + dy), width=Inches(w), height=Inches(h))


# ===========================================================================
# 12 页幻灯片逐页构建
# ===========================================================================

def build_s01_cover(slide, bg):
    add_full_bg(slide, bg)
    add_rect(slide, 0.24, 0.24, 0.055, 6.72, TEAL, 0.0)
    add_kicker(slide, "网易智企帝王蟹黑客松（衢州站） · 赛道 E TOP25 决赛", 0.62, 0.56, 5.65, TEAL)
    add_text(slide, "南孔医晓 YiXiao", 0.62, 1.08, 7.6, 0.82, size=42, color=WHITE, bold=True)
    add_text(slide, "“老者安之，少者怀之”", 0.62, 1.92, 7.4, 0.54, size=24, color=GOLD, bold=True)
    add_text(slide, "衢州“一老一小”夜间急救分诊与三衢康养智能体", 0.62, 2.48, 7.8, 0.44, size=16.5, color=TEAL, bold=True)

    add_text(
        slide,
        "依托太原理工大学集成电路学院（张虎林教授 · 顾问）柔性水凝胶传感硬件底座\n"
        "与人工智能学院（刘雪宇副教授 · 指导老师）顶会 AI 医学算法技术指导，\n"
        "构建“患者端夜间分诊与三衢康养 + 医生协同端 8-Agent 临床推理”一核双端架构，\n"
        "以 0.06ms 确定性护栏与 Safety Gate 真实驳回权，守护衢州一老一小与文旅宾客。",
        0.62, 3.04, 7.35, 1.42, size=11.4, color=MUTED, line_spacing=1.35
    )

    # 团队与导师信息条
    add_round(slide, 0.62, 4.54, 7.25, 0.56, PANEL_DARK, 0.12, GOLD, 0.28)
    add_text(
        slide,
        "太原理工大学 · 团队 DeX    ｜    指导老师：刘雪宇 副教授    ｜    顾问：张虎林 教授",
        0.78, 4.69, 6.95, 0.28, size=10.6, color=GOLD, bold=True
    )

    # 4 枚核心硬核指标卡
    metrics = [
        ("8-Agent", "19科室·584病·837检"),
        ("0.06 ms", "105/105 确定性护栏"),
        ("Nature Comm.", "顶刊水凝胶硬件底座"),
        ("CVPR 2025", "顶会 AI 算法指导"),
    ]
    for i, (val, lbl) in enumerate(metrics):
        mx = 0.62 + i * 1.85
        add_round(slide, mx, 5.32, 1.72, 1.02, RGBColor(6, 30, 52), 0.10, TEAL if i < 2 else GOLD, 0.25)
        add_text(slide, val, mx + 0.05, 5.48, 1.62, 0.36, size=15 if i < 2 else 12.8, color=TEAL if i < 2 else GOLD, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, lbl, mx + 0.05, 5.92, 1.62, 0.30, size=8.8, color=MUTED, align=PP_ALIGN.CENTER)

    add_text(slide, "安全边界声明：仅提供夜间分诊指引、居家安全物理护理与康养科普，不构成医学诊断或处方；突发急症第一时间拨打 120。", 0.62, 6.60, 11.8, 0.28, size=8.8, color=DIM)
    add_footer(slide, 1)


def build_s02_culture_need(slide, bg):
    add_full_bg(slide, bg)
    add_header(
        slide,
        "01 文化立意与数亿级刚需",
        "从《论语》“南孔三典”出发，回应 4 亿慢病与 3 亿银发守护刚需",
        "权威数据源自国家卫健委与国家统计局公开报告；每一重产品设计均自然扎根于《论语》原典与衢州本土文化。",
        GOLD
    )

    # 顶部权威数据条
    stats = [
        ("3 亿+", "我国 60 岁及以上老年人口（占比超 22%）", TEAL),
        ("4 亿+", "我国确诊慢性病患者总数（占死亡率超 80%）", SKY),
        ("75%–78%", "60 岁以上老年人慢病患病率（一人多病普遍）", GOLD),
        ("3 类刚需人群", "银发独居/术后康复 · ≤6岁儿童 · 来衢游客", GREEN),
    ]
    for i, (num, desc, col) in enumerate(stats):
        sx = 0.58 + i * 3.08
        add_round(slide, sx, 2.04, 2.92, 1.05, PANEL_DARK, 0.12, col, 0.28)
        add_text(slide, num, sx + 0.16, 2.16, 2.60, 0.36, size=20, color=col, bold=True)
        add_text(slide, desc, sx + 0.16, 2.58, 2.60, 0.42, size=8.8, color=MUTED, line_spacing=1.18)

    # 三列并排「南孔三典」映射大卡
    classics = [
        (
            "📜《论语·公冶长》 & 南宗家庙祖孙三代",
            "“老者安之，朋友信之，少者怀之。”",
            "映射人群：“一老一小”银发经济 + 来衢游客三重守护",
            "衢州孔氏南宗家庙独供孔子、孔鲤、孔伋祖孙三代同堂，彰显代际守护。\n\n"
            "《南孔医晓》以双向年龄规则守护独居老人（老者安之）与≤6岁婴幼儿（少者怀之），"
            "并将守护码铺入水亭门、孔庙周边民宿，让八方来衢游客（朋友信之）夜游安心。",
            GOLD
        ),
        (
            "📜《论语·卫灵公》 · 子曰：“有教无类”",
            "打破知识壁垒，人人听得懂、用得上",
            "映射产品：打破医学信息壁垒 · 适老化语音与多轮科普",
            "孔子兴办私学打破世家知识垄断，普罗大众皆可受教。\n\n"
            "今天三甲急救指南晦涩冗长、老人搜网徒增焦虑；《南孔医晓》以 DeepSeek 细致居家护理指引 +"
            " 0.9x 慢速语音朗读 + 多轮语音追问，把急救常识翻译成大白话行动卡，践行数字时代医学普惠。",
            TEAL
        ),
        (
            "📜《论语·乡党》 · “不时不食” × 三衢医脉",
            "顺应四时科学食养，务实护民促康养",
            "映射经济：急症零商业，非急症联动三衢医脉促消费",
            "《论语·乡党》倡导“不时不食”的科学饮食卫生观，务实不迷信。\n\n"
            "急症层严守现代医学底线、零商业干扰；非急症层通过「三衢康养学堂」串联国家级非遗杨继洲针灸、"
            "雷氏医学《时病论》、常山胡柚“U系列”与“衢六味”药膳，带动本地文旅康养消费。",
            GREEN
        ),
    ]
    for i, (src, quote, arrow, desc, col) in enumerate(classics):
        cx = 0.58 + i * 4.10
        add_round(slide, cx, 3.28, 3.94, 3.66, PANEL, 0.12, col, 0.30, line_w=1.4)
        add_rect(slide, cx, 3.28, 3.94, 0.07, col, 0.0)
        add_text(slide, src, cx + 0.18, 3.46, 3.58, 0.26, size=9.2, color=col, bold=True)
        add_text(slide, quote, cx + 0.18, 3.78, 3.58, 0.56, size=14.0, color=WHITE, bold=True, line_spacing=1.18)
        add_round(slide, cx + 0.18, 4.42, 3.58, 0.44, RGBColor(8, 38, 62), 0.06, SKY, 0.25)
        add_text(slide, "↳ " + arrow, cx + 0.28, 4.50, 3.38, 0.32, size=8.9, color=SKY, bold=True)
        add_text(slide, desc, cx + 0.18, 5.00, 3.58, 1.80, size=9.8, color=MUTED, line_spacing=1.28)

    add_footer(slide, 2)


def build_s03_pain_points(slide, bg):
    add_full_bg(slide, bg)
    add_header(
        slide,
        "02 真实痛点与行业空白",
        "现有纯软件大模型分诊存在三大致命短板：缺体征、易降级、问完即忘",
        "深夜两点突发不适，家属和老人最急的不是泛泛医学百科，而是“客观监测 + 绝不误判 + 精准导航”。",
        RED
    )

    pains = [
        ("痛点 01 · 缺乏客观体征", "老人爱硬扛、幼儿说不清，纯靠嘴说极易漏判",
         "独居老人常说“没事就是有点累”，婴幼儿深夜骤发高烧难以自述，术后老人隐匿体温/体液异常肉眼难察觉——纯软件问诊看不到真实生理信号。", RED),
        ("痛点 02 · 大模型幻觉与顺从降级", "回答冗长且极易被情绪带偏，把心梗降成“在家观察”",
         "通用大模型存在顺从偏差：家属随口一句“好像没那么痛，明天再去行不行”，普通 ChatBot 极易妥协降级；或机械复读“马上去医院”毫无居家安全指导。", ORANGE),
        ("痛点 03 · 问完即忘、无法持续进化", "不懂患者慢病用药史，系统能力原地踏步",
         "每次使用都要重新填写高血压、抗凝药、过敏史与既往跌倒史；同时缺乏临床专家在环的脱敏难例回流机制，方言与新药覆盖难以安全迭代。", GOLD),
    ]
    for i, (k, h, b, col) in enumerate(pains):
        py = 2.08 + i * 1.62
        add_round(slide, 0.58, py, 7.25, 1.44, PANEL, 0.12, col, 0.30, line_w=1.3)
        add_rect(slide, 0.58, py, 0.09, 1.44, col, 0.0)
        add_text(slide, k, 0.82, py + 0.14, 3.2, 0.24, size=9.5, color=col, bold=True)
        add_text(slide, h, 0.82, py + 0.40, 6.80, 0.34, size=14.2, color=WHITE, bold=True)
        add_text(slide, b, 0.82, py + 0.80, 6.80, 0.54, size=10.0, color=MUTED, line_spacing=1.24)

    # 右侧：三大深夜典型危机实景
    add_round(slide, 8.10, 2.08, 4.65, 4.68, PANEL_DARK, 0.10, TEAL, 0.28)
    add_text(slide, "衢州深夜三大真实高焦虑场景", 8.34, 2.28, 4.2, 0.32, size=13.5, color=TEAL, bold=True)

    cases = [
        ("👴 银发独居 / 术后居家康复", "“心口窝堵得慌直冒冷汗”或“吃氯吡格雷滑倒”——不知该叫 120 还是扛到天亮，更缺乏手腕/头巾实时心率与冷汗预警。", RED),
        ("👶 婴幼儿童（≤6岁）夜间突发", "“3岁娃趁大人不注意误服降压药”或“4岁高烧39.5℃精神发蔫”——家长慌乱不敢乱用药，急需儿科急诊明确指引。", ORANGE),
        ("🧳 来衢过夜文旅宾客", "逛完水亭门、孔庙吃完“三头一掌”鲜辣回民宿突发过敏或摔倒磕头——人生地不熟，不知去市人民医院还是杨继洲医院。", GOLD),
    ]
    for i, (ct, cb, cc) in enumerate(cases):
        cy = 2.74 + i * 1.28
        add_round(slide, 8.32, cy, 4.20, 1.14, RGBColor(9, 32, 54), 0.12, cc, 0.30)
        add_text(slide, ct, 8.48, cy + 0.10, 3.90, 0.26, size=10.6, color=cc, bold=True)
        add_text(slide, cb, 8.48, cy + 0.40, 3.90, 0.66, size=9.2, color=MUTED, line_spacing=1.22)

    add_footer(slide, 3)


def build_s04_architecture(slide, bg):
    add_full_bg(slide, bg)
    add_header(
        slide,
        "03 一核双端架构 × 8-Agent 临床推理协同平台",
        "患者端分诊康养 × 临床协同端 8-Agent 接力（19科室 / 584病 / 837检）",
        "统一 CaseState 中心病例状态 + 0.06ms 确定性引擎 + 水凝胶体征接入，1:1 映射网易智企全家桶。",
        TEAL
    )

    # 顶部：一核双端架构双卡对比
    add_round(slide, 0.58, 2.00, 5.96, 1.48, PANEL_DARK, 0.10, TEAL, 0.28, line_w=1.4)
    add_rect(slide, 0.58, 2.00, 5.96, 0.06, TEAL, 0.0)
    add_text(slide, "端 A · 面向公众/家庭「患者端分诊与康养」", 0.78, 2.14, 5.56, 0.28, size=12.0, color=TEAL, bold=True)
    add_text(
        slide,
        "· 入口：门户主页 + 深夜急救分诊（triage.html）+ 三衢康养学堂与互动顾问（wellness.html）\n"
        "· 能力：水凝胶体征接入 + 0.06ms 直通 120 + DeepSeek 多轮护理 + 养生茶/针灸/轻训练问答\n"
        "· 边界：严守不诊断/不开药，康养问答前置 0.06ms 急症熔断器，高危急症零商业纯净救援",
        0.78, 2.48, 5.56, 0.90, size=9.1, color=MUTED, line_spacing=1.28
    )

    add_round(slide, 6.78, 2.00, 5.96, 1.48, PANEL_DARK, 0.10, GOLD, 0.28, line_w=1.4)
    add_rect(slide, 6.78, 2.00, 5.96, 0.06, GOLD, 0.0)
    add_text(slide, "端 B · 面向执业医师「8-Agent 临床推理协同端」", 6.98, 2.14, 5.56, 0.28, size=12.0, color=GOLD, bold=True)
    add_text(
        slide,
        "· 入口：8-Agent 临床推理工作台（clinical.html）+ 实时 SSE 审计事件流\n"
        "· 能力：19 科室/584 疾病 Skill 鉴别 + 837 目录守门过滤 + 双专科并行 + Safety Gate 驳回权\n"
        "· 边界：检查结果强制人工录入（绝不伪造），输出供执业医师复核的结构化临床报告",
        6.98, 2.48, 5.56, 0.90, size=9.1, color=MUTED, line_spacing=1.28
    )

    # 中部：8-Agent 完整接力流水线可视化（核心亮点）
    add_round(slide, 0.58, 3.64, 12.16, 2.02, PANEL, 0.10, SKY, 0.30, line_w=1.4)
    add_text(
        slide,
        "核心引擎 · 8 个独立智能体围绕 CaseState 接力协作（已实机接入 DeepSeek + 后端 SSE 事件流）",
        0.78, 3.76, 11.70, 0.26, size=11.0, color=WHITE, bold=True
    )

    agents_8 = [
        ("① 分诊", "0.06ms 规则锁\n19 科室路由", TEAL),
        ("② 问诊", "信息差驱动\n每轮 2–3 问", SKY),
        ("③ 鉴别", "584 疾病 Skill\n鉴别矩阵", SKY),
        ("④ 检查", "837 目录过滤\n人工录入结果", GOLD),
        ("⑤ 双专科", "专科 A || B\n双线程并行", TEAL),
        ("⑥ 主治", "一致项/冲突项\n综合处置草案", SKY),
        ("⑦ 安全", "Safety Gate\n真驳回+修订", RED),
        ("⑧ 审计", "SSE 全程留痕\n可复盘报告", GREEN),
    ]
    for i, (aname, adesc, acol) in enumerate(agents_8):
        ax = 0.78 + i * 1.48
        add_round(slide, ax, 4.12, 1.38, 1.36, RGBColor(7, 24, 44), 0.10, acol, 0.26, line_w=1.3)
        add_rect(slide, ax, 4.12, 1.38, 0.055, acol, 0.0)
        add_text(slide, aname, ax + 0.04, 4.24, 1.30, 0.28, size=11.0, color=acol, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, adesc, ax + 0.05, 4.58, 1.28, 0.80, size=8.4, color=MUTED, line_spacing=1.24, align=PP_ALIGN.CENTER)
        if i < 7:
            add_text(slide, "→", ax + 1.37, 4.62, 0.14, 0.26, size=10.0, color=GOLD, bold=True, align=PP_ALIGN.CENTER)

    # 底部：网易智企全家桶 1:1 映射条
    add_round(slide, 0.58, 5.84, 12.16, 1.12, RGBColor(10, 26, 48), 0.08, GOLD, 0.28, line_w=1.4)
    add_text(slide, "网易智企产品矩阵 1:1 行业落地映射", 0.78, 5.94, 4.5, 0.26, size=11.0, color=GOLD, bold=True)
    ne_items = [
        ("网易智企 · 云信（帝王蟹）", "AI 网关低延迟语音接入 + 融合通信一键直呼 120 与家属通知", TEAL),
        ("网易智企 · CodeWave", "可视化编排 8-Agent 接力流 + 确定性规则节点 + Safety 驳回修订回环", SKY),
        ("网易智企 · 易盾审核智能体", "协同 Safety Gate 核查过敏/禁忌/越权荐药，防幻觉与 Prompt 注入", GREEN),
    ]
    for i, (nt, nb, nc) in enumerate(ne_items):
        nx = 0.78 + i * 3.98
        add_text(slide, "● " + nt, nx, 6.24, 3.80, 0.24, size=10.2, color=nc, bold=True)
        add_text(slide, nb, nx, 6.49, 3.80, 0.40, size=8.6, color=MUTED, line_spacing=1.18)

    add_footer(slide, 4)


def build_s05_academic_papers(slide, bg):
    """重磅专页：展示张虎林教授（顾问）与刘雪宇副教授（指导老师）的真实顶刊/顶会官网截图 + 头衔 + 成果转化里程碑"""
    add_full_bg(slide, bg)
    add_header(
        slide,
        "04 产学研顶刊底座 · 专家背书与成果转化路线",
        "太原理工大学双学院顶尖学者联合护航：柔性传感硬件 × AI 医学算法",
        "左：顾问张虎林教授（Nature Communications 顶刊实证，成果转化中）；右：指导老师刘雪宇副教授（CVPR 2025 顶会实证）。",
        GOLD
    )

    # ---- 左栏：张虎林教授（顾问）----
    add_round(slide, 0.55, 1.98, 6.02, 5.02, PANEL_DARK, 0.10, GOLD, 0.28, line_w=1.4)
    add_chip(slide, "项目顾问 · 柔性硬件底座", 0.74, 2.12, 2.25, GOLD)
    add_text(slide, "张虎林 教授", 3.12, 2.10, 3.25, 0.36, size=18, color=WHITE, bold=True)
    add_text(
        slide,
        "太原理工大学集成电路学院 教授 · 博士生导师 · 学院学术委员会主任\n"
        "全球前 2% 顶尖科学家 · 山西省自然科学二等奖（第一完成人）",
        0.74, 2.52, 5.64, 0.44, size=8.9, color=MUTED, line_spacing=1.22
    )

    # 镶入 Nature Communications 官方实拍高清截图
    add_round(slide, 0.74, 3.00, 5.64, 2.52, WHITE, 0.0, GOLD, 0.20, line_w=1.2)
    add_pic_fit(slide, PAPER_DIR / "zhang_nature_comm_clean.png", 0.78, 3.04, 5.56, 2.44)

    add_text(
        slide,
        "代表顶刊：Nature Communications (2026, 24k 访问/93 引用) · Adv. Funct. Mater. (2026) · Adv. Sci. (2025)\n"
        "核心原理：PVA 双离子通道水凝胶集成压电/摩擦电/塞贝克热电自供能，可直驱端侧单片机并同步传感。",
        0.74, 5.60, 5.64, 0.56, size=8.4, color=MUTED, line_spacing=1.24
    )
    add_round(slide, 0.74, 6.22, 5.64, 0.64, RGBColor(26, 36, 18), 0.10, GOLD, 0.22)
    add_text(
        slide,
        "🚀 成果转化路线（当前已进入转化阶段）：\n"
        "预计 6 个月内完成腕贴/头巾 MVP 研发  →  1 年内取得可穿戴智能医疗设备小试报告",
        0.88, 6.30, 5.36, 0.50, size=8.9, color=GOLD, bold=True, line_spacing=1.24
    )

    # ---- 右栏：刘雪宇副教授（指导老师）----
    add_round(slide, 6.76, 1.98, 6.02, 5.02, PANEL_DARK, 0.10, TEAL, 0.28, line_w=1.4)
    add_chip(slide, "指导老师 · AI 与医学算法", 6.95, 2.12, 2.28, TEAL)
    add_text(slide, "刘雪宇 副教授", 9.35, 2.10, 2.50, 0.36, size=18, color=WHITE, bold=True)
    add_text(
        slide,
        "太原理工大学人工智能学院 预聘副教授 · 硕士生导师\n"
        "山西省优秀博士学位论文获得者 · 山西省人工智能青年突击队骨干",
        6.95, 2.52, 4.90, 0.44, size=8.9, color=MUTED, line_spacing=1.22
    )
    # 右上角放刘雪宇副教授圆形头像
    avatar_p = PAPER_DIR / "liu_avatar.png"
    if avatar_p.exists():
        slide.shapes.add_picture(str(avatar_p), Inches(11.86), Inches(2.08), width=Inches(0.76), height=Inches(0.76))

    # 镶入 CVPR 2025 官方实拍高清截图
    add_round(slide, 6.95, 3.00, 5.64, 2.52, WHITE, 0.0, TEAL, 0.20, line_w=1.2)
    add_pic_fit(slide, PAPER_DIR / "liu_cvpr_2025_clean.png", 6.99, 3.04, 5.56, 2.44)

    add_text(
        slide,
        "代表顶会与期刊：CVPR 2025 (pp. 4332-4342，山西省首次第一作者发表 CVPR 历史性突破)\n"
        "医学交叉成果：合作发表于《海军军医大学学报》等权威医学核心期刊（计算病理与医学图像智能分析）。",
        6.95, 5.60, 5.64, 0.56, size=8.5, color=MUTED, line_spacing=1.24
    )
    add_round(slide, 6.95, 6.22, 5.64, 0.64, RGBColor(6, 36, 48), 0.10, TEAL, 0.22)
    add_text(
        slide,
        "🧠 对《南孔医晓》的核心算法指导：\n"
        "多模态医学信息融合 · 自适应提示优化（Prompt Optimization） · 安全可控的辅助分诊与演化评测框架",
        7.09, 6.30, 5.36, 0.50, size=8.9, color=TEAL, bold=True, line_spacing=1.24
    )

    add_footer(slide, 5)


def build_s05b_hydrogel_mechanism(slide, bg):
    """新增硬核技术专页：讲透 PVA 双离子通道自供能水凝胶传感原理 vs 市面普通手环（拒绝“贴牌物理 AI”）"""
    add_full_bg(slide, bg)
    add_header(
        slide,
        "05 原创硬件护城河 · PVA 双离子通道自供能水凝胶机理",
        "绝非通用手环拼装：压电 + 摩擦电 + 塞贝克热电三合一自供能直驱单片机",
        "源自张虎林教授课题组顶刊机理论证——从分子级双离子通道到端侧低功耗单片机自供能，彻底破解老人忘充电漏测痛点。",
        GOLD
    )

    # 左栏：三大核心物理与材料创新（通俗易懂又极具学术厚度）
    pillars = [
        (
            "01  高生物相容性 · PVA 柔顺水凝胶基底",
            "对比传统刚性电极与其他水凝胶，聚乙烯醇（PVA）水凝胶具备优异生物相容性、柔顺亲肤与低致敏特性，让银发长辈与术后康复人群整夜无感佩戴、不易闷痒脱落。",
            TEAL
        ),
        (
            "02  双离子通道 × Fe³⁺/Fe²⁺ 氧化还原电位差 × 电荷中心偏移",
            "水凝胶内部构建双离子传导通道，利用铁离子（Fe³⁺）与亚铁离子（Fe²⁺）之间的电势差，以及受力形变时的正负电荷中心偏移，高效收集人体微弱生物电信号。",
            SKY
        ),
        (
            "03  三重发电机制集成 · 自供能直驱端侧单片机（MCU）",
            "单块 PVA 水凝胶集成「压电效应（脉搏/微动）+ 摩擦电效应（贴合摩擦）+ 热电/塞贝克效应（体表温差）」，实现自发电即自传感，直接为端侧小型算力单片机供能！",
            GOLD
        ),
    ]
    for i, (pt, pb, col) in enumerate(pillars):
        py = 2.02 + i * 1.32
        add_round(slide, 0.58, py, 6.85, 1.18, PANEL_DARK, 0.10, col, 0.28, line_w=1.4)
        add_rect(slide, 0.58, py, 0.08, 1.18, col, 0.0)
        add_text(slide, pt, 0.80, py + 0.12, 6.45, 0.30, size=11.8, color=col, bold=True)
        add_text(slide, pb, 0.80, py + 0.46, 6.45, 0.64, size=9.2, color=MUTED, line_spacing=1.24)

    # 右栏：降维打击对比矩阵（为什么别人抄不走）
    add_round(slide, 7.64, 2.02, 5.10, 3.82, PANEL, 0.10, TEAL, 0.28, line_w=1.4)
    add_text(slide, "核心壁垒对比：原创传感底座 vs 市面普通设备", 7.84, 2.18, 4.70, 0.30, size=11.6, color=WHITE, bold=True)

    rows = [
        ("供电模式", "压电+摩擦电+塞贝克热电自供能，直驱端侧单片机", "依赖电池频繁充电，老人忘充即失效"),
        ("传感维度", "自发电即自传感：体温 / 脉搏心率 / 汗液体液解耦", "多为单一光学心率，缺体液冷汗信号"),
        ("贴肤体验", "PVA 高生物相容性柔性电子皮肤，整夜无感佩戴", "硬质表带或金属电极，夜间易闷痒摘除"),
        ("技术壁垒", "Nature Comm. 顶刊课题实证，具备原创专利护城河", "采购通用消费手环拼装，极易同质化"),
    ]
    # 表头
    add_round(slide, 7.82, 2.56, 4.74, 0.34, RGBColor(10, 42, 66), 0.06, SKY, 0.20)
    add_text(slide, "维度", 7.90, 2.62, 0.78, 0.22, size=8.6, color=SKY, bold=True)
    add_text(slide, "南孔医晓 · PVA 自供能水凝胶", 8.70, 2.62, 2.08, 0.22, size=8.6, color=GOLD, bold=True)
    add_text(slide, "市面通用穿戴/贴片", 10.82, 2.62, 1.66, 0.22, size=8.6, color=DIM, bold=True)

    for i, (dim, ours, other) in enumerate(rows):
        ry = 2.98 + i * 0.70
        add_round(slide, 7.82, ry, 4.74, 0.62, PANEL_DARK, 0.08, SKY, 0.18)
        add_text(slide, dim, 7.90, ry + 0.18, 0.78, 0.26, size=8.8, color=TEAL, bold=True)
        add_text(slide, ours, 8.70, ry + 0.08, 2.08, 0.48, size=8.1, color=WHITE, line_spacing=1.18)
        add_text(slide, other, 10.82, ry + 0.08, 1.66, 0.48, size=8.0, color=DIM, line_spacing=1.18)

    # 底部全宽震撼总结条
    add_round(slide, 0.58, 6.04, 12.16, 0.86, RGBColor(26, 36, 18), 0.10, GOLD, 0.25, line_w=1.4)
    add_text(
        slide,
        "⚡ 物理 AI 的真正门槛在于底层材料与信号链路：PVA 双离子通道自供能水凝胶 + 端侧单片机 + 0.06ms 确定性规则引擎，\n"
        "     将“科研级前沿材料创新”直接转化为守护 3 亿银发群体深夜安全的不可替代护城河！（半年 MVP · 一年小试报告）",
        0.80, 6.18, 11.72, 0.60, size=10.2, color=GOLD, bold=True, line_spacing=1.30
    )

    add_footer(slide, 6)


def build_s06_safety_engine(slide, bg):
    add_full_bg(slide, bg)
    add_header(
        slide,
        "06 确定性护栏 × Safety Gate 真实驳回权",
        "安全不是提示，是流程：0.06ms 前置直判 + 结论前强制驳回修订",
        "前端确定性引擎 CN-QZ-RULES v1.1 与临床协同端 Safety Gate 双重锁死，杜绝急症降级与致命用药冲突。",
        TEAL
    )

    cards = [
        ("16 组红旗 + 否定作用域精控", "生命体征危象采用否定豁免；中文“不小心/不注意误服”防误杀；等长不确定词掩码杜绝索引偏移；“血已止住”后向停止词防误报。", RED),
        ("“一老一小”双向年龄 + 水凝胶融合", "≥75 岁高龄放大保护；≤6 岁误服成人药直通 120（R03-EM-09）、≥39℃ 高热直奔儿科急诊；融合贴片心率/体温/冷汗（R08-HW）破解老人硬扛。", GOLD),
        ("837 目录守门 + 禁止伪造检验数据", "检查规划严格受 837 项标准目录约束（必要/鉴别/避免三清单），实时过滤目录外过度检查；强制等待人工录入检查结果，系统绝不编造指标。", TEAL),
        ("Safety Gate 真实驳回权（Veto 闭环）", "核查用药前置禁忌（如硝酸酯类未排除 PDE-5 抑制剂 [precondition_0]）、过敏原冲突与急症降级：第 1 轮真驳回退回主治修订 → 第 2 轮复审通过。", GREEN),
    ]
    for i, (t_head, t_body, col) in enumerate(cards):
        col_i = i % 2
        row_i = i // 2
        cx = 0.58 + col_i * 6.18
        cy = 2.08 + row_i * 1.98
        add_round(slide, cx, cy, 5.98, 1.80, PANEL, 0.12, col, 0.30, line_w=1.3)
        add_rect(slide, cx, cy, 0.08, 1.80, col, 0.0)
        add_text(slide, t_head, cx + 0.24, cy + 0.18, 5.55, 0.34, size=14.2, color=col, bold=True)
        add_text(slide, t_body, cx + 0.24, cy + 0.60, 5.55, 1.06, size=10.2, color=MUTED, line_spacing=1.30)

    add_round(slide, 0.58, 6.14, 12.16, 0.78, RGBColor(46, 12, 22), 0.12, RED, 0.25, line_w=1.4)
    add_text(
        slide,
        "🔒 llm_override_allowed = false  ｜  105/105 跨端零误差（0.06ms）  ｜  Safety Gate 实测：第 1 轮 REJECTED → 修订 → 第 2 轮 APPROVED",
        0.72, 6.38, 11.90, 0.32, size=10.9, color=WHITE, bold=True, align=PP_ALIGN.CENTER
    )
    add_footer(slide, 7)


def build_s07_dual_flywheel(slide, bg):
    add_full_bg(slide, bg)
    add_header(
        slide,
        "07 护城河 · 双飞轮持续进化架构",
        "越用越懂全家（长期健康记忆） × 越用越准不漂移（临床受控自进化）",
        "医疗 AI 严禁黑盒在线乱微调；我们通过“个体纵向记忆 + 临床专家在环（HITL）进化池”实现安全可控进化。",
        GREEN
    )

    # 左栏：飞轮一
    add_round(slide, 0.58, 2.08, 5.96, 4.78, PANEL_DARK, 0.10, TEAL, 0.28, line_w=1.4)
    add_chip(slide, "飞轮一 · 面向患者与家庭", 0.80, 2.26, 2.35, TEAL)
    add_text(slide, "家庭长期健康记忆档案（越用越懂全家）", 0.80, 2.72, 5.50, 0.38, size=15.5, color=WHITE, bold=True)
    f1_items = [
        ("PIPL 自主可控", "默认支持一键开关「长期记忆模式」或「阅后即焚模式」，随时一键彻底销毁全部数据。"),
        ("纵向时间线沉淀", "记录一老一小慢病（如冠心病支架术后）、长期用药（氯吡格雷）、过敏史与历次夜间记录。"),
        ("千人千面安全叠加", "张大伯下次只需说“又头晕了想吃阿莫西林”，系统自动叠加青霉素过敏拦截 + 关联前天滑倒史。"),
        ("急诊 10 秒病史摘要", "一键生成含年龄、过敏、长期用药、贴片实测体征与主诉的精炼摘要，到医院直接给医生看。"),
    ]
    for i, (ft, fb) in enumerate(f1_items):
        fy = 3.24 + i * 0.86
        add_round(slide, 0.80, fy, 5.50, 0.76, PANEL, 0.14, SKY, 0.32)
        add_text(slide, ft, 0.96, fy + 0.09, 1.60, 0.24, size=9.6, color=TEAL, bold=True)
        add_text(slide, fb, 2.58, fy + 0.08, 3.60, 0.62, size=8.9, color=MUTED, line_spacing=1.20)

    # 右栏：飞轮二
    add_round(slide, 6.78, 2.08, 5.96, 4.78, PANEL_DARK, 0.10, GOLD, 0.28, line_w=1.4)
    add_chip(slide, "飞轮二 · 面向系统与临床", 7.00, 2.26, 2.35, GOLD)
    add_text(slide, "临床受控自进化飞轮（越用越准零漂移）", 7.00, 2.72, 5.50, 0.38, size=15.5, color=WHITE, bold=True)
    f2_items = [
        ("Step 1 · 脱敏难例捕获", "每轮对话支持点击「🚩 标记难例」，系统自动剥离身份信息（仅留年龄段）写入 evolution_pool.jsonl。"),
        ("Step 2 · 临床专家签核", "衢州急诊与全科医师定期复核方言口语、新型老年用药与复杂症状组合，杜绝错误样本污染。"),
        ("Step 3 · 规则与测试扩容", "签核后合入单一事实源 rules_definition.json 与回归矩阵（已从 93 例进化至 105 例，持续扩容）。"),
        ("Step 4 · 100% 回归放行", "自动生成前端 engine.js 并跑通 Python/JS 100% 双端对拍与新 SHA-256 指纹校验方可上线。"),
    ]
    for i, (ft, fb) in enumerate(f2_items):
        fy = 3.24 + i * 0.86
        add_round(slide, 7.00, fy, 5.50, 0.76, PANEL, 0.14, GOLD, 0.32)
        add_text(slide, ft, 7.16, fy + 0.09, 1.72, 0.24, size=9.4, color=GOLD, bold=True)
        add_text(slide, fb, 8.92, fy + 0.08, 3.46, 0.62, size=8.9, color=MUTED, line_spacing=1.20)

    add_footer(slide, 8)


def build_s08_isolation_and_path(slide, bg):
    add_full_bg(slide, bg)
    add_header(
        slide,
        "08 双库物理隔离与“急症零商业”红线",
        "584 疾病临床库物理隔离，精准对齐衢州分级医疗地标",
        "治疗方案与处方剂量严禁流入患者链路；高危急症页面硬隐藏全部文化与消费入口，敬畏生命。",
        SKY
    )

    # 左：双库隔离
    add_round(slide, 0.58, 2.08, 5.20, 4.78, PANEL_DARK, 0.10, SKY, 0.28)
    add_text(slide, "双库物理隔离架构", 0.82, 2.26, 4.6, 0.34, size=15, color=TEAL, bold=True)

    add_round(slide, 0.82, 2.74, 4.72, 1.82, RGBColor(6, 38, 54), 0.08, GREEN, 0.25, line_w=1.3)
    add_text(slide, "✅ 患者端安全检索库（唯一准入 RAG）", 1.00, 2.88, 4.36, 0.28, size=11.0, color=GREEN, bold=True)
    add_text(
        slide,
        "· patient_safe_kb.md：通俗症状与红旗警示科普\n"
        "· navigation_rules.md：衢州四级分级就医与一老一小规则\n"
        "· medical_safety_rules.md：七项安全硬约束与驳回清单",
        1.00, 3.24, 4.36, 1.18, size=9.6, color=MUTED, line_spacing=1.35
    )

    add_round(slide, 0.82, 4.76, 4.72, 1.82, RGBColor(44, 14, 22), 0.08, RED, 0.25, line_w=1.3)
    add_text(slide, "🩺 临床参考库（患者端隔离 · 专供 8-Agent 协同端）", 1.00, 4.90, 4.36, 0.28, size=10.6, color=RED, bold=True)
    add_text(
        slide,
        "· clinical_reference/：19 科室 / 584 疾病 / 837 检查项\n"
        "· 严禁流入面向患者的公开分诊对话链路\n"
        "· 专供医生辅助 8-Agent 临床推理端与 Safety Gate 禁忌核对",
        1.00, 5.26, 4.36, 1.18, size=9.6, color=MUTED, line_spacing=1.35
    )

    # 右：衢州分级就医与急症零商业隔离矩阵
    add_round(slide, 6.02, 2.08, 6.72, 4.78, PANEL_DARK, 0.10, GOLD, 0.28)
    add_text(slide, "衢州分级医疗映射 × “急症零商业”硬隔离", 6.26, 2.26, 6.24, 0.34, size=15, color=GOLD, bold=True)

    tiers = [
        ("EMERGENCY", "立即拨打 120 急救（严禁自驾）", "⛔ 0 商业 · 0 文化装饰，纯生命救援通道", RED),
        ("HIGH", "今晚前往衢州市人民医院（四省边际中心医院）急诊 / 儿科急诊", "⛔ 0 商业 · 聚焦安全陪护、测血压与病史交接", ORANGE),
        ("MEDIUM", "24–48h 社区卫生服务中心 / 衢州市中医医院（杨继洲医院）", "✅ 安全放行 · 温和提供三衢康养学堂入口", SKY),
        ("LOW", "互联网医院线上问诊或严格按指标居家观察", "✅ 安全放行 · 联动《论语》食养与节气调摄", GREEN),
        ("INSUFFICIENT", "拨打 12320 卫生热线或就近急诊预检（禁止自动判低）", "⛔ 0 商业 · 引导补充症状或专业电话核实", DIM),
    ]
    for i, (tk, tpath, tcom, tcol) in enumerate(tiers):
        ty = 2.74 + i * 0.78
        add_round(slide, 6.24, ty, 6.28, 0.68, PANEL, 0.12, tcol, 0.30)
        add_text(slide, tk, 6.38, ty + 0.18, 1.32, 0.28, size=9.5, color=tcol, bold=True)
        add_text(slide, tpath, 7.74, ty + 0.08, 4.65, 0.26, size=9.6, color=WHITE, bold=True)
        add_text(slide, tcom, 7.74, ty + 0.36, 4.65, 0.24, size=8.4, color=MUTED)

    add_footer(slide, 9)


def build_s09_live_demo(slide, bg):
    add_full_bg(slide, bg)
    add_header(
        slide,
        "09 实机运行界面全景 · 一核双端真实 DeepSeek 实拍",
        "非概念图！全部界面已接入真实 DeepSeek 与 0.06ms 规则引擎实机跑通",
        "单命令 python server.py 一键启动（零第三方依赖），涵盖深夜急救分诊、三衢康养智能顾问与 8-Agent 临床推理三大实景界面。",
        TEAL
    )

    shots = [
        (
            "① 深夜急救分诊（患者端 · 零商业）",
            UI_SHOT_DIR / "ui_triage_crop.png",
            "· 实拍：72岁长辈胸闷 + 水凝胶 132bpm 冷汗\n"
            "· 1.01ms 锁死 EMERGENCY 直通 120（不可降级）\n"
            "· 同步输出 DeepSeek 护理要点与 10 秒病史摘要",
            "★ 软硬联动破硬扛 · 105/105 规则零漂移",
            RED
        ),
        (
            "② 三衢康养学堂 · 智能顾问（非急症）",
            UI_SHOT_DIR / "ui_wellness_crop.png",
            "· 实拍：实时问“冬天喝什么衢州养生茶/慢病禁忌”\n"
            "· 结构化推常山胡柚茶、杨继洲医院与水亭门步道\n"
            "· 含 4 大专题 24 图卡 + 0.06ms 急症跨栏熔断",
            "★ 语音问康养促消费 · 误问急症 0.6ms 秒熔断",
            GOLD
        ),
        (
            "③ 8-Agent 临床推理协同端（医生辅助）",
            UI_SHOT_DIR / "ui_clinical_crop.png",
            "· 实拍：56岁胸痛病例，9 次模型调用 / 17,842 Tokens\n"
            "· 8 智能体全接力 + 837 目录过滤 + 双专科并行\n"
            "· 右栏实证：Safety Gate 第 1 轮驳回 → 第 2 轮通过",
            "★ 安全不是提示，是流程（真实 Veto 闭环）",
            GREEN
        ),
    ]
    for i, (stitle, img_p, sdesc, shl, col) in enumerate(shots):
        dx = 0.54 + i * 4.14
        add_round(slide, dx, 2.00, 3.98, 4.98, PANEL_DARK, 0.10, col, 0.30, line_w=1.4)
        add_rect(slide, dx, 2.00, 3.98, 0.06, col, 0.0)
        add_text(slide, stitle, dx + 0.14, 2.14, 3.70, 0.28, size=11.0, color=col, bold=True)

        # 实机高清截图画框
        add_round(slide, dx + 0.14, 2.48, 3.70, 2.52, RGBColor(6, 16, 30), 0.0, col, 0.25, line_w=1.1)
        if img_p.exists():
            add_pic_fit(slide, img_p, dx + 0.18, 2.52, 3.62, 2.44)

        add_text(slide, sdesc, dx + 0.16, 5.10, 3.66, 1.12, size=8.9, color=MUTED, line_spacing=1.28)
        add_round(slide, dx + 0.14, 6.30, 3.70, 0.52, RGBColor(7, 32, 52), 0.06, col, 0.25)
        add_text(slide, shl, dx + 0.22, 6.42, 3.54, 0.28, size=8.6, color=col, bold=True, align=PP_ALIGN.CENTER)

    add_footer(slide, 10)


def build_s10_economy(slide, bg):
    add_full_bg(slide, bg)
    add_header(
        slide,
        "10 地方经济闭环 · 银发经济与农文旅康养融合",
        "“公益生命守护 → 信任沉淀 → 三衢康养消费”四步增长飞轮",
        "立足衢州真实文化与地标产业，让每一张免费铺设的夜间守护码，成为带动本地消费的温暖入口。",
        GOLD
    )

    steps = [
        ("01", "酒店 / 社区免费铺码", "水亭门、孔庙周边酒店民宿与社区康养驿站免费铺设“南孔医晓有礼守护码”与示范水凝胶贴片。", TEAL),
        ("02", "安全感提升过夜率", "外地游客和长三角银发康养团敢带老人小孩过夜、敢尝“三头一掌”鲜辣特色菜，显著提升留宿体验。", SKY),
        ("03", "康养顾问 + 非遗体验", "通过「三衢康养智能顾问」随时问针灸、茶饮与银发轻训练，精准导流至杨继洲医院与针灸文化馆。", GREEN),
        ("04", "特产药膳伴手礼转化", "结合《论语》“不时不食”，吃辣解腻推荐常山胡柚“U系列”与“衢六味”药膳民宿，促本地消费。", GOLD),
    ]
    for i, (sn, st, sb, col) in enumerate(steps):
        sx = 0.58 + i * 3.08
        add_round(slide, sx, 2.08, 2.92, 2.52, PANEL_DARK, 0.10, col, 0.30, line_w=1.4)
        add_round(slide, sx + 0.18, 2.26, 0.54, 0.36, col, 0.0)
        add_text(slide, sn, sx + 0.18, 2.31, 0.54, 0.26, size=11, color=PANEL_DARK, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, st, sx + 0.18, 2.76, 2.56, 0.32, size=12.6, color=WHITE, bold=True)
        add_text(slide, sb, sx + 0.18, 3.16, 2.56, 1.32, size=9.6, color=MUTED, line_spacing=1.28)

    # 底部三方共赢价值卡
    wins = [
        ("🏛 政府与文旅价值", "擦亮“南孔圣地·衢州有礼”与“中国针灸城”双名片，把“一老一小”民生关怀转化为可见的城市治理标杆。", GOLD),
        ("🏥 康养与医疗价值", "构建三甲急诊防挤兑分流层：重症直通市人民医院，慢病与日间康复精准对接杨继洲医院与社区卫生服务中心。", TEAL),
        ("💼 商业可持续模式", "B2G（社区/银发驿站软硬采购）+ B2B（酒店文旅守护）+ 康养消费导流（针灸/胡柚与衢六味）。", GREEN),
    ]
    for i, (wt, wb, wc) in enumerate(wins):
        wx = 0.58 + i * 4.10
        add_round(slide, wx, 4.86, 3.94, 2.02, PANEL, 0.12, wc, 0.28)
        add_text(slide, wt, wx + 0.20, 5.04, 3.54, 0.32, size=12.5, color=wc, bold=True)
        add_text(slide, wb, wx + 0.20, 5.44, 3.54, 1.28, size=9.8, color=MUTED, line_spacing=1.30)

    add_footer(slide, 11)


def build_s11_verification(slide, bg):
    add_full_bg(slide, bg)
    add_header(
        slide,
        "11 工程实测验证与 PIPL 隐私合规",
        "105/105 跨端零误差实测 + 端到端全链路验证 + 零第三方依赖",
        "如实区分“已实测完成模块”与“硬件/临床转化规划”，绝不虚假宣称临床认证。",
        GREEN
    )

    # 左栏：实测清单
    add_round(slide, 0.58, 2.08, 6.20, 4.78, PANEL_DARK, 0.10, GREEN, 0.28)
    add_text(slide, "本地可一键复现的实测证据（2026-12-17）", 0.82, 2.26, 5.72, 0.32, size=14.2, color=GREEN, bold=True)
    tests = [
        ("✅ Python & JS 确定性引擎 105/105 零误差", "passed=105 failed=0，均耗 0.06ms，共享 SHA-256 指纹 e12ca0319ee23a4b"),
        ("✅ 8-Agent 临床推理 + Safety Gate 驳回实测", "19科室/584疾病/837目录过滤 + 双专科并行 + 第1轮 REJECTED→修订→第2轮 APPROVED"),
        ("✅ 后端 SSE 审计流 & 结构化报告实测", "33 条结构化交接事件实时推送回放，完整生成可验收临床协作报告 RPT-QZ"),
        ("✅ 硬件体征 + 长期记忆 + 动态升级 E2E", "腕贴 132bpm+冷汗直判 emergency；磕头 HIGH 动态升红 EMERGENCY；进化池入库"),
        ("✅ 纯 Python 零依赖部署 + 弱网兜底", "一条 python server.py 启动 4 页全栈应用，断网/无 Key 自动切换本地精编引擎"),
    ]
    for i, (tt, tb) in enumerate(tests):
        ty = 2.72 + i * 0.78
        add_round(slide, 0.82, ty, 5.72, 0.68, PANEL, 0.14, TEAL, 0.32)
        add_text(slide, tt, 0.98, ty + 0.08, 5.40, 0.24, size=10.2, color=TEAL, bold=True)
        add_text(slide, tb, 0.98, ty + 0.35, 5.40, 0.28, size=8.6, color=MUTED)

    # 右栏：PIPL 隐私保护
    add_round(slide, 7.02, 2.08, 5.72, 4.78, PANEL_DARK, 0.10, SKY, 0.28)
    add_text(slide, "《个人信息保护法》（PIPL）四重隐私护栏", 7.26, 2.26, 5.24, 0.32, size=14.2, color=SKY, bold=True)
    pipl = [
        ("1. 独立知情同意门", "进入前独立告知采集范围、模型传输边界与急症零商业承诺，未同意绝不收集数据。"),
        ("2. 最小化字段采集", "绝不收集真实姓名、身份证号、医保卡号、家庭住址或精确 GPS 定位，仅处理必要安全画像。"),
        ("3. 记忆可控与一键销毁", "长期健康档案支持随时关闭切回“阅后即焚”模式；结果页一键“撤回同意并清空”立即销毁内存。"),
        ("4. 进化数据严格去标识化", "临床进化样本池仅留存泛化年龄段（如 60-74）、脱敏症状片段与命中规则，严防隐私外泄。"),
    ]
    for i, (pt, pb) in enumerate(pipl):
        py = 2.74 + i * 0.98
        add_round(slide, 7.26, py, 5.24, 0.86, PANEL, 0.14, SKY, 0.32)
        add_text(slide, pt, 7.42, py + 0.10, 4.92, 0.26, size=10.4, color=GOLD, bold=True)
        add_text(slide, pb, 7.42, py + 0.40, 4.92, 0.42, size=8.9, color=MUTED, line_spacing=1.20)

    add_footer(slide, 12)


def build_s12_team_roadmap(slide, bg):
    add_full_bg(slide, bg)
    add_header(
        slide,
        "12 团队阵容、产学研路线图与致谢",
        "太原理工大学 · 团队 DeX —— 从可运行软硬原型走向衢州康养落地",
        "双学院顶级学者学术护航 + 核心实战团队高效交付，半年冲刺硬件 MVP、一年取得小试报告。",
        GOLD
    )

    # 左栏：导师与团队
    add_round(slide, 0.58, 2.04, 5.88, 4.86, PANEL_DARK, 0.10, TEAL, 0.28)
    add_text(slide, "学术导师与核心团队（太原理工大学）", 0.82, 2.22, 5.40, 0.32, size=14.0, color=TEAL, bold=True)

    # 顾问卡
    add_round(slide, 0.82, 2.64, 5.40, 0.88, RGBColor(20, 34, 50), 0.08, GOLD, 0.25)
    add_text(slide, "顾问 · 张虎林 教授", 0.98, 2.72, 5.10, 0.28, size=11.8, color=GOLD, bold=True)
    add_text(slide, "太原理工大学集成电路学院 教授 / 博导 / 学术委员会主任\n方向：柔性水凝胶多模态传感与可穿戴医疗监测（Nature Comm. 等）", 0.98, 3.02, 5.10, 0.44, size=8.6, color=MUTED, line_spacing=1.22)

    # 指导老师卡（带圆形头像）
    add_round(slide, 0.82, 3.64, 5.40, 0.92, RGBColor(8, 34, 52), 0.08, TEAL, 0.25)
    add_text(slide, "指导老师 · 刘雪宇 副教授", 0.98, 3.72, 4.20, 0.28, size=11.8, color=TEAL, bold=True)
    add_text(slide, "太原理工大学人工智能学院 预聘副教授 / 硕导\n方向：计算机视觉与医学数据分析（CVPR 2025 等）", 0.98, 4.02, 4.25, 0.44, size=8.6, color=MUTED, line_spacing=1.22)
    avatar_p = PAPER_DIR / "liu_avatar.png"
    if avatar_p.exists():
        slide.shapes.add_picture(str(avatar_p), Inches(5.36), Inches(3.72), width=Inches(0.74), height=Inches(0.74))

    # 团队 DeX 3人核心阵容卡片（宽行大气排布）
    add_text(slide, "核心研发与运营团队 · 团队 DeX", 0.82, 4.70, 5.40, 0.26, size=10.6, color=WHITE, bold=True)
    members = [
        ("刘宇轩", "项目负责人 · 产品与核心工程开发", GOLD),
        ("林燊", "核心工程开发 · 现场演讲与决赛路演", TEAL),
        ("张云策", "运营与生态合作 · 市场推广与文旅对接", SKY),
    ]
    for i, (mn, mr, mc) in enumerate(members):
        my = 5.04 + i * 0.56
        add_round(slide, 0.82, my, 5.40, 0.46, PANEL, 0.14, mc, 0.35)
        add_rect(slide, 0.82, my, 0.07, 0.46, mc, 0.0)
        add_text(slide, mn, 1.02, my + 0.10, 1.10, 0.26, size=11.0, color=mc, bold=True)
        add_text(slide, mr, 2.12, my + 0.11, 3.96, 0.24, size=9.6, color=WHITE, bold=False)

    # 右栏：三阶段清晰落地路线图 + 致谢金句
    add_round(slide, 6.70, 2.04, 6.04, 3.30, PANEL_DARK, 0.10, GOLD, 0.28)
    add_text(slide, "产学研落地与成果转化里程碑", 6.94, 2.22, 5.56, 0.32, size=14.0, color=GOLD, bold=True)

    milestones = [
        ("近期 · 1–3 个月", "对接网易智企（帝王蟹 / CodeWave / 易盾）云端生产部署；在衢州社区康养驿站与水亭门/孔庙周边酒店开展“有礼守护码”试点。", TEAL),
        ("中期 · 6 个月内", "联合张虎林教授课题组完成腕部水凝胶贴片 / 柔性智能头巾硬件 MVP 样机研发，打通蓝牙实时生理体征接入闭环。", GOLD),
        ("长期 · 1 年之内", "取得可穿戴智能医疗设备小试报告，携手衢州医院急诊与全科专家完成规则表临床签核，迈向规模化康养与慢病服务。", GREEN),
    ]
    for i, (mt, mb, mc) in enumerate(milestones):
        my = 2.66 + i * 0.86
        add_round(slide, 6.94, my, 5.56, 0.76, PANEL, 0.14, mc, 0.32)
        add_text(slide, mt, 7.10, my + 0.08, 1.55, 0.24, size=9.8, color=mc, bold=True)
        add_text(slide, mb, 8.66, my + 0.08, 3.72, 0.62, size=8.8, color=MUTED, line_spacing=1.20)

    # 致谢金句框
    add_round(slide, 6.70, 5.50, 6.04, 1.40, RGBColor(6, 36, 54), 0.08, TEAL, 0.22, line_w=1.4)
    add_text(
        slide,
        "承南孔“老者安之，少者怀之”之仁心，传针圣杨继洲济世之医脉\n"
        "愿做守在三衢万家灯火与八方游客身边的深夜安全哨！",
        6.94, 5.66, 5.56, 0.66, size=11.6, color=WHITE, bold=True, line_spacing=1.32
    )
    add_text(
        slide,
        "感谢各位评委老师审阅与指导！  ｜  《南孔医晓 YiXiao》 · 赛道 E TOP25 决赛",
        6.94, 6.42, 5.56, 0.28, size=10.2, color=GOLD, bold=True
    )

    add_footer(slide, 13)


def main() -> None:
    BG_DIR.mkdir(parents=True, exist_ok=True)
    bg_specs = [
        ("cover", "left"),
        ("paper", "full_dark"),
        ("safety", "full_dark"),
        ("agents", "full_dark"),
        ("knowledge", "full_dark"),
        ("paper", "full_dark"),
        ("safety", "full_dark"),
        ("roadmap", "full_dark"),
        ("knowledge", "full_dark"),
        ("paper", "full_dark"),
        ("roadmap", "full_dark"),
        ("agents", "full_dark"),
        ("cover", "full_dark"),
    ]
    bgs: List[Path] = []
    for idx, (img_key, mode) in enumerate(bg_specs, 1):
        out = BG_DIR / f"finals_bg_{idx:02d}.png"
        make_bg(IMAGES[img_key], out, mode)
        bgs.append(out)

    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    builders = [
        build_s01_cover,
        build_s02_culture_need,
        build_s03_pain_points,
        build_s04_architecture,
        build_s05_academic_papers,
        build_s05b_hydrogel_mechanism,
        build_s06_safety_engine,
        build_s07_dual_flywheel,
        build_s08_isolation_and_path,
        build_s09_live_demo,
        build_s10_economy,
        build_s11_verification,
        build_s12_team_roadmap,
    ]

    for fn, bg in zip(builders, bgs):
        slide = prs.slides.add_slide(blank)
        fn(slide, bg)

    prs.save(str(OUT_MAIN))
    print(f"OK -> {OUT_MAIN} ({OUT_MAIN.stat().st_size / 1024 / 1024:.2f} MB)")

    if OUT_MIRROR.parent.exists():
        shutil.copy2(OUT_MAIN, OUT_MIRROR)
        print(f"MIRROR -> {OUT_MIRROR}")


if __name__ == "__main__":
    main()
