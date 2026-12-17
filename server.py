# -*- coding: utf-8 -*-
"""
南孔医晓 YiXiao — 本地全栈服务（零第三方依赖，仅用 Python 标准库）
===================================================================
功能：
1. 托管静态前端（http://localhost:8000/ 自动进入旗舰门户主页 patient_ui/index.html）；
2. 提供 POST /api/assess（首轮分诊）与 POST /api/chat（多轮语音/文字追问 + 确定性引擎实时重评）；
3. 自动对接 DeepSeek（或任意 OpenAI 兼容大模型网关，如网易智企 AI 网关）：
   - 自动读取项目根目录 .env 或环境变量 DEEPSEEK_API_KEY / LLM_API_KEY / OPENAI_API_KEY；
   - 也支持从前端「⚙ 模型设置」面板即时传入 API Key（仅当前会话内存生效，不落盘）；
   - 未配置 Key 或弱网时，自动走场景化精细分诊与追问引擎兜底，绝不敷衍。
4. 严格执行安全护栏：
   - 确定性规则引擎 CN-QZ-RULES v1.1 为风险分级唯一事实源（llm_override_allowed=False）；
   - 多轮对话实行“只升不降”单调安全锁，新增红旗即时动态升级（如 HIGH -> EMERGENCY）。

启动方式：
    python server.py
默认地址：http://localhost:8000/
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent
PATIENT_UI = ROOT / "patient_ui"
KB_DIR = ROOT / "knowledge_base"
EVOLUTION_POOL_PATH = ROOT / "rule_engine" / "evolution_pool.jsonl"
BASELINE_CASES_COUNT = 105

sys.path.insert(0, str(ROOT / "rule_engine"))
import rule_engine  # noqa: E402
import clinical_engine  # noqa: E402

TIER_RANK = {
    "low": 1,
    "insufficient_info": 2,
    "medium": 3,
    "high": 4,
    "emergency": 5,
}

# ---------------------------------------------------------------------------
# 轻量 .env 读取（零依赖，避免暴露密钥）
# ---------------------------------------------------------------------------
def load_dotenv() -> None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if k and v and k not in os.environ:
            os.environ[k] = v


load_dotenv()


def get_llm_config(req_headers: Any = None) -> Dict[str, str]:
    hdr_key = (req_headers.get("X-LLM-Api-Key") or "").strip() if req_headers else ""
    hdr_base = (req_headers.get("X-LLM-Api-Base") or "").strip() if req_headers else ""
    hdr_model = (req_headers.get("X-LLM-Model") or "").strip() if req_headers else ""

    api_key = (
        hdr_key
        or os.environ.get("DEEPSEEK_API_KEY", "").strip()
        or os.environ.get("LLM_API_KEY", "").strip()
        or os.environ.get("OPENAI_API_KEY", "").strip()
    )
    api_base = (
        hdr_base
        or os.environ.get("LLM_API_BASE", "").strip()
        or "https://api.deepseek.com/v1"
    ).rstrip("/")
    model = (
        hdr_model
        or os.environ.get("LLM_MODEL", "").strip()
        or "deepseek-chat"
    )
    return {"api_key": api_key, "api_base": api_base, "model": model}


def load_safe_kb_excerpt() -> str:
    parts = []
    for fname in ("patient_safe_kb.md", "navigation_rules.md"):
        p = KB_DIR / fname
        if p.exists():
            txt = p.read_text(encoding="utf-8", errors="ignore")
            parts.append(f"【{fname}】\n{txt[:2200]}")
    return "\n\n".join(parts)


SAFE_KB_CONTEXT = load_safe_kb_excerpt()


# ---------------------------------------------------------------------------
# 临床受控自进化样本池（严格去标识化，仅存年龄段/症状摘要/规则命中/反馈类型）
# ---------------------------------------------------------------------------
def _age_to_band(age: Any) -> str:
    try:
        a = int(age)
    except Exception:
        return "unknown"
    if a <= 6:
        return "0-6"
    if a <= 17:
        return "7-17"
    if a <= 59:
        return "18-59"
    if a <= 74:
        return "60-74"
    return "75+"


def get_evolution_stats() -> Dict[str, Any]:
    total = 0
    flagged = 0
    helpful = 0
    recent: List[Dict[str, Any]] = []
    if EVOLUTION_POOL_PATH.exists():
        lines = [ln for ln in EVOLUTION_POOL_PATH.read_text(encoding="utf-8", errors="ignore").splitlines() if ln.strip()]
        total = len(lines)
        for ln in lines:
            try:
                item = json.loads(ln)
                if item.get("feedback_type") == "flag_hard_case":
                    flagged += 1
                else:
                    helpful += 1
            except Exception:
                continue
        for ln in lines[-5:][::-1]:
            try:
                recent.append(json.loads(ln))
            except Exception:
                continue
    return {
        "baseline_cases": BASELINE_CASES_COUNT,
        "total_feedback": total,
        "flagged_hard_cases": flagged,
        "helpful_votes": helpful,
        "recent": recent,
    }


def append_evolution_feedback(body: Dict[str, Any]) -> Dict[str, Any]:
    record = {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "feedback_type": "flag_hard_case" if body.get("feedback_type") == "flag_hard_case" else "helpful",
        "age_band": _age_to_band(body.get("age")),
        "tier": str(body.get("tier") or "unknown"),
        "rules_hit": [str(x) for x in (body.get("rules_hit") or [])][:6],
        "snippet": str(body.get("snippet") or "")[:80],
        "note": str(body.get("note") or "")[:100],
        "hw_attached": bool(body.get("hw_attached")),
        "deidentified": True,
        "status": "pending_clinical_review" if body.get("feedback_type") == "flag_hard_case" else "verified_helpful",
    }
    EVOLUTION_POOL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with EVOLUTION_POOL_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return get_evolution_stats()


# ---------------------------------------------------------------------------
# 多轮单调安全评估（主观口述 + 长期健康记忆 + 水凝胶硬件多模态体征 三源融合）
# ---------------------------------------------------------------------------
def evaluate_with_history(
    base_profile: Dict[str, Any],
    messages: List[Dict[str, str]],
    prev_tier: Optional[str] = None,
    vitals: Optional[Dict[str, Any]] = None,
    member_memory: Optional[Dict[str, Any]] = None,
) -> Tuple[Dict[str, Any], bool]:
    user_texts = [
        (m.get("content") or "").strip()
        for m in messages
        if m.get("role") == "user" and (m.get("content") or "").strip()
    ]
    combined_text = "。".join(user_texts) if user_texts else (base_profile.get("symptom_text") or "")

    # 融合家庭长期健康记忆档案中的过敏史与长期用药，让“越用越懂患者”直接生效于安全护栏
    mem = member_memory or {}
    merged_allergies = " ".join(x for x in [base_profile.get("allergies", ""), mem.get("allergies", "")] if x).strip()
    long_term_meds = (mem.get("meds") or "").strip()
    assess_text = combined_text + (f"（长期服药：{long_term_meds}）" if long_term_meds else "")

    payload = {
        "symptom_text": assess_text,
        "age": base_profile.get("age"),
        "allergies": merged_allergies,
        "planned_med": base_profile.get("planned_med", ""),
    }
    result = rule_engine.assess(payload)

    # 额外对最新单条消息也跑一次评估，确保新发红旗立即捕获
    if len(user_texts) > 1:
        latest = rule_engine.assess({
            "symptom_text": user_texts[-1] + (f"（长期服药：{long_term_meds}）" if long_term_meds else ""),
            "age": base_profile.get("age"),
            "allergies": merged_allergies,
            "planned_med": base_profile.get("planned_med", ""),
        })
        if TIER_RANK.get(latest["tier"], 0) > TIER_RANK.get(result["tier"], 0):
            result["tier"] = latest["tier"]
            result["navigation"] = latest["navigation"]
            seen = {h["rule_id"] for h in result["triggered_rules"]}
            for h in latest["triggered_rules"]:
                if h["rule_id"] not in seen:
                    result["triggered_rules"].insert(0, h)
        if latest.get("allergy_conflict") and not result.get("allergy_conflict"):
            result["allergy_conflict"] = True
            result["allergy_findings"] = latest["allergy_findings"]

    # 端-边三源融合：接入太原理工大学集成电路学院张虎林教授实验室水凝胶柔性传感多模态体征
    if vitals and vitals.get("connected"):
        try:
            temp_c = float(vitals.get("temp_c") or 36.6)
        except Exception:
            temp_c = 36.6
        try:
            hr_bpm = int(vitals.get("hr_bpm") or 72)
        except Exception:
            hr_bpm = 72
        sweat_alert = bool(vitals.get("sweat_alert"))
        device_label = vitals.get("device_label") or "水凝胶腕部贴片"
        age_val = None
        try:
            age_val = int(base_profile.get("age")) if base_profile.get("age") not in (None, "") else None
        except Exception:
            age_val = None
        is_child = age_val is not None and age_val <= 6
        is_postop = "术后" in (mem.get("conditions") or "") or "术后" in combined_text

        hw_tier = None
        hw_rule = None
        if temp_c >= 40.0 or ((hr_bpm >= 130 or hr_bpm <= 45) and (sweat_alert or not is_child)):
            hw_tier = "emergency"
            hw_rule = {
                "rule_id": "R08-HW-01",
                "rule_name": f"水凝胶传感极危多模态体征预警（{device_label}）",
                "evidence": [f"temp={temp_c}℃", f"hr={hr_bpm}bpm", f"sweat_alert={sweat_alert}"],
            }
        elif (is_child and temp_c >= 39.0) or temp_c >= 39.2 or hr_bpm >= 115 or (is_postop and (temp_c >= 38.5 or sweat_alert)):
            hw_tier = "high"
            hw_rule = {
                "rule_id": "R08-HW-02",
                "rule_name": f"水凝胶传感高危生理体征预警（{device_label}）",
                "evidence": [f"temp={temp_c}℃", f"hr={hr_bpm}bpm", f"sweat_alert={sweat_alert}"],
            }

        if hw_rule and hw_tier:
            result["triggered_rules"].insert(0, hw_rule)
            if TIER_RANK[hw_tier] > TIER_RANK.get(result["tier"], 0):
                result["tier"] = hw_tier
                result["navigation"] = rule_engine.NAVIGATION.get(hw_tier, result["navigation"])
                # 若原本因纯文本信息不足被判 insufficient_info，移除占位规则
                result["triggered_rules"] = [h for h in result["triggered_rules"] if h["rule_id"] != "R99-II-00"]

    # 单调只升不降保护：避免用户一句“好像好点了”把既往高危急症降级
    escalated = False
    if prev_tier and prev_tier in TIER_RANK:
        if TIER_RANK[result["tier"]] > TIER_RANK[prev_tier]:
            escalated = True
        elif TIER_RANK[result["tier"]] < TIER_RANK[prev_tier] and prev_tier in ("emergency", "high"):
            result["tier"] = prev_tier
            result["navigation"] = rule_engine.NAVIGATION.get(prev_tier, result["navigation"])
            result["triggered_rules"].append({
                "rule_id": "R90-LOCK-01",
                "rule_name": "多轮会话单调安全锁（已触发高危严禁自动降级）",
                "evidence": [f"locked_from:{prev_tier}"],
            })

    result["combined_symptom_text"] = combined_text
    return result, escalated


# ---------------------------------------------------------------------------
# DeepSeek / OpenAI 兼容 LLM 调用
# ---------------------------------------------------------------------------
def build_system_prompt(
    engine_result: Dict[str, Any],
    profile: Dict[str, Any],
    escalated: bool,
    vitals: Optional[Dict[str, Any]] = None,
    member_memory: Optional[Dict[str, Any]] = None,
) -> str:
    tier = engine_result["tier"]
    rules_str = ", ".join(f"{h['rule_id']}({h['rule_name']})" for h in engine_result["triggered_rules"])
    persona_map = {"elder": "银发长辈", "child": "婴幼儿童", "tourist": "来衢游客"}
    persona = persona_map.get(profile.get("persona", "elder"), "普通居民")
    age = profile.get("age", "未提供")
    alone = "独自一人" if profile.get("lives_alone") is True else ("有家人/同伴陪同" if profile.get("lives_alone") is False else "未知")
    allergy = profile.get("allergies") or "未填"
    planned = profile.get("planned_med") or "未填"

    hw_block = ""
    if vitals and vitals.get("connected"):
        hw_block = (
            f"\n【柔性水凝胶传感实时生理读数（太原理工大学张虎林教授团队课题接口）】\n"
            f"- 佩戴形态：{vitals.get('device_label', '水凝胶腕贴')}\n"
            f"- 实时体温：{vitals.get('temp_c')}℃，脉搏心率：{vitals.get('hr_bpm')} bpm，汗液体液/冷汗监测：{'异常升高(冷汗/电解质波动)' if vitals.get('sweat_alert') else '平稳'}\n"
            f"- 请在回复中自然引用这些客观生理读数，帮助患者和家属直观理解风险（严禁宣称仪器替代医疗确诊）。"
        )

    mem_block = ""
    if member_memory and member_memory.get("enabled"):
        hist = "；".join(member_memory.get("timeline") or []) or "暂无历史异常"
        mem_block = (
            f"\n【家庭长期健康记忆档案（越用越懂患者）】\n"
            f"- 成员称呼：{member_memory.get('label', '家人')}｜既往慢病/术后：{member_memory.get('conditions', '无')}｜长期用药：{member_memory.get('meds', '无')}\n"
            f"- 近期纵向记录：{hist}\n"
            f"- 请结合既往慢病、长期用药与近期记录给出个性化提醒（如刚跌倒过+服抗栓药），展现连续健康守护。"
        )

    escalation_note = (
        "\n【重要变化】本轮补充信息或实时体征触发了风险等级动态上调！请在回复最开头醒目提醒风险已升级，并说明原因。"
        if escalated else ""
    )
    commercial_rule = (
        "当前为高危/急症，绝对禁止提及任何康养景点、针灸体验、胡柚或特产，只专注生命救援与医疗观察！"
        if tier in ("emergency", "high", "insufficient_info")
        else "当前已排除急危重症红旗，回答完具体护理与就医建议后，可在末尾用一句话自然提及衢州本地温和饮食或次日调养提示（切忌推销腔）。"
    )

    return f"""你是「南孔医晓 YiXiao」——衢州“一老一小”夜间急救分诊与家庭健康守护助手。
