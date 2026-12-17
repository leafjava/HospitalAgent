# -*- coding: utf-8 -*-
from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
ASSET_DIR = ROOT / "assets" / "generated"
BG_DIR = ASSET_DIR / "ppt_track_e_backgrounds"
OUT = ROOT / "医晓YiXiao_夜间急救分诊_赛道E路演PPT.pptx"

SLIDE_W = Inches(13.333333)
SLIDE_H = Inches(7.5)
W_PX, H_PX = 1600, 900

TEAL = RGBColor(46, 230, 214)
PANEL = RGBColor(6, 28, 46)
SKY = RGBColor(82, 196, 255)
GOLD = RGBColor(255, 200, 87)
WHITE = RGBColor(246, 252, 255)
MUTED = RGBColor(182, 210, 228)
DIM = RGBColor(122, 156, 180)
RED = RGBColor(255, 92, 119)
GREEN = RGBColor(52, 211, 153)
ORANGE = RGBColor(255, 154, 72)
FONT = "Microsoft YaHei"

FOOTER = "网易智企帝王蟹黑客松（衢州站） · 赛道 E（AI+ 自由命题） · 医晓 YiXiao · 2026-12-07"

IMAGES = {
    "cover": ASSET_DIR / "cover_medtech_command_center.png",
    "paper": ASSET_DIR / "paper_to_product_bridge.png",
    "agents": ASSET_DIR / "eight_agent_architecture.png",
    "knowledge": ASSET_DIR / "knowledge_base_network.png",
    "safety": ASSET_DIR / "safety_gate_audit.png",
    "roadmap": ASSET_DIR / "competition_impact_roadmap.png",
}

SLIDES = [
    {
        "kicker": "网易智企帝王蟹黑客松（衢州站） · 赛道 E（AI+ 自由命题）",
        "title": "医晓 YiXiao",
        "subtitle": "适老化夜间急救分诊与分级就医导航智能体（中国 / 衢州版）",
        "image": "cover",
        "side": "left",
        "kind": "cover",
    },
    {
        "kicker": "01 场景定位",
        "title": "聚焦衢州康养与基层社区：老年人夜间分诊最后一公里",
        "subtitle": "回答独居老人与家属深夜最急的三个问题：现在安不安全、要不要叫 120、该去哪就医。",
        "image": "paper",
        "side": "left",
        "kind": "three_rows",
        "rows": [
            ("民生刚需", "聚焦中国基层与衢州康养养老场景中的夜间突发不适，不做泛医学百科"),
            ("适老交付", "中文大字高对比行动卡，两步“一步一问”，支持语音输入与 0.9x 慢速朗读"),
            ("工程克制", "确定性代码规则引擎前置，LLM 只升不降；只做分诊导航，绝不替代医师诊断"),
        ],
    },
    {
        "kicker": "02 真实痛点",
        "title": "深夜突发不适的三重决策困境",
        "subtitle": "搜索越搜越慌，通用大模型易被诱导降级，急症窗口在犹豫中白白流失。",
        "image": "safety",
        "side": "left",
        "kind": "pain_cards",
    },
    {
        "kicker": "03 解决方案",
        "title": "六智能体协同，确定性规则引擎与证据审核双闸门",
        "subtitle": "专业分工与安全硬护栏结合，标准 JSON 契约可无缝接入网易智企 ClawHive 等平台。",
        "image": "cover",
        "side": "left",
        "kind": "agent_wheel",
    },
    {
        "kicker": "04 编排工作流",
        "title": "急症秒级直通 120，药物核查触发导航二次修订",
        "subtitle": "代码引擎毫秒定级，120 急救卡先行渲染、审计后台异步继续；用药冲突自动触发修订回环。",
        "image": "agents",
        "side": "left",
        "kind": "workflow",
    },
    {
        "kicker": "05 双库隔离",
        "title": "患者端安全库与 584 疾病临床参考库物理隔离",
        "subtitle": "治疗方案、具体药名与剂量严禁流入患者链路；患者端仅检索安全库与中国/衢州分级导航库。",
        "image": "knowledge",
        "side": "left",
        "kind": "knowledge",
    },
    {
        "kicker": "06 核心交付",
        "title": "适老化就医行动卡：听得懂、拿得走、不遗漏",
        "subtitle": "现在就做 / 去哪里 / 出门带什么 / 怎么向医生说 / 何时立刻叫 120 —— 一键慢速朗读。",
        "image": "knowledge",
        "side": "right",
        "kind": "action_card",
    },
    {
        "kicker": "07 安全双闸门",
        "title": "规则引擎单一事实源前置，七项硬约束审核后置",
        "subtitle": "信息不足严禁判低（转 12320 / 急诊预检）；引擎异常或超时强制保守回退高风险。",
        "image": "safety",
        "side": "right",
        "kind": "safety",
    },
    {
        "kicker": "08 实机演示路径",
        "title": "同一引擎，两条高危分级处置闭环",
        "subtitle": "夜间胸痛秒级直通 120 急救卡；误服双倍降压药触发三甲急诊与测血压修订卡。",
        "image": "paper",
        "side": "right",
        "kind": "role_bridge",
    },
    {
        "kicker": "09 实测验证",
        "title": "确定性引擎 93/93 实测通过，Python/JS 跨端零漂移",
        "subtitle": "覆盖危象否定豁免、复杂否定截断、药物过量三档、跌倒与抗凝药、过敏冲突与异常回退。",
        "image": "roadmap",
        "side": "left",
        "kind": "measured",
    },
    {
        "kicker": "10 架构与隐私合规",
        "title": "分级不出域 + 《个人信息保护法》（PIPL）最小化保护",
        "subtitle": "独立知情同意门、浏览器零落盘、一键撤回清除；支持弱网自动降级本地同源引擎。",
        "image": "agents",
        "side": "right",
        "kind": "arch_privacy",
    },
    {
        "kicker": "11 决赛计划与团队",
        "title": "从可运行原型到衢州基层康养落地闭环",
        "subtitle": "四位核心成员兼具全栈工程、算法规则与产业落地能力，决赛阶段完成云端联调与专家复核。",
        "image": "roadmap",
        "side": "left",
        "kind": "closing",
    },
]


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


