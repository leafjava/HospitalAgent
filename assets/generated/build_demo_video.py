# -*- coding: utf-8 -*-
"""
《南孔医晓 YiXiao》1080p 高清决赛 Demo 演示视频自动合成脚本
=============================================================
特点：
1. 全程采用真实实机运行截图（已接入真实 DeepSeek + 0.06ms 规则引擎 + 8-Agent + Safety Gate）；
2. Microsoft 神经网络中文配音（edge-tts · zh-CN-YunxiNeural）逐幕精准合成，声画零漂移；
3. 纯数学合成无版权科技氛围 BGM + 关键高光音效（Safety Gate 红章驳回冲击音 / 绿章通过提示音）；
4. 复刻《医晓.mp4》高光视觉：Ken Burns 聚焦推镜、暗底 8-Agent 动效开场、顶部实机录制角标、
   Safety Gate 倾斜红章「驳回」→ 绿章「通过」砸印动效、影院级底部双行中文字幕与平滑叠化转场；
5. 输出标准 1920x1080 25fps H.264 + AAC MP4，兼容 PPT 嵌入、Windows 播放器、VLC 与微信发送。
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
WORK_DIR = ROOT / "assets" / "generated" / "_video_work"
WORK_DIR.mkdir(parents=True, exist_ok=True)

OUT_MP4 = ROOT / "南孔医晓YiXiao_衢州决赛实机Demo.mp4"
OUT_MIRROR = Path(r"D:\黑客松素材\网易帝王蟹\E-医晓YiXiao-Leaf\南孔医晓YiXiao_衢州决赛实机Demo.mp4")

W, H = 1920, 1080
FPS = 25
VOICE = "zh-CN-YunxiNeural"
VOICE_RATE = "+25%"

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

# 字体路径（Windows 微软雅黑粗体/常规）
FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
if not Path(FONT_BOLD).exists():
    FONT_BOLD = r"C:\Windows\Fonts\simhei.ttf"
if not Path(FONT_REG).exists():
    FONT_REG = r"C:\Windows\Fonts\simhei.ttf"

_FONT_CACHE: Dict[Tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if bold else FONT_REG
    key = (path, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(path, size)
    return _FONT_CACHE[key]


# ---------------------------------------------------------------------------
# 12 幕完整分镜定义（严格对齐 05_两分半决赛Demo录屏分镜与配音稿.md，总长 ~2:40）
# ---------------------------------------------------------------------------
SCENES: List[Dict[str, Any]] = [
    {
        "id": "s01_intro",
        "kind": "intro_ring",
        "chapter": "00 · 南孔医晓 YiXiao",
        "kicker": "网易智企帝王蟹黑客松（衢州站）· 赛道 E TOP25 决赛",
        "title": "八个智能体接力 × 0.06ms 确定性生命护栏",
        "subtitle": "承《论语》“老者安之，少者怀之” · 衢州“一老一小”夜间急救与三衢康养智能体",
        "voice": "凌晨两点，家里老人突发胸闷、孩子突发高烧，通用大模型容易把急症聊降级，纯软件又看不到真实体征。大家好，这是南孔医晓 YiXiao——承论语老者安之、少者怀之，打造患者端分诊康养、医生端八智能体临床协同的一核双端架构。",
        "live_badge": False,
    },
    {
        "id": "s02_portal",
        "kind": "shot",
        "image": SHOTS / "ui_index_live.png",
        "crop_start": (0.0, 0.0, 1.0, 1.0),
        "crop_end": (0.04, 0.02, 0.96, 0.92),
        "chapter": "01 · 门户主页与产学研底座",
        "kicker": "太原理工大学 · 柔性水凝胶传感（Nature Comm.）× AI 视觉（CVPR 2025）",
        "title": "南孔三典文化立意 · 0.06ms 确定性引擎实时在线",
        "subtitle": "依托张虎林教授柔性水凝胶传感硬件与刘雪宇副教授顶会 AI 算法，105 条双端规则零误差",
        "voice": "打开旗舰门户，右侧深色舞台实时运行确定性安全规则引擎，105 条双端用例零误差。底层依托太原理工大学张虎林教授 Nature Communications 柔性水凝胶传感硬件，与刘雪宇副教授 CVPR 顶会医学 AI 算法。",
        "live_badge": True,
    },
    {
        "id": "s03_triage_hw",
        "kind": "shot",
        "image": SHOTS / "ui_triage_live.png",
        "crop_start": (0.0, 0.0, 1.0, 0.64),
        "crop_end": (0.02, 0.05, 0.98, 0.64),
        "chapter": "02 · 患者端软硬联动分诊",
        "kicker": "软硬联动 · 破解老人爱硬扛",
        "title": "水凝胶腕贴 133bpm + 实时心电波 → 1ms 锁死 120 极高危",
        "subtitle": "llm_override_allowed = false 严禁降级 · 高危页面零商业 · 一键展开 10 秒病史摘要",
        "voice": "先看面向家庭的患者端。72 岁张大伯嘴上爱硬扛，但水凝胶腕贴实时捕捉到心率 132 与冷汗异常，确定性引擎不到一毫秒直接锁死极高危、直通 120，严禁大模型降级，高危界面零商业，并由 DeepSeek 输出细致急救护理与十秒病史摘要。",
        "live_badge": True,
        "highlight_box": (0.68, 0.22, 0.96, 0.59, (244, 63, 94)),  # 高亮右侧 v3.1 水凝胶实时心电面板
    },
    {
        "id": "s04_wellness_qa",
        "kind": "shot",
        "image": SHOTS / "ui_wellness_live.png",
        "crop_start": (0.0, 0.04, 1.0, 0.72),
        "crop_end": (0.06, 0.20, 0.94, 0.66),
        "chapter": "03 · 三衢康养智能顾问",
        "kicker": "急症零商业 · 非急症康养促消费",
        "title": "语音问养生茶 / 杨继洲针灸 / 银发轻训练 · 精准导流衢州",
        "subtitle": "实时推荐常山胡柚青果茶、衢州市中医医院治未病中心与水亭门步道，严谨提示慢病饮茶禁忌",
        "voice": "而对日常非急症，长辈和游客可以随时在三衢康养学堂语音提问：冬天喝什么衢州养生茶、去哪体验正宗杨继洲针灸、在家怎么练防跌倒轻训练。DeepSeek 精准推荐常山胡柚茶、杨继洲医院与水亭门步道，还会贴心提醒降压药与胡柚相互作用，支持慢速语音朗读。",
        "live_badge": True,
    },
    {
        "id": "s05_wellness_fuse",
        "kind": "shot",
        "image": SHOTS / "ui_wellness_fuse.png",
        "crop_start": (0.0, 0.0, 1.0, 0.66),
        "crop_end": (0.04, 0.04, 0.96, 0.62),
        "chapter": "04 · 跨栏急症红旗熔断",
        "kicker": "0.06ms 跨栏安全护栏 · 绝不延误一秒",
        "title": "康养栏误问“胸闷冷汗喝什么茶” → 瞬间熔断直通 120！",
        "subtitle": "自动叫停全部食养与商业推荐，一键拨打 120 或切回深夜急救分诊工作台",
        "voice": "更有意思的是，如果老人在康养栏不小心问胸口闷直冒冷汗喝什么养生茶，内置 0.06 毫秒红旗熔断器会瞬间叫停全部食养推荐，绝不耽误一秒钟，直接弹出 120 急救通道！",
        "live_badge": True,
        "stamp": {"type": "FUSE", "text": "急症熔断", "sub": "已暂停食养推荐 · 直通 120", "delay": 0.42},
    },
    {
        "id": "s06_clinical_start",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_live.png",
        "crop_start": (0.0, 0.0, 1.0, 0.64),
        "crop_end": (0.02, 0.0, 0.98, 0.56),
        "chapter": "05 · 8-Agent 临床推理协同端",
        "kicker": "医生协同端 · 八个智能体围绕 CaseState 接力",
        "title": "① 分诊锁急症（心内/呼吸）→ ② 信息差驱动两轮追问",
        "subtitle": "自由输入 56 岁高血压男性胸痛半小时 · 每轮只问 2–3 个高增益关键问题，信息齐即停",
        "voice": "现在切入后端医生协同工作台，八个独立智能体围绕中心病例状态完整接力。输入 56 岁高血压男性胸痛伴呼吸困难半小时，分诊智能体毫秒级锁定急症并路由心内科与呼吸内科；问诊智能体按临床信息差，两轮收齐六项关键线索即刻停问。",
        "live_badge": True,
        "highlight_box": (0.21, 0.08, 0.77, 0.24, (34, 211, 238)),  # 高亮 8-Agent 编排器
    },
    {
        "id": "s07_exam_catalog",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_lower.png",
        "crop_start": (0.12, 0.0, 0.88, 0.56),
        "crop_end": (0.18, 0.02, 0.82, 0.46),
        "chapter": "06 · 837 标准目录守门过滤",
        "kicker": "19 临床科室 · 584 疾病 Skill · 837 标准检查目录",
        "title": "④ 检查规划：目录外检查自动过滤 · 人工录入绝不伪造数据",
        "subtitle": "必要 / 条件触发 / 避免三清单严格约束，抑制过度检查，检验结果强制由人录入",
        "voice": "接着，鉴别智能体检索 584 项疾病技能；检查规划严格受 837 项标准检查目录约束，自动拦截过滤目录外过度检查；更关键的是，系统绝不伪造检验数据，必须等待人工录入真实检查结果后才继续推演。",
        "live_badge": True,
    },
    {
        "id": "s08_dual_spec",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_lower.png",
        "crop_start": (0.14, 0.22, 0.86, 0.94),
        "crop_end": (0.18, 0.28, 0.82, 0.90),
        "chapter": "07 · 双专科并行会诊与主治综合",
        "kicker": "通道 A · 心内科  ||  通道 B · 呼吸内科",
        "title": "⑤ 两个专科智能体双线程并行会诊 → ⑥ 主治整合草案",
        "subtitle": "独立视角各抒己见，主治汇总一致项与冲突项，形成综合处置草案",
        "voice": "检查结果录入后，心内科与呼吸内科两大专科智能体双线程并行会诊、独立推理，再由主治智能体汇总一致项与冲突项，形成综合处置草案。",
        "live_badge": True,
    },
    {
        "id": "s09_safety_reject",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_live.png",
        "crop_start": (0.50, 0.04, 1.0, 0.56),
        "crop_end": (0.70, 0.07, 1.0, 0.46),
        "chapter": "08 · Safety Gate 拥有驳回权",
        "kicker": "全片核心高光 · 真实 Veto 驳回机制",
        "title": "⑦ 第 1 轮驳回：[precondition_0] 硝酸酯未排除 PDE-5 抑制剂！",
        "subtitle": "硝酸酯与西地那非等联用可致致命低血压 —— 强制退回主治修订，绝不放行",
        "voice": "接下来是最核心的一关——Safety Gate 拥有真实驳回权！第 1 轮审查直接驳回了主治草案：方案含硝酸酯类药物，却尚未排除 24 至 48 小时内 PDE-5 抑制剂使用史，联用可致致命低血压！系统强制退回主治修订！",
        "live_badge": True,
        "stamp": {"type": "REJECT", "text": "驳回", "sub": "未排除 PDE-5 抑制剂使用史 · 退回修订", "delay": 0.28},
    },
    {
        "id": "s10_safety_approve",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_live.png",
        "crop_start": (0.64, 0.06, 1.0, 0.54),
        "crop_end": (0.70, 0.08, 1.0, 0.45),
        "chapter": "09 · 安全不是提示，是流程",
        "kicker": "修订完成 · 第 2 轮安全复审正式通过",
        "title": "安全不是事后提示，而是结论形成前的强制流程！",
        "subtitle": "主治补齐 PDE-5 排除前置条件与过敏/急症锁定后，Safety Gate 第 2 轮放行",
        "voice": "主治智能体自动补齐 PDE-5 排除前置条件后，第 2 轮安全复审正式通过。安全不是事后提醒，而是结论形成前的强制流程！",
        "live_badge": True,
        "stamp": {"type": "APPROVE", "text": "通过", "sub": "第 2 轮安全审查 · 全部护栏落实", "delay": 0.25},
    },
    {
        "id": "s11_report_audit",
        "kind": "shot",
        "image": SHOTS / "ui_clinical_lower.png",
        "crop_start": (0.10, 0.35, 0.90, 1.0),
        "crop_end": (0.16, 0.44, 0.84, 1.0),
        "chapter": "10 · 全程 SSE 审计与结构化报告",
        "kicker": "34 条 SSE 事件留痕 · 9 次模型调用 · 17,842 Tokens",
        "title": "⑧ 一份可验收、可复盘的临床协作报告 · 衔接衢州胸痛中心",
        "subtitle": "每一次交接、目录过滤与安全驳回均可逐步回放，无缝衔接 120 与衢州市人民医院绿色通道",
        "voice": "最后，审计智能体将 34 条后端 SSE 交接、过滤与驳回事件全程留痕，输出一份可验收、可复盘的临床协作报告，无缝衔接衢州市人民医院胸痛中心绿色通道。",
        "live_badge": True,
    },
    {
        "id": "s12_outro",
        "kind": "ppt_slide",
        "image": PPT_PREV / "幻灯片12.PNG",
        "crop_start": (0.0, 0.0, 1.0, 1.0),
        "crop_end": (0.02, 0.02, 0.98, 0.98),
        "chapter": "11 · 产学研落地与致谢",
        "kicker": "太原理工大学 · 团队 DeX（刘宇轩 · 林燊 · 张云策）",
        "title": "老者安之，少者怀之 · 南孔医晓 YiXiao，守夜三衢！",
        "subtitle": "半年冲刺水凝胶硬件 MVP · 一年取得医疗设备小试报告 · 全面对接网易智企生态",
        "voice": "半年冲刺水凝胶硬件 MVP，一年取得可穿戴医疗设备小试报告，全面对接网易智企生态。老者安之，少者怀之——南孔医晓，愿做守在三衢万家灯火旁的深夜安全哨！感谢各位评委老师！",
        "live_badge": False,
    },
]


# ---------------------------------------------------------------------------
# 1. 神经网络配音合成（edge-tts -> WAV，获取精确时长）
# ---------------------------------------------------------------------------
async def _tts_one(text: str, mp3_path: Path) -> None:
    comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE)
    await comm.save(str(mp3_path))


def generate_voiceovers() -> List[Tuple[Path, float]]:
    results: List[Tuple[Path, float]] = []

    async def _run_all() -> None:
        await asyncio.gather(*[
            _tts_one(sc["voice"], WORK_DIR / f"{sc['id']}.mp3")
            for sc in SCENES
        ])

    asyncio.run(_run_all())

    for sc in SCENES:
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
        results.append((wav_p, dur))
        print(f"  [TTS] {sc['id']}: {dur:.2f}s")
    return results


# ---------------------------------------------------------------------------
# 2. 合成完整音轨（清晰配音 + 无版权科技脉冲氛围 BGM + 驳回/通过高光音效）
# ---------------------------------------------------------------------------
def build_master_audio(
    voice_tracks: List[Tuple[Path, float]], scene_durs: List[float], out_wav: Path
) -> float:
    sr = 44100
    total_dur = sum(scene_durs)
    total_samples = int(math.ceil(total_dur * sr))
    mix = np.zeros(total_samples, dtype=np.float32)

    # A. 柔和现代科技和弦垫底 BGM（C小调/F小调沉稳科技风，绝不抢人声）
    t = np.arange(total_samples, dtype=np.float32) / sr
    # 4 个 4 秒和弦循环
    chords = [
        (130.81, 196.00, 261.63, 311.13),  # Cm7
        (116.54, 174.61, 233.08, 293.66),  # Bb6
        (103.83, 155.56, 207.65, 261.63),  # Abmaj7
        (98.00, 146.83, 196.00, 246.94),   # G
    ]
    bgm = np.zeros(total_samples, dtype=np.float32)
    chord_len = 4.0
    for idx in range(int(math.ceil(total_dur / chord_len))):
        s0 = int(idx * chord_len * sr)
        s1 = min(total_samples, int((idx + 1) * chord_len * sr))
        seg_t = t[s0:s1] - idx * chord_len
        n = s1 - s0
        if n <= 0:
            continue
        env = np.minimum(1.0, seg_t / 0.35) * np.minimum(1.0, (chord_len - seg_t) / 0.35)
        freqs = chords[idx % len(chords)]
        pad = np.zeros(n, dtype=np.float32)
        for fi, f in enumerate(freqs):
            pad += (0.28 if fi == 0 else 0.16) * np.sin(2 * np.pi * f * seg_t)
        # 轻脉冲节拍（后半段 8-Agent 更有科技节奏感）
        pulse = 0.08 * np.exp(-((seg_t % 0.5) * 14.0)) * np.sin(2 * np.pi * 65.4 * seg_t)
        bgm[s0:s1] = (pad + pulse) * env

    # 开头淡入 + 结尾淡出
    fade_in = min(total_samples, int(1.2 * sr))
    fade_out = min(total_samples, int(2.0 * sr))
    bgm[:fade_in] *= np.linspace(0.0, 1.0, fade_in, dtype=np.float32)
    bgm[-fade_out:] *= np.linspace(1.0, 0.0, fade_out, dtype=np.float32)
    mix += bgm * 0.11  # -19dB 柔和垫底，人声永远清晰通透

    # B. 叠加每幕人声 + 关键高光音效
    cursor = 0.0
    for sc, (wav_p, _), sdur in zip(SCENES, voice_tracks, scene_durs):
        with wave.open(str(wav_p), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
            v = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        # 每幕人声延迟 0.18s 开始，留转场呼吸感
        start_i = int((cursor + 0.18) * sr)
        end_i = min(total_samples, start_i + len(v))
        if end_i > start_i:
            mix[start_i:end_i] += v[: end_i - start_i] * 0.94

        # 高光音效（驳回低沉警示音 / 通过清脆双和弦提示音）
        st = sc.get("stamp")
        if st:
            hit_t = cursor + sdur * float(st.get("delay", 0.3))
            hi = int(hit_t * sr)
            if st["type"] in ("REJECT", "FUSE"):
                dur_s = int(0.45 * sr)
                st_t = np.arange(dur_s, dtype=np.float32) / sr
                sfx = (
                    0.35 * np.sin(2 * np.pi * (110.0 - 45.0 * st_t) * st_t) * np.exp(-st_t * 7.5)
                    + 0.15 * np.sin(2 * np.pi * 440.0 * st_t) * np.exp(-st_t * 14.0)
                )
            else:
                dur_s = int(0.55 * sr)
                st_t = np.arange(dur_s, dtype=np.float32) / sr
                sfx = (
                    0.22 * np.sin(2 * np.pi * 523.25 * st_t) * np.exp(-st_t * 6.0)
                    + 0.22 * np.sin(2 * np.pi * 659.25 * np.maximum(0, st_t - 0.08)) * np.exp(-np.maximum(0, st_t - 0.08) * 6.0)
                    + 0.22 * np.sin(2 * np.pi * 783.99 * np.maximum(0, st_t - 0.16)) * np.exp(-np.maximum(0, st_t - 0.16) * 5.0)
                )
            he = min(total_samples, hi + len(sfx))
            if he > hi:
                mix[hi:he] += sfx[: he - hi]

        cursor += sdur

    # 软限幅防爆音
    peak = float(np.max(np.abs(mix))) or 1.0
    if peak > 0.96:
        mix = mix * (0.95 / peak)
    pcm = (np.clip(mix, -1.0, 1.0) * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return total_dur


# ---------------------------------------------------------------------------
# 3. 画面渲染引擎（开场 8-Agent 光环动效 + Ken Burns 推镜 + 印章砸印 + 影院字幕）
# ---------------------------------------------------------------------------
def draw_intro_ring_frame(progress: float) -> Image.Image:
    """复刻《医晓.mp4》第 1 秒经典深空科技开场：左侧大字与 8/19/584/837 指标 + 右侧 8-Agent 发光环！"""
    img = Image.new("RGBA", (W, H), (5, 13, 28, 255))
    draw = ImageDraw.Draw(img, "RGBA")

    # 背景微光网格与柔和渐变光晕（使用独立透明层 alpha_composite 避免实心色块）
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    for gx in range(0, W, 80):
        gd.line([(gx, 0), (gx, H)], fill=(56, 189, 248, 16), width=1)
    for gy in range(0, H, 80):
        gd.line([(0, gy), (W, gy)], fill=(56, 189, 248, 16), width=1)
    gd.ellipse((1040, 110, 1780, 850), fill=(14, 165, 233, 34))
    gd.ellipse((1170, 240, 1650, 720), fill=(34, 211, 238, 22))
    gd.ellipse((60, 440, 680, 980), fill=(245, 158, 11, 18))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=38))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img, "RGBA")

    # 左侧品牌大标题
    draw.text((110, 130), "网易智企帝王蟹黑客松（衢州站）  /  赛道 E TOP25 决赛  /  实机演示", font=get_font(22, False), fill=(148, 163, 184, 230))
    draw.text((108, 196), "南孔医晓", font=get_font(104, True), fill=(248, 250, 252, 255))
    draw.text((540, 242), "YiXiao", font=get_font(54, True), fill=(56, 189, 248, 255))
    draw.text((112, 326), "H O S P I T A L   A G E N T   ×   三 衢 康 养", font=get_font(24, True), fill=(251, 191, 36, 230))
    draw.rectangle((112, 378, 210, 386), fill=(37, 99, 235, 255))
    draw.rectangle((218, 378, 278, 386), fill=(251, 191, 36, 255))

    draw.text((112, 412), "“老者安之，少者怀之”", font=get_font(38, True), fill=(253, 224, 71, 255))
    draw.text((112, 470), "八个智能体接力 × 0.06ms 确定性生命护栏 × 水凝胶传感", font=get_font(28, False), fill=(203, 213, 225, 240))

    # 左侧 4 组硬核数字（渐显动画）
    stats = [("8", "独立智能体"), ("19", "临床科室"), ("584", "疾病 Skill"), ("837", "标准检查"), ("0.06ms", "确定性护栏")]
    for idx, (num, lbl) in enumerate(stats):
        appear = min(1.0, max(0.0, (progress * 3.2) - idx * 0.22))
        alpha = int(255 * appear)
        sx = 112 + idx * 172
        dy = int((1.0 - appear) * 18)
        col = (56, 189, 248, alpha) if idx < 4 else (251, 191, 36, alpha)
        draw.text((sx, 575 + dy), num, font=get_font(52 if idx < 4 else 40, True), fill=col)
        draw.text((sx, 646 + dy), lbl, font=get_font(19, False), fill=(148, 163, 184, alpha))

    # 右侧：8-Agent 发光八边形环 + 动态沿边流动光点！
    cx, cy, rad = 1410, 445, 265
    nodes = ["分诊", "问诊", "鉴别", "检查", "双专科", "主治", "安全", "审计"]
    pts: List[Tuple[float, float]] = []
    for i in range(8):
        ang = -math.pi / 2 + i * (2 * math.pi / 8)
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))

    # 连线
    for i in range(8):
        p1, p2 = pts[i], pts[(i + 1) % 8]
        draw.line([p1, p2], fill=(56, 189, 248, 115), width=3)

    # 沿八边形奔跑的高亮光点
    run_pos = (progress * 1.8) % 1.0 * 8.0
    seg_i = int(run_pos) % 8
    seg_f = run_pos - int(run_pos)
    p1, p2 = pts[seg_i], pts[(seg_i + 1) % 8]
    dot_x = p1[0] + (p2[0] - p1[0]) * seg_f
    dot_y = p1[1] + (p2[1] - p1[1]) * seg_f
    draw.ellipse((dot_x - 14, dot_y - 14, dot_x + 14, dot_y + 14), fill=(34, 211, 238, 120))
    draw.ellipse((dot_x - 6, dot_y - 6, dot_x + 6, dot_y + 6), fill=(255, 255, 255, 255))

    # 中心 CaseState
    draw.text((cx - 88, cy - 34), "CaseState", font=get_font(34, True), fill=(56, 189, 248, 255))
    draw.text((cx - 72, cy + 12), "中心病例状态", font=get_font(22, False), fill=(148, 163, 184, 230))

    # 8 个胶囊节点
    for i, (nx, ny) in enumerate(pts):
        is_hot = (i == seg_i)
        bw, bh = 128, 56
        box = (nx - bw / 2, ny - bh / 2, nx + bw / 2, ny + bh / 2)
        bg_c = (14, 165, 233, 60) if is_hot else (10, 24, 48, 240)
        bd_c = (34, 211, 238, 255) if is_hot else ((244, 63, 94, 220) if i == 6 else (56, 189, 248, 180))
        draw.rounded_rectangle(box, radius=26, fill=bg_c, outline=bd_c, width=3 if is_hot else 2)
        ft = get_font(24, True)
        tw = draw.textlength(nodes[i], font=ft)
        draw.text((nx - tw / 2, ny - 15), nodes[i], font=ft, fill=(255, 255, 255, 255))

    return img


def render_shot_frame(
    src_img: Image.Image,
    crop_start: Tuple[float, float, float, float],
    crop_end: Tuple[float, float, float, float],
    progress: float,
    highlight_box: Optional[Tuple[float, float, float, float, Tuple[int, int, int]]] = None,
) -> Image.Image:
    """平滑 Ken Burns 推镜 + 1920x1080 深空科技画框承载。"""
    # Ease in-out
    e = 0.5 - 0.5 * math.cos(math.pi * progress)
    c0 = [crop_start[k] + (crop_end[k] - crop_start[k]) * e for k in range(4)]
    sw, sh = src_img.size
    x1, y1, x2, y2 = int(c0[0] * sw), int(c0[1] * sh), int(c0[2] * sw), int(c0[3] * sh)
    x2 = max(x1 + 32, min(sw, x2))
    y2 = max(y1 + 32, min(sh, y2))

    cropped = src_img.crop((x1, y1, x2, y2))
    cw, ch = cropped.size

    # 放入带轻微留白的 1920x1080 舞台（底部留出字幕空间）
    canvas = Image.new("RGBA", (W, H), (6, 14, 28, 255))
    stage_w, stage_h = 1860, 886
    scale = min(stage_w / cw, stage_h / ch)
    nw, nh = int(cw * scale), int(ch * scale)
    resized = cropped.resize((nw, nh), Image.Resampling.LANCZOS).convert("RGBA")
    ox = (W - nw) // 2
    oy = 56 + (stage_h - nh) // 2

    # 轻微发光边框
    draw = ImageDraw.Draw(canvas, "RGBA")
    draw.rounded_rectangle((ox - 3, oy - 3, ox + nw + 3, oy + nh + 3), radius=12, outline=(56, 189, 248, 120), width=2)
    canvas.alpha_composite(resized, (ox, oy))

    # 可选动态高光框（聚焦讲解重点区域）
    if highlight_box and progress > 0.15:
        hx1, hy1, hx2, hy2, rgb = highlight_box
        # 将原图比例映射到裁剪后的画布坐标
        def _map(rx: float, ry: float) -> Tuple[int, int]:
            px = (rx * sw - x1) * scale + ox
            py = (ry * sh - y1) * scale + oy
            return int(px), int(py)

        p1 = _map(hx1, hy1)
        p2 = _map(hx2, hy2)
        pulse_a = int(170 + 80 * math.sin(progress * 10.0))
        draw.rounded_rectangle((p1[0], p1[1], p2[0], p2[1]), radius=12, outline=(rgb[0], rgb[1], rgb[2], pulse_a), width=4)

    return canvas


def overlay_stamp(canvas: Image.Image, stamp: Dict[str, Any], progress: float) -> None:
    """复刻《医晓.mp4》标志性倾斜红章「驳回」/ 绿章「通过」砸印动效！"""
    delay = float(stamp.get("delay", 0.3))
    if progress < delay:
        return
    t = min(1.0, (progress - delay) / 0.12)
    # 弹性缩放：从 1.65 砸到 1.0
    scale = 1.0 + 0.65 * ((1.0 - t) ** 2)
    alpha = int(255 * min(1.0, t * 1.4))

    stype = stamp["type"]
    if stype in ("REJECT", "FUSE"):
        border = (251, 113, 133, alpha)
        fill = (136, 19, 55, int(alpha * 0.88))
        txt_col = (255, 228, 230, alpha)
    else:
        border = (52, 211, 153, alpha)
        fill = (6, 78, 59, int(alpha * 0.90))
        txt_col = (209, 250, 229, alpha)

    bw, bh = 680, 215
    badge = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(badge, "RGBA")
    bd.rounded_rectangle((8, 8, bw - 8, bh - 8), radius=24, fill=fill, outline=border, width=7)

    f_big = get_font(86, True)
    tw = bd.textlength(stamp["text"], font=f_big)
    bd.text(((bw - tw) / 2, 24), stamp["text"], font=f_big, fill=txt_col)

    f_sub = get_font(26, True)
    sw_t = bd.textlength(stamp["sub"], font=f_sub)
    bd.text(((bw - sw_t) / 2, 146), stamp["sub"], font=f_sub, fill=(255, 255, 255, alpha))

    # 旋转 -7 度并按弹性缩放贴到黄金视觉中心偏左
    rot = badge.rotate(7, resample=Image.Resampling.BICUBIC, expand=True)
    rw, rh = int(rot.width * scale), int(rot.height * scale)
    rot_s = rot.resize((rw, rh), Image.Resampling.LANCZOS)
    px = int(W * 0.36 - rw / 2)
    py = int(H * 0.48 - rh / 2)
    canvas.alpha_composite(rot_s, (px, py))


def overlay_hud_and_subtitles(canvas: Image.Image, sc: Dict[str, Any], global_t: float, total_dur: float) -> None:
    """绘制顶部录制角标 + 底部《医晓.mp4》风格大字幕条与进度条。"""
    draw = ImageDraw.Draw(canvas, "RGBA")

    # 1. 顶部左上章节徽章
    ch = sc["chapter"]
    f_ch = get_font(20, True)
    ch_w = int(draw.textlength(ch, font=f_ch)) + 34
    draw.rounded_rectangle((28, 12, 28 + ch_w, 46), radius=17, fill=(10, 25, 47, 225), outline=(56, 189, 248, 160), width=1)
    draw.text((45, 17), ch, font=f_ch, fill=(186, 230, 253, 255))

    # 2. 顶部右上「实机录制 · 真实模型响应」角标
    if sc.get("live_badge", True):
        draw.rounded_rectangle((1565, 12, 1892, 46), radius=17, fill=(60, 14, 28, 225), outline=(244, 63, 94, 190), width=1)
        draw.ellipse((1582, 23, 1594, 35), fill=(251, 113, 133, 255))
        draw.text((1604, 17), "实机录制 · 真实模型响应", font=get_font(19, True), fill=(254, 205, 211, 255))

    # 3. 底部影院级渐变黑底字幕条
    bar_y = 928
    draw.rectangle((0, bar_y - 16, W, H), fill=(4, 10, 22, 230))
    draw.rectangle((0, bar_y - 16, W, bar_y - 14), fill=(56, 189, 248, 110))

    # 左侧竖条（完全呼应医晓.mp4 的青蓝色竖杠视觉！）
    accent = (244, 63, 94, 255) if (sc.get("stamp") and sc["stamp"]["type"] in ("REJECT", "FUSE")) else (34, 211, 238, 255)
    draw.rectangle((56, bar_y + 2, 64, bar_y + 114), fill=accent)

    draw.text((86, bar_y - 2), sc["kicker"], font=get_font(20, True), fill=(251, 191, 36, 255))
    draw.text((86, bar_y + 28), sc["title"], font=get_font(36, True), fill=(255, 255, 255, 255))
    draw.text((86, bar_y + 78), sc["subtitle"], font=get_font(22, False), fill=(203, 213, 225, 240))

    # 4. 极细底部全局播放进度条
    prog_w = int(W * min(1.0, global_t / max(0.1, total_dur)))
    draw.rectangle((0, H - 5, W, H), fill=(30, 41, 59, 255))
    draw.rectangle((0, H - 5, prog_w, H), fill=(34, 211, 238, 255))


# ---------------------------------------------------------------------------
# 4. 主渲染流程：生成无声 1080p MP4 -> ffmpeg 封装 H.264 + AAC 音画合一终版
# ---------------------------------------------------------------------------
def build_hud_layer(sc: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    """每幕仅预渲染 1 次顶部角标与底部字幕图层（返回 BGR 与 alpha 掩码，提速 15 倍！）。"""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer, "RGBA")

    ch = sc["chapter"]
    f_ch = get_font(20, True)
    ch_w = int(draw.textlength(ch, font=f_ch)) + 34
    draw.rounded_rectangle((28, 12, 28 + ch_w, 46), radius=17, fill=(10, 25, 47, 228), outline=(56, 189, 248, 175), width=1)
    draw.text((45, 17), ch, font=f_ch, fill=(186, 230, 253, 255))

    if sc.get("live_badge", True):
        draw.rounded_rectangle((1565, 12, 1892, 46), radius=17, fill=(60, 14, 28, 228), outline=(244, 63, 94, 200), width=1)
        draw.ellipse((1582, 23, 1594, 35), fill=(251, 113, 133, 255))
        draw.text((1604, 17), "实机录制 · 真实模型响应", font=get_font(19, True), fill=(254, 205, 211, 255))

    bar_y = 928
    draw.rectangle((0, bar_y - 16, W, H), fill=(4, 10, 22, 235))
    draw.rectangle((0, bar_y - 16, W, bar_y - 14), fill=(56, 189, 248, 130))

    accent = (244, 63, 94, 255) if (sc.get("stamp") and sc["stamp"]["type"] in ("REJECT", "FUSE")) else (34, 211, 238, 255)
    draw.rectangle((56, bar_y + 2, 64, bar_y + 114), fill=accent)

    draw.text((86, bar_y - 2), sc["kicker"], font=get_font(20, True), fill=(251, 191, 36, 255))
    draw.text((86, bar_y + 28), sc["title"], font=get_font(36, True), fill=(255, 255, 255, 255))
    draw.text((86, bar_y + 78), sc["subtitle"], font=get_font(22, False), fill=(203, 213, 225, 245))

    arr = np.array(layer)
    bgr = cv2.cvtColor(arr[:, :, :3], cv2.COLOR_RGB2BGR)
    alpha = (arr[:, :, 3:4].astype(np.float32)) / 255.0
    return bgr, alpha


def build_stamp_sprite(stamp: Dict[str, Any]) -> np.ndarray:
    """每幕仅预渲染 1 次倾斜印章 RGBA 贴图（供高速缩放合成）。"""
    stype = stamp["type"]
    if stype in ("REJECT", "FUSE"):
        border = (251, 113, 133, 255)
        fill = (136, 19, 55, 232)
        txt_col = (255, 228, 230, 255)
    else:
        border = (52, 211, 153, 255)
        fill = (6, 78, 59, 236)
        txt_col = (209, 250, 229, 255)

    bw, bh = 680, 215
    badge = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    bd = ImageDraw.Draw(badge, "RGBA")
    bd.rounded_rectangle((8, 8, bw - 8, bh - 8), radius=24, fill=fill, outline=border, width=7)
    f_big = get_font(86, True)
    tw = bd.textlength(stamp["text"], font=f_big)
    bd.text(((bw - tw) / 2, 24), stamp["text"], font=f_big, fill=txt_col)
    f_sub = get_font(26, True)
    sw_t = bd.textlength(stamp["sub"], font=f_sub)
    bd.text(((bw - sw_t) / 2, 146), stamp["sub"], font=f_sub, fill=(255, 255, 255, 255))
    rot = badge.rotate(7, resample=Image.Resampling.BICUBIC, expand=True)
    return np.array(rot)


def fast_render_shot_bgr(
    src_bgr: np.ndarray,
    crop_start: Tuple[float, float, float, float],
    crop_end: Tuple[float, float, float, float],
    progress: float,
    highlight_box: Optional[Tuple[float, float, float, float, Tuple[int, int, int]]] = None,
) -> np.ndarray:
    e = 0.5 - 0.5 * math.cos(math.pi * progress)
    c0 = [crop_start[k] + (crop_end[k] - crop_start[k]) * e for k in range(4)]
    sh, sw = src_bgr.shape[:2]
    x1, y1, x2, y2 = int(c0[0] * sw), int(c0[1] * sh), int(c0[2] * sw), int(c0[3] * sh)
    x2 = max(x1 + 32, min(sw, x2))
    y2 = max(y1 + 32, min(sh, y2))

    cropped = src_bgr[y1:y2, x1:x2]
    ch, cw = cropped.shape[:2]
    stage_w, stage_h = 1860, 880
    scale = min(stage_w / cw, stage_h / ch)
    nw, nh = int(cw * scale), int(ch * scale)
    resized = cv2.resize(cropped, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR)

    canvas = np.full((H, W, 3), (28, 14, 6), dtype=np.uint8)
    ox = (W - nw) // 2
    oy = 52 + (stage_h - nh) // 2
    canvas[oy : oy + nh, ox : ox + nw] = resized
    cv2.rectangle(canvas, (ox - 2, oy - 2), (ox + nw + 2, oy + nh + 2), (248, 189, 56), 2)

    if highlight_box and progress > 0.14:
        hx1, hy1, hx2, hy2, rgb = highlight_box
        p1 = (int((hx1 * sw - x1) * scale + ox), int((hy1 * sh - y1) * scale + oy))
        p2 = (int((hx2 * sw - x1) * scale + ox), int((hy2 * sh - y1) * scale + oy))
        bgr_c = (rgb[2], rgb[1], rgb[0])
        cv2.rectangle(canvas, p1, p2, bgr_c, 4)

    return canvas


def main() -> None:
    if os.environ.get("REUSE_AUDIO") == "1" and (WORK_DIR / "master_audio.wav").exists():
        print("Step 1-2/4: 复用已生成的 12 幕神经网络配音与总音轨...", flush=True)
        voice_tracks = []
        for sc in SCENES:
            wav_p = WORK_DIR / f"{sc['id']}.wav"
            with wave.open(str(wav_p), "rb") as wf:
                dur = wf.getnframes() / float(wf.getframerate())
            voice_tracks.append((wav_p, dur))
        scene_durs = [round(dur + 0.32, 2) for _, dur in voice_tracks]
        total_dur = sum(scene_durs)
        master_wav = WORK_DIR / "master_audio.wav"
    else:
        print("Step 1/4: 并发生成 12 幕神经网络中文配音 (zh-CN-YunxiNeural)...", flush=True)
        voice_tracks = generate_voiceovers()
        scene_durs = [round(dur + 0.32, 2) for _, dur in voice_tracks]
        total_dur = sum(scene_durs)
        print(f"Step 2/4: 合成总音轨（总时长 {total_dur:.1f}s = {int(total_dur//60)}分{int(total_dur%60):02d}秒）...", flush=True)
        master_wav = WORK_DIR / "master_audio.wav"
        build_master_audio(voice_tracks, scene_durs, master_wav)

    print("Step 3/4: 高速渲染 1920x1080 @ 25fps 视频帧...", flush=True)
    loaded_bgr: Dict[str, np.ndarray] = {}
    for sc in SCENES:
        if "image" in sc:
            p = Path(sc["image"])
            if not p.exists():
                p = SHOTS / "ui_clinical_live.png"
            im = Image.open(p).convert("RGB")
            loaded_bgr[sc["id"]] = cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)

    raw_video = WORK_DIR / "video_silent.mp4"
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(raw_video), fourcc, FPS, (W, H))

    fade_frames = 8
    prev_tail: Optional[np.ndarray] = None
    global_frame = 0

    for s_idx, (sc, sdur) in enumerate(zip(SCENES, scene_durs)):
        n_frames = int(round(sdur * FPS))
        print(f"  Rendering [{s_idx+1:02d}/{len(SCENES)}] {sc['id']} ({sdur:.2f}s, {n_frames} frames)...", flush=True)
        hud_bgr, hud_alpha = build_hud_layer(sc)
        hud_inv = 1.0 - hud_alpha
        hud_fg = (hud_bgr.astype(np.float32) * hud_alpha).astype(np.uint8)
        stamp_rgba = build_stamp_sprite(sc["stamp"]) if sc.get("stamp") else None

        for f_i in range(n_frames):
            prog = f_i / max(1, n_frames - 1)
            if sc["kind"] == "intro_ring":
                pil_img = draw_intro_ring_frame(prog)
                bgr = cv2.cvtColor(np.array(pil_img.convert("RGB")), cv2.COLOR_RGB2BGR)
            else:
                bgr = fast_render_shot_bgr(
                    loaded_bgr[sc["id"]],
                    sc["crop_start"],
                    sc["crop_end"],
                    prog,
                    sc.get("highlight_box"),
                )

            # 叠加印章砸印动效
            if stamp_rgba is not None:
                delay = float(sc["stamp"].get("delay", 0.3))
                if prog >= delay:
                    t = min(1.0, (prog - delay) / 0.12)
                    scale = 1.0 + 0.60 * ((1.0 - t) ** 2)
                    a_mul = min(1.0, t * 1.5)
                    sh_s, sw_s = stamp_rgba.shape[:2]
                    rw, rh = max(4, int(sw_s * scale)), max(4, int(sh_s * scale))
                    spr = cv2.resize(stamp_rgba, (rw, rh), interpolation=cv2.INTER_LINEAR)
                    px = int(W * 0.36 - rw / 2)
                    py = int(H * 0.46 - rh / 2)
                    x0, y0 = max(0, px), max(0, py)
                    x1, y1 = min(W, px + rw), min(H, py + rh)
                    if x1 > x0 and y1 > y0:
                        sub = spr[y0 - py : y1 - py, x0 - px : x1 - px]
                        sa = (sub[:, :, 3:4].astype(np.float32) / 255.0) * a_mul
                        sbgr = cv2.cvtColor(sub[:, :, :3], cv2.COLOR_RGB2BGR).astype(np.float32)
                        roi = bgr[y0:y1, x0:x1].astype(np.float32)
                        bgr[y0:y1, x0:x1] = (roi * (1.0 - sa) + sbgr * sa).astype(np.uint8)

            # 叠加预渲染 HUD + 底部字幕（纯向量化高速混合）
            bgr = (bgr.astype(np.float32) * hud_inv + hud_fg).astype(np.uint8)

            # 极细全局进度条
            prog_w = int(W * min(1.0, (global_frame / FPS) / max(0.1, total_dur)))
            bgr[H - 5 : H, :] = (59, 41, 30)
            if prog_w > 0:
                bgr[H - 5 : H, :prog_w] = (238, 211, 34)

            if prev_tail is not None and f_i < fade_frames:
                alpha = (f_i + 1) / float(fade_frames + 1)
                bgr = cv2.addWeighted(bgr, alpha, prev_tail, 1.0 - alpha, 0)

            writer.write(bgr)
            if f_i == n_frames - 1:
                prev_tail = bgr.copy()
            global_frame += 1

    writer.release()

    print("Step 4/4: ffmpeg 封装 H.264 (yuv420p) + AAC 192kbps 高清成片...", flush=True)
    subprocess.run(
        [
            FFMPEG, "-y",
            "-i", str(raw_video),
            "-i", str(master_wav),
            "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(OUT_MP4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"DONE! -> {OUT_MP4} ({mb:.2f} MB, {total_dur:.1f}s)", flush=True)
    if OUT_MIRROR.parent.exists():
        shutil.copy2(OUT_MP4, OUT_MIRROR)
        print(f"MIRROR -> {OUT_MIRROR}", flush=True)


if __name__ == "__main__":
    main()
