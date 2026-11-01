from __future__ import annotations

import math
from datetime import datetime, timezone

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
ASSET_DIR = ROOT / "assets" / "generated"
BG_DIR = ASSET_DIR / "ppt_redraw_backgrounds"
OUT = ROOT / "HospitalAgent_HC1_夜间分诊导航_答辩PPT.pptx"

SLIDE_W = Inches(13.333333)
SLIDE_H = Inches(7.5)
W_PX, H_PX = 1600, 900

CYAN = RGBColor(38, 229, 255)
PANEL = RGBColor(5, 26, 52)
CYAN_2 = RGBColor(75, 185, 255)
GOLD = RGBColor(255, 196, 82)
WHITE = RGBColor(244, 251, 255)
MUTED = RGBColor(175, 205, 225)
DIM = RGBColor(116, 151, 178)
PINK = RGBColor(255, 92, 132)
GREEN = RGBColor(90, 238, 177)
ORANGE = RGBColor(255, 150, 70)
FONT = "Microsoft YaHei"

FOOTER = "Healthcare Challenge 1 · 智能自我分诊与就医导航 · 新加坡 · 2026"

IMAGES = {
    "cover": ASSET_DIR / "cover_medtech_command_center.png",
    "paper": ASSET_DIR / "paper_to_product_bridge.png",
    "agents": ASSET_DIR / "eight_agent_architecture.png",
    "knowledge": ASSET_DIR / "knowledge_base_network.png",
    "safety": ASSET_DIR / "safety_gate_audit.png",
    "roadmap": ASSET_DIR / "competition_impact_roadmap.png",
}

