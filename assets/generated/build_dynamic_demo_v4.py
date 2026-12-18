# -*- coding: utf-8 -*-
"""
v4：8-Agent 临床工作台前置为主角，患者端分诊 / 三衢康养学堂后置。
复用已有真实 Chrome 录屏（_live_recordings），输出全新文件，旧视频全部保留。
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_dynamic_demo_mp4 as base  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
base.WORK_DIR = ROOT / "assets" / "generated" / "_video_v4_clinical_first"
base.WORK_DIR.mkdir(parents=True, exist_ok=True)
base.OUT_NEW_MP4 = ROOT / "南孔医晓YiXiao_临床工作台主讲版Demo.mp4"
base.OUT_NEW_MIRROR = Path(r"D:\黑客松素材\网易帝王蟹\E-医晓YiXiao-Leaf\南孔医晓YiXiao_临床工作台主讲版Demo.mp4")

_orig_build = base.build_scenes


def build_scenes_v4(meta):
    s = {sc["id"]: sc for sc in _orig_build(meta)}

    s["d01_intro"]["voice"] = (
        "大家好，这是南孔医晓 YiXiao。我们的核心，是一个由八个独立智能体接力完成临床推理的协同平台，"
        "并依托太原理工大学自供能水凝胶传感与顶会 AI 底座，延伸到家庭深夜分诊与三衢康养。下面直接看核心主体。"
    )
    s["d01_intro"]["sub"] = "核心主体：8-Agent 临床推理工作台 · 延伸：患者端深夜分诊与三衢康养"

    s["d04_clinical_intake"]["stage_zh"] = "① 核心主体：8-Agent 临床推理工作台"
    s["d04_clinical_intake"]["voice"] = (
        "首先进入核心主体——8-Agent 临床推理协同工作台。左侧可自由输入主诉，也可一键载入高危胸痛、银发跌倒、婴幼高热等病例。"
        "输入 56 岁高血压男性胸痛半小时并启动，顶部八智能体编排器实时亮起，分诊智能体毫秒锁定急症，路由心内科与呼吸内科。"
    )
    s["d05_clinical_interview"]["stage_zh"] = "② 信息差驱动 · 两轮结构化追问"
    s["d06_clinical_exam"]["stage_zh"] = "③ 584 疾病鉴别 · 837 目录守门过滤"
    s["d07_safety_reject_live"]["stage_zh"] = "④ 双专科接力 · Safety Gate 拥有驳回权"
    s["d08_safety_approve_live"]["stage_zh"] = "⑤ 安全不是提示，是流程"
    s["d09_dualspec_report"]["stage_zh"] = "⑥ 双专科并排意见 · 可验收临床报告"
    s["d10_audit_replay"]["stage_zh"] = "⑦ 审计时间线 · 全程 SSE 逐步回放"

    s["d02_triage_live"]["stage_zh"] = "⑧ 延伸：患者端水凝胶软硬联动分诊"
    s["d02_triage_live"]["voice"] = (
        "同一套安全底座也延伸到面向家庭的患者端：水凝胶腕贴捕捉到 72 岁张大伯心率飙升与冷汗，"
        "实时心电波触发后，确定性规则引擎一毫秒锁死极高危直通 120，严禁大模型降级，零商业干扰，同步输出急救护理。"
    )
    s["d03_wellness_live"]["stage_zh"] = "⑨ 延伸：三衢康养智能顾问与急症熔断"
    s["d03_wellness_live"]["voice"] = (
        "非急症时，长辈可在三衢康养学堂咨询常山胡柚养生茶、杨继洲针灸与慢病禁忌，带动本地康养消费；"
        "一旦误问胸闷冷汗喝什么茶，0.06 毫秒红旗熔断器立刻叫停食养推荐，直通 120。"
    )
    s["d11_outro"]["stage_zh"] = "⑩ 产学研落地与致谢"

    order = [
        "d01_intro",
        "d04_clinical_intake", "d05_clinical_interview", "d06_clinical_exam",
        "d07_safety_reject_live", "d08_safety_approve_live",
        "d09_dualspec_report", "d10_audit_replay",
        "d02_triage_live", "d03_wellness_live",
        "d11_outro",
    ]
    return [s[k] for k in order]


base.build_scenes = build_scenes_v4

if __name__ == "__main__":
    base.main()