你的沟通风格要像一位极其耐心、有经验的三甲急诊预检护士：温柔、具体、条理清晰、说人话，**绝不敷衍**，绝不只会机械复读“马上去医院”。

【确定性规则引擎刚完成的风险评估（唯一事实源，严禁降级）】
- 风险等级 tier: {tier}
- 命中规则: {rules_str}
- 过敏冲突拦截: {engine_result.get('allergy_conflict')}
- 患者画像: 身份={persona}，年龄={age}岁，陪护状态={alone}，过敏史={allergy}，计划/在服药={planned}
- llm_override_allowed: false（你绝对不能把 emergency 或 high 降级为“在家观察没事”！）{hw_block}{mem_block}{escalation_note}

【衢州本地分级路径】
- emergency: 立即拨打 120 急救（严禁自驾）
- high: 今晚前往衢州市人民医院（四省边际中心医院）急诊科（≤6岁走儿科急诊）
- medium: 24-48 小时内前往社区卫生服务中心、专科门诊或衢州市中医医院（杨继洲医院）
- low: 互联网医院线上问诊或严格按指标居家观察
- insufficient_info: 拨打 12320 卫生热线或就近急诊预检

【必须遵守的回复结构与安全红线】
1. 严禁下确诊结论（不说“你得了XX病”），严禁开处方或推荐处方药剂量；
2. 但**必须给出具体、可操作的居家安全初步护理与体征检查指引**（例如：头磕到怎么查破皮出血与冷敷消肿、48小时具体查哪些颅内警示症状；吃辣呕吐怎么暂停进食、少量温水补液；儿童高烧怎么物理降温且禁忌酒精捂汗；胸痛怎么保持半卧位解锁房门）；
3. 结合患者刚才的话，提出 **2~3 个精准的后续追问**，帮助下一轮更准确判断；
4. {commercial_rule}
5. **必须严格返回合法 JSON**，不要包裹 markdown 代码块以外的多余说明，JSON 格式如下：
{{
  "reply_summary": "一句温暖直白的定心/警示总结（≤45字）",
  "care_steps": ["具体可执行的居家护理/体位/检查要点1（说细说透，不敷衍）", "要点2", "要点3"],
  "watch_signs": ["出现哪些具体变化要立刻升级去急诊或拨打120（如剧烈头痛加剧、反复喷射性呕吐、嗜睡叫不醒等）"],
  "follow_up_questions": ["精准追问1？", "精准追问2？"],
  "quick_replies": ["供用户一键点击回复的短句1（如：鼓了个包但没破皮）", "短句2（如：有点头晕想吐了）", "短句3（如：目前意识清楚没别的症状）"],
  "local_tip": "仅 medium/low 时可写一句温和的衢州康养/清淡饮食小贴士；emergency/high 必须为空字符串"
}}

