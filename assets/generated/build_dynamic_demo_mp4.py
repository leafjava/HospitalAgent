# -*- coding: utf-8 -*-
"""
《南孔医晓 YiXiao》真实动态录屏版 Demo 视频合成器（v3.0 Live Dynamic Edition）
==============================================================================
- 完整保留旧版视频（南孔医晓YiXiao_衢州决赛实机Demo.mp4），生成全新文件：
  《南孔医晓YiXiao_实机录屏动态版Demo.mp4》
- 以 clinical.html（8-Agent 临床推理工作台）为绝对主体（占 ~72% 篇幅）：
  全程采用 Playwright 真实驱动 Chrome 录制的动态视频流（真实逐字打字、鼠标滑动点击涟漪、
  水凝胶心电波实时跳动、8-Agent 节点实时点亮、Token 数字实时跳升、Safety Gate 实时从待审
  跳红「驳回」→ 主治修订 → 翻绿「通过」、以及底部审计时间线真实点击「逐步回放」逐行刷出！）
- 智能非均匀时序映射：LLM 等待停顿段自动丝滑加速（等待模型响应处已加速），交互/打字/滚动/
  翻牌段保持自然实时动感，叠加《医晓.mp4》同款发光竖杠标题、霓虹印章、浮空毛玻璃卡与立体声配乐。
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
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_demo_video_v2 as v2  # 复用霓虹印章、浮空卡、开场8-Agent环、立体声混音与字体引擎

ROOT = Path(__file__).resolve().parents[2]
REC_DIR = ROOT / "assets" / "generated" / "_live_recordings"
WORK_DIR = ROOT / "assets" / "generated" / "_video_v3_live"
WORK_DIR.mkdir(parents=True, exist_ok=True)
PPT_PREV = ROOT / "preview_ppt_finals"

# 全新输出文件名 —— 绝不覆盖或删除旧视频！
OUT_NEW_MP4 = ROOT / "南孔医晓YiXiao_实机录屏动态版Demo.mp4"
OUT_NEW_MIRROR = Path(r"D:\黑客松素材\网易帝王蟹\E-医晓YiXiao-Leaf\南孔医晓YiXiao_实机录屏动态版Demo.mp4")

W, H, FPS = 1280, 720, 30


class VideoReaderCache:
    """将录制好的真实 .webm 片段转码为帧精确的 30fps .mp4 并缓存按帧随机访问，确保抽帧 100% 流畅无花屏。"""

    def __init__(self) -> None:
        self._caps: Dict[str, Tuple[cv2.VideoCapture, float, int]] = {}

    def open_clip(self, webm_path: Path) -> Tuple[cv2.VideoCapture, float, int]:
        key = str(webm_path)
        if key not in self._caps:
            cfr_mp4 = WORK_DIR / (webm_path.stem + "_cfr30.mp4")
            subprocess.run(
                [
                    v2.FFMPEG, "-y", "-i", str(webm_path),
                    "-r", "30", "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=#050c1a",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16", "-g", "15", "-an",
                    str(cfr_mp4),
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            cap = cv2.VideoCapture(str(cfr_mp4))
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            fc = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            self._caps[key] = (cap, fps, fc)
        return self._caps[key]

    def read_segment_frames(self, webm_path: Path, t0: float, t1: float, n_out: int) -> List[np.ndarray]:
        """从真实录屏的 [t0, t1] 区间均匀/平滑采样 n_out 帧（保持真实动态播放 + 智能加速等待）。"""
        cap, fps, fc = self.open_clip(webm_path)
        f_start = max(0, min(fc - 1, int(round(t0 * fps))))
        f_end = max(f_start + 1, min(fc - 1, int(round(t1 * fps))))
        # 顺序预读该区间所有源帧到内存，避免 VideoCapture.set 频繁 seek 导致的卡顿与耗时！
        cap.set(cv2.CAP_PROP_POS_FRAMES, f_start)
        src_frames: List[np.ndarray] = []
        for _ in range(f_end - f_start + 1):
            ok, fr = cap.read()
            if not ok:
                break
            src_frames.append(fr)
        if not src_frames:
            return [np.zeros((H, W, 3), dtype=np.uint8) for _ in range(n_out)]

        # 线性重采样至 n_out 帧（帧间运动完全真实连续！）
        out: List[np.ndarray] = []
        m = len(src_frames)
        for i in range(n_out):
            idx = int(round((i / max(1, n_out - 1)) * (m - 1)))
            out.append(src_frames[min(m - 1, max(0, idx))])
        return out

    def close_all(self) -> None:
        for cap, _, _ in self._caps.values():
            cap.release()


def build_scenes(meta: Dict[str, Any]) -> List[Dict[str, Any]]:
    tm = meta["triage"]["marks"]
    wm = meta["wellness"]["marks"]
    cm = meta["clinical"]["marks"]

    t_vid = Path(meta["triage"]["video"])
    w_vid = Path(meta["wellness"]["video"])
    c_vid = Path(meta["clinical"]["video"])

    # 安全计算 clinical 关键时间点
    t_intake0 = cm.get("start_intake", 0.5)
    t_start8 = cm.get("click_start_8agent", t_intake0 + 4.0)
    t_r1 = cm.get("r1_ready", t_start8 + 6.0)
    t_r1_sub = cm.get("click_r1_submit", t_r1 + 4.0)
    t_r2 = cm.get("r2_ready", t_r1_sub + 5.0)
    t_r2_sub = cm.get("click_r2_submit", t_r2 + 4.0)
    t_exam = cm.get("exam_ready", t_r2_sub + 6.0)
    t_exam_sub = cm.get("click_exam_submit", t_exam + 5.0)
    t_watch = cm.get("watch_relay_start", t_exam_sub + 1.0)
    t_rej = cm.get("safety_rejected_live", (t_watch + cm.get("all_8_done", t_watch + 25.0)) * 0.5)
    t_done = cm.get("all_8_done", cm.get("scroll_dual_spec", t_rej + 10.0) - 2.0)
    t_spec = cm.get("scroll_dual_spec", t_done + 1.5)
    t_rpt = cm.get("scroll_report", t_spec + 3.0)
    t_aud = cm.get("scroll_audit", t_rpt + 3.0)
    t_end = cm.get("end", t_aud + 6.5)

    return [
        {
            "id": "d01_intro",
            "kind": "intro_ring",
            "stage_en": "Opening · NanKong YiXiao",
            "stage_zh": "南孔医晓 YiXiao",
            "title": "八个智能体接力 × 0.06ms 确定性生命护栏",
            "sub": "老者安之，少者怀之 · 患者端分诊康养 + 医生端 8-Agent 临床推理协同",
            "voice": "大家好，这是南孔医晓 YiXiao。依托太原理工大学柔性水凝胶传感与顶会 AI 底座，我们打造了面向家庭的深夜急救分诊与康养学堂，以及面向执业医师的八智能体完整临床推理平台。",
            "live_badge": False,
        },
        {
            "id": "d02_triage_live",
            "kind": "live_clip",
            "video": t_vid,
            "t_range": (tm.get("start_live", 1.0), tm.get("end", 12.0)),
            "stage_en": "Patient Side · Hydrogel Live ECG",
            "stage_zh": "① 患者端 · 水凝胶软硬联动分诊",
            "title": "水凝胶 133bpm 实时心电波 → 1ms 锁死 120 极高危",
            "sub": "客观生理体征破解老人嘴上硬扛 · 高危零商业 · DeepSeek 同步输出护理指引",
            "voice": "先快速看患者端实机演示：水凝胶腕贴捕捉到 72 岁张大伯心率飙升与冷汗，实时心电波形触发后，确定性规则引擎一毫秒锁死极高危直通 120，严禁大模型降级，零商业干扰，同步由 DeepSeek 输出急救护理。",
            "live_badge": True,
        },
        {
            "id": "d03_wellness_live",
            "kind": "live_clip",
            "video": w_vid,
            "t_range": (wm.get("start_live", 0.8), wm.get("end", 12.0)),
            "stage_en": "SanQu Wellness · 0.06ms Safety Fuse",
            "stage_zh": "② 三衢康养智能顾问与急症熔断",
            "title": "日常语音问茶饮针灸促消费 · 误问胸痛 0.06ms 秒熔断！",
            "sub": "常山胡柚茶、杨继洲医院与慢病禁忌实时解答；一旦命中急症红旗立刻叫停食养直通 120",
            "voice": "非急症时，老人可在三衢康养学堂实时咨询常山胡柚养生茶、杨继洲针灸与慢病禁忌；一旦在这里误问胸闷冷汗喝什么茶，0.06 毫秒红旗熔断器立刻砸出熔断印章，叫停食养推荐直通 120。",
            "live_badge": True,
        },
        {
            "id": "d04_clinical_intake",
            "kind": "live_clip",
            "video": c_vid,
            "t_range": (t_intake0, t_r1),
            "stage_en": "Core Platform · Free-text Intake & Triage",
            "stage_zh": "③ 核心主体：8-Agent 临床推理工作台",
            "title": "自由输入病例主诉 · 八个智能体实时接力启动",
            "sub": "支持高危胸痛、银发跌倒、婴幼高热等多类真实病例 · ① 分诊毫秒锁急症并路由双专科",
            "voice": "接下来进入我们的核心主体——8-Agent 临床推理协同工作台！左侧支持自由输入主诉或一键载入高危胸痛、银发跌倒、婴幼高热等病例。输入 56 岁高血压男胸痛半小时并启动，顶部八智能体编排器实时亮起，分诊智能体立刻锁定急症，路由心内科与呼吸内科。",
            "live_badge": True,
        },
        {
            "id": "d05_clinical_interview",
            "kind": "live_clip",
            "video": c_vid,
            "t_range": (t_r1, t_exam),
            "stage_en": "Agent ② Interview · Information-Gap Driven",
            "stage_zh": "④ 信息差驱动 · 两轮结构化追问",
            "title": "每轮只问 2–3 个高增益关键问题，信息收齐即停",
            "sub": "每道问题附带专业临床推理依据 · 两轮收齐痛性、放散、劳力诱因与家族史即刻交接",
            "voice": "② 问诊智能体按临床信息差动态发问，不闲聊、不套模板，每轮只问两到三个最关键问题，并同步给出临床鉴别依据。两轮作答收齐疼痛性质、放散部位、吸烟与早发心梗家族史后，立刻停问交接给鉴别智能体。",
            "live_badge": True,
        },
        {
            "id": "d06_clinical_exam",
            "kind": "live_clip",
            "video": c_vid,
            "t_range": (t_exam, t_exam_sub + 0.6),
            "stage_en": "Agent ③④ Differential & 837 Exam Catalog Gate",
            "stage_zh": "⑤ 584 疾病鉴别 · 837 目录守门过滤",
            "title": "目录外检查实时过滤 · 检查结果由人录入绝不伪造",
            "sub": "必要 / 鉴别 / 避免三清单抑制过度检查 · 等待真实心超与心电图录入后才进入会诊",
            "voice": "③ 鉴别智能体检索 584 项疾病技能后，④ 检查规划严格受 837 项标准目录约束，自动过滤目录外过度检查并提示急性期禁忌；更关键的是，系统绝不伪造任何检验数据，必须等待人工录入真实检查结果才进入双专科会诊。",
            "live_badge": True,
        },
        {
            "id": "d07_safety_reject_live",
            "kind": "live_clip",
            "video": c_vid,
            "t_range": (t_watch, min(t_done, max(t_rej + 1.8, t_watch + 5.0))),
            "cam_zoom": (0.64, 0.44, 0.80),  # 聚焦实时运转的编排器与右侧 Safety Gate 驳回瞬间！
            "stage_en": "Agent ⑤⑥⑦ Parallel Specialists → Safety Gate Veto",
            "stage_zh": "⑥ 双专科接力 · Safety Gate 拥有驳回权",
            "title": "第 1 轮真驳回：[precondition_0] 硝酸酯未排除 PDE-5！",
            "sub": "硝酸酯与西地那非等联用可致致命低血压 —— 强制退回主治修订，绝不放行",
            "voice": "看顶部智能体实时接力，心内科与呼吸内科双线程并行会诊，主治形成处置草案后进入最关键的一关——Safety Gate 拥有真实驳回权！第 1 轮审查直接红框驳回：方案含硝酸酯却未排除 24 至 48 小时 PDE-5 抑制剂使用史，联用可致致命低血压，强制退回主治修订！",
            "live_badge": True,
            "shake_at": 0.42,
            "stamp": {"type": "REJECT", "text": "驳回", "sub": "[precondition_0] 未排除 PDE-5 抑制剂使用史", "delay": 0.42},
        },
        {
            "id": "d08_safety_approve_live",
            "kind": "live_clip",
            "video": c_vid,
            "t_range": (max(t_rej, t_done - 3.5), t_spec),
            "cam_zoom": (0.58, 0.44, 0.88),
            "stage_en": "Safety Gate · Round 2 Approved",
            "stage_zh": "⑦ 安全不是提示，是流程",
            "title": "安全不是提示，是流程",
            "sub": "安全约束发生在结论形成之前，页面实时弹出「通过」印章并放行临床方案",
            "voice": "主治智能体自动补齐 PDE-5 排除前置条件后，右侧 Safety Gate 实时翻绿，第 2 轮安全复审正式通过。安全不是事后提醒，而是结论形成前的强制流程！",
            "live_badge": True,
            "no_duplicate_stamp": True,
        },
        {
            "id": "d09_dualspec_report",
            "kind": "live_clip",
            "video": c_vid,
            "t_range": (t_spec, t_aud),
            "stage_en": "Dual Specialists A/B & Evaluable Clinical Report",
            "stage_zh": "⑧ 双专科并排意见 · 可验收临床报告",
            "title": "心内科 || 呼吸内科并行意见 · 结构化临床协作报告",
            "sub": "清晰列出一致项与冲突项、安全修订落实条目及衢州市人民医院胸痛中心绿色通道",
            "voice": "向下滚动可以看到心内科与呼吸内科两大专科独立出具的并行会诊意见，以及主治整合出的可验收临床协作报告，清晰标出安全审查修订落实与衢州市人民医院胸痛中心绿色通道。",
            "live_badge": True,
        },
        {
            "id": "d10_audit_replay",
            "kind": "live_clip",
            "video": c_vid,
            "t_range": (t_aud, t_end),
            "stage_en": "Agent ⑧ SSE Audit Timeline · Step-by-Step Replay",
            "stage_zh": "⑨ 底部审计时间线 · 全程 SSE 逐步回放",
            "title": "全程事件留痕，点击即可逐步回放每一次交接",
            "sub": "后端 SSE 实时事件流记录每一次模型调用、目录过滤与安全驳回，全程可追溯",
            "voice": "滑到最底部，点击审计时间线的逐步回放，全部后端 SSE 事件一行行动态还原——每一次智能体交接、目录过滤与安全驳回全程留痕、可追溯可复盘。",
            "live_badge": True,
            "caption_top": True,  # 字幕移至中上方，彻底让出底部 SSE 审计时间线实时回放画面！
        },
        {
            "id": "d11_outro",
            "kind": "ppt_slide",
            "image": PPT_PREV / "幻灯片12.PNG",
            "stage_en": "Quzhou Finals · Team DeX",
            "stage_zh": "⑩ 产学研落地与致谢",
            "title": "老者安之，少者怀之 · 南孔医晓 YiXiao，守夜三衢！",
            "sub": "半年冲刺水凝胶硬件 MVP · 一年取得医疗设备小试报告 · 全面对接网易智企生态",
            "voice": "半年冲刺水凝胶硬件 MVP，一年取得医疗设备小试报告，全面对接网易智企生态。老者安之，少者怀之——南孔医晓，感谢各位评委老师！",
            "live_badge": False,
        },
    ]


def main() -> None:
    marks_path = REC_DIR / "marks.json"
    if not marks_path.exists():
        raise FileNotFoundError(f"请先运行 record_live_demo.py 生成真实录屏：{marks_path}")
    meta = json.loads(marks_path.read_text(encoding="utf-8"))
    scenes = build_scenes(meta)

    # 1. 复用已生成的 11 幕神经网络配音与立体声音轨（零重复等待！）
    master_wav = WORK_DIR / "master_stereo_live.wav"
    voice_tracks: List[Tuple[Path, float]] = []
    if master_wav.exists() and all((WORK_DIR / f"{sc['id']}.wav").exists() for sc in scenes):
        print("Step 1-2/4: 复用已生成的 11 幕神经网络配音与立体声音轨...", flush=True)
        for sc in scenes:
            wav_p = WORK_DIR / f"{sc['id']}.wav"
            with wave.open(str(wav_p), "rb") as wf:
                dur = wf.getnframes() / float(wf.getframerate())
            voice_tracks.append((wav_p, dur))
        scene_durs = [round(dur + 0.30, 2) for _, dur in voice_tracks]
        total_dur = sum(scene_durs)
    else:
        print("Step 1/4: 并发生成 11 幕神经网络中文配音...", flush=True)
        async def _tts_all() -> None:
            await asyncio.gather(*[v2._tts_one(sc["voice"], WORK_DIR / f"{sc['id']}.mp3") for sc in scenes])
        asyncio.run(_tts_all())
        for sc in scenes:
            mp3_p = WORK_DIR / f"{sc['id']}.mp3"
            wav_p = WORK_DIR / f"{sc['id']}.wav"
            subprocess.run(
                [v2.FFMPEG, "-y", "-i", str(mp3_p), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(wav_p)],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            with wave.open(str(wav_p), "rb") as wf:
                dur = wf.getnframes() / float(wf.getframerate())
            voice_tracks.append((wav_p, dur))
        scene_durs = [round(dur + 0.30, 2) for _, dur in voice_tracks]
        total_dur = sum(scene_durs)
        print(f"Step 2/4: 合成宽声场立体声音轨（总时长 {total_dur:.1f}s）...", flush=True)
        v2.SCENES = scenes
        v2.build_stereo_master_audio(voice_tracks, scene_durs, master_wav)

    # 3. 逐幕合成真实动态录屏帧 + 霓虹特效 + 字幕
    print("Step 3/4: 合成真实动态录屏 + 电影级特效 (1280x720 @ 30fps)...", flush=True)
    reader = VideoReaderCache()
    intro_bg = v2.build_intro_static_bg()
    outro_bgr = cv2.cvtColor(np.array(Image.open(PPT_PREV / "幻灯片12.PNG").convert("RGB")), cv2.COLOR_RGB2BGR)

    raw_mp4 = WORK_DIR / "live_dynamic_silent.mp4"
    writer = cv2.VideoWriter(str(raw_mp4), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))

    fade_frames = 10
    prev_tail: Optional[np.ndarray] = None
    global_frame = 0

    for s_idx, (sc, sdur) in enumerate(zip(scenes, scene_durs)):
        n_frames = int(round(sdur * FPS))
        print(f"  Compositing [{s_idx+1:02d}/{len(scenes)}] {sc['id']} ({sdur:.2f}s, {n_frames}f)...", flush=True)

        # 实机录屏幕：完全不遮挡网页自带的顶栏（南孔医晓 + 事件数/Tokens + 120），仅保留干净暗角！
        if sc["kind"] == "live_clip":
            vig_arr = np.zeros((H, W, 4), dtype=np.uint8)
            if sc.get("caption_top"):
                # 审计时间线幕：顶部柔暗衬托字幕，底部 100% 透亮展示 SSE 审计回放！
                for y in range(185):
                    a = int(218 * ((1.0 - y / 185.0) ** 1.25))
                    vig_arr[y, :, 0:3] = (4, 10, 20)
                    vig_arr[y, :, 3] = a
            else:
                for dy in range(175):
                    y = H - 1 - dy
                    a = int(224 * ((1.0 - dy / 175.0) ** 1.3))
                    vig_arr[y, :, 0:3] = (4, 10, 20)
                    vig_arr[y, :, 3] = a
            vig_rgba = vig_arr
        else:
            vig_rgba = v2.build_vignette_and_topbar(sc)

        vig_a = vig_rgba[:, :, 3:4].astype(np.float32) / 255.0
        vig_inv = 1.0 - vig_a
        vig_fg = cv2.cvtColor(vig_rgba[:, :, :3], cv2.COLOR_RGB2BGR).astype(np.float32) * vig_a
        cap_spr = v2.build_bottom_caption_sprite(sc)
        stamp_spr = v2.build_neon_stamp(sc["stamp"]) if sc.get("stamp") else None

        clip_frames: Optional[List[np.ndarray]] = None
        if sc["kind"] == "live_clip":
            t0, t1 = sc["t_range"]
            clip_frames = reader.read_segment_frames(sc["video"], t0, t1, n_frames)

        for f_i in range(n_frames):
            prog = f_i / max(1, n_frames - 1)
            sec_local = f_i / float(FPS)

            shake_xy = (0.0, 0.0)
            if sc.get("shake_at") is not None:
                dt_sh = prog - float(sc["shake_at"])
                if 0.0 <= dt_sh <= 0.06:
                    amp = 8.5 * (1.0 - dt_sh / 0.06)
                    shake_xy = (amp * math.sin(dt_sh * 240.0), amp * math.cos(dt_sh * 190.0))

            if sc["kind"] == "intro_ring":
                bgr = v2.render_intro_frame(intro_bg, prog)
            elif sc["kind"] == "ppt_slide":
                bgr = v2.subpixel_camera_frame(outro_bgr, (0.50, 0.50, 1.0), (0.50, 0.50, 0.94), prog)
            else:
                src_f = clip_frames[f_i]
                if sc.get("cam_zoom"):
                    cz = sc["cam_zoom"]
                    bgr = v2.subpixel_camera_frame(src_f, (0.50, 0.48, 1.00), cz, min(1.0, prog * 1.4), shake_xy)
                elif shake_xy != (0.0, 0.0):
                    bgr = v2.subpixel_camera_frame(src_f, (0.50, 0.50, 1.0), (0.50, 0.50, 1.0), prog, shake_xy)
                else:
                    bgr = src_f.copy()

            # 印章出场时轻微压暗背景突出霓虹主体
            if stamp_spr is not None:
                sdel = float(sc["stamp"].get("delay", 0.30))
                if prog >= sdel - 0.08:
                    dm = v2.ease_out_expo(min(1.0, max(0.0, (prog - (sdel - 0.08)) / 0.14)))
                    bgr = (bgr.astype(np.float32) * (1.0 - 0.24 * dm)).astype(np.uint8)
                if prog >= sdel:
                    st_p = min(1.0, (prog - sdel) / 0.10)
                    sc_val = 1.55 - 0.55 * v2.ease_out_back(st_p, 1.5)
                    op_val = min(1.0, st_p * 2.0)
                    v2.alpha_blit(bgr, stamp_spr, int(W * 0.36), int(H * 0.48), sc_val, op_val)

            # 柔和顶底渐变暗角 + 阶段栏
            bgr = (bgr.astype(np.float32) * vig_inv + vig_fg).astype(np.uint8)

            # 发光竖杠主副标题上浮渐显（d10 审计回放幕放中上方避开底部 SSE 时间线）
            ce_in = v2.ease_out_expo(min(1.0, sec_local / 0.45))
            if sc.get("caption_top"):
                cap_y = int(112 + (1.0 - ce_in) * 18)
            else:
                cap_y = int(H - 64 + (1.0 - ce_in) * 22)
            v2.alpha_blit(bgr, cap_spr, int(cap_spr.shape[1] / 2 + 28), cap_y, 1.0, ce_in)

            # 极细 3px 底部进度条
            pw = int(W * min(1.0, (global_frame / float(FPS)) / max(0.1, total_dur)))
            bgr[H - 3 : H, :] = (40, 26, 18)
            if pw > 0:
                bgr[H - 3 : H, :pw] = (238, 211, 34)

            if prev_tail is not None and f_i < fade_frames:
                a = v2.ease_in_out_cubic((f_i + 1) / float(fade_frames + 1))
                bgr = cv2.addWeighted(bgr, a, prev_tail, 1.0 - a, 0)

            writer.write(bgr)
            if f_i == n_frames - 1:
                prev_tail = bgr.copy()
            global_frame += 1

    writer.release()
    reader.close_all()

    print("Step 4/4: ffmpeg 封装全新动态录屏成片...", flush=True)
    subprocess.run(
        [
            v2.FFMPEG, "-y",
            "-i", str(raw_mp4),
            "-i", str(master_wav),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            "-shortest",
            str(OUT_NEW_MP4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    mb = OUT_NEW_MP4.stat().st_size / (1024 * 1024)
    print(f"DONE NEW LIVE DYNAMIC VIDEO! -> {OUT_NEW_MP4} ({mb:.2f} MB, {total_dur:.1f}s @ 30fps)", flush=True)
    if OUT_NEW_MIRROR.parent.exists():
        shutil.copy2(OUT_NEW_MP4, OUT_NEW_MIRROR)
        print(f"MIRROR -> {OUT_NEW_MIRROR}", flush=True)


if __name__ == "__main__":
    main()
