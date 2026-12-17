# -*- coding: utf-8 -*-
"""
《南孔医晓 YiXiao》Remotion 电影级 30fps 特效 Demo 视频引擎 (v2.0)
===================================================================
全面复刻并超越《医晓.mp4》视觉质感，彻底根除一切卡顿与生硬感：
1. 【零卡顿核心】：30fps + 全浮点亚像素仿射变换（cv2.warpAffine + INTER_CUBIC），
   彻底消灭整数裁剪跳帧锯齿，推镜/平摇如 After Effects / Remotion 般丝滑；
2. 【100% 满屏沉浸】：去黑边、去生硬大黑框，界面满幅铺满 16:9 画布 + 底部柔和透明暗角渐变
   +《医晓.mp4》同款发光竖杠主副标题 + 顶部极简半透明阶段指示条；
3. 【电影级特效体系】：
   - 背景智能压暗聚光 + 弹性浮空毛玻璃高亮卡片（带真实高斯霓虹外发光 Bloom）；
   - 暗底半透明霓虹发光印章（「驳回」/「通过」/「急症熔断」：弹性砸印 + 微震动 + 霓虹辉光）；
   - 贝塞尔丝滑移动光标 + 点击扩散光波涟漪，精准指向 133bpm 心电波 / 常山胡柚 / PDE-5 禁忌；
   - 动态平滑交错叠化 + 立体声脉冲科技 BGM + 转场 Whoosh 音效 + 冲击/通过音效。
"""

from __future__ import annotations

import asyncio
import math
import os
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
SHOTS = ROOT / "assets" / "generated" / "ui_shots"
PPT_PREV = ROOT / "preview_ppt_finals"
WORK_DIR = ROOT / "assets" / "generated" / "_video_v2"
WORK_DIR.mkdir(parents=True, exist_ok=True)

OUT_MP4 = ROOT / "南孔医晓YiXiao_衢州决赛实机Demo.mp4"
OUT_MIRROR = Path(r"D:\黑客松素材\网易帝王蟹\E-医晓YiXiao-Leaf\南孔医晓YiXiao_衢州决赛实机Demo.mp4")

# 与《医晓.mp4》完全一致的黄金规格：1280x720 @ 30fps（完美匹配 1024px 原图清晰度且无比丝滑）
W, H = 1280, 720
FPS = 30
VOICE = "zh-CN-YunxiNeural"
VOICE_RATE = "+26%"
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_LIGHT = r"C:\Windows\Fonts\msyhl.ttc"
if not Path(FONT_LIGHT).exists():
    FONT_LIGHT = FONT_REG