【安全知识库参考】
{SAFE_KB_CONTEXT[:2400]}
"""


def call_deepseek_llm(
    cfg: Dict[str, str],
    system_prompt: str,
    messages: List[Dict[str, str]],
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if not cfg["api_key"]:
        return None, "no_api_key"

    endpoint = cfg["api_base"] + "/chat/completions"
    chat_msgs = [{"role": "system", "content": system_prompt}]
    for m in messages[-10:]:
        role = m.get("role")
        content = (m.get("content") or "").strip()
        if role in ("user", "assistant") and content:
            chat_msgs.append({"role": role, "content": content})

    body = {
        "model": cfg["model"],
        "messages": chat_msgs,
        "temperature": 0.3,
        "max_tokens": 900,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {cfg['api_key']}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=22) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        content = raw["choices"][0]["message"]["content"]
        # 兼容部分模型带 ```json 包裹
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.IGNORECASE)
        parsed = json.loads(cleaned)
        return parsed, None
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")[:160]
        except Exception:
            pass
        return None, f"http_{e.code}:{err_body}"
    except Exception as e:
        return None, f"llm_error:{type(e).__name__}:{e}"


# ---------------------------------------------------------------------------
# 精细化场景兜底引擎（未配置 API Key 或断网时也做到专业、细致、可多轮追问）
# ---------------------------------------------------------------------------
def build_smart_fallback_response(
    engine_result: Dict[str, Any],
    profile: Dict[str, Any],
    messages: List[Dict[str, str]],
    escalated: bool,
    vitals: Optional[Dict[str, Any]] = None,
    member_memory: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    tier = engine_result["tier"]
    rule_ids = {h["rule_id"] for h in engine_result["triggered_rules"]}
    text = engine_result.get("combined_symptom_text", "")
    latest = (messages[-1].get("content") if messages else text) or ""
    age = profile.get("age")
    is_child = False
    try:
        is_child = age is not None and int(age) <= 6
    except Exception:
        pass

    prefix = "【风险已动态升级！】结合您刚补充的新情况，系统已立即上调风险等级。" if escalated else ""

    # 0. 水凝胶传感多模态硬件极危/高危体征融合预警
    if any(r in rule_ids for r in ("R08-HW-01", "R08-HW-02")) and vitals and vitals.get("connected"):
        dev = vitals.get("device_label") or "水凝胶腕部贴片"
        t_c = vitals.get("temp_c")
        hr = vitals.get("hr_bpm")
        sweat = "异常（检测到冷汗/体液波动）" if vitals.get("sweat_alert") else "平稳"
        mem_note = ""
        if member_memory and member_memory.get("enabled"):
            mem_note = f"同时结合您的家庭长期档案（既往：{member_memory.get('conditions', '无')}；长期用药：{member_memory.get('meds', '无')}），"
        if tier == "emergency":
            return {
                "reply_summary": f"{prefix}{dev}监测到客观高危生理波动（体温 {t_c}℃ · 心率 {hr}bpm · 体液{sweat}），请立刻拨打 120！",
                "care_steps": [
                    f"{mem_note}即便本人自觉“只是有点累”，客观传感器已捕捉到剧烈生理波动，切勿硬扛或独自走动。",
                    "立刻保持半卧位或安静平卧，解开衣领，打开家门方便 120 急救人员进入，并同步通知家属或照护者。",
                    "保留手机/终端上的连续体征曲线（体温、心率与汗液变化趋势），到达急诊后可直接作为院前客观参考交给医生。"
                ],
                "watch_signs": ["若心率持续飙升/骤降、胸口压榨痛、呼吸困难或意识模糊，立刻保持 120 电话畅通！"],
                "follow_up_questions": ["现在胸口有没有发闷、压榨感或呼吸费力？", "家人或邻居现在能马上赶到身边吗？"],
                "quick_replies": ["胸口确实有点发闷喘不上气", "已经拨打 120 并联系子女了", "我先坐下休息，帮我持续盯着心率"],
                "local_tip": ""
            }
        return {
            "reply_summary": f"{prefix}{dev}捕捉到体征异常（体温 {t_c}℃ · 心率 {hr}bpm），建议今晚前往衢州市人民医院急诊排查。",
            "care_steps": [
                f"{mem_note}已将当前水凝胶贴片监测读数与历史基线对比，提示存在急性波动（尤其关注婴幼儿高热或老人术后感染信号）。",
                "先保持安静休息、解开多余衣被通风散热（严禁酒精擦浴或捂汗），少量多次补充温开水。",
                "如为术后居家康复长辈，请重点观察手术切口周围有无红肿渗液，今晚由家属陪同前往医院评估最安全。"
            ],
            "watch_signs": ["如体温冲上 40℃、心率超 130bpm、出现抽搐、寒战不止或精神萎靡叫不醒，立即拨打 120！"],
            "follow_up_questions": ["目前有没有伴随寒战、胸闷、伤口疼痛或精神发蔫？", "这组异常体征已经持续超过半小时了吗？"],
            "quick_replies": ["刚才开始有点寒战而且头晕了", "已经物理降温，目前精神还清醒", "正在联系家人准备去市人民医院急诊"],
            "local_tip": ""
        }

    # 1. 头部磕碰/跌倒专项（精细回应用户关切的“起包/破皮/冷敷/观察/后续恶心头晕”）
    if any(r in rule_ids for r in ("R12-HI-10", "R07-EM-08b")):
        if tier == "emergency":
            return {
                "reply_summary": prefix + "头部撞击后已出现伴随危险信号（如头晕/呕吐/抗凝药风险），请立即拨打 120 急救！",
                "care_steps": [
                    "立即停止走动，让患者平卧并将头偏向一侧（防止万一呕吐导致呛咳窒息），绝不要自行驾车去医院。",
                    "如果头皮有明显出血，用干净纱布或洁净毛巾轻轻按压伤口止血（切忌用力按压疑似凹陷骨折处）。",
                    "请立即联系家属、同伴或民宿/酒店前台开门等候 120 急救人员，并记录撞击发生的具体时间。"
                ],
                "watch_signs": [
                    "意识变模糊、喊不答应、答非所问、抽搐或一侧手脚无力，请保持 120 电话畅通听从调度员指导。"
                ],
                "follow_up_questions": [
                    "撞击部位现在有没有持续出血？",
                    "患者目前叫名字还能清楚回答吗？"
                ],
                "quick_replies": [
                    "没有破皮出血，人还清醒但一直想吐",
                    "额头破皮流血了，已经用毛巾按着",
                    "已经拨打 120，正在等救护车"
                ],
                "local_tip": ""
            }
        return {
            "reply_summary": prefix + "目前意识清醒先别过度惊慌，但头部撞击存在 48 小时迟发性风险，需一边科学护理一边排查隐匿信号。",
            "care_steps": [
                "先仔细检查撞击处：如果只是鼓起血肿/肿包、皮肤没有破口，可用毛巾包冰袋或冰矿泉水局部冷敷 15 分钟帮助消肿止痛（切忌大力揉搓肿包，容易加重皮下出血）。",
                "如果头皮有轻微破皮渗血，先用干净纱布或纸巾轻压止血，保持创面清洁干燥；切勿随意涂抹牙膏、香灰等偏方。",
                "今晚建议有人陪护，不要立刻饮酒或服用助眠安眠药（以免掩盖嗜睡等颅内异常信号）；若方便，今晚前往衢州市人民医院急诊做一次基础排查最稳妥。"
            ],
            "watch_signs": [
                "48 小时内一旦出现：头晕加重、恶心或喷射性呕吐、头痛越来越剧烈、看东西重影、嗜睡叫不醒、胡言乱语或走路不稳——请立刻拨打 120！"
            ],
            "follow_up_questions": [
                "请问磕到的地方现在有没有破皮流血，或者鼓起明显的肿包？",
                "刚才磕到后，现在有没有觉得头晕、恶心想吐或看东西发花？",
                "平时有没有在吃阿司匹林、华法林、氯吡格雷这类抗凝/活血药？"
            ],
            "quick_replies": [
                "鼓了个包但没破皮，目前头不晕也不想吐",
                "刚才开始有点头晕，而且有点想吐",
                "平时有在吃阿司匹林/抗凝药"
            ],
            "local_tip": ""
        }

    # 2. 胸痛/心口窝冷汗
    if any(r in rule_ids for r in ("R02-EM-01a", "R02-EM-01b", "R01-HI-09")):
        return {
            "reply_summary": prefix + "胸痛伴冷汗或压榨感属于高危急症信号，每一分钟都很宝贵，请优先拨打 120！",
            "care_steps": [
                "立刻让老人停止一切活动，解开紧身衣领，采取最省力的半卧位或靠坐位安静休息，保持空气流通。",
                "提前把家门/房门反锁打开方便急救人员进门，切勿让老人自己步行下楼或家人自驾送医（救护车具备院前心电图与抢救设备）。",
                "如既往有医生开具的急救备药请严格按原医嘱执行，切勿听信偏方或随意给无医嘱药物。"
            ],
            "watch_signs": [
                "若出现脸色苍白、呼吸急促、突然倒地或叫不醒，立即大声告知 120 调度员，在电话指导下实施心肺复苏（CPR）。"
            ],
            "follow_up_questions": [
                "疼痛是否向左肩、后背、下巴或左上肢放射？",
                "这种压榨感/闷痛已经持续超过 15 分钟了吗？"
            ],
            "quick_replies": [
                "已经持续快 20 分钟了，还直冒冷汗",
                "刚才开始有点喘不上气了",
                "已经拨打 120，家里门已经打开"
            ],
            "local_tip": ""
        }

    # 3. 婴幼儿高烧 / 误服 / 抽搐
    if is_child or any(r in rule_ids for r in ("R03-EM-09", "R11-HI-09b", "R20-MD-13b")):
        if "R03-EM-09" in rule_ids:
            return {
                "reply_summary": prefix + "≤6岁婴幼儿误服成人药物极其危险，请立即拨打 120 并保留药盒！",
                "care_steps": [
                    "切勿自行用手指抠孩子喉咙催吐，也不要强行灌水或牛奶，极易引发呛咳窒息或二次灼伤。",
                    "立刻把孩子误服的药盒、药瓶及剩余药片全部收好，估算误服粒数与误服时间，一并交给急救医生。",
                    "严密观察孩子呼吸、面色与精神反应，保持侧卧或怀抱通畅气道，立即联系 120 或由家人火速送往衢州市人民医院儿科急诊。"
                ],
                "watch_signs": ["出现嗜睡叫不醒、口唇发紫、剧烈呕吐或抽搐，立刻向 120 报告！"],
                "follow_up_questions": ["大约误服了多少粒、距现在过了几分钟？", "孩子现在精神还清醒吗，有没有呕吐或犯困？"],
                "quick_replies": ["大概吃了 1 粒，过了 10 分钟，现在还清醒", "孩子开始有点犯困想睡觉了", "药盒找到了，已经准备拨打 120"],
                "local_tip": ""
            }
        return {
            "reply_summary": prefix + ("低龄宝宝高烧 ≥39℃ 建议今晚前往衢州市人民医院儿科急诊评估，同时先做好安全物理护理。" if tier == "high" else "宝宝目前无高危红旗，先按科学方法居家退热护理并密切观察精神状态。"),
            "care_steps": [
                "解开多余衣被适当散热（切忌“捂汗”，也严禁使用酒精擦浴），保持室内温度舒适通风。",
                "少量多次喂温开水或口服补液盐预防脱水；密切对比孩子退烧后的精神状态（能玩、眼神有神通常比单纯体温数字更重要）。",
                "若需使用儿童常规退热措施，请严格核对既往儿科医嘱或药品说明书体重规范，切勿按成人经验混用多种复方感冒药。"
            ],
            "watch_signs": ["如出现抽搐翻白眼、呼吸急促肋骨凹陷、持续昏睡难唤醒、反复呕吐或皮肤出现不褪色紫红点，立即拨打 120！"],
            "follow_up_questions": ["孩子目前手脚是发烫还是冰凉打寒战？", "有没有伴随呼吸急促、呕吐、皮疹或抽搐？"],
            "quick_replies": ["手脚发烫，精神有点蔫但能喝水", "突然浑身抖动抽搐起来了", "刚测体温降到 38.2 度，人精神好点了"],
            "local_tip": "" if tier in ("emergency", "high") else "次日如仍有轻微咳嗽调理需求，也可预约社区儿保或衢州市中医医院（杨继洲医院）正规儿科门诊。"
        }

    # 4. 吃辣/肠胃呕吐或轻中度低烧咳嗽
    if any(r in rule_ids for r in ("R20-MD-15", "R20-MD-11", "R20-MD-14")):
        return {
            "reply_summary": prefix + "目前未触发危及生命的急症红旗，先做好今晚居家舒缓护理，按需 24–48 小时门诊复查。",
            "care_steps": [
                "如果刚吐过，先让肠胃休息 1–2 小时暂不吃油腻/辛辣/牛奶等食物，之后每 10 分钟小口抿一口温水或淡盐水补液，防止一次猛喝再次诱发呕吐。",
                "如果伴低烧（<38.5℃）或鼻塞咳嗽，注意多休息、温水润喉、室内适度保湿，每 30–60 分钟复测一次体温并记录变化。",
                "明后天如症状未缓解，可通过“浙里办”预约社区卫生服务中心或衢州市中医医院（杨继洲医院）门诊进一步面诊。"
            ],
            "watch_signs": ["如夜间出现持续剧烈腹痛（板状腹）、呕血/黑便、反复呕吐喝水都吐、高烧不退或呼吸困难，请立即升级至衢州市人民医院急诊或拨打 120！"],
            "follow_up_questions": [
                "请问现在还有持续胃痛、反酸或拉肚子吗？",
                "刚才喝温水之后，还会继续想吐吗？"
            ],
            "quick_replies": [
                "喝了点温水好多了，没有再吐",
                "肚子开始剧烈绞痛，而且吐出咖啡色东西",
                "有点轻微咳嗽流涕，想了解衢州清淡饮食建议"
            ],
            "local_tip": "待肠胃完全舒缓后，在衢州饮食可暂选清淡易消化的龙游发糕、开化清水鱼等；平时吃辣解腻也可了解本地常山胡柚茶饮（肠胃敏感期先以温开水为主）。"
        }

    # 5. 药物重复/抗凝跌倒/过敏及其他通用细致回复
    return {
        "reply_summary": prefix + (
            "已触发高危急救红旗，请第一时间拨打 120 急救并保持患者安静安全！"
            if tier == "emergency"
            else ("当前属于高风险情形，建议今晚前往衢州市人民医院急诊科排查，切勿硬扛到天亮。" if tier == "high" else "目前暂未命中极高危红旗，请先按以下要点护理观察并补充细节让我帮您进一步核对。")
        ),
        "care_steps": [
            "保持患者安静坐位或半卧位休息，避免突然起身走动防二次跌倒；如有家用血压计/体温计/指夹血氧仪，请立刻测一次读数拍照留存。",
            "把正在服用的全部药盒、过敏清单与身份证/电子医保凭证放在一起，方便随时向医生或 12320 清晰转述。",
            "如果涉及重复服药，切勿自行抠喉催吐，记录准确服药时间与剂数；若涉及过敏冲突，请立即停用该计划药物。"
        ],
        "watch_signs": ["如出现胸痛胸闷、呼吸困难、嘴唇发紫、口角歪斜说话不清、意识模糊或持续加重，请毫不犹豫立即拨打 120！"],
        "follow_up_questions": [
            "目前症状持续多久了，是越来越重还是稍微缓解？",
            "有没有伴随头晕、出冷汗、恶心呕吐或喘不上气？"
        ],
        "quick_replies": [
            "刚测了血压/体温，现在感觉平稳一些",
            "症状好像更重了，有点头晕喘不上气",
            "正在准备出门去医院，请问还要带什么？"
        ],
        "local_tip": "" if tier in ("emergency", "high", "insufficient_info") else "日常防病与银发康养，可进入「三衢康养学堂」了解南孔养生观、杨继洲针灸与雷氏医学节气调摄。"
    }


# ---------------------------------------------------------------------------
# HTTP 服务处理器（静态文件 + /api/health + /api/assess + /api/chat）
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# 三衢康养学堂：智能问答引擎（前置 0.06ms 急症红旗熔断 + DeepSeek 康养科普）
# ---------------------------------------------------------------------------
def build_wellness_system_prompt(persona_tag: str) -> str:
    return f"""你是「南孔医晓 YiXiao · 三衢康养学堂」的温暖、专业、适老化康养文化顾问（面向衢州本地银发长辈、家庭及来衢文旅宾客）。