def make_bg(image_path: Path, out_path: Path, side: str) -> None:
    img = px_crop_16_9(Image.open(image_path).convert("RGB"))
    img = ImageEnhance.Contrast(img).enhance(1.10)
    img = ImageEnhance.Color(img).enhance(1.04)
    img = ImageEnhance.Brightness(img).enhance(0.76)
    base = img.convert("RGBA")

    overlay = Image.new("RGBA", (W_PX, H_PX), (2, 14, 24, 78))
    base.alpha_composite(overlay)

    grad = Image.new("RGBA", (W_PX, H_PX), (0, 0, 0, 0))
    draw = ImageDraw.Draw(grad)
    for x in range(W_PX):
        if side == "right":
            t = max(0.0, (x - W_PX * 0.28) / (W_PX * 0.72))
        else:
            t = max(0.0, 1.0 - x / (W_PX * 0.74))
        alpha = int(186 * min(1.0, t))
        draw.line([(x, 0), (x, H_PX)], fill=(2, 14, 24, alpha))

    vignette = Image.new("L", (W_PX, H_PX), 0)
    vd = ImageDraw.Draw(vignette)
    for radius in range(0, 340, 12):
        alpha = int(76 * (radius / 340))
        vd.rectangle((radius, radius, W_PX - radius, H_PX - radius), outline=alpha, width=14)
    vignette = vignette.filter(ImageFilter.GaussianBlur(20))
    vignette_rgba = Image.new("RGBA", (W_PX, H_PX), (0, 8, 16, 0))
    vignette_rgba.putalpha(vignette)

    base.alpha_composite(grad)
    base.alpha_composite(vignette_rgba)
    base.save(out_path)


def prepare_backgrounds() -> list[Path]:
    BG_DIR.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for idx, spec in enumerate(SLIDES, 1):
        out = BG_DIR / f"slide_{idx:02d}.png"
        make_bg(IMAGES[spec["image"]], out, spec.get("side", "left"))
        paths.append(out)
    return paths


def add_full_bg(slide, path: Path) -> None:
    slide.shapes.add_picture(str(path), 0, 0, width=SLIDE_W, height=SLIDE_H)


def add_shape(slide, shape_type, x, y, w, h, fill_rgb, transparency=0.0, line_rgb=None, line_transparency=0.0):
    shape = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_rgb
    shape.fill.transparency = transparency
    if line_rgb is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_rgb
        shape.line.transparency = line_transparency
        shape.line.width = Pt(1.1)
    return shape


