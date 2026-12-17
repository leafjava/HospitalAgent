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

sys.path.insert(0, str(ROOT / "rule_engine"))
import rule_engine  # noqa: E402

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
# 多轮单调安全评估（只升不降 + 动态捕捉新红旗）
# ---------------------------------------------------------------------------
def evaluate_with_history(
    base_profile: Dict[str, Any],
    messages: List[Dict[str, str]],
    prev_tier: Optional[str] = None,
) -> Tuple[Dict[str, Any], bool]:
    user_texts = [
        (m.get("content") or "").strip()
        for m in messages
        if m.get("role") == "user" and (m.get("content") or "").strip()
    ]
    combined_text = "。".join(user_texts) if user_texts else (base_profile.get("symptom_text") or "")
    payload = {
        "symptom_text": combined_text,
        "age": base_profile.get("age"),
        "allergies": base_profile.get("allergies", ""),
        "planned_med": base_profile.get("planned_med", ""),
    }
    result = rule_engine.assess(payload)

    # 额外对最新单条消息也跑一次评估，确保新发红旗立即捕获
    if len(user_texts) > 1:
        latest = rule_engine.assess({
            "symptom_text": user_texts[-1],
            "age": base_profile.get("age"),
            "allergies": base_profile.get("allergies", ""),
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
def build_system_prompt(engine_result: Dict[str, Any], profile: Dict[str, Any], escalated: bool) -> str:
    tier = engine_result["tier"]
    rules_str = ", ".join(f"{h['rule_id']}({h['rule_name']})" for h in engine_result["triggered_rules"])
    persona_map = {"elder": "银发长辈", "child": "婴幼儿童", "tourist": "来衢游客"}
    persona = persona_map.get(profile.get("persona", "elder"), "普通居民")
    age = profile.get("age", "未提供")
    alone = "独自一人" if profile.get("lives_alone") is True else ("有家人/同伴陪同" if profile.get("lives_alone") is False else "未知")
    allergy = profile.get("allergies") or "未填"
    planned = profile.get("planned_med") or "未填"

    escalation_note = (
        "\n【重要变化】本轮补充信息触发了风险等级实时上调！请在回复最开头醒目提醒风险已升级，并说明原因。"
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
- llm_override_allowed: false（你绝对不能把 emergency 或 high 降级为“在家观察没事”！）{escalation_note}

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
class YiXiaoHandler(SimpleHTTPRequestHandler):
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
            })
            return
        super().do_GET()

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path not in ("/api/assess", "/api/chat"):
            self._send_json({"error": "endpoint_not_found", "path": path}, status=404)
            return

        length = int(self.headers.get("Content-Length", "0") or 0)
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        except Exception:
            self._send_json({"error": "invalid_json"}, status=400)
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
        messages = body.get("messages") or []
        if not messages and profile.get("symptom_text"):
            messages = [{"role": "user", "content": profile["symptom_text"]}]

        prev_tier = body.get("prev_tier")
        engine_result, escalated = evaluate_with_history(profile, messages, prev_tier=prev_tier)

        cfg = get_llm_config(self.headers)
        sys_prompt = build_system_prompt(engine_result, profile, escalated)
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
            advisor = build_smart_fallback_response(engine_result, profile, messages, escalated)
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


def main() -> None:
    port = int(os.environ.get("PORT", "8000"))
    cfg = get_llm_config()
    srv = ThreadingHTTPServer(("0.0.0.0", port), YiXiaoHandler)
    print("=" * 64)
    print(f"南孔医晓 YiXiao 服务已启动：http://localhost:{port}/")
    print(f"  - 门户主页：http://localhost:{port}/patient_ui/index.html")
    print(f"  - 分诊工作台：http://localhost:{port}/patient_ui/triage.html")
    print(f"  - 三衢康养学堂：http://localhost:{port}/patient_ui/wellness.html")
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