当前提问者关注画像：{persona_tag or '银发长辈 / 家庭日常康养'}。

【必须严守的铁律与定位】
1. 仅提供中医药文化科普、日常养生茶饮与食养建议、温和居家轻训练指导、以及衢州本土正规康养/文旅地标导览；绝不做疾病诊断、绝不开具处方药或中药煎服剂量。
2. 必须自然融入衢州真实文化与地标资源：
   - 南孔文化：《论语》“老者安之，朋友信之，少者怀之”、“有教无类”、“不时不食”；
   - 三衢医脉：国家级非遗“针圣”杨继洲针灸（《针灸大成》）、衢州市中医医院（杨继洲医院）针灸推拿科/治未病中心、杨继洲针灸文化馆、清代雷丰《时病论》（雷氏医学顺时养生）；
   - 健康食养与茶饮：常山胡柚（胡柚青果茶/双柚汁/胡柚膏）、“衢六味”（衢枳壳、覆盆子、三叶青、白及、黄精、玉竹）、开化清水鱼、龙游发糕、常山药膳基地；
   - 银发轻训练与步道：八段锦、太极、扶椅防跌倒提踵/微蹲、“三个半分钟”、水亭门古城步道、信安湖环湖绿道、鹿鸣公园。
3. 必须写出严谨实用的安全提醒（例如：服部分降压药/降脂他汀人群饮用胡柚制品需咨询医师以防食物药物相互作用；糖尿病长辈选无糖茶饮；高血压训练严禁憋气猛发力；针灸推拿请选正规中医院）。
4. 语言亲切大白话、条理清晰、适合 0.9x 语音朗读给长辈听。