def add_rect(slide, x, y, w, h, color, transparency=0.0, line=None, line_transparency=0.0):
    return add_shape(slide, MSO_SHAPE.RECTANGLE, x, y, w, h, color, transparency, line, line_transparency)


def add_round(slide, x, y, w, h, color=PANEL, transparency=0.14, line=SKY, line_transparency=0.35):
    shape = add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, color, transparency, line, line_transparency)
    if h >= 2.0:
        shape.adjustments[0] = 0.045
    elif h >= 0.9:
        shape.adjustments[0] = 0.08
    return shape


def add_line(slide, x1, y1, x2, y2, color=TEAL, width=1.2, transparency=0.15):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = color
    line.line.width = Pt(width)
    line.line.transparency = transparency
    return line


def add_text(slide, text, x, y, w, h, size=18, color=WHITE, bold=False, align=PP_ALIGN.LEFT, font=FONT, line_spacing=1.08):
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


def add_kicker(slide, text, x, y, w=4.8):
    add_round(slide, x, y, w, 0.34, RGBColor(4, 38, 58), 0.04, TEAL, 0.25)
    add_text(slide, text, x + 0.14, y + 0.075, w - 0.24, 0.2, size=8.5, color=TEAL, bold=True)


def add_title_block(slide, spec, x, y, w):
    add_kicker(slide, spec["kicker"], x, y, min(5.3, w * 0.85))
    add_text(slide, spec["title"], x, y + 0.56, w, 1.05, size=26, color=WHITE, bold=True)
    add_text(slide, spec["subtitle"], x, y + 1.66, w * 0.96, 0.55, size=12.0, color=MUTED)
    add_rect(slide, x, y + 2.30, 1.35, 0.035, TEAL, 0.0)
    add_rect(slide, x + 1.43, y + 2.30, 0.58, 0.035, GOLD, 0.0)


def add_footer(slide, idx: int):
    add_rect(slide, 0, 7.22, 13.333, 0.28, RGBColor(2, 18, 32), 0.1)
    add_text(slide, FOOTER, 0.35, 7.28, 8.8, 0.14, size=6.8, color=DIM)
    add_text(slide, f"{idx:02d}", 12.62, 7.27, 0.38, 0.16, size=7.5, color=TEAL, bold=True, align=PP_ALIGN.RIGHT)


def metric(slide, value, label, x, y, w=1.66):
    add_round(slide, x, y, w, 0.74, RGBColor(5, 32, 54), 0.08, SKY, 0.25)
    add_text(slide, value, x, y + 0.13, w, 0.24, size=17, color=TEAL, bold=True, align=PP_ALIGN.CENTER)
    add_text(slide, label, x, y + 0.44, w, 0.18, size=7.8, color=MUTED, align=PP_ALIGN.CENTER)


def small_chip(slide, text, x, y, color=GOLD, w=None):
    width = w or max(1.2, min(4.8, 0.23 * len(text) + 0.5))
    add_round(slide, x, y, width, 0.33, RGBColor(7, 26, 44), 0.05, color, 0.2)
    add_text(slide, text, x + 0.1, y + 0.075, width - 0.2, 0.16, size=7.8, color=color, bold=True, align=PP_ALIGN.CENTER)


def row_item(slide, label, body, x, y, w, accent=TEAL, body_size=10.2, h=0.70):
    add_round(slide, x, y, w, h, RGBColor(5, 25, 44), 0.14, accent, 0.32)
    add_text(slide, label, x + 0.18, y + 0.16, 1.32, 0.22, size=8.6, color=accent, bold=True)
    add_text(slide, body, x + 1.52, y + 0.13, w - 1.72, h - 0.20, size=body_size, color=WHITE, bold=True)