_FONT_CACHE: Dict[Tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(size: int, weight: str = "reg") -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if weight == "bold" else (FONT_LIGHT if weight == "light" else FONT_REG)
    key = (path, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(path, size)
    return _FONT_CACHE[key]


# ---------------------------------------------------------------------------
# 缓动与弹性物理曲线（Remotion 质感灵魂）
# ---------------------------------------------------------------------------
def ease_in_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def ease_out_expo(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 if t >= 1.0 else 1.0 - (2.0 ** (-10.0 * t))


def ease_out_back(t: float, s: float = 1.6) -> float:
    t = max(0.0, min(1.0, t))
    u = t - 1.0
    return 1.0 + (s + 1.0) * (u ** 3) + s * (u ** 2)


# ---------------------------------------------------------------------------
# 11 幕高能紧凑分镜（~2:25，节奏干脆利落、每幕都有真实视觉高潮！）
# ---------------------------------------------------------------------------
SCENES: List[Dict[str, Any]] = [
    {
        "id": "v01_intro",
        "kind": "intro_ring",
        "stage_en": "Opening · NanKong YiXiao",
        "stage_zh": "南孔医晓 YiXiao",
        "title": "八个智能体接力 × 0.06ms 确定性生命护栏",
        "sub": "老者安之，少者怀之 · 患者端分诊康养 + 医生端 8-Agent 临床协同",
        "voice": "凌晨两点，老人突发胸闷、孩子突发高烧，通用大模型容易把急症聊降级，纯软件又看不到真实体征。大家好，这是南孔医晓 YiXiao——承论语老者安之、少者怀之，打造患者端分诊康养、医生端八智能体临床协同的一核双端平台。",
        "live_badge": False,
    },
    {
        "id": "v02_portal",
        "kind": "shot",
        "image": SHOTS / "ui_index_live.png",
        # (center_x, center_y, zoom_width_ratio) — 全程 16:9 满屏绝无黑边！
        "cam_start": (0.50, 0.50, 1.00),
        "cam_end": (0.58, 0.48, 0.84),
        "stage_en": "Portal · Dual-Engine",
        "stage_zh": "① 旗舰门户与产学研底座",
        "title": "南孔三典立意 · 0.06ms 规则引擎实时在线",
        "sub": "张虎林教授 Nature Comm. 柔性水凝胶传感 × 刘雪宇副教授 CVPR 2025 顶会 AI",
        "voice": "打开新版门户，右侧确定性规则引擎毫秒级试算，105 条双端用例零误差。底层依托太原理工大学张虎林教授 Nature Communications 柔性水凝胶传感硬件，与刘雪宇副教授 CVPR 顶会医学 AI 算法。",
        "cursor": [(0.30, 0.65), (0.74, 0.36), (0.76, 0.55)],
        "click_at": 0.48,
        "callouts": [
            {
                "delay": 0.36, "pos": (0.06, 0.16), "accent": (56, 189, 248),
                "head": "双学院顶刊产学研底座",
                "lines": [
                    "顾问 · 张虎林教授（Nature Comm. 2026）：柔性水凝胶腕贴 / 头巾",
                    "指导 · 刘雪宇副教授（CVPR 2025）：医学影像与多模态分析",
                    "确定性护栏：CN-QZ-RULES v1.1 · Python/JS 105/105 零漂移",
                ],
            }
        ],
    },
    {
        "id": "v03_triage_hw",
        "kind": "shot",
        "image": SHOTS / "ui_triage_live.png",
        "cam_start": (0.50, 0.30, 1.00),
        "cam_end": (0.64, 0.36, 0.72),
        "stage_en": "Triage · Hydrogel Vitals",
        "stage_zh": "② 患者端软硬联动分诊",
        "title": "水凝胶 133bpm + 实时心电波 → 1ms 锁死 120 极高危",
        "sub": "客观体征破解老人嘴上硬扛 · llm_override_allowed=false · 高危零商业",
        "voice": "先看面向家庭的患者端。72 岁张大伯嘴上只说有点累，但水凝胶腕贴捕捉到心率 133 伴冷汗与心电异常，确定性引擎不到一毫秒直接锁死极高危直通 120，严禁大模型降级，界面零商业，并由 DeepSeek 输出细致护理与十秒病史摘要。",
        "cursor": [(0.42, 0.22), (0.80, 0.38), (0.82, 0.52)],
        "click_at": 0.42,
        "callouts": [
            {
                "delay": 0.32, "pos": (0.05, 0.46), "accent": (244, 63, 94),
                "head": "水凝胶体征融合 · 破解硬扛",
                "lines": [
                    "皮肤体温 36.1℃ ｜ 脉搏心率 133 bpm ｜ 体液冷汗 异常↑",
                    "命中规则：R08-HW-01 · R02-EM-01a · 耗时 1.0ms",
                    "硬锁：llm_override_allowed = false · 严禁大模型降级",
                ],
            }
        ],
    },
    {
        "id": "v04_wellness_qa",
        "kind": "shot",
        "image": SHOTS / "ui_wellness_live.png",
        "cam_start": (0.50, 0.32, 1.00),
        "cam_end": (0.44, 0.38, 0.76),
        "stage_en": "SanQu Wellness · Local Economy",
        "stage_zh": "③ 三衢康养智能顾问",
        "title": "语音问养生茶 / 针灸 / 轻训练 · 精准导流衢州康养",
        "sub": "实时推荐常山胡柚青果茶、衢州市中医医院与水亭门步道，贴心提示慢病用药禁忌",
        "voice": "对日常非急症，长辈和游客可随时在三衢康养学堂语音提问：冬天喝什么衢州养生茶、去哪体验杨继洲针灸、在家怎么练防跌倒轻训练。DeepSeek 精准推荐常山胡柚茶、杨继洲医院与水亭门步道，还会提醒降压药与胡柚相互作用。",
        "cursor": [(0.78, 0.30), (0.45, 0.50), (0.55, 0.56)],
        "click_at": 0.30,
        "callouts": [
            {
                "delay": 0.38, "pos": (0.54, 0.16), "accent": (251, 191, 36),
                "head": "急症零商业 · 康养促消费",
                "lines": [
                    "特色茶饮：常山胡柚青果茶 / 道地衢六味温和代茶饮",
                    "正规理疗：衢州市中医医院（杨继洲医院）治未病中心",
                    "安全护栏：提示胡柚与地平类降压药 / 他汀相互作用",
                ],
            }
        ],
    },
    {
        "id": "v05_wellness_fuse",
        "kind": "shot",
        "image": SHOTS / "ui_wellness_fuse.png",
        "cam_start": (0.50, 0.32, 0.98),
        "cam_end": (0.46, 0.34, 0.78),
        "stage_en": "Safety Fuse · 0.06ms Intercept",
        "stage_zh": "④ 康养跨栏急症红旗熔断",
        "title": "误问“胸闷冷汗喝什么茶” → 0.06ms 瞬间熔断直通 120！",
        "sub": "自动叫停全部食养与商业推荐，绝不延误一秒生命救援窗口",
        "voice": "如果老人在康养栏不小心问胸口闷直冒冷汗喝什么养生茶，内置 0.06 毫秒红旗熔断器会瞬间叫停全部食养与商业推荐，绝不延误一秒钟，直接弹出 120 急救通道！",
        "cursor": [(0.74, 0.44), (0.45, 0.36)],
        "click_at": 0.25,
        "dim_bg": 0.35,
        "stamp": {"type": "REJECT", "text": "急症熔断", "sub": "已暂停全部食养推荐 · 直通 120", "delay": 0.32},
    },
    {
        "id": "v06_clinical_relay",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_live.png",
        "cam_start": (0.50, 0.28, 1.00),
        "cam_end": (0.50, 0.32, 0.80),
        "stage_en": "8-Agent Orchestrator · Triage & Interview",
        "stage_zh": "⑤ 医生端：八个智能体开始接力",
        "title": "① 分诊锁急症（心内/呼吸）→ ② 信息差驱动两轮追问",
        "sub": "56岁高血压男胸痛半小时 · 每轮只问 2–3 个高增益关键问题，信息收齐即停",
        "voice": "现在切入后端医生协同工作台，八个独立智能体围绕中心病例状态完整接力。输入 56 岁高血压男性胸痛伴呼吸困难半小时，分诊智能体毫秒级锁定急症并路由心内科与呼吸内科；问诊智能体按临床信息差，两轮收齐核心线索即停。",
        "cursor": [(0.12, 0.42), (0.38, 0.16), (0.48, 0.46)],
        "click_at": 0.28,
        "callouts": [
            {
                "delay": 0.42, "pos": (0.56, 0.46), "accent": (34, 211, 238),
                "head": "分诊与信息差追问已就绪",
                "lines": [
                    "紧急程度：emergency（0.345ms 规则锁定不可降级）",
                    "优先会诊科室：心内科（主责） / 呼吸内科（协查）",
                    "两轮共 6 项高增益追问：压榨样放散痛 + 吸烟30年 + 家族史",
                ],
            }
        ],
    },
    {
        "id": "v07_exam_filter",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_lower.png",
        "cam_start": (0.50, 0.30, 0.96),
        "cam_end": (0.50, 0.22, 0.74),
        "stage_en": "Catalog Gate · 837 Standard Exams",
        "stage_zh": "⑥ 837 目录守门 · 抑制过度检查",
        "title": "目录外检查自动过滤 · 检查结果由人录入绝不伪造数据",
        "sub": "基于 19 科室 / 584 疾病 / 837 标准检查目录，必要 / 鉴别 / 避免三清单严格约束",
        "voice": "鉴别智能体检索 584 项疾病技能后，检查规划严格受 837 项标准目录约束，自动过滤目录外过度检查并标出急性期禁忌；更关键的是，系统绝不伪造任何检验数据，必须等待人工录入真实结果。",
        "cursor": [(0.42, 0.14), (0.52, 0.24)],
        "click_at": 0.38,
        "callouts": [
            {
                "delay": 0.32, "pos": (0.05, 0.46), "accent": (251, 191, 36),
                "head": "837 目录守门器实时拦截",
                "lines": [
                    "已拦截过滤目录外检查（抑制过度检查与模型幻觉）",
                    "急性期禁忌提示：禁止运动负荷试验 / CCTA 延误再灌注",
                    "铁律：检查结果强制由人录入 · 系统绝不伪造数据",
                ],
            }
        ],
    },
    {
        "id": "v08_dual_spec",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_lower.png",
        "cam_start": (0.50, 0.56, 0.94),
        "cam_end": (0.50, 0.58, 0.78),
        "stage_en": "Parallel Consultation · Specialist A / B",
        "stage_zh": "⑦ 双专科并行会诊 · 主治综合",
        "title": "两个专科智能体，双线程并行会诊",
        "sub": "心内科 || 呼吸内科独立推理，主治汇总一致项与冲突项形成综合处置草案",
        "voice": "检验结果录入后，心内科与呼吸内科两大专科智能体双线程并行会诊、独立推理，再由主治智能体汇总一致项与冲突项，形成综合处置草案。",
        "dim_bg": 0.28,
        "callouts": [
            {
                "delay": 0.22, "pos": (0.05, 0.24), "w": 555, "accent": (34, 211, 238),
                "head": "专科 A · 心内科（并行通道 A）",
                "lines": [
                    "高度疑似急性冠脉综合征（ACS / STEMI）",
                    "典型劳力压榨胸痛向左肩臂放射伴大汗持续 30 分钟",
                    "建议立即启动 12 导联心电图复查与急诊再灌注通道",
                ],
            },
            {
                "delay": 0.36, "pos": (0.52, 0.24), "w": 555, "accent": (96, 165, 250),
                "head": "专科 B · 呼吸内科（并行通道 B）",
                "lines": [
                    "原发性呼吸系统疾病证据不足，支持心源性主线",
                    "无咯血与单侧下肢肿痛，胸痛不随呼吸体位加重",
                    "不独立启动抗栓，床旁并行快排肺栓塞与主动脉夹层",
                ],
            },
        ],
    },
    {
        "id": "v09_safety_reject",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_live.png",
        "cam_start": (0.72, 0.34, 0.76),
        "cam_end": (0.78, 0.36, 0.60),
        "stage_en": "Attending · Safety Gate (Veto)",
        "stage_zh": "⑧ Safety Gate 拥有驳回权",
        "title": "第 1 轮驳回：硝酸酯未排除 PDE-5 抑制剂使用史！",
        "sub": "核查过敏、致命禁忌、急症降级与过度检查 —— 强制退回主治修订",
        "voice": "接下来是最核心的一关——Safety Gate 拥有真实驳回权！第 1 轮审查直接驳回了主治草案：方案含硝酸酯类药物，却尚未排除 24 至 48 小时内 PDE-5 抑制剂使用史，联用可致致命低血压，强制退回主治修订！",
        "cursor": [(0.74, 0.34), (0.82, 0.38)],
        "click_at": 0.22,
        "dim_bg": 0.38,
        "shake_at": 0.28,
        "stamp": {"type": "REJECT", "text": "驳回", "sub": "[precondition_0] 未排除 PDE-5 抑制剂使用史", "delay": 0.28},
    },
    {
        "id": "v10_safety_approve",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_live.png",
        "cam_start": (0.76, 0.34, 0.66),
        "cam_end": (0.78, 0.32, 0.58),
        "stage_en": "Safety Gate · Round 2 Approved",
        "stage_zh": "⑨ 安全不是提示，是流程",
        "title": "安全不是提示，是流程",
        "sub": "安全约束发生在结论形成之前，主治补齐前置禁忌后第 2 轮复审正式通过",
        "voice": "主治智能体自动补齐 PDE-5 排除前置条件后，第 2 轮安全复审正式通过。安全不是事后提醒，而是结论形成前的强制流程！",
        "dim_bg": 0.30,
        "stamp": {"type": "APPROVE", "text": "通过", "sub": "第 2 轮安全审查 · 全部护栏落实", "delay": 0.24},
    },
    {
        "id": "v11_outro",
        "kind": "ppt_slide",
        "image": PPT_PREV / "幻灯片12.PNG",
        "cam_start": (0.50, 0.50, 1.00),
        "cam_end": (0.50, 0.50, 0.94),
        "stage_en": "Audit Report & Quzhou Roadmap",
        "stage_zh": "⑩ SSE 全程审计 · 产学研落地",
        "title": "老者安之，少者怀之 · 南孔医晓 YiXiao，守夜三衢！",
        "sub": "35 条 SSE 事件留痕可复盘 · 半年水凝胶硬件 MVP · 一年医疗设备小试报告",
        "voice": "最后，35 条后端 SSE 审计事件全程留痕，生成可复盘临床协作报告，无缝衔接衢州市人民医院胸痛中心。半年冲刺水凝胶硬件 MVP，一年取得小试报告，全面对接网易智企生态。老者安之，少者怀之——感谢各位评委老师！",
        "live_badge": False,
    },
]


# ---------------------------------------------------------------------------
# 1. 并发神经网络中文配音
# ---------------------------------------------------------------------------
async def _tts_one(text: str, mp3_path: Path) -> None:
    comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE)
    await comm.save(str(mp3_path))


def generate_voiceovers() -> List[Tuple[Path, float]]:
    async def _run_all() -> None:
        await asyncio.gather(*[_tts_one(sc["voice"], WORK_DIR / f"{sc['id']}.mp3") for sc in SCENES])

    asyncio.run(_run_all())
    out: List[Tuple[Path, float]] = []
    for sc in SCENES:
        mp3_p = WORK_DIR / f"{sc['id']}.mp3"
        wav_p = WORK_DIR / f"{sc['id']}.wav"
        subprocess.run(
            [FFMPEG, "-y", "-i", str(mp3_p), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(wav_p)],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        with wave.open(str(wav_p), "rb") as wf:
            dur = wf.getnframes() / float(wf.getframerate())
        out.append((wav_p, dur))
        print(f"  [TTS] {sc['id']}: {dur:.2f}s", flush=True)
    return out


# ---------------------------------------------------------------------------
# 2. 立体声现代电子科技 BGM + Whoosh 转场音 + 驳回重击/通过清脆和弦
# ---------------------------------------------------------------------------
def build_stereo_master_audio(
    voice_tracks: List[Tuple[Path, float]], scene_durs: List[float], out_wav: Path
) -> float:
    sr = 44100
    total_dur = sum(scene_durs)
    n_tot = int(math.ceil(total_dur * sr))
    L = np.zeros(n_tot, dtype=np.float32)
    R = np.zeros(n_tot, dtype=np.float32)
    t = np.arange(n_tot, dtype=np.float32) / sr

    # 现代科技感立体声和弦 + 轻量级琶音脉冲（宽声场，绝不喧宾夺主）
    chords = [
        (130.81, 196.00, 261.63, 311.13, 392.00),  # Cm9
        (116.54, 174.61, 233.08, 293.66, 349.23),  # Bb6
        (103.83, 155.56, 207.65, 261.63, 311.13),  # Abmaj7
        (98.00, 146.83, 196.00, 246.94, 293.66),   # G
    ]
    chord_len = 4.0
    bgm_l = np.zeros(n_tot, dtype=np.float32)
    bgm_r = np.zeros(n_tot, dtype=np.float32)

    for idx in range(int(math.ceil(total_dur / chord_len))):
        s0 = int(idx * chord_len * sr)
        s1 = min(n_tot, int((idx + 1) * chord_len * sr))
        st = t[s0:s1] - idx * chord_len
        if len(st) == 0:
            continue
        env = np.minimum(1.0, st / 0.35) * np.minimum(1.0, (chord_len - st) / 0.35)
        fs = chords[idx % len(chords)]
        pad_l = 0.25 * np.sin(2 * np.pi * fs[0] * st) + 0.14 * np.sin(2 * np.pi * fs[1] * st) + 0.12 * np.sin(2 * np.pi * fs[3] * st)
        pad_r = 0.25 * np.sin(2 * np.pi * fs[0] * st) + 0.14 * np.sin(2 * np.pi * fs[2] * st) + 0.12 * np.sin(2 * np.pi * fs[4] * st)
        # 轻量 16 分音符科技脉冲（每 0.25s 轻微点亮）
        arp_step = (st / 0.25).astype(np.int32)
        arp_f = np.array([fs[1], fs[2], fs[3], fs[4]], dtype=np.float32)[arp_step % 4]
        arp_env = np.exp(-((st % 0.25) * 18.0)) * 0.055
        arp_sig = np.sin(2 * np.pi * arp_f * st) * arp_env
        sub_kick = 0.07 * np.exp(-((st % 0.5) * 16.0)) * np.sin(2 * np.pi * 62.0 * st)
        bgm_l[s0:s1] = (pad_l + arp_sig * 0.8 + sub_kick) * env
        bgm_r[s0:s1] = (pad_r + arp_sig * 1.1 + sub_kick) * env

    fi = min(n_tot, int(1.0 * sr))
    fo = min(n_tot, int(1.8 * sr))
    bgm_l[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    bgm_r[:fi] *= np.linspace(0, 1, fi, dtype=np.float32)
    bgm_l[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    bgm_r[-fo:] *= np.linspace(1, 0, fo, dtype=np.float32)
    L += bgm_l * 0.11
    R += bgm_r * 0.11

    rng = np.random.default_rng(42)
    cursor = 0.0
    for idx, (sc, (wav_p, _), sdur) in enumerate(zip(SCENES, voice_tracks, scene_durs)):
        with wave.open(str(wav_p), "rb") as wf:
            v = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
        si = int((cursor + 0.14) * sr)
        ei = min(n_tot, si + len(v))
        if ei > si:
            L[si:ei] += v[: ei - si] * 0.94
            R[si:ei] += v[: ei - si] * 0.94

        # 转场柔和气流感 Whoosh SFX
        if idx > 0:
            wi = max(0, int((cursor - 0.12) * sr))
            wn = int(0.28 * sr)
            wt = np.arange(wn, dtype=np.float32) / sr
            noise = rng.normal(0, 1, wn).astype(np.float32)
            # 简单移动平均低通滤波模拟柔和空气声
            k = np.ones(18, dtype=np.float32) / 18.0
            whoosh = np.convolve(noise, k, mode="same") * np.sin(np.pi * wt / 0.28) * 0.12
            we = min(n_tot, wi + wn)
            if we > wi:
                L[wi:we] += whoosh[: we - wi] * 0.9
                R[wi:we] += whoosh[: we - wi] * 1.1

        # 印章冲击 / 通过提示音
        st_cfg = sc.get("stamp")
        if st_cfg:
            hi = int((cursor + sdur * float(st_cfg.get("delay", 0.28))) * sr)
            if st_cfg["type"] == "REJECT":
                dn = int(0.50 * sr)
                st_t = np.arange(dn, dtype=np.float32) / sr
                sfx = 0.42 * np.sin(2 * np.pi * (105.0 - 50.0 * st_t) * st_t) * np.exp(-st_t * 6.5)
                sfx += 0.14 * np.sin(2 * np.pi * 310.0 * st_t) * np.exp(-st_t * 14.0)
            else:
                dn = int(0.60 * sr)
                st_t = np.arange(dn, dtype=np.float32) / sr
                sfx = (
                    0.20 * np.sin(2 * np.pi * 523.25 * st_t) * np.exp(-st_t * 5.5)
                    + 0.20 * np.sin(2 * np.pi * 659.25 * np.maximum(0, st_t - 0.07)) * np.exp(-np.maximum(0, st_t - 0.07) * 5.5)
                    + 0.24 * np.sin(2 * np.pi * 783.99 * np.maximum(0, st_t - 0.14)) * np.exp(-np.maximum(0, st_t - 0.14) * 4.5)
                )
            he = min(n_tot, hi + len(sfx))
            if he > hi:
                L[hi:he] += sfx[: he - hi]
                R[hi:he] += sfx[: he - hi]
        cursor += sdur

    stereo = np.stack([L, R], axis=1)
    peak = float(np.max(np.abs(stereo))) or 1.0
    if peak > 0.95:
        stereo *= (0.94 / peak)
    pcm = (np.clip(stereo, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return total_dur


# ---------------------------------------------------------------------------
# 3. 预渲染特效贴图（霓虹发光印章、毛玻璃浮空卡、柔和渐变暗角、精致光标）
# ---------------------------------------------------------------------------
def alpha_blit(dst_bgr: np.ndarray, spr_rgba: np.ndarray, cx: int, cy: int, scale: float = 1.0, opacity: float = 1.0) -> None:
    if opacity <= 0.01 or scale <= 0.05:
        return
    sh, sw = spr_rgba.shape[:2]
    nw, nh = max(2, int(round(sw * scale))), max(2, int(round(sh * scale)))
    spr = spr_rgba if (nw == sw and nh == sh) else cv2.resize(spr_rgba, (nw, nh), interpolation=cv2.INTER_LINEAR)
    px = int(round(cx - nw / 2.0))
    py = int(round(cy - nh / 2.0))
    x0, y0 = max(0, px), max(0, py)
    x1, y1 = min(W, px + nw), min(H, py + nh)
    if x1 <= x0 or y1 <= y0:
        return
    sub = spr[y0 - py : y1 - py, x0 - px : x1 - px]
    a = (sub[:, :, 3:4].astype(np.float32) / 255.0) * opacity
    fg = cv2.cvtColor(sub[:, :, :3], cv2.COLOR_RGB2BGR).astype(np.float32)
    bg = dst_bgr[y0:y1, x0:x1].astype(np.float32)
    dst_bgr[y0:y1, x0:x1] = (bg * (1.0 - a) + fg * a).astype(np.uint8)


def build_neon_stamp(stamp: Dict[str, Any]) -> np.ndarray:
    """《医晓.mp4》同款暗底半透明霓虹发光印章（真实外发光 Bloom + 清晰边框）。"""
    is_rej = stamp["type"] == "REJECT"
    neon = (251, 113, 133) if is_rej else (52, 211, 153)
    fill_bg = (32, 10, 20, 215) if is_rej else (6, 36, 32, 218)

    bw, bh = 560, 196
    pad = 36
    base = Image.new("RGBA", (bw + pad * 2, bh + pad * 2), (0, 0, 0, 0))
    # 1. 外发光层
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    gd.rounded_rectangle((pad, pad, pad + bw, pad + bh), radius=18, outline=(neon[0], neon[1], neon[2], 210), width=10)
    glow = glow.filter(ImageFilter.GaussianBlur(radius=14))
    base = Image.alpha_composite(base, glow)

    # 2. 暗玻璃本体 + 霓虹细框 + 发光文字
    bd = ImageDraw.Draw(base, "RGBA")
    bd.rounded_rectangle((pad, pad, pad + bw, pad + bh), radius=18, fill=fill_bg, outline=(neon[0], neon[1], neon[2], 255), width=4)
    f_big = get_font(68, "bold")
    tw = bd.textlength(stamp["text"], font=f_big)
    bd.text((pad + (bw - tw) / 2, pad + 24), stamp["text"], font=f_big, fill=(neon[0], neon[1], neon[2], 255))

    f_sub = get_font(20, "reg")
    sw = bd.textlength(stamp["sub"], font=f_sub)
    bd.text((pad + (bw - sw) / 2, pad + 128), stamp["sub"], font=f_sub, fill=(241, 245, 249, 245))

    rot = base.rotate(6, resample=Image.Resampling.BICUBIC, expand=True)
    return np.array(rot)


def build_callout_card(card: Dict[str, Any]) -> np.ndarray:
    """《医晓.mp4》同款暗色毛玻璃浮空高亮卡片（带霓虹外发光与顶部微色条）。"""
    cw = int(card.get("w", 520))
    lines = card.get("lines") or []
    ch = 64 + len(lines) * 34 + 18
    pad = 26
    acc = card.get("accent", (56, 189, 248))

    base = Image.new("RGBA", (cw + pad * 2, ch + pad * 2), (0, 0, 0, 0))
    glow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    gd.rounded_rectangle((pad, pad, pad + cw, pad + ch), radius=14, outline=(acc[0], acc[1], acc[2], 145), width=6)
    glow = glow.filter(ImageFilter.GaussianBlur(radius=10))
    base = Image.alpha_composite(base, glow)

    d = ImageDraw.Draw(base, "RGBA")
    d.rounded_rectangle((pad, pad, pad + cw, pad + ch), radius=14, fill=(7, 17, 34, 228), outline=(acc[0], acc[1], acc[2], 225), width=2)
    d.rounded_rectangle((pad + 18, pad + 18, pad + 22, pad + 44), radius=2, fill=(acc[0], acc[1], acc[2], 255))
    d.text((pad + 34, pad + 16), card["head"], font=get_font(22, "bold"), fill=(248, 250, 252, 255))
    for i, ln in enumerate(lines):
        d.text((pad + 22, pad + 58 + i * 34), "• " + ln, font=get_font(16, "reg"), fill=(203, 213, 225, 245))
    return np.array(base)


def build_vignette_and_topbar(sc: Dict[str, Any]) -> np.ndarray:
    """无黑框！顶部极简半透明阶段栏 + 底部柔和透明暗角渐变。"""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    arr = np.zeros((H, W, 4), dtype=np.uint8)
    # 顶部 64px 极柔渐暗
    for y in range(68):
        a = int(175 * ((1.0 - y / 68.0) ** 1.4))
        arr[y, :, 0:3] = (5, 11, 22)
        arr[y, :, 3] = a
    # 底部 175px 电影级渐暗暗角（完全不生硬！）
    for dy in range(185):
        y = H - 1 - dy
        a = int(228 * ((1.0 - dy / 185.0) ** 1.35))
        arr[y, :, 0:3] = (4, 10, 20)
        arr[y, :, 3] = a
    layer = Image.fromarray(arr, mode="RGBA")
    d = ImageDraw.Draw(layer, "RGBA")

    # 顶部左：极简呼吸蓝点 + 阶段名 + 英文副标（同款医晓.mp4）
    d.ellipse((32, 21, 40, 29), fill=(56, 189, 248, 255))
    d.text((50, 14), sc["stage_zh"], font=get_font(18, "bold"), fill=(226, 232, 240, 245))
    zh_w = int(d.textlength(sc["stage_zh"], font=get_font(18, "bold")))
    d.text((62 + zh_w, 17), sc["stage_en"], font=get_font(14, "light"), fill=(148, 163, 184, 210))

    # 顶部右：实机录制优雅胶囊
    if sc.get("live_badge", True):
        d.text((875, 17), "等待模型响应处已加速", font=get_font(13, "light"), fill=(148, 163, 184, 190))
        d.rounded_rectangle((1028, 10, 1252, 38), radius=14, fill=(42, 12, 24, 195), outline=(244, 63, 94, 180), width=1)
        d.ellipse((1042, 20, 1050, 28), fill=(251, 113, 133, 255))
        d.text((1058, 14), "实机录制 · 真实模型响应", font=get_font(14, "bold"), fill=(254, 205, 211, 245))

    return np.array(layer)


def build_bottom_caption_sprite(sc: Dict[str, Any]) -> np.ndarray:
    """《医晓.mp4》标志性左下青/红发光竖杠 + 现代纤细大字标题（支持滑入动效）。"""
    cw, ch = 1160, 110
    img = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    is_alert = bool(sc.get("stamp") and sc["stamp"]["type"] == "REJECT")
    bar_c = (244, 63, 94) if is_alert else (34, 211, 238)

    # 竖杠发光
    g = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    ImageDraw.Draw(g, "RGBA").rectangle((14, 14, 22, 92), fill=(bar_c[0], bar_c[1], bar_c[2], 200))
    g = g.filter(ImageFilter.GaussianBlur(radius=6))
    img = Image.alpha_composite(img, g)
    d = ImageDraw.Draw(img, "RGBA")
    d.rectangle((15, 14, 20, 92), fill=(bar_c[0], bar_c[1], bar_c[2], 255))

    # 清晰大标题 + 副标题（带微投影保证亮色网页上也 100% 锐利可读）
    f_t = get_font(34, "bold")
    f_s = get_font(18, "reg")
    d.text((38, 13), sc["title"], font=f_t, fill=(0, 0, 0, 150))
    d.text((36, 11), sc["title"], font=f_t, fill=(255, 255, 255, 255))
    d.text((37, 63), sc["sub"], font=f_s, fill=(0, 0, 0, 140))
    d.text((36, 62), sc["sub"], font=f_s, fill=(203, 213, 225, 245))
    return np.array(img)


def build_cursor_sprite() -> np.ndarray:
    img = Image.new("RGBA", (36, 44), (0, 0, 0, 0))
    d = ImageDraw.Draw(img, "RGBA")
    pts = [(4, 3), (4, 33), (12, 25), (18, 38), (23, 35), (17, 23), (28, 23)]
    d.polygon([(x + 2, y + 2) for x, y in pts], fill=(0, 0, 0, 120))
    d.polygon(pts, fill=(255, 255, 255, 255), outline=(15, 23, 42, 255))
    return np.array(img)


# ---------------------------------------------------------------------------
# 4. 亚像素 30fps 全满屏相机引擎（彻底零卡顿！）
# ---------------------------------------------------------------------------
def subpixel_camera_frame(
    src_bgr: np.ndarray,
    cam_start: Tuple[float, float, float],
    cam_end: Tuple[float, float, float],
    progress: float,
    shake_xy: Tuple[float, float] = (0.0, 0.0),
) -> np.ndarray:
    """
    使用 cv2.warpAffine 浮点亚像素三次插值（INTER_CUBIC）：
    - cam = (center_x_norm, center_y_norm, visible_width_ratio)
    - 自动将取景框夹在图像边界内，保证 100% 满屏 16:9 绝无任何黑边！
    """
    e = ease_in_out_cubic(progress)
    cx_n = cam_start[0] + (cam_end[0] - cam_start[0]) * e
    cy_n = cam_start[1] + (cam_end[1] - cam_start[1]) * e
    vw_n = cam_start[2] + (cam_end[2] - cam_start[2]) * e

    sh, sw = src_bgr.shape[:2]
    # 保证取景框严格满足 16:9 比例且不超出原图宽高
    view_w = min(float(sw), sw * vw_n)
    view_h = view_w * (H / float(W))
    if view_h > sh:
        view_h = float(sh)
        view_w = view_h * (W / float(H))

    cx = cx_n * sw
    cy = cy_n * sh
    cx = max(view_w / 2.0, min(sw - view_w / 2.0, cx))
    cy = max(view_h / 2.0, min(sh - view_h / 2.0, cy))

    scale = W / view_w
    tx = W / 2.0 - cx * scale + shake_xy[0]
    ty = H / 2.0 - cy * scale + shake_xy[1]
    M = np.array([[scale, 0.0, tx], [0.0, scale, ty]], dtype=np.float32)
    return cv2.warpAffine(src_bgr, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


# 预构建第 1 幕静态背景底图（只高斯模糊 1 次，30fps 渲染只需 2ms/帧！）
def build_intro_static_bg() -> Image.Image:
    img = Image.new("RGBA", (W, H), (5, 12, 26, 255))
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    for gx in range(0, W, 64):
        gd.line([(gx, 0), (gx, H)], fill=(56, 189, 248, 15), width=1)
    for gy in range(0, H, 64):
        gd.line([(0, gy), (W, gy)], fill=(56, 189, 248, 15), width=1)
    gd.ellipse((680, 60, 1220, 600), fill=(14, 165, 233, 38))
    gd.ellipse((790, 170, 1110, 490), fill=(34, 211, 238, 22))
    gd.ellipse((40, 300, 480, 680), fill=(245, 158, 11, 20))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=30))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img, "RGBA")

    d.text((74, 86), "网易智企帝王蟹黑客松（衢州站）  /  赛道 E TOP25 决赛", font=get_font(16, "reg"), fill=(148, 163, 184, 230))
    d.text((72, 124), "南孔医晓", font=get_font(72, "bold"), fill=(248, 250, 252, 255))
    d.text((374, 158), "YiXiao", font=get_font(38, "bold"), fill=(56, 189, 248, 255))
    d.text((76, 218), "H O S P I T A L   A G E N T   ×   三 衢 康 养", font=get_font(16, "bold"), fill=(251, 191, 36, 235))
    d.rectangle((76, 252, 148, 257), fill=(37, 99, 235, 255))
    d.rectangle((154, 252, 196, 257), fill=(251, 191, 36, 255))
    d.text((76, 276), "“老者安之，少者怀之”", font=get_font(28, "bold"), fill=(253, 224, 71, 255))
    d.text((76, 318), "八个智能体接力 × 0.06ms 确定性生命护栏 × 水凝胶传感", font=get_font(19, "reg"), fill=(203, 213, 225, 240))
    return img


def render_intro_frame(base_img: Image.Image, progress: float) -> np.ndarray:
    img = base_img.copy()
    d = ImageDraw.Draw(img, "RGBA")

    stats = [("8", "独立智能体"), ("19", "临床科室"), ("584", "疾病 Skill"), ("837", "标准检查"), ("0.06ms", "确定性护栏")]
    for idx, (num, lbl) in enumerate(stats):
        t = max(0.0, min(1.0, (progress * 3.4) - idx * 0.16))
        e = ease_out_expo(t)
        a = int(255 * e)
        dy = int((1.0 - e) * 16)
        sx = 76 + idx * 116
        col = (56, 189, 248, a) if idx < 4 else (251, 191, 36, a)
        d.text((sx, 392 + dy), num, font=get_font(36 if idx < 4 else 28, "bold"), fill=col)
        d.text((sx, 442 + dy), lbl, font=get_font(13, "reg"), fill=(148, 163, 184, a))

    # 右侧 8-Agent 发光八边形环 + 流畅旋转奔跑光点
    cx, cy, rad = 955, 315, 186
    nodes = ["分诊", "问诊", "鉴别", "检查", "双专科", "主治", "安全", "审计"]
    pts = [(cx + rad * math.cos(-math.pi / 2 + i * math.pi / 4), cy + rad * math.sin(-math.pi / 2 + i * math.pi / 4)) for i in range(8)]
    for i in range(8):
        d.line([pts[i], pts[(i + 1) % 8]], fill=(56, 189, 248, 115), width=2)

    run_pos = (progress * 2.2) % 1.0 * 8.0
    si = int(run_pos) % 8
    sf = run_pos - int(run_pos)
    dx = pts[si][0] + (pts[(si + 1) % 8][0] - pts[si][0]) * sf
    dy = pts[si][1] + (pts[(si + 1) % 8][1] - pts[si][1]) * sf
    d.ellipse((dx - 11, dy - 11, dx + 11, dy + 11), fill=(34, 211, 238, 130))
    d.ellipse((dx - 5, dy - 5, dx + 5, dy + 5), fill=(255, 255, 255, 255))

    d.text((cx - 60, cy - 22), "CaseState", font=get_font(24, "bold"), fill=(56, 189, 248, 255))
    d.text((cx - 48, cy + 10), "中心病例状态", font=get_font(15, "reg"), fill=(148, 163, 184, 230))

    for i, (nx, ny) in enumerate(pts):
        hot = (i == si)
        bw, bh = 90, 40
        box = (nx - bw / 2, ny - bh / 2, nx + bw / 2, ny + bh / 2)
        bg = (14, 165, 233, 80) if hot else (9, 22, 42, 238)
        bd = (34, 211, 238, 255) if hot else ((244, 63, 94, 225) if i == 6 else (56, 189, 248, 175))
        d.rounded_rectangle(box, radius=20, fill=bg, outline=bd, width=2)
        f = get_font(17, "bold")
        tw = d.textlength(nodes[i], font=f)
        d.text((nx - tw / 2, ny - 11), nodes[i], font=f, fill=(255, 255, 255, 255))

    return cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2BGR)


# ---------------------------------------------------------------------------
# 5. 主流程：并发配音 -> 立体声混音 -> 30fps 亚像素特效渲染 -> H.264 成片
# ---------------------------------------------------------------------------
def main() -> None:
    print("Step 1/4: 并发生成 11 幕高能中文神经网络配音...", flush=True)
    voice_tracks = generate_voiceovers()
    scene_durs = [round(dur + 0.30, 2) for _, dur in voice_tracks]
    total_dur = sum(scene_durs)
    print(f"Step 2/4: 合成宽声场立体声 BGM + Whoosh + 冲击音（总时长 {total_dur:.1f}s = {int(total_dur//60)}分{int(total_dur%60):02d}秒）...", flush=True)
    master_wav = WORK_DIR / "master_stereo.wav"
    build_stereo_master_audio(voice_tracks, scene_durs, master_wav)

    print("Step 3/4: 亚像素 30fps (1280x720) 电影级特效渲染...", flush=True)
    loaded_bgr: Dict[str, np.ndarray] = {}
    for sc in SCENES:
        if "image" in sc:
            im = Image.open(sc["image"]).convert("RGB")
            loaded_bgr[sc["id"]] = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)

    intro_bg = build_intro_static_bg()
    cursor_spr = build_cursor_sprite()

    raw_mp4 = WORK_DIR / "silent_30fps.mp4"
    writer = cv2.VideoWriter(str(raw_mp4), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))

    fade_frames = 10  # 0.33s 丝滑叠化
    prev_tail: Optional[np.ndarray] = None
    global_frame = 0

    for s_idx, (sc, sdur) in enumerate(zip(SCENES, scene_durs)):
        n_frames = int(round(sdur * FPS))
        print(f"  Rendering [{s_idx+1:02d}/{len(SCENES)}] {sc['id']} ({sdur:.2f}s, {n_frames}f)...", flush=True)

        vig_rgba = build_vignette_and_topbar(sc)
        vig_a = vig_rgba[:, :, 3:4].astype(np.float32) / 255.0
        vig_inv = 1.0 - vig_a
        vig_fg = cv2.cvtColor(vig_rgba[:, :, :3], cv2.COLOR_RGB2BGR).astype(np.float32) * vig_a

        cap_spr = build_bottom_caption_sprite(sc)
        stamp_spr = build_neon_stamp(sc["stamp"]) if sc.get("stamp") else None
        callout_sprs = [(c, build_callout_card(c)) for c in (sc.get("callouts") or [])]

        for f_i in range(n_frames):
            prog = f_i / max(1, n_frames - 1)
            sec_local = f_i / float(FPS)

            # 驳回砸印瞬间的 0.25s 轻微电影震动
            shake_xy = (0.0, 0.0)
            if sc.get("shake_at") is not None:
                dt_sh = prog - float(sc["shake_at"])
                if 0.0 <= dt_sh <= 0.06:
                    amp = 9.0 * (1.0 - dt_sh / 0.06)
                    shake_xy = (amp * math.sin(dt_sh * 240.0), amp * math.cos(dt_sh * 190.0))

            if sc["kind"] == "intro_ring":
                bgr = render_intro_frame(intro_bg, prog)
            else:
                bgr = subpixel_camera_frame(loaded_bgr[sc["id"]], sc["cam_start"], sc["cam_end"], prog, shake_xy)

            # 背景聚光渐暗（为浮空卡片与霓虹印章腾出景深层次！）
            dim_target = float(sc.get("dim_bg", 0.0))
            if dim_target > 0.0:
                dim_t = ease_out_expo(min(1.0, max(0.0, (prog - 0.16) / 0.18)))
                factor = 1.0 - dim_target * dim_t
                bgr = (bgr.astype(np.float32) * factor).astype(np.uint8)

            # 贝塞尔丝滑光标 + 点击扩散光波涟漪
            c_pts = sc.get("cursor")
            if c_pts and len(c_pts) >= 2:
                segs = len(c_pts) - 1
                u_all = min(0.999, max(0.0, (prog - 0.05) / 0.85)) * segs
                si = int(u_all)
                sf = ease_in_out_cubic(u_all - si)
                mx = int((c_pts[si][0] + (c_pts[si + 1][0] - c_pts[si][0]) * sf) * W)
                my = int((c_pts[si][1] + (c_pts[si + 1][1] - c_pts[si][1]) * sf) * H)
                # 点击光波涟漪
                cat = sc.get("click_at")
                if cat is not None and 0.0 <= (prog - cat) <= 0.12:
                    rt = (prog - cat) / 0.12
                    rad_r = int(8 + 34 * ease_out_expo(rt))
                    overlay = bgr.copy()
                    cv2.circle(overlay, (mx, my), rad_r, (238, 211, 34), 2, cv2.LINE_AA)
                    bgr = cv2.addWeighted(overlay, 1.0 - rt, bgr, rt, 0)
                alpha_blit(bgr, cursor_spr, mx + 12, my + 16, 1.0, 0.96)

            # 浮空毛玻璃高亮卡片（弹性 spring 弹出）
            for c_cfg, c_spr in callout_sprs:
                cdel = float(c_cfg.get("delay", 0.30))
                if prog >= cdel:
                    ct = min(1.0, (prog - cdel) / 0.09)
                    ce = ease_out_back(ct, 1.3)
                    sc_val = 0.88 + 0.12 * ce
                    op_val = min(1.0, ct * 1.6)
                    sh_c, sw_c = c_spr.shape[:2]
                    cx_p = int(c_cfg["pos"][0] * W + sw_c / 2.0)
                    cy_p = int(c_cfg["pos"][1] * H + sh_c / 2.0 + (1.0 - ease_out_expo(ct)) * 22)
                    alpha_blit(bgr, c_spr, cx_p, cy_p, sc_val, op_val)

            # 霓虹发光倾斜印章（弹性砸印）
            if stamp_spr is not None:
                sdel = float(sc["stamp"].get("delay", 0.28))
                if prog >= sdel:
                    st_p = min(1.0, (prog - sdel) / 0.10)
                    # 从 1.55 弹性砸回 1.0（带轻微回弹）
                    sc_val = 1.55 - 0.55 * ease_out_back(st_p, 1.5)
                    op_val = min(1.0, st_p * 2.0)
                    alpha_blit(bgr, stamp_spr, int(W * 0.38), int(H * 0.48), sc_val, op_val)

            # 柔和顶底暗角与极简阶段栏
            bgr = (bgr.astype(np.float32) * vig_inv + vig_fg).astype(np.uint8)

            # 底部《医晓.mp4》风格标题（每幕开场 0.45s 丝滑上浮渐显）
            ct_in = min(1.0, sec_local / 0.45)
            ce_in = ease_out_expo(ct_in)
            cap_y = int(H - 64 + (1.0 - ce_in) * 24)
            alpha_blit(bgr, cap_spr, int(cap_spr.shape[1] / 2 + 28), cap_y, 1.0, ce_in)

            # 极细 3px 底部发光进度条
            pw = int(W * min(1.0, (global_frame / float(FPS)) / max(0.1, total_dur)))
            bgr[H - 3 : H, :] = (40, 26, 18)
            if pw > 0:
                bgr[H - 3 : H, :pw] = (238, 211, 34)

            if prev_tail is not None and f_i < fade_frames:
                a = ease_in_out_cubic((f_i + 1) / float(fade_frames + 1))
                bgr = cv2.addWeighted(bgr, a, prev_tail, 1.0 - a, 0)

            writer.write(bgr)
            if f_i == n_frames - 1:
                prev_tail = bgr.copy()
            global_frame += 1

    writer.release()

    print("Step 4/4: ffmpeg 封装 30fps H.264 + 立体声 AAC 192kbps 成片...", flush=True)
    subprocess.run(
        [
            FFMPEG, "-y",
            "-i", str(raw_mp4),
            "-i", str(master_wav),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(OUT_MP4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"DONE v2.0! -> {OUT_MP4} ({mb:.2f} MB, {total_dur:.1f}s @ 30fps)", flush=True)
    if OUT_MIRROR.parent.exists():
        shutil.copy2(OUT_MP4, OUT_MIRROR)
        print(f"MIRROR -> {OUT_MIRROR}", flush=True)


if __name__ == "__main__":
    main()