SLIDES = [
    {"kicker": "Healthcare Challenge 1 · 智能自我分诊与就医导航", "title": "医晓 YiXiao Hospital Agent",
     "subtitle": "老年人夜间智能分诊与就医导航助手（新加坡）", "image": "cover", "side": "left", "kind": "cover"},
    {"kicker": "01 赛题对齐", "title": "聚焦一个明确场景：老年人夜间症状分诊",
     "subtitle": "回答家属深夜最急的问题：现在该怎么办、要不要去医院、去哪里。",
     "image": "paper", "side": "left", "kind": "three_rows",
     "rows": [
         ("场景聚焦", "新加坡夜间发病的老人与家属，不做大而全医学平台"),
         ("患者端输出", "一张可执行行动卡，英文优先中文对照，可朗读"),
         ("安全优先", "红旗规则代码引擎先于任何模型判断，LLM 只能升级"),
     ]},
    {"kicker": "02 真实痛点", "title": "夜间发病的三重困境",
     "subtitle": "搜索越搜越慌，问答机器人口播科普，没有人告诉他现在做什么。",
     "image": "safety", "side": "left", "kind": "pain_cards"},
    {"kicker": "03 解决方案", "title": "六件套 Agent 协作，规则引擎与审核双闸门",
     "subtitle": "由原八 Agent 收敛而来：双专科会诊移出主流程，新增就医导航。",
     "image": "cover", "side": "left", "kind": "agent_wheel"},
    {"kicker": "04 工作流", "title": "急症先行 995，导航支持二次修订",
     "subtitle": "引擎毫秒出级，Call 995 先渲染、审计后台继续；用药检查触发导航修订。",
     "image": "agents", "side": "left", "kind": "workflow"},
    {"kicker": "05 知识双库", "title": "患者端安全库与临床参考库隔离",
     "subtitle": "治疗、剂量、手术内容不进入患者链路；584 疾病 Skill 仅作后台证据核对。",
     "image": "knowledge", "side": "left", "kind": "knowledge"},
    {"kicker": "06 就医导航", "title": "行动卡：患者端核心交付",
     "subtitle": "Do now / Where / Bring / Tell doctor / Escalate —— 每条不超过 20 词，可朗读。",
     "image": "knowledge", "side": "right", "kind": "action_card"},
    {"kicker": "07 安全双闸门", "title": "代码引擎前置，证据审核后置",
     "subtitle": "信息不足禁止判低，转 NurseFirst 6262 6262；引擎异常保守回退 high。",
     "image": "safety", "side": "right", "kind": "safety"},
    {"kicker": "08 场景演示", "title": "同一系统，两条分级路径",
     "subtitle": "夜间胸痛 30 秒进入 995 路径；降压药加倍走 UCC 修订路径。",
     "image": "paper", "side": "right", "kind": "role_bridge"},
    {"kicker": "09 实测结果", "title": "本地规则回归 93/93，平台取证进行中",
     "subtitle": "回归集持续扩充：急症漏判、否定误报、跌倒分级、过敏否定均已入集。",
     "image": "roadmap", "side": "left", "kind": "measured"},
    {"kicker": "10 腾讯云架构与隐私", "title": "目标架构：分级不出域，PDPA 最小化",
     "subtitle": "Target architecture, deployment evidence in progress。最小化收集、会话即弃、日志哈希脱敏。",
     "image": "agents", "side": "right", "kind": "arch_privacy"},
    {"kicker": "11 证据与团队", "title": "每一项声明都有对应证据位",
     "subtitle": "截图、日志、部署 URL、临床审核签核 —— 清单化管理，完成一项勾一项。",
     "image": "roadmap", "side": "left", "kind": "evidence_closing"},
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


def make_bg(image_path, out_path, side: str) -> None:
    img = px_crop_16_9(Image.open(image_path).convert("RGB"))
    img = ImageEnhance.Contrast(img).enhance(1.12)
    img = ImageEnhance.Color(img).enhance(1.08)
    img = ImageEnhance.Brightness(img).enhance(0.84)
    base = img.convert("RGBA")

    overlay = Image.new("RGBA", (W_PX, H_PX), (0, 8, 22, 64))
    base.alpha_composite(overlay)

    grad = Image.new("RGBA", (W_PX, H_PX), (0, 0, 0, 0))
    draw = ImageDraw.Draw(grad)
    for x in range(W_PX):
        if side == "right":
            t = max(0, (x - W_PX * 0.30) / (W_PX * 0.70))
        elif side == "center":
            t = 1 - abs((x - W_PX / 2) / (W_PX / 2))
        else:
            t = max(0, 1 - x / (W_PX * 0.72))
        alpha = int(172 * min(1, t))
        draw.line([(x, 0), (x, H_PX)], fill=(0, 8, 22, alpha))

    vignette = Image.new("L", (W_PX, H_PX), 0)
    vd = ImageDraw.Draw(vignette)
    vd.rectangle((0, 0, W_PX, H_PX), fill=0)
    for radius in range(0, 360, 12):
        alpha = int(80 * (radius / 360))
        vd.rectangle((radius, radius, W_PX - radius, H_PX - radius), outline=alpha, width=14)
    vignette = vignette.filter(ImageFilter.GaussianBlur(20))
    vignette_rgba = Image.new("RGBA", (W_PX, H_PX), (0, 4, 12, 0))
    vignette_rgba.putalpha(vignette)

    base.alpha_composite(grad)
    base.alpha_composite(vignette_rgba)
    base.save(out_path)


def prepare_backgrounds():
    BG_DIR.mkdir(parents=True, exist_ok=True)
    paths = []
    for idx, spec in enumerate(SLIDES, 1):
        src = IMAGES[spec["image"]]
        out = BG_DIR / f"slide_{idx:02d}.png"
        make_bg(src, out, spec.get("side", "left"))
        paths.append(out)
    return paths


def add_full_bg(slide, path):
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


def add_round(slide, x, y, w, h, color=PANEL, transparency=0.18, line=CYAN_2, line_transparency=0.38):
    return add_shape(slide, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, color, transparency, line, line_transparency)


def add_line(slide, x1, y1, x2, y2, color=CYAN, width=1.2, transparency=0.15):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = color
    line.line.width = Pt(width)
    line.line.transparency = transparency
    return line


def add_text(slide, text, x, y, w, h, size=18, color=WHITE, bold=False, align=PP_ALIGN.LEFT, font=FONT, line_spacing=1.05):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.TOP
    lines = str(text).split("\n")
    for idx, line_text in enumerate(lines):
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


def add_kicker(slide, text, x, y, w=4.2):
    add_round(slide, x, y, w, 0.34, RGBColor(0, 37, 66), 0.05, CYAN, 0.25)
    add_text(slide, text, x + 0.14, y + 0.075, w - 0.25, 0.2, size=8.5, color=CYAN, bold=True)


def add_title_block(slide, spec, x, y, w):
    add_kicker(slide, spec["kicker"], x, y, min(4.9, w * 0.72))
    add_text(slide, spec["title"], x, y + 0.62, w, 1.05, size=29, color=WHITE, bold=True)
    add_text(slide, spec["subtitle"], x, y + 1.68, w * 0.95, 0.55, size=12.5, color=MUTED)
    add_rect(slide, x, y + 2.34, 1.35, 0.035, CYAN, 0.0)
    add_rect(slide, x + 1.43, y + 2.34, 0.58, 0.035, GOLD, 0.0)


def add_footer(slide, idx):
    add_rect(slide, 0, 7.22, 13.333, 0.28, RGBColor(0, 17, 35), 0.12)
    add_text(slide, FOOTER, 0.35, 7.28, 7.4, 0.14, size=6.6, color=DIM)
    add_text(slide, f"{idx:02d}", 12.62, 7.27, 0.38, 0.16, size=7.5, color=CYAN, bold=True, align=PP_ALIGN.RIGHT)


def metric(slide, value, label, x, y, w=1.58):
    add_round(slide, x, y, w, 0.72, RGBColor(4, 31, 61), 0.08, CYAN_2, 0.25)
    add_text(slide, value, x, y + 0.14, w, 0.22, size=17, color=CYAN, bold=True, align=PP_ALIGN.CENTER)
    add_text(slide, label, x, y + 0.43, w, 0.18, size=7.6, color=MUTED, align=PP_ALIGN.CENTER)


def small_chip(slide, text, x, y, color=GOLD, w=None):
    width = w or max(1.15, min(3.2, 0.23 * len(text) + 0.5))
    add_round(slide, x, y, width, 0.32, RGBColor(7, 23, 42), 0.05, color, 0.2)
    add_text(slide, text, x + 0.12, y + 0.075, width - 0.24, 0.15, size=7.5, color=color, bold=True, align=PP_ALIGN.CENTER)


def row_item(slide, label, body, x, y, w, accent=CYAN, body_size=10.8):
    add_round(slide, x, y, w, 0.7, RGBColor(4, 24, 48), 0.16, accent, 0.35)
    add_text(slide, label, x + 0.2, y + 0.16, 1.18, 0.18, size=8.4, color=accent, bold=True)
    add_text(slide, body, x + 1.35, y + 0.14, w - 1.55, 0.32, size=body_size, color=WHITE, bold=True)


def add_cover(slide):
    add_rect(slide, 0.25, 0.18, 0.05, 6.5, CYAN, 0.08)
    add_text(slide, "NIGHT TRIAGE & CARE NAVIGATION · SINGAPORE", 0.65, 0.72, 4.4, 0.18, size=8.5, color=CYAN, bold=True)
    add_text(slide, "医晓 YiXiao\nHospital Agent", 0.65, 1.04, 6.2, 1.25, size=42, color=WHITE, bold=True, line_spacing=0.92)
    add_text(slide, "老年人夜间智能分诊与就医导航助手", 0.68, 2.56, 5.8, 0.34, size=20, color=GOLD, bold=True)
    add_text(slide, "面向 Healthcare Challenge 1：症状采集、确定性规则引擎、分诊建议、就医行动卡、用药禁忌核查与证据审核，全部按新加坡路径 —— Call 995 / NurseFirst 6262 6262 / GP·Polyclinic / UCC / Telemedicine。",
             0.68, 3.08, 5.35, 0.9, size=12.2, color=MUTED)
    small_chip(slide, "规则引擎优先", 0.7, 4.24, CYAN, 1.62)
    small_chip(slide, "行动卡导航", 2.49, 4.24, GOLD, 1.55)
    small_chip(slide, "审核驳回权", 4.21, 4.24, GREEN, 1.55)
    metric(slide, "6", "协作 Agent", 0.7, 5.05)
    metric(slide, "93/93", "规则测试实测", 2.55, 5.05)
    metric(slide, "995", "急症直通", 4.4, 5.05)


def add_three_rows(slide, spec):
    add_title_block(slide, spec, 0.65, 0.58, 6.0)
    y = 3.18
    colors = [GOLD, CYAN, GREEN]
    for i, (label, body) in enumerate(spec["rows"]):
        row_item(slide, label, body, 0.72, y + i * 0.92, 6.1, colors[i], body_size=10.4)
    add_round(slide, 7.65, 4.68, 4.62, 1.02, RGBColor(3, 16, 33), 0.28, GOLD, 0.35)
    add_text(slide, "一句话口径", 7.92, 4.88, 1.4, 0.18, size=8.8, color=GOLD, bold=True)
    add_text(slide, "只做分诊与就医指引，不诊断不开处方；急症一律 Call 995。", 7.92, 5.16, 3.85, 0.35, size=12.0, color=WHITE, bold=True)


def add_pain_cards(slide, spec):
    add_title_block(slide, spec, 0.64, 0.58, 6.35)
    pains = [
        ("不会判断", "深夜症状突然出现，搜索越搜越慌，分不清危险信号。", CYAN),
        ("不知道去哪", "扛到天亮怕延误，冲急诊又怕挤兑，995 还是 GP 分不清。", GOLD),
        ("说不清楚", "见了医生讲不清起病时间和用药，关键信息丢失。", PINK),
    ]
    for i, (t, b, c) in enumerate(pains):
        add_round(slide, 0.72 + i * 2.22, 3.42, 1.96, 1.52, RGBColor(4, 25, 49), 0.16, c, 0.25)
        add_text(slide, t, 0.96 + i * 2.22, 3.68, 1.45, 0.22, size=13.4, color=c, bold=True, align=PP_ALIGN.CENTER)
        add_text(slide, b, 0.93 + i * 2.22, 4.12, 1.48, 0.62, size=8.8, color=MUTED, align=PP_ALIGN.CENTER)
    small_chip(slide, "目标：把慌乱的搜索变成一张可执行的行动卡", 1.2, 5.65, GREEN, 4.9)


def add_agent_wheel(slide, spec):
    add_title_block(slide, spec, 0.62, 0.58, 5.65)
    center_x, center_y = 8.9, 3.78
    agents = ["症状采集", "风险引擎", "分诊建议", "就医导航", "用药核查", "证据审核"]
    colors = [CYAN, PINK, GOLD, GREEN, CYAN_2, GOLD]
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
        add_line(slide, sx, sy, ex, ey, colors[i], 0.8, 0.55)
        add_shape(slide, MSO_SHAPE.OVAL, x - 0.46, y - 0.46, 0.92, 0.92, RGBColor(6, 30, 57), 0.06, colors[i], 0.18)
        add_text(slide, name, x - 0.54, y - 0.08, 1.08, 0.16, size=8.2, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    add_shape(slide, MSO_SHAPE.OVAL, center_x - 0.88, center_y - 0.88, 1.76, 1.76, RGBColor(4, 47, 80), 0.0, CYAN, 0.08)
    add_text(slide, "夜间\n病例", center_x - 0.48, center_y - 0.32, 0.96, 0.52, size=14.5, color=WHITE, bold=True, align=PP_ALIGN.CENTER, line_spacing=0.9)
    add_round(slide, 0.76, 4.36, 5.58, 1.1, RGBColor(4, 21, 43), 0.18, CYAN, 0.35)
    add_text(slide, "引擎节点", 1.05, 4.6, 1.0, 0.18, size=9.5, color=CYAN, bold=True)
    add_text(slide, "风险引擎为代码节点 rule_engine.py，LLM 只能提交升级线索复评，不得降级。", 2.02, 4.58, 3.95, 0.4, size=10.6, color=WHITE, bold=True)


def add_workflow(slide, spec):
    add_title_block(slide, spec, 0.62, 0.58, 6.2)
    flow = ["症状采集", "规则引擎", "分诊建议", "就医导航", "用药核查", "证据审核"]
    x0, y0 = 0.82, 3.18
    for i, item in enumerate(flow):
        x = x0 + i * 1.02
        color = [CYAN, PINK, GOLD, GREEN, CYAN_2, GOLD][i]
        add_round(slide, x, y0, 0.92, 0.58, RGBColor(4, 27, 52), 0.09, color, 0.23)
        add_text(slide, item, x, y0 + 0.20, 0.92, 0.14, size=9.5, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        if i < len(flow) - 1:
            add_line(slide, x + 0.92, y0 + 0.29, x + 1.02, y0 + 0.29, CYAN, 1.1, 0.25)
    # 急症 bypass（收窄宽度，给回环线让路）
    add_line(slide, x0 + 1 * 1.02 + 0.46, y0 + 0.58, x0 + 3 * 1.02 + 0.46, y0 + 0.95, PINK, 1.6, 0.1)
    add_round(slide, x0 + 1.32, y0 + 0.92, 3.1, 0.4, RGBColor(30, 12, 24), 0.05, PINK, 0.3)
    add_text(slide, "急症 bypass：Call 995 先行渲染", x0 + 1.46, y0 + 1.01, 2.9, 0.2, size=9.5, color=PINK, bold=True)
    # 修订回环（垂直短线落在框顶，不穿过 bypass 框）
    add_line(slide, x0 + 4.98, y0 + 0.58, x0 + 4.98, y0 + 1.5, GREEN, 1.2, 0.25)
    add_round(slide, x0 + 3.9, y0 + 1.5, 2.1, 0.72, RGBColor(6, 24, 20), 0.05, GREEN, 0.3)
    add_text(slide, "导航修订回环", x0 + 4.02, y0 + 1.58, 1.3, 0.18, size=9.0, color=GREEN, bold=True)
    add_text(slide, "用药核查 → 第二次调用导航，出修订卡", x0 + 4.02, y0 + 1.8, 1.9, 0.4, size=7.4, color=MUTED)
    add_round(slide, 0.84, 5.75, 5.78, 0.6, RGBColor(7, 23, 42), 0.15, GOLD, 0.28)
    add_text(slide, "LLM 升级线索只能回传引擎复评；信息不足禁止判低 → NurseFirst。", 1.0, 5.93, 5.5, 0.16, size=10.2, color=WHITE, bold=True)


def add_knowledge(slide, spec):
    add_title_block(slide, spec, 0.62, 0.58, 6.15)
    metric(slide, "12组", "患者红旗征象", 0.82, 3.05, 1.7)
    metric(slide, "584", "疾病 Skill(后台)", 2.82, 3.05, 1.7)
    metric(slide, "5级", "就医路径", 4.82, 3.05, 1.7)
    points = [
        ("患者端安全库", "唯一进入患者 RAG：红旗、路径、准备、升级信号"),
        ("临床参考库隔离", "治疗/剂量/手术内容不进患者链路，仅后台核对"),
        ("导航与安全规则", "995 / NurseFirst / GP·Polyclinic / UCC / Telemedicine"),
    ]
    for i, (t, b) in enumerate(points):
        row_item(slide, t, b, 0.82, 4.22 + i * 0.72, 5.72, [CYAN, PINK, GOLD][i], body_size=9.8)


def add_action_card(slide, spec):
    add_title_block(slide, spec, 6.75, 0.62, 5.7)
    x0, y0 = 0.72, 0.66
    add_round(slide, x0, y0, 5.6, 5.7, RGBColor(3, 14, 30), 0.12, GREEN, 0.4)
    add_text(slide, "Action Card（示例：night chest pain, emergency）", x0 + 0.3, y0 + 0.22, 5.0, 0.2, size=12.0, color=GREEN, bold=True)
    sections = [
        ("Do now", "Call 995 now. Do not drive — ambulance is safer. Unlock the door.", PINK),
        ("Where", "Nearest A&E with cardiac capability; 995 dispatch decides.", GOLD),
        ("Bring", "NRIC/FIN, his BP pill boxes, allergy list, phone charger.", CYAN),
        ("Tell doctor", "72M, hypertension, crushing chest pain with sweating since 11pm (~20 min).", CYAN_2),
        ("Escalate", "Call 995 again and follow dispatcher instructions; if not breathing normally, dispatcher-guided CPR / AED.", PINK),
    ]
    for i, (t, b, c) in enumerate(sections):
        y = y0 + 0.62 + i * 0.94
        add_round(slide, x0 + 0.25, y, 5.1, 0.82, RGBColor(5, 24, 46), 0.14, c, 0.3)
        add_text(slide, t, x0 + 0.45, y + 0.12, 1.1, 0.2, size=9.5, color=c, bold=True)
        add_text(slide, b, x0 + 1.6, y + 0.08, 3.6, 0.68, size=9.0, color=WHITE, bold=True)
    add_text(slide, "每条不超过 20 词 · 中文对照 · 一键朗读（患者端已实现）", x0 + 0.3, y0 + 5.35, 5.0, 0.2, size=9, color=MUTED)


def add_safety(slide, spec):
    add_title_block(slide, spec, 6.75, 0.62, 5.7)
    checks = [
        ("前置闸门", "16 组红旗代码规则，命中即 Call 995 先行"),
        ("后置闸门", "审核节点七项硬约束，拥有驳回权"),
        ("保守回退", "信息不足禁止判低 → NurseFirst；异常回退 high"),
        ("边界声明", "可追溯已实现；临床审核进行中，不宣称 reviewed"),
    ]
    for i, (t, b) in enumerate(checks):
        y = 3.02 + i * 0.72
        row_item(slide, t, b, 6.92, y, 5.18, [PINK, GOLD, GREEN, CYAN][i], body_size=9.8)
    small_chip(slide, "展示点：一次 995 直通 + 一次用药驳回", 7.35, 6.08, PINK, 3.95)


def add_role_bridge(slide, spec):
    add_title_block(slide, spec, 6.75, 0.62, 5.65)
    x0, y0 = 0.72, 0.9
    add_round(slide, x0, y0, 5.6, 2.3, RGBColor(4, 25, 50), 0.17, PINK, 0.3)
    add_text(slide, "路径A · 急症直通", x0 + 0.28, y0 + 0.18, 2.4, 0.2, size=11.5, color=PINK, bold=True)
    add_text(slide, "夜间胸痛伴大汗（72岁，高血压）\n\n规则引擎 R02-EM-01 → Call 995 now 先行渲染 → 行动卡：不要自行驾车、解锁房门、带降压药盒、记录起病时间。",
             x0 + 0.28, y0 + 0.52, 5.05, 1.6, size=10.2, color=WHITE, line_spacing=1.15)
    add_round(slide, x0, y0 + 2.6, 5.6, 2.3, RGBColor(4, 25, 50), 0.17, GREEN, 0.3)
    add_text(slide, "路径B · 用药修订（NT-03）", x0 + 0.28, y0 + 2.78, 2.8, 0.2, size=11.5, color=GREEN, bold=True)
    add_text(slide, "降压药加倍 + 头晕（无红旗）\n\n引擎 R07-HI-08c = high → 行动卡 v1 → 用药核查 → 导航二次调用 → 修订卡：测血压、坐下休息，持续不缓解当晚 UCC。",
             x0 + 0.28, y0 + 3.12, 5.05, 1.6, size=10.2, color=WHITE, line_spacing=1.15)


def add_measured(slide, spec):
    add_title_block(slide, spec, 0.62, 0.58, 5.95)
    rows = [
        ("✅ 已实测", "规则回归 passed=83/83（否定/跌倒/过敏持续扩充）", GREEN),
        ("✅ 已实测", "JS/Python 同源对拍一致（node parity_test.js，93/93）", GREEN),
        ("⏳ 进行中", "NT-01~06 端到端 + 对抗 A01-A12：待 WorkBuddy 部署后执行", ORANGE),
        ("⏳ 进行中", "腾讯云落地取证：工作流导出、节点日志、部署 URL、录屏", ORANGE),
        ("❌ 未开始", "临床审核（evidence E 组）：完成前不宣称 clinically reviewed", PINK),
    ]
    for i, (t, b, c) in enumerate(rows):
        y = 3.02 + i * 0.62
        row_item(slide, t, b, 0.82, y, 5.95, c, body_size=9.6)
    add_round(slide, 7.55, 5.35, 4.25, 0.92, RGBColor(5, 25, 48), 0.2, CYAN, 0.3)
    add_text(slide, "可复现", 7.82, 5.55, 1.0, 0.18, size=9, color=CYAN, bold=True)
    add_text(slide, "python rule_engine/run_tests.py\n即得 93/93 实测结果。", 8.88, 5.5, 2.7, 0.5, size=9.6, color=WHITE, bold=True)


def add_arch_privacy(slide, spec):
    add_title_block(slide, spec, 6.7, 0.62, 5.8)
    # 左：架构链（左侧无标题，独占整列）
    x0, y0 = 0.72, 0.95
    nodes = [
        ("患者端 Web/语音", "COS + CDN 静态托管，固定 995 按钮", CYAN),
        ("WorkBuddy 编排", "代码节点 rule_engine.py + 5 个 LLM 节点", GOLD),
        ("腾讯云大模型 API", "仅追问与行动卡文本生成，同意页披露", CYAN_2),
        ("日志服务", "audit_id + 哈希脱敏，30 天滚动删除", GREEN),
    ]
    for i, (t, b, c) in enumerate(nodes):
        y = y0 + i * 1.32
        add_round(slide, x0, y, 5.35, 1.0, RGBColor(4, 25, 50), 0.14, c, 0.28)
        add_text(slide, t, x0 + 0.25, y + 0.14, 2.4, 0.22, size=11.0, color=c, bold=True)
        add_text(slide, b, x0 + 0.25, y + 0.5, 4.85, 0.35, size=9.4, color=WHITE)
        if i < len(nodes) - 1:
            add_line(slide, x0 + 0.6, y + 1.0, x0 + 0.6, y + 1.32, CYAN, 1.4, 0.2)
    # 右：PDPA 卡放在标题块下方（标题占 y0.62-2.9）
    px0, py0 = 6.92, 2.98
    add_round(slide, px0, py0, 5.6, 4.12, RGBColor(3, 14, 30), 0.12, GREEN, 0.35)
    add_text(slide, "PDPA 设计（privacy_pdpa.md）", px0 + 0.28, py0 + 0.18, 4.9, 0.22, size=11.5, color=GREEN, bold=True)
    priv = [
        "最小化收集：症状/年龄/独居/过敏，不收姓名与 NRIC 号",
        "独立同意页：目的、外部模型传输、用户权利明示",
        "分级不出域：rule_engine 自托管，判级无需外发",
        "会话即弃：行动卡仅前端内存，无本地持久化",
        "日志脱敏：原文哈希引用，人工查看双人授权留痕",
    ]
    for i, t in enumerate(priv):
        add_text(slide, "✓  " + t, px0 + 0.3, py0 + 0.6 + i * 0.68, 5.05, 0.62, size=9.8, color=WHITE, bold=True)


def add_evidence_closing(slide, spec):
    add_title_block(slide, spec, 0.62, 0.58, 6.15)
    checklist = [
        ("A 工作流", "WorkBuddy 导出图 + 六节点配置 + 引擎代码节点截图"),
        ("B 日志", "4 档分级输出、NT-01/NT-03 trace、对抗 A01-A12 结果"),
        ("C 部署", "患者端 URL + 二维码 + 60-90 秒录屏"),
        ("D/E 测试与审核", "端到端实测回填 + 新加坡临床审核签核"),
        ("F 团队", "产品 / 临床顾问 / 平台搭建 / 前端 / 答辩（角色表）"),
    ]
    for i, (t, b) in enumerate(checklist):
        row_item(slide, t, b, 0.82, 3.02 + i * 0.72, 5.95, [CYAN, CYAN_2, GOLD, GREEN, PINK][i], body_size=9.6)
    # 二维码占位
    add_round(slide, 7.45, 3.02, 2.15, 2.15, RGBColor(240, 246, 250), 0.05, CYAN, 0.2)
    add_text(slide, "Demo QR\n(部署后生成)", 7.62, 3.87, 1.85, 0.5, size=9.5, color=RGBColor(10, 30, 50), bold=True, align=PP_ALIGN.CENTER)
    add_round(slide, 7.45, 5.5, 4.4, 0.86, RGBColor(5, 24, 46), 0.18, GOLD, 0.32)
    add_text(slide, "答辩收束", 7.72, 5.72, 1.0, 0.17, size=8.8, color=GOLD, bold=True)
    add_text(slide, "医晓：深夜里第一句话告诉你该做什么的系统。", 8.62, 5.68, 3.1, 0.4, size=10.5, color=WHITE, bold=True)


def build_deck() -> None:
    bg_paths = prepare_backgrounds()
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    for idx, spec in enumerate(SLIDES, 1):
        slide = prs.slides.add_slide(blank)
        add_full_bg(slide, bg_paths[idx - 1])
        add_rect(slide, 0.0, 0.0, 13.333, 0.035, CYAN, 0.0)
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
        elif kind == "evidence_closing":
            add_evidence_closing(slide, spec)
        add_footer(slide, idx)

    core = prs.core_properties
    core.author = "医晓团队 YiXiao Team"
    core.last_modified_by = "医晓团队 YiXiao Team"
    core.title = "医晓 YiXiao：老年人夜间智能分诊与就医导航助手"
    core.subject = "Healthcare Challenge 1 智能自我分诊与就医导航（新加坡）"
    core.comments = "答辩演示用；分诊与就医指引不构成诊断、处方或治疗建议。紧急情况 Call 995。"
    now = datetime.now(timezone.utc)
    core.created = now
    core.modified = now

    prs.save(OUT)
    print(OUT)


if __name__ == "__main__":
    build_deck()