def add_cover(slide):
    add_rect(slide, 0.25, 0.18, 0.055, 6.55, TEAL, 0.06)
    add_text(slide, "网易智企帝王蟹黑客松（衢州站） · 赛道 E（AI+ 自由命题）", 0.65, 0.66, 6.2, 0.22, size=9.2, color=TEAL, bold=True)
    add_text(slide, "医晓 YiXiao\n夜间急救分诊智能体", 0.65, 1.04, 6.6, 1.35, size=38, color=WHITE, bold=True, line_spacing=0.98)
    add_text(slide, "适老化夜间症状分诊与分级就医导航助手（中国 / 衢州版）", 0.68, 2.66, 6.3, 0.36, size=16.5, color=GOLD, bold=True)
    add_text(
        slide,
        "面向社区独居老人与夜间照护家庭：通过“确定性代码规则引擎前置 + 六智能体协同 + 双库安全隔离”，全流程对齐中国/衢州分级路径 —— 120 急救 / 衢州市人民医院等三甲急诊 / 社区卫生服务中心 / 互联网医院线上问诊。",
        0.68, 3.16, 5.8, 0.96, size=11.8, color=MUTED,
    )
    small_chip(slide, "确定性引擎只升不降", 0.68, 4.30, TEAL, 1.88)
    small_chip(slide, "大字可朗读行动卡", 2.70, 4.30, GOLD, 1.78)
    small_chip(slide, "双库隔离 + PIPL合规", 4.62, 4.30, GREEN, 1.92)
    metric(slide, "6", "协同智能体", 0.68, 5.10, 1.66)
    metric(slide, "93/93", "跨端实测通过", 2.52, 5.10, 1.66)
    metric(slide, "120", "急症秒级直通", 4.36, 5.10, 1.66)


def add_three_rows(slide, spec):
    add_title_block(slide, spec, 0.65, 0.56, 6.1)
    y = 3.14
    colors = [GOLD, TEAL, GREEN]
    for i, (label, body) in enumerate(spec["rows"]):
        row_item(slide, label, body, 0.70, y + i * 0.92, 6.15, colors[i], body_size=10.2)
    add_round(slide, 7.55, 4.68, 4.82, 1.12, RGBColor(4, 18, 34), 0.22, GOLD, 0.35)
    add_text(slide, "安全边界口径", 7.82, 4.86, 1.8, 0.2, size=9.0, color=GOLD, bold=True)
    add_text(slide, "只做夜间分诊与分级就医导航，绝不诊断不开处方；危急情况一律第一时间拨打 120。", 7.82, 5.14, 4.3, 0.54, size=11.2, color=WHITE, bold=True)


def add_pain_cards(slide, spec):
    add_title_block(slide, spec, 0.64, 0.56, 6.4)
    pains = [
        ("不会判断风险", "深夜症状突袭，网上搜索越看越慌，普通大模型易被情绪带偏导致漏判。", TEAL),
        ("不知去哪就医", "硬扛到天亮怕延误抢救，盲目冲急诊又怕奔波折腾，120 / 三甲 / 社区分不清。", GOLD),
        ("见医生说不清", "老人紧张焦急，讲不清起病时间、慢病史和在服药盒，延误接诊效率。", RED),
    ]
    for i, (t, b, c) in enumerate(pains):
        add_round(slide, 0.70 + i * 2.24, 3.36, 2.02, 1.64, RGBColor(5, 25, 46), 0.14, c, 0.28)
        add_text(slide, t, 0.88 + i * 2.24, 3.60, 1.66, 0.24, size=12.6, color=c, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, b, 0.85 + i * 2.24, 4.02, 1.72, 0.86, size=8.8, color=MUTED, align=PP_ALIGN.CENTER)
    small_chip(slide, "核心目标：把深夜慌乱的搜索变成一张大字、可朗读、不降级的就医行动卡", 0.85, 5.58, GREEN, 5.95)