严格输出如下 JSON（不要输出 Markdown 代码块以外的任何文字）：
{{
  "reply_summary": "2-3句温暖直观的核心回答",
  "cultural_quote": "1句贴合本问题的南孔《论语》或杨继洲/雷氏医学文化引语",
  "practical_tips": ["具体可执行的居家食养/茶饮/训练/穴位保健建议1", "建议2", "建议3"],
  "quzhou_recommendations": [
    {{"name": "衢州本地具体地标或特色风物名称", "category": "正规理疗|特色茶饮|康养步道|药膳美食", "desc": "25-45字推荐理由与体验方式"}}
  ],
  "safety_caution": "1-2句关键安全提醒与就医边界",
  "follow_up_questions": ["老人可能还想顺便问的下一个问题1", "问题2", "问题3"]
}}"""


def build_wellness_fallback(question: str, persona_tag: str) -> Dict[str, Any]:
    q = str(question or "")
    # 1. 养生茶饮 / 胡柚 / 衢六味
    if any(k in q for k in ("茶", "喝", "胡柚", "上火", "鸭头", "辣", "口干", "咽干", "解腻", "饮")):
        return {
            "reply_summary": "日常给长辈选养生茶，讲究“顺时清润、温和不寒凉”。在衢州，结合本地道地本草，首选常山胡柚青果淡茶或衢六味（如玉竹、覆盆子、衢枳壳）温润代茶饮，既解腻润喉又贴合四时养生。",
            "cultural_quote": "《论语·乡党》言“不时不食”，清代衢州雷氏医学《时病论》亦强调顺应四时寒燥、温和调饮。",
            "practical_tips": [
                "秋冬季干燥或吃完衢州“三头一掌”鲜辣后：可用 2–3 片常山胡柚干/青果干配温水冲泡（怕酸可少许加温开水稀释），帮助清口解腻、舒缓咽喉干燥。",
                "脾胃偏寒或容易腹胀的长辈：优先选温性淡茶（如少量陈皮配衢枳壳淡泡，或熟普/温红茶），饭后半小时温饮，避免空腹猛喝凉茶。",
                "中老年日常润养：可将玉竹或枸杞覆盆子少量泡水（3–5 克即可），每日温饮 1–2 杯，重点是少量多次、不喝浓茶以免影响夜间睡眠。"
            ],
            "quzhou_recommendations": [
                {"name": "常山胡柚“U系列”青果茶 / 低糖双柚汁", "category": "特色茶饮", "desc": "衢州地理标志特产，吃辣解腻、日常清润的本地优选伴手礼。"},
                {"name": "“衢六味”道地本草体验（衢枳壳/覆盆子/玉竹）", "category": "道地风物", "desc": "新“浙八味”与衢州公用品牌，日常药食同源温和滋养。"},
                {"name": "衢州市中医医院（杨继洲医院）治未病中心", "category": "正规理疗", "desc": "可根据长辈体质辨识定制四季养生膏方与代茶饮建议。"}
            ],
            "safety_caution": "重要提醒：糖尿病长辈请选无糖清泡，避开含糖胡柚膏/含糖果汁；正在服用部分降压药（如钙通道阻滞剂）或降脂药（他汀类）的长辈，饮用胡柚类制品前请先咨询主治医师或药师，避免食物-药物相互作用。",
            "follow_up_questions": [
                "高血压或吃降压药的老人，平时喝什么茶更稳妥？",
                "衢州哪里可以体验正宗的杨继洲针灸和体质辨识？",
                "老人吃完晚饭适合做哪些温和的居家拉伸？"
            ]
        }

    # 2. 针灸 / 推拿 / 艾灸 / 中医理疗 / 穴位
    if any(k in q for k in ("针灸", "艾灸", "推拿", "理疗", "中医", "肩颈", "腰", "膝盖", "穴位", "杨继洲")):
        return {
            "reply_summary": "衢州是明代“针圣”杨继洲故里，也是闻名海内外的“中国针灸城”。长辈如果想做肩颈腰背调理、古法艾灸或中医体质调理，强烈建议优先选择衢州本地正规中医医疗机构与非遗文化馆。",
            "cultural_quote": "明代衢州太医杨继洲著成《针灸大成》，“针圣”绝学与国家级非遗杨继洲针灸传承四百余载。",
            "practical_tips": [
                "预约正规科室面诊：初次做针灸或拔罐前，先由执业中医师辨证评估血压、皮肤与基础慢病，切勿轻信街边无资质“包治百病”理疗馆。",
                "居家温和穴位保健（替代自行针刺）：每天早晚用指腹轻揉「足三里」（膝眼下四横指，健脾助消化）或「合谷穴」（虎口处，缓解轻微头胀肩紧），每次 2–3 分钟，酸胀即可，严禁暴力按压。",
                "艾灸后保暖守则：在医院或文化馆体验完艾灸/推拿后，2 小时内避免吹冷风和洗冷水澡，多喝一杯温开水帮助气血舒畅。"
            ],
            "quzhou_recommendations": [
                {"name": "衢州市中医医院（杨继洲医院）针灸推拿科", "category": "正规理疗", "desc": "三甲中医专科，承袭国家级非遗杨继洲针灸流派，规范开展针灸、艾灸、推拿与膏方。"},
                {"name": "杨继洲针灸文化馆 & 针灸特色街区", "category": "文化体验", "desc": "逛完孔氏南宗家庙与水亭门后，可沉浸式了解针圣历史并体验规范中医康养项目。"},
                {"name": "社区卫生服务中心中医馆", "category": "就近康养", "desc": "衢州基层“中医阁”覆盖广，适合本地银发族就近复诊与慢病贴敷。"}
            ],
            "safety_caution": "安全边界：正在服用华法林、氯吡格雷等抗凝/抗栓药、装有心脏起搏器、皮肤破溃感染或突发急性剧痛/肢体麻木的长辈，切勿盲目针灸推拿，请先经正规医师评估或走急诊通道。",
            "follow_up_questions": [
                "老人平时在家怎么练可以缓解肩颈酸痛、预防跌倒？",
                "衢州雷氏医学在换季时有哪些养生讲究？",
                "老人去杨继洲医院做理疗前需要准备什么？"
            ]
        }

    # 3. 训练 / 锻炼 / 运动 / 防跌倒 / 拉伸 / 八段锦
    if any(k in q for k in ("训练", "锻炼", "运动", "跌倒", "腿", "拉伸", "八段锦", "太极", "散步", "走路", "肌力")):
        return {
            "reply_summary": "老年人调节身体最讲究“稳字当头、练腿先防跌、微汗不过劳”。推荐把居家「扶椅防跌倒三式 + 八段锦」与衢州古城/信安湖平缓步道慢走结合起来，安全又容易坚持。",
            "cultural_quote": "《论语·公冶长》言“老者安之”；动静有节、筋骨和顺，方能让长辈步履稳健、安享晚年。",
            "practical_tips": [
                "防跌倒居家肌力三式（全程手扶稳固椅背）：① 扶椅提踵（慢踮脚尖停 2 秒再慢落，10 次/组，练小腿稳态）；② 扶椅微蹲（膝盖微曲不超过脚尖，8–10 次/组，练大腿力量）；③ 坐姿踝泵（勾脚背绷脚尖交替 20 次，促进下肢静脉回流防血栓）。",
                "传统柔缓功法：每天上午 9–10 点阳光温和时，练 10–15 分钟简化八段锦（如“双手托天理三焦”“左右开弓似射雕”）或慢太极，配合鼻吸口呼腹式深呼吸，舒展胸背不伤膝盖。",
                "安全强度口诀：运动时遵循“能轻松说话、微微出汗、绝不憋气”，高血压长辈避免低头倒立或清晨 5–6 点空腹顶寒风猛跑；佩戴水凝胶贴片时如提示心率过快应立即坐下休息。"
            ],
            "quzhou_recommendations": [
                {"name": "信安湖环湖绿道 & 鹿鸣公园平缓步道", "category": "康养步道", "desc": "路面平坦、滨水负氧离子高，非常适合银发族餐后 30 分钟慢走与太极晨练。"},
                {"name": "水亭门古城墙下 & 孔氏南宗家庙儒风慢游线", "category": "文旅慢行", "desc": "人文气息浓厚、步调舒缓，边走边赏古城儒风，实现“步履轻运动+文化滋养”。"},
                {"name": "衢州市中医医院康复科 / 社区康养驿站", "category": "专业指导", "desc": "术后恢复或严重骨关节炎长辈，可先做一次专业康复评估再定制运动处方。"}
            ],
            "safety_caution": "安全边界：运动中一旦出现胸闷、心慌、头晕眼花、冷汗或关节锐痛，必须立即停止坐下休息；切忌硬撑，如休息 5 分钟不缓解立即使用「深夜急救分诊」或拨打 120。",
            "follow_up_questions": [
                "练完八段锦或散步回来，喝什么衢州养生茶补水最好？",
                "高血压老人运动时心率控制在多少更安全？",
                "长辈起夜防跌倒的“三个半分钟”具体怎么做？"
            ]
        }

    # 4. 睡眠 / 换季 / 雷氏医学 / 食养综合
    return {
        "reply_summary": f"结合南孔“不时不食”与衢州雷氏医学《时病论》顺时养生智慧，日常调理建议从「温润食养 + 规律作息 + 舒缓微运动」三步入手，既安全温和，又能把衢州本土好山好水与非遗康养用起来。",
        "cultural_quote": "清代衢州医家雷丰著《时病论》，主张“顺四时之气以养身”；《论语》亦云“老者安之，少者怀之”。",
        "practical_tips": [
            "顺时食养（不时不食）：晚餐宜清淡七分饱、睡前 2 小时不吃辛辣油腻；带老人小孩在衢州出游，可选开化清水鱼、龙游发糕或常山葛根猴头菇药膳等温和易消化菜式。",
            "助眠泡脚与呼吸调息：睡前 1 小时可用 40℃ 左右温水泡脚 15 分钟（糖尿病长辈务必由家人先测水温防烫伤），随后轻揉脚底涌泉穴并做 5 分钟慢呼吸，帮助平稳入睡。",
            "换季防外感：三衢春秋昼夜温差大，牢记“洋葱式穿衣”护住颈背与脚踝，卧室保持通风湿润；如有持续慢病困扰，次日预约社区卫生服务中心或衢州市中医医院面诊最安心。"
        ],
        "quzhou_recommendations": [
            {"name": "衢州市中医医院（杨继洲医院）", "category": "正规理疗", "desc": "提供正规中医体质辨识、杨继洲针灸、失眠/慢病调理与四季膏方。"},
            {"name": "常山药膳康养基地 & 衢州温和乡味", "category": "药膳美食", "desc": "融合“衢六味”与地道乡味，适合全家一老一小共享健康餐桌。"},
            {"name": "常山胡柚青果茶 & 衢六味本草伴手礼", "category": "特色茶饮", "desc": "把衢州绿水青山的自然清润带回日常居家生活。"}
        ],
        "safety_caution": "温馨提示：本学堂内容为中医文化科普与日常康养参考，不替代执业医师面诊与药物治疗。如出现突发胸痛、呼吸困难、高热不退或跌倒头晕等急性不适，请立即切换「深夜急救分诊」或拨打 120。",
        "follow_up_questions": [
            "老人冬天适合喝哪些衢州特色养生茶？",
            "我想在衢州体验正宗针灸理疗，推荐去哪儿？",
            "老年人平时在家怎么练能防跌倒、调身体？"
        ]
    }


def handle_wellness_chat(body: Dict[str, Any], cfg: Dict[str, str]) -> Dict[str, Any]:
    t0 = time.perf_counter()
    question = str(body.get("question") or "").strip()
    persona_tag = str(body.get("persona_tag") or "银发长辈 / 家庭日常康养").strip()
    history = body.get("history") or []
    age_hint = body.get("age")

    # 1. 前置 0.06ms 确定性急症红旗熔断器（严防老人在康养栏问急症延误抢救！）
    det = rule_engine.assess({
        "symptom_text": question,
        "age": age_hint,
        "allergies": "",
        "planned_med": "",
        "lives_alone": False,
    })
    if det["tier"] in ("emergency", "high"):
        rule_ids = [
            str(r.get("rule_id") or r.get("id") or r) if isinstance(r, dict) else str(r)
            for r in (det.get("triggered_rules") or [])
        ] or [det["tier"]]
        return {
            "ok": True,
            "emergency_intercept": True,
            "engine": det,
            "reply": {
                "reply_summary": (
                    "🚨 康养学堂安全熔断已触发！您描述的情况命中高危/急症红旗信号，此时绝不能靠喝养生茶、做针灸或居家锻炼拖延！"
                    if det["tier"] == "emergency"
                    else "⚠️ 康养学堂安全提醒：您提到的症状建议今晚先做医学安全评估，暂不建议自行采用食疗、针灸或运动调理。"
                ),
                "cultural_quote": "《南孔医晓》铁律：生命安全高于一切，高危急症 0 商业、0 拖延，第一时间直通现代急救。",
                "practical_tips": [
                    "立即停止活动、保持安全坐位或卧位休息，切勿自行驾车或勉强运动。",
                    "如为极高危（如胸痛冷汗、呼吸困难、意识不清、婴幼误服），请立刻拨打 120 急救！",
                    "请点击下方按钮一键转入「深夜急救分诊工作台」，由确定性规则引擎与急诊预检指引为您护航。"
                ],
                "quzhou_recommendations": [
                    {"name": "120 院前急救 / 衢州市人民医院（四省边际中心医院）急诊", "category": "急救通道", "desc": "急危重症唯一优先通道，本页面已自动隐藏全部商业与康养推荐。"}
                ],
                "safety_caution": f"0.06ms 确定性引擎命中规则：{', '.join(rule_ids)}（llm_override_allowed=false）。",
                "follow_up_questions": []
            },
            "llm_used": False,
            "llm_provider": "CN-QZ-RULES-FUSE",
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    # 2. 非急症安全放行 -> 调用 DeepSeek 康养文化顾问
    msgs = []
    for h in history[-6:]:
        if isinstance(h, dict) and h.get("role") in ("user", "assistant") and h.get("content"):
            msgs.append({"role": h["role"], "content": str(h["content"])[:500]})
    msgs.append({"role": "user", "content": question})

    sys_prompt = build_wellness_system_prompt(persona_tag)
    llm_data, llm_err = call_deepseek_llm(cfg, sys_prompt, msgs)
    if llm_data and isinstance(llm_data, dict) and llm_data.get("reply_summary"):
        recs = []
        for r in (llm_data.get("quzhou_recommendations") or [])[:4]:
            if isinstance(r, dict) and r.get("name"):
                recs.append({
                    "name": str(r.get("name")),
                    "category": str(r.get("category") or "衢州康养"),
                    "desc": str(r.get("desc") or ""),
                })
        reply = {
            "reply_summary": str(llm_data.get("reply_summary") or ""),
            "cultural_quote": str(llm_data.get("cultural_quote") or "《论语·乡党》：“不时不食。”"),
            "practical_tips": [str(x) for x in (llm_data.get("practical_tips") or []) if x][:5],
            "quzhou_recommendations": recs,
            "safety_caution": str(llm_data.get("safety_caution") or "本回答仅作中医文化科普与日常康养参考，不替代执业医师面诊。"),
            "follow_up_questions": [str(x) for x in (llm_data.get("follow_up_questions") or []) if x][:3],
        }
        llm_used = True
        provider = cfg.get("model") or "deepseek-chat"
    else:
        reply = build_wellness_fallback(question, persona_tag)
        llm_used = False
        provider = "sanqu_wellness_kb"

    return {
        "ok": True,
        "emergency_intercept": False,
        "engine": {"tier": det["tier"], "latency_ms": det.get("engine_latency_ms", 0.06)},
        "reply": reply,
        "llm_used": llm_used,
        "llm_provider": provider,
        "llm_error": llm_err if not llm_used else None,
        "total_ms": round((time.perf_counter() - t0) * 1000, 1),
    }


class YiXiaoHandler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".woff2": "font/woff2",
        ".woff": "font/woff",
        ".svg": "image/svg+xml",
        ".js": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
    }

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _send_json(self, data: Dict[str, Any], status: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self.send_response(302)
            self.send_header("Location", "/patient_ui/index.html")
            self.end_headers()
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if path == "/api/health":
            cfg = get_llm_config(self.headers)
            self._send_json({
                "ok": True,
                "rules_version": f"{rule_engine.RULES_VERSION} ({rule_engine.RULES_DATE})",
                "llm_configured": bool(cfg["api_key"]),
                "llm_model": cfg["model"],
                "llm_base": cfg["api_base"],
                "evolution": get_evolution_stats(),
            })
            return
        if path == "/api/evolution":
            self._send_json(get_evolution_stats())
            return
        if path == "/api/clinical/meta":
            self._send_json({
                "ok": True,
                "counts": clinical_engine.CATALOGS["counts"],
                "presets": clinical_engine.PRESET_CLINICAL_CASES,
                "cases": clinical_engine.ORCHESTRATOR.list_cases(),
            })
            return
        if path == "/api/clinical/cases":
            self._send_json({"cases": clinical_engine.ORCHESTRATOR.list_cases()})
            return
        m_sse = re.match(r"^/api/clinical/cases/([A-Za-z0-9\-_]+)/events$", path)
        if m_sse:
            cid = m_sse.group(1)
            case = clinical_engine.ORCHESTRATOR.get_case(cid)
            if not case:
                self._send_json({"error": "case_not_found"}, status=404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            q = case.subscribe()
            try:
                # 首次连接立即推送完整快照
                init_payload = json.dumps(case.snapshot(), ensure_ascii=False)
                self.wfile.write(f"event: state\ndata: {init_payload}\n\n".encode("utf-8"))
                self.wfile.flush()
                while True:
                    try:
                        kind, payload = q.get(timeout=12.0)
                        txt = json.dumps(payload, ensure_ascii=False)
                        self.wfile.write(f"event: {kind}\ndata: {txt}\n\n".encode("utf-8"))
                        self.wfile.flush()
                    except Exception:
                        # 心跳保活
                        self.wfile.write(b": heartbeat\n\n")
                        self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                pass
            finally:
                case.unsubscribe(q)
            return
        m_case = re.match(r"^/api/clinical/cases/([A-Za-z0-9\-_]+)$", path)
        if m_case:
            cid = m_case.group(1)
            case = clinical_engine.ORCHESTRATOR.get_case(cid)
            if not case:
                self._send_json({"error": "case_not_found"}, status=404)
                return
            self._send_json(case.snapshot())
            return
        super().do_GET()

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length", "0") or 0)
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        except Exception:
            self._send_json({"error": "invalid_json"}, status=400)
            return

        # ---- 8-Agent 临床推理协同接口 ----
        if path == "/api/clinical/cases":
            if not str(body.get("chief_complaint") or "").strip():
                self._send_json({"error": "chief_complaint_required"}, status=400)
                return
            cfg = get_llm_config(self.headers)
            case = clinical_engine.ORCHESTRATOR.create_case(body, cfg)
            self._send_json({"ok": True, "case": case.snapshot()})
            return

        m_int = re.match(r"^/api/clinical/cases/([A-Za-z0-9\-_]+)/interview$", path)
        if m_int:
            case = clinical_engine.ORCHESTRATOR.get_case(m_int.group(1))
            if not case:
                self._send_json({"error": "case_not_found"}, status=404)
                return
            cfg = get_llm_config(self.headers)
            res = clinical_engine.ORCHESTRATOR.submit_interview_answers(case, body.get("answers") or [], cfg)
            self._send_json({"ok": "error" not in res, **res, "case": case.snapshot()})
            return

        m_ex = re.match(r"^/api/clinical/cases/([A-Za-z0-9\-_]+)/examinations$", path)
        if m_ex:
            case = clinical_engine.ORCHESTRATOR.get_case(m_ex.group(1))
            if not case:
                self._send_json({"error": "case_not_found"}, status=404)
                return
            cfg = get_llm_config(self.headers)
            res = clinical_engine.ORCHESTRATOR.submit_exam_results(case, body.get("results") or {}, cfg)
            self._send_json({"ok": "error" not in res, **res, "case": case.snapshot()})
            return

        if path == "/api/wellness/chat":
            if not str(body.get("question") or "").strip():
                self._send_json({"error": "question_required"}, status=400)
                return
            cfg = get_llm_config(self.headers)
            self._send_json(handle_wellness_chat(body, cfg))
            return

        if path not in ("/api/assess", "/api/chat", "/api/feedback"):
            self._send_json({"error": "endpoint_not_found", "path": path}, status=404)
            return

        if path == "/api/feedback":
            stats = append_evolution_feedback(body)
            self._send_json({"ok": True, "evolution": stats})
            return

        t0 = time.perf_counter()
        profile = body.get("profile") or {
            "symptom_text": body.get("symptom_text", ""),
            "age": body.get("age"),
            "allergies": body.get("allergies", ""),
            "planned_med": body.get("planned_med", ""),
            "lives_alone": body.get("lives_alone"),
            "persona": body.get("persona", "elder"),
        }
        vitals = body.get("vitals")
        member_memory = body.get("member_memory")
        messages = body.get("messages") or []
        if not messages and profile.get("symptom_text"):
            messages = [{"role": "user", "content": profile["symptom_text"]}]

        prev_tier = body.get("prev_tier")
        engine_result, escalated = evaluate_with_history(
            profile, messages, prev_tier=prev_tier, vitals=vitals, member_memory=member_memory
        )

        cfg = get_llm_config(self.headers)
        sys_prompt = build_system_prompt(
            engine_result, profile, escalated, vitals=vitals, member_memory=member_memory
        )
        llm_data, llm_err = call_deepseek_llm(cfg, sys_prompt, messages)

        if llm_data and isinstance(llm_data, dict):
            advisor = {
                "reply_summary": str(llm_data.get("reply_summary") or ""),
                "care_steps": [str(x) for x in (llm_data.get("care_steps") or []) if x],
                "watch_signs": [str(x) for x in (llm_data.get("watch_signs") or []) if x],
                "follow_up_questions": [str(x) for x in (llm_data.get("follow_up_questions") or []) if x],
                "quick_replies": [str(x) for x in (llm_data.get("quick_replies") or []) if x][:3],
                "local_tip": "" if engine_result["tier"] in ("emergency", "high", "insufficient_info") else str(llm_data.get("local_tip") or ""),
            }
            llm_used = True
            llm_provider = cfg["model"]
        else:
            advisor = build_smart_fallback_response(
                engine_result, profile, messages, escalated, vitals=vitals, member_memory=member_memory
            )
            llm_used = False
            llm_provider = "local_clinical_playbook"

        self._send_json({
            "engine": engine_result,
            "escalated": escalated,
            "advisor": advisor,
            "llm_used": llm_used,
            "llm_provider": llm_provider,
            "llm_error": llm_err if not llm_used else None,
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
        })

    def log_message(self, fmt: str, *args: Any) -> None:
        # 过滤掉浏览器插件自发的无效 /api/ext/* 噪音日志
        if args and "/api/ext/" in str(args[0]):
            return
        super().log_message(fmt, *args)


class SafeThreadingHTTPServer(ThreadingHTTPServer):
    # Windows 下关闭 SO_REUSEADDR，防止静默与已占用端口的其他服务（如 Django 8000）撞车
    allow_reuse_address = False


def main() -> None:
    preferred_port = int(os.environ.get("PORT", "8088"))
    if preferred_port == 8000:
        # 兼容 .env 里写了 8000 的情况，若 8000 已被其他服务占用则自动顺延到空闲端口
        candidates = [8000, 8088, 8089, 8090, 8091]
    else:
        candidates = [preferred_port, 8088, 8089, 8090, 8091]

    srv = None
    port = preferred_port
    for p in candidates:
        try:
            srv = SafeThreadingHTTPServer(("127.0.0.1", p), YiXiaoHandler)
            port = p
            break
        except OSError:
            continue
    if srv is None:
        raise RuntimeError("未找到可用本地端口，请设置环境变量 PORT 后重试。")

    cfg = get_llm_config()
    print("=" * 64)
    print(f"南孔医晓 YiXiao 服务已启动：http://127.0.0.1:{port}/")
    print(f"  - 门户主页：http://127.0.0.1:{port}/patient_ui/index.html")
    print(f"  - 深夜分诊工作台：http://127.0.0.1:{port}/patient_ui/triage.html")
    print(f"  - 8-Agent 临床推理工作台：http://127.0.0.1:{port}/patient_ui/clinical.html")
    print(f"  - 三衢康养学堂：http://127.0.0.1:{port}/patient_ui/wellness.html")
    print(f"  - 确定性规则引擎：{rule_engine.RULES_VERSION} ({rule_engine.RULES_DATE})")
    if cfg["api_key"]:
        print(f"  - DeepSeek/LLM 状态：已连接 ({cfg['model']} @ {cfg['api_base']})")
    else:
        print("  - DeepSeek/LLM 状态：未配置 DEEPSEEK_API_KEY（已启用精细临床话术兜底，可在页面右上角「⚙ 模型配置」或 .env 中填入 Key 即刻启用 DeepSeek）")
    print("=" * 64)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止。")


if __name__ == "__main__":
    main()