def add_agent_wheel(slide, spec):
    add_title_block(slide, spec, 0.62, 0.56, 5.75)
    center_x, center_y = 9.0, 3.78
    agents = ["症状采集", "规则引擎", "分诊建议", "就医导航", "药物核查", "证据审核"]
    colors = [TEAL, RED, GOLD, GREEN, SKY, GOLD]
    radius = 2.22
    for i, name in enumerate(agents):
        angle = -90 + i * 360 / len(agents)
        rad = math.radians(angle)
        x = center_x + math.cos(rad) * radius
        y = center_y + math.sin(rad) * radius
        sx = center_x + math.cos(rad) * 0.92
        sy = center_y + math.sin(rad) * 0.92
        ex = x - math.cos(rad) * 0.48
        ey = y - math.sin(rad) * 0.48
        add_line(slide, sx, sy, ex, ey, colors[i], 0.9, 0.45)
        add_shape(slide, MSO_SHAPE.OVAL, x - 0.47, y - 0.47, 0.94, 0.94, RGBColor(6, 30, 52), 0.05, colors[i], 0.16)
        add_text(slide, name, x - 0.54, y - 0.09, 1.08, 0.20, size=8.6, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    add_shape(slide, MSO_SHAPE.OVAL, center_x - 0.88, center_y - 0.88, 1.76, 1.76, RGBColor(5, 48, 76), 0.0, TEAL, 0.08)
    add_text(slide, "夜间\n病例", center_x - 0.48, center_y - 0.34, 0.96, 0.58, size=14.5, color=WHITE, bold=True, align=PP_ALIGN.CENTER, line_spacing=0.92)
    add_round(slide, 0.72, 4.30, 5.62, 1.24, RGBColor(5, 22, 42), 0.16, TEAL, 0.35)
    add_text(slide, "确定性引擎核心", 0.98, 4.52, 1.4, 0.2, size=9.5, color=TEAL, bold=True)
    add_text(slide, "规则引擎为纯 Python 代码节点 rule_engine.py（CN-QZ-RULES v1.0），输出锁定 llm_override_allowed=false，大模型仅可提交升级线索回传复评。", 0.98, 4.80, 5.1, 0.64, size=9.8, color=WHITE, bold=True)


def add_workflow(slide, spec):
    add_title_block(slide, spec, 0.62, 0.56, 6.25)
    flow = ["症状采集", "规则引擎", "分诊建议", "就医导航", "药物核查", "证据审核"]
    x0, y0 = 0.76, 3.16
    for i, item in enumerate(flow):
        x = x0 + i * 1.03
        color = [TEAL, RED, GOLD, GREEN, SKY, GOLD][i]
        add_round(slide, x, y0, 0.93, 0.58, RGBColor(5, 27, 48), 0.08, color, 0.22)
        add_text(slide, item, x, y0 + 0.19, 0.93, 0.18, size=9.4, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        if i < len(flow) - 1:
            add_line(slide, x + 0.93, y0 + 0.29, x + 1.03, y0 + 0.29, TEAL, 1.1, 0.22)
    add_line(slide, x0 + 1 * 1.03 + 0.46, y0 + 0.58, x0 + 2.8 * 1.03, y0 + 0.95, RED, 1.6, 0.08)
    add_round(slide, x0 + 1.18, y0 + 0.92, 3.45, 0.42, RGBColor(36, 12, 22), 0.05, RED, 0.28)
    add_text(slide, "急症旁路：立即置顶“拨打 120 急救”", x0 + 1.30, y0 + 1.01, 3.22, 0.22, size=9.4, color=RED, bold=True)
    add_line(slide, x0 + 4.58, y0 + 0.58, x0 + 4.58, y0 + 1.52, GREEN, 1.2, 0.22)
    add_round(slide, x0 + 3.68, y0 + 1.52, 2.35, 0.74, RGBColor(6, 28, 22), 0.05, GREEN, 0.28)
    add_text(slide, "导航修订回环", x0 + 3.82, y0 + 1.60, 1.6, 0.18, size=9.0, color=GREEN, bold=True)
    add_text(slide, "药物核查触发二次调用，输出修订行动卡", x0 + 3.82, y0 + 1.84, 2.08, 0.36, size=7.6, color=MUTED)
    add_round(slide, 0.78, 5.72, 5.95, 0.62, RGBColor(7, 25, 42), 0.14, GOLD, 0.28)
    add_text(slide, "LLM 升级线索必须回传引擎复评；信息不足严禁判低 → 12320 卫生热线或急诊预检。", 0.96, 5.91, 5.6, 0.24, size=9.8, color=WHITE, bold=True)


def add_knowledge(slide, spec):
    add_title_block(slide, spec, 0.62, 0.56, 6.2)
    metric(slide, "12 组", "红旗危象清单", 0.78, 3.04, 1.76)
    metric(slide, "584", "后台疾病参考库", 2.80, 3.04, 1.76)
    metric(slide, "5 级", "中国/衢州路径", 4.82, 3.04, 1.76)
    points = [
        ("患者端安全库", "唯一进入患者 RAG：红旗征象、就医路径、带物清单、升级信号"),
        ("临床参考库隔离", "治疗方案/药名剂量/手术内容物理隔离后台，杜绝越权流出"),
        ("中国/衢州导航库", "120 急救 / 衢州市人民医院等三甲急诊 / 社区卫生服务中心 / 线上问诊"),
    ]
    for i, (t, b) in enumerate(points):
        row_item(slide, t, b, 0.78, 4.18 + i * 0.76, 5.82, [TEAL, RED, GOLD][i], body_size=9.6)


def add_action_card(slide, spec):
    add_title_block(slide, spec, 6.72, 0.60, 5.75)
    x0, y0 = 0.70, 0.64
    add_round(slide, x0, y0, 5.65, 5.82, RGBColor(4, 16, 30), 0.10, GREEN, 0.38)
    add_text(slide, "适老化就医行动卡（示例：夜间压榨样胸痛 · EMERGENCY）", x0 + 0.26, y0 + 0.20, 5.15, 0.24, size=11.0, color=GREEN, bold=True)
    sections = [
        ("现在就做", "立即拨打 120 急救！切勿自行驾车；提前打开家门，留在老人身边陪护。", RED),
        ("去哪里", "120 救护车就近转运至具备胸痛中心的三甲医院急诊科（如衢州市人民医院）。", GOLD),
        ("出门带什么", "身份证、医保卡（或电子医保凭证）、全部在服降压药盒、过敏清单。", TEAL),
        ("向医生转述", "“父亲72岁，高血压史，今晚11点胸口压榨痛伴大汗约20分钟，服降压药。”", SKY),
        ("何时升级", "如出现意识模糊或呼吸停止，立即按 120 调度员电话指导进行 CPR / 使用 AED。", RED),
    ]
    for i, (t, b, c) in enumerate(sections):
        y = y0 + 0.60 + i * 0.96
        add_round(slide, x0 + 0.24, y, 5.16, 0.84, RGBColor(6, 25, 44), 0.12, c, 0.30)
        add_text(slide, t, x0 + 0.40, y + 0.14, 1.18, 0.22, size=9.2, color=c, bold=True)
        add_text(slide, b, x0 + 1.62, y + 0.10, 3.64, 0.66, size=8.9, color=WHITE, bold=True)
    add_text(slide, "中文大字高对比 · 独居自动加联系家属提醒 · 一键 0.9x 慢速语音朗读", x0 + 0.26, y0 + 5.46, 5.15, 0.22, size=8.8, color=MUTED)


def add_safety(slide, spec):
    add_title_block(slide, spec, 6.72, 0.60, 5.75)
    checks = [
        ("前置代码闸门", "16 组确定性红旗规则，生命体征危象否定豁免，命中秒弹 120"),
        ("后置审核闸门", "七项硬约束审核（禁诊断/禁荐药/禁越库/禁降级），保留驳回权"),
        ("保守回退机制", "信息不足转 12320 严禁判低；引擎异常/超时强制回退 high"),
        ("跨端一致指纹", "rules_definition.json 同源生成 Python & JS，附 SHA-256 核验指纹"),
    ]
    for i, (t, b) in enumerate(checks):
        row_item(slide, t, b, 6.86, 3.04 + i * 0.78, 5.45, [RED, GOLD, GREEN, TEAL][i], body_size=9.5)
    small_chip(slide, "现场实机演示：胸痛直通 120 + 降压药重复修订 + 过敏拦截", 6.95, 6.26, RED, 5.25)


def add_role_bridge(slide, spec):
    add_title_block(slide, spec, 6.72, 0.60, 5.70)
    x0, y0 = 0.70, 0.86
    add_round(slide, x0, y0, 5.65, 2.40, RGBColor(5, 24, 44), 0.14, RED, 0.30)
    add_text(slide, "路径 A · 极高危直通 120（NT-01）", x0 + 0.26, y0 + 0.18, 3.6, 0.22, size=11.4, color=RED, bold=True)
    add_text(
        slide,
        "输入：“我父亲72岁，胸口像压了块石头，出汗很多，独居。”\n\n确定性引擎毫秒命中 R02-EM-01a → emergency → 首句置顶“立即拨打 120 急救”，附禁止自驾、开锁留陪、独居联系子女提醒与慢速朗读。",
        x0 + 0.26, y0 + 0.54, 5.12, 1.66, size=10.0, color=WHITE, line_spacing=1.18,
    )
    add_round(slide, x0, y0 + 2.72, 5.65, 2.40, RGBColor(5, 24, 44), 0.14, GREEN, 0.30)
    add_text(slide, "路径 B · 用药核查修订闭环（NT-03）", x0 + 0.26, y0 + 2.90, 3.8, 0.22, size=11.4, color=GREEN, bold=True)
    add_text(
        slide,
        "输入：“今晚不小心多吃了一次降压药，现在有点头晕。”\n\n引擎精准落入药物过量中档 R07-HI-08c → high → 药物核查触发导航二次修订：先用家用血压计测读数，今晚家属陪同前往衢州市人民医院等三甲急诊。",
        x0 + 0.26, y0 + 3.26, 5.12, 1.66, size=10.0, color=WHITE, line_spacing=1.18,
    )


def add_measured(slide, spec):
    add_title_block(slide, spec, 0.62, 0.56, 6.05)
    rows = [
        ("✅ 已实测", "Python 引擎回归 passed=93/93，contract_broken=0，平均耗时 <0.1ms", GREEN),
        ("✅ 已实测", "Python vs 前端 JS 同源对拍 93/93 零差异（SHA-256 指纹绑定）", GREEN),
        ("✅ 已就绪", "中文适老化患者端（patient_ui/index.html）开箱可交互、可语音朗读", TEAL),
        ("⏳ 决赛联调", "六节点接入网易智企 ClawHive 编排平台并补齐云端运行 trace 存证", ORANGE),
        ("⏳ 决赛复核", "对接衢州基层社区与急诊临床专家复核规则库（未签核前严守免责边界）", GOLD),
    ]
    for i, (t, b, c) in enumerate(rows):
        row_item(slide, t, b, 0.78, 3.00 + i * 0.68, 6.10, c, body_size=9.4, h=0.60)
    add_round(slide, 7.52, 5.26, 4.65, 1.04, RGBColor(5, 26, 46), 0.18, TEAL, 0.30)
    add_text(slide, "一键复现", 7.78, 5.44, 1.1, 0.20, size=9.2, color=TEAL, bold=True)
    add_text(slide, "python rule_engine/run_tests.py\nnode rule_engine/parity_test.js\n双端立得 93/93 实测报告。", 8.82, 5.40, 3.20, 0.72, size=9.2, color=WHITE, bold=True)


def add_arch_privacy(slide, spec):
    add_title_block(slide, spec, 6.70, 0.60, 5.80)
    x0, y0 = 0.70, 0.92
    nodes = [
        ("适老化患者端（Web / 语音）", "零构建单页应用，常驻 120 按钮，弱网自动降级本地同源引擎", TEAL),
        ("企业智能体编排层（可接 ClawHive）", "确定性代码节点 rule_engine.py + 5 个标准 JSON LLM 节点", GOLD),
        ("双库安全隔离检索", "患者端安全库 + 中国/衢州导航库；584 疾病临床库物理隔离", SKY),
        ("脱敏审计日志", "仅留存 audit_id 与规则编号，30 天滚动清理，人工查阅双人授权", GREEN),
    ]
    for i, (t, b, c) in enumerate(nodes):
        y = y0 + i * 1.34
        add_round(slide, x0, y, 5.45, 1.02, RGBColor(5, 25, 46), 0.14, c, 0.28)
        add_text(slide, t, x0 + 0.24, y + 0.14, 4.95, 0.22, size=10.8, color=c, bold=True)
        add_text(slide, b, x0 + 0.24, y + 0.48, 4.95, 0.42, size=9.2, color=WHITE)
        if i < len(nodes) - 1:
            add_line(slide, x0 + 0.6, y + 1.02, x0 + 0.6, y + 1.34, TEAL, 1.4, 0.2)
    px0, py0 = 6.86, 2.98
    add_round(slide, px0, py0, 5.65, 4.02, RGBColor(4, 16, 30), 0.12, GREEN, 0.35)
    add_text(slide, "《个人信息保护法》（PIPL）合规设计", px0 + 0.26, py0 + 0.18, 5.1, 0.24, size=11.2, color=GREEN, bold=True)
    priv = [
        "最小化收集：仅症状/年龄/独居/过敏，绝不收集姓名、身份证号与定位",
        "独立知情同意门：明确披露本地引擎与云端模型边界，拒绝则零采集",
        "核心分级不出域：确定性引擎本地/私有域完成，不依赖外部模型定级",
        "内存零落盘：不写 localStorage / Cookie，关闭页面即销毁",
        "一键撤回清除：结果页点击即可即刻清空内存并停止语音播报",
    ]
    for i, t in enumerate(priv):
        add_text(slide, "✓  " + t, px0 + 0.28, py0 + 0.60 + i * 0.64, 5.15, 0.56, size=9.4, color=WHITE, bold=True)


def add_closing(slide, spec):
    add_title_block(slide, spec, 0.62, 0.56, 6.20)
    plans = [
        ("决赛目标 1", "接入网易智企 ClawHive 编排六节点工作流，打通云端 API 与对抗测试 A01–A12"),
        ("决赛目标 2", "上线静态演示公网域名 + 手机扫码体验，适配衢州本地社区康养驿站场景"),
        ("决赛目标 3", "对接急诊与社区全科医师复核 CN-QZ-RULES 规则表，完善临床安全闭环"),
        ("核心团队", "刘宇轩（产品与全栈）· Quantum（规则与算法）· leaf（生态落地）· gaoyuanbo（工程研发）"),
    ]
    for i, (t, b) in enumerate(plans):
        row_item(slide, t, b, 0.78, 3.04 + i * 0.80, 6.25, [TEAL, GOLD, GREEN, SKY][i], body_size=9.5, h=0.68)
    add_round(slide, 7.48, 3.04, 4.95, 2.02, RGBColor(4, 24, 42), 0.14, TEAL, 0.32)
    add_text(slide, "项目定位一句话", 7.76, 3.28, 2.4, 0.22, size=10.2, color=TEAL, bold=True)
    add_text(slide, "用确定性工程守护大模型的温度，做深夜里第一句话告诉老人该做什么的智能安全哨。", 7.76, 3.66, 4.38, 1.15, size=14.2, color=WHITE, bold=True, line_spacing=1.24)
    add_round(slide, 7.48, 5.32, 4.95, 0.96, RGBColor(5, 22, 38), 0.16, GOLD, 0.32)
    add_text(slide, "感谢各位评委老师审阅！", 7.76, 5.56, 4.4, 0.32, size=14.0, color=GOLD, bold=True)
    add_text(slide, "《医晓 YiXiao》 · 赛道 E（AI+ 自由命题） · 2026-12-07", 7.76, 5.92, 4.4, 0.22, size=9.0, color=MUTED)


def build_deck() -> None:
    bg_paths = prepare_backgrounds()
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    for idx, spec in enumerate(SLIDES, 1):
        slide = prs.slides.add_slide(blank)
        add_full_bg(slide, bg_paths[idx - 1])
        add_rect(slide, 0.0, 0.0, 13.333, 0.035, TEAL, 0.0)
        kind = spec["kind"]
        if kind == "cover":
            add_cover(slide)
        elif kind == "three_rows":
            add_three_rows(slide, spec)
        elif kind == "pain_cards":
            add_pain_cards(slide, spec)
        elif kind == "agent_wheel":
            add_agent_wheel(slide, spec)
        elif kind == "workflow":
            add_workflow(slide, spec)
        elif kind == "knowledge":
            add_knowledge(slide, spec)
        elif kind == "action_card":
            add_action_card(slide, spec)
        elif kind == "safety":
            add_safety(slide, spec)
        elif kind == "role_bridge":
            add_role_bridge(slide, spec)
        elif kind == "measured":
            add_measured(slide, spec)
        elif kind == "arch_privacy":
            add_arch_privacy(slide, spec)
        elif kind == "closing":
            add_closing(slide, spec)
        add_footer(slide, idx)

    core = prs.core_properties
    core.author = "医晓 YiXiao 团队"
    core.last_modified_by = "医晓 YiXiao 团队"
    core.title = "医晓 YiXiao：适老化夜间急救分诊与就医导航智能体"
    core.subject = "网易智企帝王蟹黑客松（衢州站）赛道 E（AI+ 自由命题）"
    core.comments = "仅提供夜间分诊与分级就医指引，不构成医学诊断或处方。紧急情况请立即拨打 120。"
    now = datetime.now(timezone.utc)
    core.created = now
    core.modified = now

    tmp_out = OUT.with_suffix(".tmp.pptx")
    prs.save(tmp_out)
    try:
        tmp_out.replace(OUT)
        print(f"OK -> {OUT}")
    except PermissionError:
        alt_out = OUT.with_name("医晓YiXiao_夜间急救分诊_赛道E路演PPT_v2.pptx")
        tmp_out.replace(alt_out)
        print(f"LOCKED -> saved to {alt_out}")


if __name__ == "__main__":
    build_deck()
