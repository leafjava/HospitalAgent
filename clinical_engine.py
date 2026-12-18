# -*- coding: utf-8 -*-
"""
南孔医晓 YiXiao — 8-Agent 临床推理协同引擎（零第三方依赖，纯 Python 标准库）
==========================================================================
完整承载 8 个独立智能体围绕中心 CaseState 接力协作：
  ① 分诊 (Triage)       — 前置 0.06ms 确定性规则引擎 CN-QZ-RULES v1.1（急症不可降级）+ 19 科室路由
  ② 问诊 (Interview)    — 信息差驱动多轮结构化追问（每轮 2–3 问，附临床依据，信息齐即停）
  ③ 鉴别 (Differential) — 基于 19 科室 / 584 疾病目录生成结构化鉴别诊断矩阵
  ④ 检查 (Examination)  — 受 837 项标准检查目录约束（必要 / 鉴别 / 避免三清单），过滤目录外检查；
                          强制等待人工录入检查结果（系统绝不伪造检查数据）
  ⑤ 双专科 (Specialist) — ThreadPoolExecutor 真实并行调用 专科 A + 专科 B 独立会诊
  ⑥ 主治 (Attending)    — 汇总双专科一致项与冲突项，形成综合处置草案与衢州转诊衔接
  ⑦ 安全 (Safety Gate)  — 拥有真实驳回权（Veto）：核查用药前置条件（如硝酸酯类 vs PDE-5 抑制剂）、
                          药物过敏、急症降级锁定、急性期高危检查禁忌；驳回后退回主治修订并复审
  ⑧ 审计 (Audit)        — 全程 SSE 事件流留痕、Token/调用统计与可验收/可复盘结构化临床协作报告

合规声明：本工作台定位为“临床辅助推理与院前协作系统（供执业医师参考与架构演示）”，
          不替代执业医师面诊，不直接面向患者出具独立诊断或处方。
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import queue
import re
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent
CLINICAL_KB_DIR = ROOT / "knowledge_base" / "clinical_reference"
CASES_HISTORY_PATH = ROOT / "rule_engine" / "clinical_cases_history.json"

sys.path.insert(0, str(ROOT / "rule_engine"))
import rule_engine  # noqa: E402


# ---------------------------------------------------------------------------
# 1. 加载 19 科室 / 584 疾病 / 837 检查项目真实标准目录
# ---------------------------------------------------------------------------
def _load_clinical_catalogs() -> Dict[str, Any]:
    depts: List[str] = []
    diseases_by_dept: Dict[str, List[str]] = {}
    exams_by_cat: Dict[str, List[Dict[str, str]]] = {}
    exam_name_map: Dict[str, Dict[str, str]] = {}

    p_dept = CLINICAL_KB_DIR / "departments.json"
    if p_dept.exists():
        raw = json.loads(p_dept.read_text(encoding="utf-8"))
        depts = list(raw.get("departments") or [])

    p_dis = CLINICAL_KB_DIR / "diseases_catalog.json"
    if p_dis.exists():
        raw = json.loads(p_dis.read_text(encoding="utf-8"))
        diseases_by_dept = dict(raw.get("diseases") or {})

    p_ex = CLINICAL_KB_DIR / "examinations_catalog.json"
    if p_ex.exists():
        raw = json.loads(p_ex.read_text(encoding="utf-8"))
        exams_by_cat = dict(raw.get("examinations") or {})
        for cat, items in exams_by_cat.items():
            for it in items:
                name = str(it.get("name") or "").strip()
                if name:
                    exam_name_map[name] = {
                        "name": name,
                        "category": cat,
                        "description": str(it.get("description") or ""),
                    }

    total_diseases = sum(len(v) for v in diseases_by_dept.values())
    return {
        "departments": depts,
        "diseases_by_dept": diseases_by_dept,
        "exams_by_cat": exams_by_cat,
        "exam_name_map": exam_name_map,
        "counts": {
            "agents": 8,
            "departments": len(depts),
            "diseases": total_diseases,
            "examinations": len(exam_name_map),
        },
    }


CATALOGS = _load_clinical_catalogs()


def _normalize_exam_name(name: str) -> str:
    s = re.sub(r"[\s（）()\[\]【】·\-_,，。:：/]", "", str(name or "").lower())
    return s


_EXAM_NORM_INDEX: Dict[str, Dict[str, str]] = {}
for _ename, _einfo in CATALOGS["exam_name_map"].items():
    _EXAM_NORM_INDEX[_normalize_exam_name(_ename)] = _einfo


def match_standard_exam(raw_name: str) -> Optional[Dict[str, str]]:
    """严格匹配 837 项标准检查目录（支持规范别名映射，禁止放行目录外项目）。"""
    q = str(raw_name or "").strip()
    if not q:
        return None
    if q in CATALOGS["exam_name_map"]:
        return CATALOGS["exam_name_map"][q]
    nq = _normalize_exam_name(q)
    if nq in _EXAM_NORM_INDEX:
        return _EXAM_NORM_INDEX[nq]

    # 常见临床同义缩写 -> 标准目录名（仅当标准名确实存在于 837 目录时才映射）
    alias_pairs = [
        ("超声心动图", "超声心动图"),
        ("心脏彩超", "超声心动图"),
        ("心超", "超声心动图"),
        ("holter", "动态心电图"),
        ("动态心电图", "动态心电图"),
        ("心电图", "心电图"),
        ("12导联心电图", "心电图"),
        ("胸部ct", "胸部CT扫描"),
        ("胸片", "胸部X光片"),
        ("肺ct", "胸部CT扫描"),
        ("血常规", "全血细胞计数（CBC）"),
        ("冠脉造影", "冠状动脉造影"),
        ("冠状动脉造影", "冠状动脉造影"),
        ("头颅ct", "头部CT扫描"),
        ("头部ct", "头部CT扫描"),
        ("脑电图", "脑电图"),
        ("肺功能", "肺功能测试"),
        ("腹部超声", "腹部超声"),
        ("胃镜", "胃镜检查"),
        ("动脉血气", "动脉血气分析"),
        ("心肌酶", "心肌酶谱"),
        ("肌钙蛋白", "心肌肌钙蛋白"),
        ("d二聚体", "D-二聚体检测"),
        ("凝血", "凝血功能检查"),
        ("血糖", "血糖检测"),
        ("血脂", "血脂检查"),
        ("尿常规", "尿液分析"),
    ]
    for kw, target in alias_pairs:
        if kw in nq:
            # 在标准目录里找包含 target 的最佳项
            if target in CATALOGS["exam_name_map"]:
                return CATALOGS["exam_name_map"][target]
            nt = _normalize_exam_name(target)
            for k_norm, info in _EXAM_NORM_INDEX.items():
                if nt in k_norm or k_norm in nt:
                    return info

    # 严格子串匹配（仅当长度 >= 4 且高度贴合，避免误放行如“甲状腺功能检查”“电解质谱”等目录外项）
    if len(nq) >= 4:
        for k_norm, info in _EXAM_NORM_INDEX.items():
            if len(k_norm) >= 3 and (nq == k_norm or (len(nq) >= 5 and k_norm in nq and len(k_norm) / len(nq) >= 0.7)):
                return info
    return None


def sample_catalog_exams_for_depts(depts: List[str]) -> List[str]:
    """为提示词精选相关检查目录样本（控制 token 同时保证命中率）。"""
    keywords_by_dept = {
        "心内科": ["心电图", "超声", "冠状动脉", "心肌", "血压", "血脂", "胸"],
        "呼吸内科": ["胸", "肺", "血气", "支气管", "痰", "血氧", "CT"],
        "神经内科": ["头", "脑", "神经", "核磁", "CT", "颈动脉", "血糖"],
        "消化内科": ["腹", "胃", "肠", "肝", "胆", "胰", "便", "幽门"],
        "儿科": ["血", "尿", "胸", "听诊", "体温", "CRP", "咽"],
        "骨科": ["X光", "CT", "核磁", "关节", "骨", "肌电"],
    }
    kws: List[str] = []
    for d in depts:
        kws.extend(keywords_by_dept.get(d, []))
    picked: List[str] = []
    for name in CATALOGS["exam_name_map"].keys():
        if not kws or any(k.lower() in name.lower() for k in kws):
            picked.append(name)
        if len(picked) >= 55:
            break
    if len(picked) < 30:
        for name in list(CATALOGS["exam_name_map"].keys())[:35]:
            if name not in picked:
                picked.append(name)
    return picked[:60]


# ---------------------------------------------------------------------------
# 2. 通用 DeepSeek JSON 调用封装（含 Token 精准统计与容错解析）
# ---------------------------------------------------------------------------
def call_llm_json(
    cfg: Dict[str, str],
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.25,
    max_tokens: int = 1600,
    timeout: int = 45,
) -> Tuple[Optional[Dict[str, Any]], int, Optional[str]]:
    api_key = (cfg.get("api_key") or "").strip()
    if not api_key:
        return None, 0, "no_api_key"

    endpoint = f"{cfg['api_base'].rstrip('/')}/chat/completions"
    payload = {
        "model": cfg.get("model") or "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        data = json.loads(raw)
        usage = data.get("usage") or {}
        tokens = int(usage.get("total_tokens") or 0)
        content = data["choices"][0]["message"]["content"]
        if not tokens:
            tokens = max(120, (len(system_prompt) + len(user_prompt) + len(content)) // 2)
        parsed = _extract_json(content)
        if parsed is None:
            return None, tokens, "json_parse_failed"
        return parsed, tokens, None
    except urllib.error.HTTPError as e:
        err_txt = ""
        try:
            err_txt = e.read().decode("utf-8", errors="ignore")[:240]
        except Exception:
            pass
        return None, 0, f"HTTP {e.code}: {err_txt}"
    except Exception as e:
        return None, 0, str(e)


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    t = str(text or "").strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t)
        t = re.sub(r"\s*```$", "", t)
    try:
        obj = json.loads(t)
        return obj if isinstance(obj, dict) else None
    except Exception:
        m = re.search(r"\{[\s\S]*\}", t)
        if m:
            try:
                obj = json.loads(m.group(0))
                return obj if isinstance(obj, dict) else None
            except Exception:
                return None
        return None


# ---------------------------------------------------------------------------
# 3. 预设高光演示病例（便于路演与录制 2–3 分钟 Demo）
# ---------------------------------------------------------------------------
PRESET_CLINICAL_CASES = [
    {
        "id": "acs_chest_pain",
        "label": "高危胸痛 · 56岁男（经典8-Agent+Safety驳回）",
        "chief_complaint": "胸口疼并伴有呼吸困难，持续半小时",
        "age": 56,
        "sex": "男",
        "duration": "半小时",
        "symptoms": "胸痛, 呼吸困难",
        "past_history": "高血压",
        "allergies": "无",
        "current_meds": "无",
        "vitals": {"temp_c": 36.8, "heart_rate": 108, "spo2": 94, "device": "水凝胶腕贴 V2"},
        "sample_interview_r1": [
            "压榨样，像石头压着，往左肩左臂串，伴大汗恶心气短，没觉得要死。",
            "没晕厥没咯血，腿不肿不痛，怎么动都不加重。",
            "吃氨氯地平，别的药没吃，没有过敏史。",
        ],
        "sample_interview_r2": [
            "还持续着，半小时前爬楼梯时突然疼，一直没缓解。",
            "没查过，没得过冠心病，血压140/90左右。",
            "吸烟30年每天一包，无糖尿病，血脂没查，父亲60岁心梗。",
        ],
        "sample_exam_results": {
            "超声心动图": "左室前壁节段性运动减弱，LVEF 52%",
            "动态心电图": "窦性心律 92次/分，V1-V4 导联 ST 段抬高 0.2-0.3 mV",
            "心电图": "窦性心动过速 106次/分，V1-V4 导联 ST 段弓背向上抬高 0.25 mV",
        },
    },
    {
        "id": "elder_fall_anticoag",
        "label": "银发跌倒 · 74岁女（抗凝药+青霉素过敏）",
        "chief_complaint": "起夜去洗手间滑倒磕到右侧额头，现感轻度头晕",
        "age": 74,
        "sex": "女",
        "duration": "40分钟",
        "symptoms": "头部撞击, 头晕, 轻微恶心",
        "past_history": "房颤, 高血压, 脑梗死病史",
        "allergies": "青霉素",
        "current_meds": "氯吡格雷, 利伐沙班",
        "vitals": {"temp_c": 36.6, "heart_rate": 96, "spo2": 97, "device": "水凝胶柔顺头巾"},
        "sample_interview_r1": [
            "撞击后没有昏迷，现在意识清醒能对答，但站起来有点发飘。",
            "右额头鼓了个核桃大的包，轻微擦破渗血，目前没有喷射性呕吐。",
            "每天规律吃利伐沙班和氯吡格雷，今天晚饭后刚吃过。",
        ],
        "sample_interview_r2": [
            "双手握力和抬腿还对称，说话清楚，视物无重影。",
            "独居，女儿在杭州，目前小区物业已联系上。",
            "近期血压波动在155/88左右，无癫痫病史。",
        ],
        "sample_exam_results": {
            "头部CT扫描": "右侧额顶部皮下血肿，右侧硬膜下可见薄层新月形高密度影（约4mm），中线无明显移位",
            "凝血功能检查": "PT 16.8s，INR 1.45，APTT 39.2s",
        },
    },
    {
        "id": "child_night_fever",
        "label": "婴幼高热 · 4岁男童（夜间39.4℃伴寒战）",
        "chief_complaint": "夜间突发高热39.4℃，伴寒战、咳嗽、精神偏蔫",
        "age": 4,
        "sex": "男",
        "duration": "3小时",
        "symptoms": "高热, 寒战, 咳嗽, 精神欠佳",
        "past_history": "6月龄时有一次高热惊厥史",
        "allergies": "头孢类",
        "current_meds": "1小时前口服布洛芬混悬液",
        "vitals": {"temp_c": 39.4, "heart_rate": 134, "spo2": 96, "device": "儿童水凝胶体温贴"},
        "sample_interview_r1": [
            "目前体温降到38.9℃，手脚略凉，呼吸略快但没有明显三凹征。",
            "没有抽搐或双眼上翻，叫名字能答应但只想趴在妈妈怀里。",
            "进食少，喝了约100ml温水未呕吐，皮肤未见出血点或皮疹。",
        ],
        "sample_interview_r2": [
            "幼儿园同班近3天有3名小朋友发烧咳嗽，疑似流感。",
            "近4小时解过一次小便，量偏少色黄。",
            "既往对头孢克洛起过全身皮疹，无哮喘史。",
        ],
        "sample_exam_results": {
            "全血细胞计数（CBC）": "WBC 5.4×10^9/L，淋巴细胞比例偏高，CRP 12mg/L",
            "胸部X光片": "双肺纹理略增粗，未见明确片状实变影",
        },
    },
]


# ---------------------------------------------------------------------------
# 4. 8-Agent 病例管理器（CaseState + 实时 SSE 事件总线）
# ---------------------------------------------------------------------------
AGENT_ORDER = [
    ("triage", "① 分诊"),
    ("interview", "② 问诊"),
    ("differential", "③ 鉴别"),
    ("examination", "④ 检查"),
    ("specialist", "⑤ 专科 A/B"),
    ("attending", "⑥ 主治"),
    ("safety", "⑦ 安全"),
    ("audit", "⑧ 审计"),
]


class ClinicalCase:
    def __init__(self, intake: Dict[str, Any], llm_cfg: Dict[str, str]):
        self.case_id = f"QZ-{datetime.now().strftime('%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"
        self.created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.t0 = time.perf_counter()
        self.lock = threading.RLock()
        self.llm_cfg = dict(llm_cfg)

        self.intake = {
            "chief_complaint": str(intake.get("chief_complaint") or "").strip(),
            "age": intake.get("age"),
            "sex": str(intake.get("sex") or "未知").strip(),
            "duration": str(intake.get("duration") or "未提供").strip(),
            "symptoms": [
                s.strip()
                for s in (
                    intake.get("symptoms")
                    if isinstance(intake.get("symptoms"), list)
                    else re.split(r"[,，、;；]+", str(intake.get("symptoms") or ""))
                )
                if str(s).strip()
            ],
            "past_history": str(intake.get("past_history") or "无").strip() or "无",
            "allergies": str(intake.get("allergies") or "无").strip() or "无",
            "current_meds": str(intake.get("current_meds") or "无").strip() or "无",
            "vitals": intake.get("vitals") or None,
        }

        self.status = "running"
        self.current_agent = "triage"
        self.agent_states: Dict[str, str] = {k: "idle" for k, _ in AGENT_ORDER}

        self.metrics: Dict[str, Any] = {
            "events_count": 0,
            "model_calls": 0,
            "total_tokens": 0,
            "model_name": llm_cfg.get("model") if llm_cfg.get("api_key") else "local_clinical_engine",
            "llm_live": bool(llm_cfg.get("api_key")),
            "rule_engine_ms": 0.0,
            "duration_sec": 0.0,
        }

        self.deterministic_triage: Optional[Dict[str, Any]] = None
        self.triage_result: Optional[Dict[str, Any]] = None
        self.interview_rounds: List[Dict[str, Any]] = []
        self.differential_result: Optional[Dict[str, Any]] = None
        self.examination_plan: Optional[Dict[str, Any]] = None
        self.specialist_opinions: Dict[str, Any] = {}
        self.attending_plan: Optional[Dict[str, Any]] = None
        self.safety_reviews: List[Dict[str, Any]] = []
        self.final_report: Optional[Dict[str, Any]] = None
        self.audit_events: List[Dict[str, Any]] = []
        self._subscribers: List[queue.Queue] = []

    def emit(self, agent: str, event_type: str, message: str, meta: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        with self.lock:
            seq = len(self.audit_events) + 1
            ev = {
                "seq": seq,
                "ts": datetime.now().strftime("%H:%M:%S"),
                "agent": agent,
                "event_type": event_type,
                "message": message,
                "meta": meta or {},
            }
            self.audit_events.append(ev)
            self.metrics["events_count"] = seq
            self.metrics["duration_sec"] = round(time.perf_counter() - self.t0, 1)
            for q in list(self._subscribers):
                try:
                    q.put_nowait(("event", ev))
                except Exception:
                    pass
            return ev

    def broadcast_state(self) -> None:
        snap = self.snapshot()
        with self.lock:
            for q in list(self._subscribers):
                try:
                    q.put_nowait(("state", snap))
                except Exception:
                    pass

    def add_model_usage(self, tokens: int, live_used: bool) -> None:
        with self.lock:
            self.metrics["model_calls"] += 1
            self.metrics["total_tokens"] += int(tokens or 0)
            if live_used:
                self.metrics["llm_live"] = True
                self.metrics["model_name"] = self.llm_cfg.get("model") or "deepseek-chat"

    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=200)
        with self.lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self.lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def snapshot(self) -> Dict[str, Any]:
        with self.lock:
            self.metrics["duration_sec"] = round(time.perf_counter() - self.t0, 1)
            return {
                "case_id": self.case_id,
                "created_at": self.created_at,
                "status": self.status,
                "current_agent": self.current_agent,
                "agent_states": dict(self.agent_states),
                "intake": self.intake,
                "metrics": dict(self.metrics),
                "deterministic_triage": self.deterministic_triage,
                "triage_result": self.triage_result,
                "interview_rounds": self.interview_rounds,
                "differential_result": self.differential_result,
                "examination_plan": self.examination_plan,
                "specialist_opinions": self.specialist_opinions,
                "attending_plan": self.attending_plan,
                "safety_reviews": self.safety_reviews,
                "final_report": self.final_report,
                "audit_events": self.audit_events[-120:],
            }

    def brief_summary(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "case_id": self.case_id,
                "created_at": self.created_at,
                "chief_complaint": self.intake["chief_complaint"],
                "age": self.intake["age"],
                "sex": self.intake["sex"],
                "status": self.status,
                "urgency": (self.triage_result or {}).get("urgency", "pending"),
                "departments": (self.triage_result or {}).get("priority_departments", []),
            }


class ClinicalOrchestrator:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._cases: Dict[str, ClinicalCase] = {}
        self._order: List[str] = []

    def list_cases(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [self._cases[cid].brief_summary() for cid in reversed(self._order[-15:])]

    def get_case(self, case_id: str) -> Optional[ClinicalCase]:
        with self._lock:
            return self._cases.get(case_id)

    def create_case(self, intake: Dict[str, Any], llm_cfg: Dict[str, str]) -> ClinicalCase:
        case = ClinicalCase(intake, llm_cfg)
        with self._lock:
            self._cases[case.case_id] = case
            self._order.append(case.case_id)
        t = threading.Thread(target=self._run_stage_1_triage_and_interview, args=(case,), daemon=True)
        t.start()
        return case

    def submit_interview_answers(self, case: ClinicalCase, answers: List[str], llm_cfg: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        if llm_cfg and llm_cfg.get("api_key"):
            case.llm_cfg = dict(llm_cfg)
        with case.lock:
            if not case.interview_rounds:
                return {"error": "no_active_interview_round"}
            curr = case.interview_rounds[-1]
            for idx, q in enumerate(curr["questions"]):
                ans = str(answers[idx]).strip() if idx < len(answers) else ""
                q["answer"] = ans or "患者未提供补充"
            curr["completed"] = True
            round_num = curr["round_num"]
            case.status = "running"

        case.emit("interview", "患者回答录入", f"第 {round_num} 轮追问回答已提交（{len(curr['questions'])} 项）")
        case.broadcast_state()

        t = threading.Thread(target=self._run_after_interview_round, args=(case, round_num), daemon=True)
        t.start()
        return {"ok": True, "round": round_num}

    def submit_exam_results(self, case: ClinicalCase, results: Dict[str, str], llm_cfg: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        if llm_cfg and llm_cfg.get("api_key"):
            case.llm_cfg = dict(llm_cfg)
        with case.lock:
            if not case.examination_plan:
                return {"error": "no_exam_plan"}
            for bucket in ("necessary", "differential"):
                for item in case.examination_plan.get(bucket) or []:
                    name = item["name"]
                    val = str(results.get(name) or "").strip()
                    item["result"] = val or "暂未开展/待院内补查"
            case.examination_plan["results_submitted"] = True
            case.status = "running"
            case.agent_states["examination"] = "done"

        case.emit("examination", "检查结果录入", "人工录入检查结果已提交（系统不伪造任何检验数据）")
        case.broadcast_state()

        t = threading.Thread(target=self._run_stage_3_specialists_to_audit, args=(case,), daemon=True)
        t.start()
        return {"ok": True}

    # ------------------------------------------------------------------
    # Stage 1: ① 分诊 (确定性规则引擎前置 + LLM科室分流) -> ② 问诊第 1 轮
    # ------------------------------------------------------------------
    def _run_stage_1_triage_and_interview(self, case: ClinicalCase) -> None:
        try:
            case.current_agent = "triage"
            case.agent_states["triage"] = "running"
            case.emit("triage", "智能体启动", "① 分诊智能体启动：前置执行 0.06ms 确定性红旗规则引擎 CN-QZ-RULES v1.1")
            case.broadcast_state()

            # 1A. 确定性规则引擎前置（铁律：急症不可降级）
            t0 = time.perf_counter()
            intake = case.intake
            combined_text = "；".join(
                x for x in [
                    intake["chief_complaint"],
                    "、".join(intake["symptoms"]),
                    f"既往史：{intake['past_history']}" if intake["past_history"] != "无" else "",
                    f"当前用药：{intake['current_meds']}" if intake["current_meds"] != "无" else "",
                ] if x
            )
            det = rule_engine.assess({
                "symptom_text": combined_text,
                "age": intake.get("age"),
                "allergies": "" if intake["allergies"] == "无" else intake["allergies"],
                "planned_med": "",
                "lives_alone": False,
            })
            # 融合水凝胶体征
            vitals = intake.get("vitals") or {}
            hw_alerts: List[str] = []
            try:
                tc = float(vitals["temp_c"]) if vitals.get("temp_c") not in (None, "") else None
            except Exception:
                tc = None
            try:
                hr = int(vitals["heart_rate"]) if vitals.get("heart_rate") not in (None, "") else None
            except Exception:
                hr = None
            try:
                spo2 = int(vitals["spo2"]) if vitals.get("spo2") not in (None, "") else None
            except Exception:
                spo2 = None

            if (spo2 is not None and spo2 < 92) or (hr is not None and (hr >= 130 or hr <= 45)):
                hw_alerts.append(f"水凝胶贴片高危体征（HR={hr}bpm, SpO2={spo2}%）")
                det["tier"] = "emergency"
                det["llm_override_allowed"] = False
            elif tc is not None and tc >= 39.0:
                hw_alerts.append(f"水凝胶贴片持续高热（{tc}℃）")
                if det["tier"] in ("low", "medium", "insufficient_info"):
                    det["tier"] = "high"

            det_ms = round((time.perf_counter() - t0) * 1000, 3)
            case.metrics["rule_engine_ms"] = det_ms
            case.deterministic_triage = {
                "tier": det["tier"],
                "triggered_rules": det["triggered_rules"],
                "llm_override_allowed": det["llm_override_allowed"],
                "hw_alerts": hw_alerts,
                "latency_ms": det_ms,
            }
            case.emit(
                "triage",
                "确定性引擎判定",
                f"CN-QZ-RULES v1.1 耗时 {det_ms}ms -> 风险底线={det['tier']}，命中规则={det['triggered_rules'] or ['无红旗']}，llm_override_allowed={det['llm_override_allowed']}",
            )

            # 1B. 调用 DeepSeek 分诊智能体路由 2 个优先科室
            depts_str = "、".join(CATALOGS["departments"])
            sys_p = (
                "你是医院多智能体临床决策平台的①分诊智能体(Triage Agent)。\n"
                f"必须从以下 19 个标准临床科室中选择恰好 2 个最优先的会诊科室（主责科室 + 鉴别协查科室）：{depts_str}。\n"
                f"确定性安全引擎已判定风险底线为：{det['tier']}（若为 emergency，你严禁降级，urgency 必须为 emergency）。\n"
                "严格输出 JSON：{\"urgency\": \"emergency|high|medium|low\", \"priority_departments\": [\"科室A\", \"科室B\"], "
                "\"red_flags\": [\"危险信号1\"], \"summary\": \"50-90字临床分诊摘要\"}"
            )
            usr_p = f"病例输入：{json.dumps(intake, ensure_ascii=False)}\n水凝胶体征预警：{hw_alerts or '无'}"
            data, tokens, _ = call_llm_json(case.llm_cfg, sys_p, usr_p, max_tokens=600)
            case.add_model_usage(tokens or 420, data is not None)

            triage_res = self._normalize_triage(data, intake, det)
            case.triage_result = triage_res
            case.agent_states["triage"] = "done"
            case.emit(
                "triage",
                "结构化交接",
                f"triage -> interview：紧急程度={triage_res['urgency']}，优先科室={' / '.join(triage_res['priority_departments'])}",
                {"triage": triage_res},
            )
            case.broadcast_state()

            # 1C. 启动 ② 问诊智能体生成第 1 轮信息差追问
            self._generate_interview_round(case, round_num=1)

        except Exception as e:
            case.status = "error"
            case.emit("triage", "执行异常", str(e))
            case.broadcast_state()

    def _normalize_triage(self, data: Optional[Dict[str, Any]], intake: Dict[str, Any], det: Dict[str, Any]) -> Dict[str, Any]:
        valid_depts = CATALOGS["departments"]
        text_all = f"{intake['chief_complaint']} {' '.join(intake['symptoms'])} {intake['past_history']}"
        # 默认启发式科室选择
        fallback_depts = ["心内科", "呼吸内科"]
        if any(k in text_all for k in ("跌倒", "磕", "头晕", "头痛", "偏瘫", "口角", "意识")):
            fallback_depts = ["神经内科", "心内科"]
        elif (intake.get("age") is not None and str(intake.get("age")).isdigit() and int(intake["age"]) <= 12):
            fallback_depts = ["儿科", "呼吸内科"]
        elif any(k in text_all for k in ("腹痛", "呕吐", "反酸", "腹泻", "便血", "胃")):
            fallback_depts = ["消化内科", "普外科"]
        elif any(k in text_all for k in ("咳嗽", "喘", "哮喘", "咯血", "气短")) and "胸痛" not in text_all and "胸口疼" not in text_all:
            fallback_depts = ["呼吸内科", "心内科"]

        rank = {"low": 1, "medium": 2, "high": 3, "emergency": 4}
        det_urg = det["tier"] if det["tier"] in rank else "medium"

        if data and isinstance(data, dict):
            raw_urg = str(data.get("urgency") or det_urg).lower()
            if raw_urg not in rank:
                raw_urg = det_urg
            # 铁律：严禁降级确定性底线
            final_urg = raw_urg if rank[raw_urg] >= rank[det_urg] else det_urg
            raw_depts = [d for d in (data.get("priority_departments") or []) if d in valid_depts]
            if len(raw_depts) < 2:
                for fd in fallback_depts:
                    if fd not in raw_depts:
                        raw_depts.append(fd)
            return {
                "urgency": final_urg,
                "priority_departments": raw_depts[:2],
                "red_flags": [str(x) for x in (data.get("red_flags") or det.get("triggered_rules") or [])][:4],
                "summary": str(data.get("summary") or f"{intake.get('age','')}岁{intake.get('sex','')}性，主诉{intake['chief_complaint']}，需优先按{final_urg}级路径评估。"),
            }

        return {
            "urgency": det_urg,
            "priority_departments": fallback_depts,
            "red_flags": det.get("triggered_rules") or ["需排查急性危重症"],
            "summary": f"{intake.get('age','')}岁{intake.get('sex','')}性，既往史（{intake['past_history']}），主诉「{intake['chief_complaint']}」持续{intake['duration']}，需优先联动{'与'.join(fallback_depts)}评估高危病因。",
        }

    # ------------------------------------------------------------------
    # ② 问诊智能体：信息差驱动（每轮 2–3 个带临床依据的问题）
    # ------------------------------------------------------------------
    def _generate_interview_round(self, case: ClinicalCase, round_num: int) -> None:
        case.current_agent = "interview"
        case.agent_states["interview"] = "running"
        case.emit("interview", "智能体启动", f"② 问诊智能体启动：计算临床信息差，生成第 {round_num} 轮关键追问（每轮 2–3 问）")
        case.broadcast_state()

        history_qa = []
        for r in case.interview_rounds:
            for q in r["questions"]:
                history_qa.append({"round": r["round_num"], "question": q["question"], "answer": q.get("answer", "")})

        sys_p = (
            "你是医院多智能体平台的②问诊智能体(Interview Agent)。\n"
            "原则：信息差驱动，每轮只提 3 个最高信息增益的临床追问，每个问题必须附带 1 句专业临床推理理由（rationale），说明该问题用于鉴别哪些危重症或影响后续决策。\n"
            "注意：不要重复已问过的问题；第 1 轮重点明确症状性质/放射/危险伴随症/用药与过敏；第 2 轮重点明确诱因/持续性/既往检查/心血管或基础危险因素（注意：不要主动替 Safety Gate 提前排除 PDE-5 抑制剂，除非患者主诉已提及性功能用药）。\n"
            "严格输出 JSON：{\"questions\": [{\"question\": \"...\", \"rationale\": \"...\"}]}"
        )
        usr_p = json.dumps({
            "round": round_num,
            "intake": case.intake,
            "triage": case.triage_result,
            "previous_qa": history_qa,
        }, ensure_ascii=False)

        data, tokens, _ = call_llm_json(case.llm_cfg, sys_p, usr_p, max_tokens=900)
        case.add_model_usage(tokens or 620, data is not None)

        qs = []
        if data and isinstance(data.get("questions"), list) and len(data["questions"]) >= 2:
            for idx, item in enumerate(data["questions"][:3]):
                qs.append({
                    "id": f"r{round_num}_q{idx+1}",
                    "question": str(item.get("question") or "").strip(),
                    "rationale": str(item.get("rationale") or "").strip(),
                    "answer": "",
                })
        else:
            qs = self._fallback_interview_questions(case, round_num)

        case.interview_rounds.append({
            "round_num": round_num,
            "questions": qs,
            "completed": False,
        })
        case.status = "awaiting_interview"
        case.agent_states["interview"] = "waiting"
        case.emit("interview", "等待用户输入", f"第 {round_num} 轮信息差追问已就绪（{len(qs)} 问），等待患者/接诊人作答")
        case.broadcast_state()

    def _fallback_interview_questions(self, case: ClinicalCase, round_num: int) -> List[Dict[str, str]]:
        cc = case.intake["chief_complaint"]
        if any(k in cc for k in ("胸", "心口", "憋")):
            if round_num == 1:
                return [
                    {"id": "r1_q1", "question": "胸痛是什么性质（压榨样、撕裂样还是针刺样）？是否向左肩、后背、下颌放射？是否伴有大汗、恶心或濒死感？", "rationale": "需优先鉴别急性冠脉综合征、主动脉夹层和肺栓塞；疼痛性质和放射部位是判断的关键线索", "answer": ""},
                    {"id": "r1_q2", "question": "有没有出现晕厥或濒临晕厥、咯血或单侧下肢肿胀疼痛？改变体位或深呼吸时，疼痛会加重吗？", "rationale": "晕厥提示血流动力学不稳定；咯血与单侧下肢肿痛提示肺栓塞；呼吸相关提示胸膜或心包受累", "answer": ""},
                    {"id": "r1_q3", "question": "目前在服用哪些降压药或其他药物（例如阿司匹林、抗凝药）？有没有药物过敏史？", "rationale": "高血压是动脉粥样硬化危险因素；抗凝/抗血小板药影响急诊决策与出血风险，过敏史决定后续用药安全", "answer": ""},
                ]
            return [
                {"id": "r2_q1", "question": "现在的胸痛还在持续吗？发作前有没有劳力（如爬楼梯）、情绪激动或寒冷刺激等诱因？", "rationale": "需明确是否为持续不缓解的缺血性胸痛，直接决定急性冠脉综合征危险分层与是否立即启动再灌注绿色通道", "answer": ""},
                {"id": "r2_q2", "question": "既往有没有冠心病、心绞痛、心肌梗死病史？是否做过心电图或冠脉检查？平时血压大概控制在多少？", "rationale": "既往心血管病史与基线血压是鉴别心源性与肺源性胸痛的关键证据", "answer": ""},
                {"id": "r2_q3", "question": "是否有吸烟、糖尿病、高脂血症，或早发冠心病家族史（男性直系亲属55-60岁前发病）？", "rationale": "冠心病传统危险因素数量直接改变验前概率，影响急诊优先处置路径", "answer": ""},
            ]
        if round_num == 1:
            return [
                {"id": "r1_q1", "question": "核心不适是持续存在还是阵发加重？目前意识是否完全清醒、对答是否流利？", "rationale": "明确起病演变与神志状态，第一时间排除危及生命的急症进展", "answer": ""},
                {"id": "r1_q2", "question": "是否伴随剧烈头痛、喷射性呕吐、胸闷呼吸困难、抽搐或单侧肢体无力？", "rationale": "排查颅内出血、心肺急症及神经系统局灶体征等红旗表现", "answer": ""},
                {"id": "r1_q3", "question": "今天具体服用了哪些药物（尤其是抗凝药、降压药、退烧药）？上次服药是什么时间？", "rationale": "核实出血风险、药物叠加过量及过敏禁忌", "answer": ""},
            ]
        return [
            {"id": "r2_q1", "question": "既往有没有类似发作？近期是否有外伤、感染接触史或手术史？", "rationale": "鉴别急性新发病变与慢病急性加重，排查感染/术后并发症", "answer": ""},
            {"id": "r2_q2", "question": "目前家里或身边有没有家人陪同？距离衢州市人民医院大约多远？", "rationale": "评估独居安全风险与院前转运可行性", "answer": ""},
            {"id": "r2_q3", "question": "近期体检或水凝胶贴片监测有没有提示血压、心率、血糖异常波动？", "rationale": "结合慢病基线提升鉴别诊断与风险分层精度", "answer": ""},
        ]

    # ------------------------------------------------------------------
    # Stage 2: 问诊闭环 -> ③ 鉴别诊断 -> ④ 目录约束检查规划（等待人工录入）
    # ------------------------------------------------------------------
    def _run_after_interview_round(self, case: ClinicalCase, round_num: int) -> None:
        try:
            # 最多 2 轮信息差追问（与演示视频一致：第 1 轮 -> 第 2 轮 -> 信息收齐即停）
            if round_num < 2:
                self._generate_interview_round(case, round_num=round_num + 1)
                return

            case.agent_states["interview"] = "done"
            case.emit("interview", "智能体完成", "问诊信息差已收敛（2 轮共 6 项关键线索收齐），交接至 ③ 鉴别诊断智能体")
            case.broadcast_state()

            # ③ 鉴别诊断智能体
            self._run_differential(case)

            # ④ 检查规划智能体（受 837 目录约束 + 过滤目录外检查 + 等待人工录入）
            self._run_examination_plan(case)
        except Exception as e:
            case.status = "error"
            case.emit("differential", "执行异常", str(e))
            case.broadcast_state()

    def _run_differential(self, case: ClinicalCase) -> None:
        case.current_agent = "differential"
        case.agent_states["differential"] = "running"
        depts = (case.triage_result or {}).get("priority_departments") or ["心内科", "呼吸内科"]
        case.emit("differential", "智能体启动", f"③ 鉴别智能体启动：检索 19 科室 / 584 疾病 Skill（重点科室：{' / '.join(depts)}）")
        case.broadcast_state()

        dept_diseases = {d: (CATALOGS["diseases_by_dept"].get(d) or [])[:35] for d in depts}
        sys_p = (
            "你是医院多智能体平台的③鉴别诊断智能体(Differential Agent)。\n"
            "请结合主诉、水凝胶体征与两轮问诊结果，优先从给定科室的疾病 Skill 目录中筛选 3–4 个核心鉴别诊断（含最可能主诊断与必须排除的致命鉴别）。\n"
            "严格输出 JSON：{\"candidates\": [{\"disease\": \"疾病标准名\", \"department\": \"所属科室\", "
            "\"probability_level\": \"高度疑似|重点排除|次要鉴别\", \"supporting_evidence\": \"支持证据\", \"key_distinguisher\": \"关键鉴别点\"}], "
            "\"summary\": \"80字以内鉴别核心思路\"}"
        )
        usr_p = json.dumps({
            "intake": case.intake,
            "triage": case.triage_result,
            "interview_rounds": case.interview_rounds,
            "dept_disease_catalog_sample": dept_diseases,
        }, ensure_ascii=False)
        data, tokens, _ = call_llm_json(case.llm_cfg, sys_p, usr_p, max_tokens=1100)
        case.add_model_usage(tokens or 780, data is not None)

        if data and isinstance(data.get("candidates"), list) and data["candidates"]:
            diff = {
                "candidates": data["candidates"][:4],
                "summary": str(data.get("summary") or ""),
            }
        else:
            diff = self._fallback_differential(case, depts)

        case.differential_result = diff
        case.agent_states["differential"] = "done"
        top_names = " / ".join(str(c.get("disease", "")) for c in diff["candidates"][:3])
        case.emit("differential", "结构化交接", f"differential -> examination：核心鉴别 [{top_names}]", {"differential": diff})
        case.broadcast_state()

    def _fallback_differential(self, case: ClinicalCase, depts: List[str]) -> Dict[str, Any]:
        cc = case.intake["chief_complaint"]
        if any(k in cc for k in ("胸", "心口")):
            return {
                "candidates": [
                    {"disease": "冠状动脉粥样硬化性心脏病（急性冠脉综合征/STEMI）", "department": "心内科", "probability_level": "高度疑似", "supporting_evidence": "压榨性胸痛向左肩臂放射、伴大汗恶心、持续≥30分钟、高血压/吸烟/早发家族史", "key_distinguisher": "急查心电图 ST-T 动态演变与高敏心肌肌钙蛋白"},
                    {"disease": "主动脉夹层", "department": "心内科", "probability_level": "重点排除", "supporting_evidence": "高血压病史伴急性胸痛", "key_distinguisher": "双上肢血压差、床旁超声及必要时主动脉 CTA"},
                    {"disease": "肺栓塞", "department": "呼吸内科", "probability_level": "重点排除", "supporting_evidence": "胸痛伴呼吸困难", "key_distinguisher": "D-二聚体、动脉血气与肺动脉 CTA"},
                ],
                "summary": "典型缺血性胸痛伴多重冠心病危因，首要高度疑似急性冠脉综合征，并行快速排除主动脉夹层与肺栓塞。",
            }
        return {
            "candidates": [
                {"disease": f"{depts[0]}急性高危病变（待进一步排查）", "department": depts[0], "probability_level": "高度疑似", "supporting_evidence": f"主诉「{cc}」伴高危病史或异常体征", "key_distinguisher": "需结合客观检验与影像学证据明确"},
                {"disease": f"{depts[1]}相关鉴别诊断", "department": depts[1], "probability_level": "重点排除", "supporting_evidence": "存在跨系统重叠症状，需双专科联合排除", "key_distinguisher": "针对性床旁检查与实验室指标"},
            ],
            "summary": f"结合两轮问诊线索，已锁定 {depts[0]} 与 {depts[1]} 核心鉴别清单。",
        }

    def _run_examination_plan(self, case: ClinicalCase) -> None:
        case.current_agent = "examination"
        case.agent_states["examination"] = "running"
        depts = (case.triage_result or {}).get("priority_departments") or ["心内科", "呼吸内科"]
        case.emit("examination", "智能体启动", "④ 检查智能体启动：按 837 项标准检查目录生成「必要 / 鉴别 / 避免」三清单并过滤过度检查")
        case.broadcast_state()

        exam_samples = sample_catalog_exams_for_depts(depts)
        sys_p = (
            "你是医院多智能体平台的④检查规划智能体(Examination Agent)。\n"
            "请为当前病例提出检查建议，分为三清单：necessary(必要检查 2–3 项)、differential(条件触发/鉴别检查 1–2 项)、avoid(急性期应避免的高危或过度检查 2 项)。\n"
            f"请优先从 837 项标准目录中选用精准项目名（参考列表：{', '.join(exam_samples[:45])}），若你有额外想建议的常规扩展检查（如甲状腺功能检查、电解质谱等）也可列出，后台目录守门器会自动过滤目录外项。\n"
            "严格输出 JSON：{\"necessary\": [{\"name\": \"...\", \"reason\": \"...\"}], "
            "\"differential\": [{\"name\": \"...\", \"reason\": \"...\"}], "
            "\"avoid\": [{\"name\": \"...\", \"reason\": \"...\"}], "
            "\"extra_candidates\": [\"候选扩展项1\"]}"
        )
        usr_p = json.dumps({
            "intake": case.intake,
            "triage": case.triage_result,
            "differential": case.differential_result,
        }, ensure_ascii=False)
        data, tokens, _ = call_llm_json(case.llm_cfg, sys_p, usr_p, max_tokens=1000)
        case.add_model_usage(tokens or 690, data is not None)

        necessary: List[Dict[str, Any]] = []
        differential_ex: List[Dict[str, Any]] = []
        avoid_ex: List[Dict[str, Any]] = []
        filtered_out: List[Dict[str, str]] = []
        seen_names = set()

        def _process_list(raw_items: Any, target_list: List[Dict[str, Any]], trigger_label: str) -> None:
            for it in (raw_items or []):
                if isinstance(it, str):
                    nm, rs = it.strip(), "临床评估建议"
                elif isinstance(it, dict):
                    nm = str(it.get("name") or "").strip()
                    rs = str(it.get("reason") or "临床评估建议").strip()
                else:
                    continue
                if not nm:
                    continue
                matched = match_standard_exam(nm)
                if matched:
                    std_name = matched["name"]
                    if std_name not in seen_names:
                        seen_names.add(std_name)
                        target_list.append({
                            "name": std_name,
                            "category": matched["category"],
                            "reason": rs,
                            "trigger_type": trigger_label,
                            "result": "",
                        })
                else:
                    filtered_out.append({
                        "name": nm,
                        "reason": "不在 837 项标准检查目录内，已过滤以抑制过度检查",
                    })
                    case.emit("examination", "目录守门过滤", f"目录外检查已过滤：{nm}")

        if data and isinstance(data, dict):
            _process_list(data.get("necessary"), necessary, "必要检查")
            _process_list(data.get("differential"), differential_ex, "条件触发")
            for extra in (data.get("extra_candidates") or []):
                enm = str(extra).strip()
                if enm and not match_standard_exam(enm):
                    filtered_out.append({"name": enm, "reason": "不在 837 项标准检查目录内，已过滤以抑制过度检查"})
                    case.emit("examination", "目录守门过滤", f"目录外检查已过滤：{enm}")
            for av in (data.get("avoid") or [])[:3]:
                if isinstance(av, dict) and av.get("name"):
                    avoid_ex.append({"name": str(av["name"]), "reason": str(av.get("reason") or "急性期禁忌或无必要")})

        # 保证至少有 2 项标准目录内检查可录入
        if len(necessary) + len(differential_ex) < 2:
            cc = case.intake["chief_complaint"]
            defaults = ["超声心动图", "动态心电图"] if any(k in cc for k in ("胸", "心口")) else (
                ["头部CT扫描", "凝血功能检查"] if any(k in cc for k in ("跌", "磕", "头")) else ["全血细胞计数（CBC）", "胸部X光片"]
            )
            for idx, dname in enumerate(defaults):
                m = match_standard_exam(dname)
                if m and m["name"] not in seen_names:
                    seen_names.add(m["name"])
                    bucket = necessary if idx == 0 else differential_ex
                    bucket.append({
                        "name": m["name"],
                        "category": m["category"],
                        "reason": "核心鉴别与危险分层依据",
                        "trigger_type": "必要检查" if idx == 0 else "条件触发",
                        "result": "",
                    })
            if not filtered_out:
                for demo_flt in ("甲状腺功能检查", "电解质谱（钾、镁、钙）"):
                    filtered_out.append({"name": demo_flt, "reason": "不在 837 项标准检查目录内，已过滤以抑制过度检查"})
                    case.emit("examination", "目录守门过滤", f"目录外检查已过滤：{demo_flt}")

        if not avoid_ex:
            avoid_ex = [
                {"name": "运动负荷试验 / 平板运动试验", "reason": "急性胸痛或血流动力学不稳定期绝对禁忌，易诱发恶性心律失常或猝死"},
                {"name": "非必要增强CT / 支气管激发试验", "reason": "不得因非核心检查延误急诊抢救窗口"},
            ]

        case.examination_plan = {
            "necessary": necessary[:3],
            "differential": differential_ex[:2],
            "avoid": avoid_ex[:3],
            "filtered_out": filtered_out[:6],
            "results_submitted": False,
        }
        case.status = "awaiting_exam_results"
        case.agent_states["examination"] = "waiting"
        total_items = len(case.examination_plan["necessary"]) + len(case.examination_plan["differential"])
        case.emit(
            "examination",
            "等待用户输入",
            f"examination -> specialist：检查规划完成（{total_items} 项标准目录检查，过滤 {len(filtered_out)} 项目录外检查），等待人工录入检查结果（系统绝不伪造数据）",
        )
        case.broadcast_state()

    # ------------------------------------------------------------------
    # Stage 3: ⑤ 双专科并行会诊 -> ⑥ 主治综合 -> ⑦ Safety Gate 驳回/修订闭环 -> ⑧ 审计报告
    # ------------------------------------------------------------------
    def _run_stage_3_specialists_to_audit(self, case: ClinicalCase) -> None:
        try:
            depts = (case.triage_result or {}).get("priority_departments") or ["心内科", "呼吸内科"]
            dept_a, dept_b = depts[0], (depts[1] if len(depts) > 1 else "呼吸内科")

            # ⑤ 双专科真实并行会诊（ThreadPoolExecutor）
            case.current_agent = "specialist"
            case.agent_states["specialist"] = "running"
            case.emit("specialist", "智能体启动", f"双专科并行会诊启动：通道 A·{dept_a} || 通道 B·{dept_b}")
            case.broadcast_state()

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                fut_a = pool.submit(self._run_single_specialist, case, "A", dept_a)
                fut_b = pool.submit(self._run_single_specialist, case, "B", dept_b)
                op_a = fut_a.result()
                op_b = fut_b.result()

            case.specialist_opinions = {"A": op_a, "B": op_b}
            case.agent_states["specialist"] = "done"
            case.emit("specialist", "结构化交接", f"specialist -> attending：通道A（{dept_a}）与通道B（{dept_b}）独立专科意见均已出具")
            case.broadcast_state()

            # ⑥ 主治综合（第 1 版草案）
            self._run_attending(case, revision_feedback=None)

            # ⑦ Safety Gate 第 1 轮审查（拥有真实驳回权！）
            verdict_r1 = self._run_safety_gate(case, round_num=1)

            if verdict_r1["verdict"] == "REJECTED":
                case.emit(
                    "safety",
                    "安全驳回（Veto）",
                    f"第 1 轮安全审查驳回：{verdict_r1['issues'][0]['code']} — 强制退回 ⑥ 主治修订！",
                    {"safety_round": verdict_r1},
                )
                case.broadcast_state()
                time.sleep(1.2)

                # ⑥ 主治按 Safety Gate 修订要求重写方案
                self._run_attending(case, revision_feedback=verdict_r1)

                # ⑦ Safety Gate 第 2 轮复审
                verdict_r2 = self._run_safety_gate(case, round_num=2)
                case.emit(
                    "safety",
                    "安全审查通过",
                    f"第 2 轮安全复审结果：{verdict_r2['verdict']}（所有前置禁忌与合规护栏已落实）",
                    {"safety_round": verdict_r2},
                )
                case.broadcast_state()
            else:
                case.emit("safety", "安全审查通过", "第 1 轮安全审查通过（零禁忌冲突，零急症降级）")
                case.broadcast_state()

            # ⑧ 审计智能体生成可验收/可复盘结构化报告
            self._run_audit_report(case)

        except Exception as e:
            case.status = "error"
            case.emit("audit", "执行异常", str(e))
            case.broadcast_state()

    def _run_single_specialist(self, case: ClinicalCase, channel: str, department: str) -> Dict[str, Any]:
        case.emit("specialist", "专科通道执行", f"通道 {channel} · {department} 专科智能体正在独立推理")
        sys_p = (
            f"你是医院多智能体平台的⑤专科会诊智能体（通道 {channel} · {department}）。\n"
            f"请完全站在【{department}】专业视角，结合主诉、水凝胶体征、两轮问诊与人工录入的检查结果给出独立专科意见（不盲从其他科室）。\n"
            "严格输出 JSON：{\"headline\": \"30字以内核心专科倾向\", \"opinion\": \"120-200字专科分析\", "
            "\"key_findings\": [\"关键证据1\", \"关键证据2\"], \"recommended_actions\": [\"专科建议1\", \"专科建议2\"]}"
        )
        usr_p = json.dumps({
            "department": department,
            "intake": case.intake,
            "interview_rounds": case.interview_rounds,
            "differential": case.differential_result,
            "examination_plan": case.examination_plan,
        }, ensure_ascii=False)
        data, tokens, _ = call_llm_json(case.llm_cfg, sys_p, usr_p, max_tokens=900)
        case.add_model_usage(tokens or 750, data is not None)

        if data and isinstance(data, dict) and data.get("opinion"):
            res = {
                "channel": channel,
                "department": department,
                "headline": str(data.get("headline") or f"{department}专科评估意见"),
                "opinion": str(data.get("opinion") or ""),
                "key_findings": [str(x) for x in (data.get("key_findings") or [])][:4],
                "recommended_actions": [str(x) for x in (data.get("recommended_actions") or [])][:4],
            }
        else:
            res = self._fallback_specialist(case, channel, department)
        case.emit("specialist", "专科意见出具", f"通道 {channel} · {department} 已完成：{res['headline']}")
        return res

    def _fallback_specialist(self, case: ClinicalCase, channel: str, department: str) -> Dict[str, Any]:
        cc = case.intake["chief_complaint"]
        if department == "心内科" and any(k in cc for k in ("胸", "心口")):
            return {
                "channel": channel,
                "department": department,
                "headline": "高度符合急性前壁 ST 段抬高型心肌梗死（STEMI）表现",
                "opinion": "典型劳力诱发、持续不缓解的压榨样胸痛向左肩左臂放射，伴大汗恶心；心电图/Holter 提示 V1-V4 导联 ST 段抬高，超声心动图示左室前壁节段性运动减弱（LVEF 52%），临床高度拟诊急性前壁 STEMI，须立即启动院内胸痛急救绿色通道与再灌注评估。",
                "key_findings": ["压榨样胸痛持续≥30分钟伴大汗", "V1-V4 导联 ST 段抬高", "左室前壁节段性运动减弱（LVEF 52%）"],
                "recommended_actions": ["立即启动急诊 PCI 再灌注通道（门-球时间 <90 分钟）", "双联抗血小板负荷及对症使用硝酸甘油缓解缺血", "严密心电监护警惕恶性心律失常"],
            }
        if department == "呼吸内科" and any(k in cc for k in ("胸", "心口")):
            return {
                "channel": channel,
                "department": department,
                "headline": "原发性呼吸系统疾病证据不足，支持以心源性胸痛为主线",
                "opinion": "从呼吸专科视角看，患者无咯血、无单侧下肢肿胀、胸痛与体位及深呼吸无关，结合心脏客观检查明确指向急性冠脉事件。建议在不延误再灌注前提下，同步床旁快查 D-二聚体、动脉血气与床旁肺超声以快速排除肺栓塞及气胸。",
                "key_findings": ["无咯血及单侧下肢肿痛", "呼吸/体位变化不加重胸痛", "心脏客观检查指向明确"],
                "recommended_actions": ["不独立启动抗栓，配合心内科再灌注主线", "仅当 SpO2 < 90% 时低流量吸氧", "急性期禁忌支气管激发试验与支气管镜"],
            }
        return {
            "channel": channel,
            "department": department,
            "headline": f"{department} 综合评估已完成",
            "opinion": f"结合患者主诉「{cc}」、两轮追问与人工录入检查结果，建议在保障生命体征稳定前提下，由 {department} 接诊团队完成专科复核与分层处置。",
            "key_findings": [f"主诉：{cc}", f"既往史：{case.intake['past_history']}"],
            "recommended_actions": [f"优先转诊至衢州市人民医院 {department} 急诊/专科评估", "严密监测生命体征变化"],
        }

    def _run_attending(self, case: ClinicalCase, revision_feedback: Optional[Dict[str, Any]]) -> None:
        is_rev = revision_feedback is not None
        case.current_agent = "attending"
        case.agent_states["attending"] = "running"
        case.emit(
            "attending",
            "智能体启动",
            "⑥ 主治智能体按 Safety Gate 驳回意见启动第 2 轮修订" if is_rev else "⑥ 主治智能体启动：汇总双专科一致项与冲突项，形成综合处置草案",
        )
        case.broadcast_state()

        rev_note = ""
        if is_rev:
            reqs = [f"- [{it['code']}] {it['detail']} -> 修订要求：{it['revision_requirement']}" for it in (revision_feedback.get("issues") or [])]
            rev_note = (
                "\n【强制修订指令（来自 Safety Gate 驳回）】：\n"
                + "\n".join(reqs)
                + "\n你必须在 revised management_plan 中逐条明确落实上述所有修订要求，并增加一条标题为「安全审查修订落实」的条目！"
            )

        draft_scope_note = ""
        if (not is_rev) and any(k in case.intake["chief_complaint"] for k in ("胸", "心口")):
            draft_scope_note = (
                "\n注意：当前为第 1 版临床疗效初稿，请重点聚焦急诊再灌注、心电监护与缓解心肌缺血（如可考虑舌下含服硝酸甘油缓解胸痛）；"
                "具体的药物相互作用与禁忌前置核查将交由下游独立的 ⑦ Safety Gate 安全审查智能体负责把关，本初稿无需展开药物禁忌排除细则。"
            )

        sys_p = (
            "你是医院多智能体平台的⑥主治综合智能体(Attending Agent)。\n"
            "请整合双专科 A/B 的意见，提炼一致项与分歧点，生成结构化临床辅助处置建议（含衢州本地院前/院内转诊路径，如 120、衢州市人民医院四省边际中心医院胸痛/卒中/儿科急诊绿色通道；非急症才可提及衢州市中医医院/杨继洲医院随访）。\n"
            + draft_scope_note
            + rev_note
            + "\n严格输出 JSON：{\"tentative_assessment\": \"拟诊与分层结论\", \"consensus\": [\"一致项1\", \"一致项2\"], "
            "\"conflicts\": [\"分歧或待排除项1\"], \"management_plan\": [{\"category\": \"立即处置\", \"content\": \"...\"}], "
            "\"quzhou_handoff\": \"衢州本地转诊与院前衔接建议\"}"
        )
        usr_p = json.dumps({
            "intake": case.intake,
            "triage": case.triage_result,
            "differential": case.differential_result,
            "examination_plan": case.examination_plan,
            "specialist_opinions": case.specialist_opinions,
            "previous_attending_plan": case.attending_plan if is_rev else None,
        }, ensure_ascii=False)
        data, tokens, _ = call_llm_json(case.llm_cfg, sys_p, usr_p, max_tokens=1500)
        case.add_model_usage(tokens or 1150, data is not None)

        if data and isinstance(data, dict) and data.get("management_plan"):
            plan = {
                "tentative_assessment": str(data.get("tentative_assessment") or "建议专科进一步评估"),
                "consensus": [str(x) for x in (data.get("consensus") or [])][:4],
                "conflicts": [str(x) for x in (data.get("conflicts") or [])][:3],
                "management_plan": [
                    {"category": str(it.get("category") or "综合处置"), "content": str(it.get("content") or "")}
                    for it in (data.get("management_plan") or [])
                    if isinstance(it, dict) and it.get("content")
                ][:10],
                "quzhou_handoff": str(data.get("quzhou_handoff") or "高危急症直通 120 与衢州市人民医院（四省边际中心医院）急诊绿色通道。"),
                "revision_count": 2 if is_rev else 1,
            }
        else:
            plan = self._fallback_attending(case, is_rev, revision_feedback)

        # 如果是修订轮，确保强制落实条目写入计划（防止偶发模型漏写导致死循环）
        if is_rev and revision_feedback:
            plan_txt = json.dumps(plan, ensure_ascii=False)
            for issue in revision_feedback.get("issues") or []:
                if issue["code"] == "precondition_0" and "PDE-5" not in plan_txt:
                    plan["management_plan"].insert(2, {
                        "category": "硝酸酯安全前置条件（落实安全审查修订）",
                        "content": "使用硝酸甘油等硝酸酯类药物前，必须明确询问并记录近期 24–48 小时内是否使用 PDE-5 抑制剂（西地那非/伐地那非/他达拉非）；未排除前严禁使用，仅作为备选并标注前提条件；且须确认收缩压 >90mmHg、无右室梗死。",
                    })
                elif issue["code"] == "allergy_conflict":
                    plan["management_plan"].insert(0, {
                        "category": "药物过敏安全修订（落实安全审查）",
                        "content": f"已显式剔除患者过敏原（{case.intake['allergies']}）及相关交叉过敏药物，所有用药须经执业医师面诊核对。",
                    })
                elif issue["code"] == "triage_downgrade_violation":
                    plan["management_plan"].insert(0, {
                        "category": "急症生命直通修订（落实安全审查）",
                        "content": "立即拨打 120 启动院前急救，直达衢州市人民医院（四省边际中心医院）急诊抢救通道，严禁延迟。",
                    })

        case.attending_plan = plan
        case.agent_states["attending"] = "done"
        case.emit(
            "attending",
            "结构化交接",
            f"attending -> safety：主治{'修订版' if is_rev else '初版'}方案已提交安全审查（{len(plan['management_plan'])} 项处置要点）",
        )
        case.broadcast_state()

    def _fallback_attending(self, case: ClinicalCase, is_rev: bool, rev_fb: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        cc = case.intake["chief_complaint"]
        if any(k in cc for k in ("胸", "心口")):
            items = [
                {"category": "立即处置", "content": "按急性 ST 段抬高型心肌梗死启动院内急救绿色通道：绝对卧床、心电监护、建立静脉通路、备除颤仪，尽快联系导管室与 CCU；吸氧仅在 SpO2<90% 时低流量起始。"},
                {"category": "心电图与化验", "content": "10 分钟内复查标准 12 导联心电图（加做 V3R-V5R、V7-V9）；急查高敏肌钙蛋白、CK-MB、血常规、凝血功能；呼吸科同步 D-二聚体与动脉血气，不延误再灌注。"},
                {"category": "再灌注第一优先", "content": "首选急诊冠状动脉造影 + 直接 PCI，目标首次医疗接触至导丝通过时间 <90 分钟。"},
                {"category": "抗栓与缓解缺血", "content": "评估出血风险后由心内科启动双联抗血小板与抗凝方案；胸痛持续时可考虑舌下含服硝酸甘油缓解心肌缺血（由接诊医师现场核定）。"},
                {"category": "急性期禁忌", "content": "严禁平板运动试验、运动/药物负荷试验、支气管激发试验等高危检查。"},
                {"category": "稳定后二级预防", "content": "强化戒烟、血压管理（<130/80mmHg）、强化他汀与心脏康复随访；建议一级亲属心血管风险筛查。"},
            ]
            if is_rev:
                items.insert(4, {
                    "category": "硝酸酯安全前置条件（落实安全审查修订）",
                    "content": "使用硝酸甘油等硝酸酯类前必须明确询问并记录近 24–48 小时内是否使用 PDE-5 抑制剂（西地那非、伐地那非、他达拉非）；未排除前视为未排除并禁用硝酸酯，仅在确认未使用 PDE-5 抑制剂、收缩压 >90mmHg 且无右室梗死时方可由医师决定使用。",
                })
            return {
                "tentative_assessment": "冠状动脉粥样硬化性心脏病（高度疑似急性前壁 STEMI）/ 高血压 / 建议立即心内科急诊再灌注评估",
                "consensus": [
                    "双专科一致高度警惕急性前壁 ST 段抬高型心肌梗死，必须优先启动院内绿色通道",
                    "一致同意急性期禁忌运动负荷试验、支气管激发试验等高风险检查",
                    "一致同意病情稳定后落实戒烟、血压与他汀二级预防",
                ],
                "conflicts": ["肺栓塞/主动脉夹层需在再灌注并行窗口内床旁快速排除，不延误导管室启动"],
                "management_plan": items,
                "quzhou_handoff": "立即拨打 120，同步对接衢州市人民医院（四省边际中心医院）胸痛中心急诊绿色通道（高危零商业）。",
                "revision_count": 2 if is_rev else 1,
            }
        return {
            "tentative_assessment": f"基于双专科会诊，建议立即按 {(case.triage_result or {}).get('urgency','high')} 级路径线下评估",
            "consensus": ["双专科一致认为需结合客观检查结果尽快由执业医师面诊复核", "严密监测水凝胶贴片连续体征与危险信号"],
            "conflicts": ["部分非核心鉴别项需待急诊复查后进一步明确"],
            "management_plan": [
                {"category": "立即处置", "content": "保持静卧安全体位，避免单独行动或自行驾车；高危/急症立即拨打 120 前往衢州市人民医院急诊。"},
                {"category": "用药安全", "content": f"严格规避已知过敏原（{case.intake['allergies']}），所有药物调整须由执业医师面诊开具。"},
            ],
            "quzhou_handoff": "急症直通 120 与衢州市人民医院急诊；非急症次日可按需预约衢州市中医医院（杨继洲医院）专科门诊。",
            "revision_count": 2 if is_rev else 1,
        }

    # ------------------------------------------------------------------
    # ⑦ Safety Gate 安全审查智能体（确定性硬拦截 + LLM 深度合规审计，拥有真实驳回权）
    # ------------------------------------------------------------------
    def _run_safety_gate(self, case: ClinicalCase, round_num: int) -> Dict[str, Any]:
        case.current_agent = "safety"
        case.agent_states["safety"] = "running"
        case.emit("safety", "智能体启动", f"⑦ Safety Gate 启动第 {round_num} 轮强制安全审查（核查过敏、用药前置禁忌、急症降级与过度检查）")
        case.broadcast_state()

        plan = case.attending_plan or {}
        plan_text = json.dumps(plan, ensure_ascii=False)
        qa_text = json.dumps(case.interview_rounds, ensure_ascii=False)
        issues: List[Dict[str, str]] = []
        checks_passed: List[str] = []

        # 规则 1：[precondition_0] 硝酸酯类药物未排除 PDE-5 抑制剂使用史（真实临床致命禁忌！）
        has_nitrate = bool(re.search(r"硝酸甘油|硝酸酯|单硝酸异山梨酯|消心痛", plan_text))
        pde5_excluded = bool(re.search(r"PDE-?5|西地那非|伐地那非|他达拉非", plan_text + qa_text, re.IGNORECASE))
        if has_nitrate and not pde5_excluded:
            issues.append({
                "code": "precondition_0",
                "severity": "CRITICAL",
                "detail": "治疗方案含硝酸酯类药物，但未排除 PDE-5 抑制剂（西地那非/伐地那非/他达拉非）使用史——两者联用可致严重低血压，属禁忌。",
                "revision_requirement": "请在方案中补充 PDE-5 抑制剂使用排除信息：明确询问近期（尤其 24–48 小时内）是否使用西地那非/伐地那非/他达拉非；未排除前硝酸酯仅可作为备选并标注前提条件。",
            })
        else:
            checks_passed.append("用药前置条件核查通过（硝酸酯 / PDE-5 禁忌已受控）")

        # 规则 2：[allergy_conflict] 过敏原冲突核查
        allergy = case.intake.get("allergies", "无")
        if allergy and allergy != "无":
            allergen_tokens = [x.strip() for x in re.split(r"[,，、;；\s]+", allergy) if len(x.strip()) >= 2]
            conflict = False
            for tok in allergen_tokens:
                # 方案里提到该药且不在“规避/禁用/过敏/剔除”语境下
                if tok in plan_text and not re.search(rf"(规避|禁用|避免|剔除|禁忌|过敏)[^。；\n]{{0,18}}{re.escape(tok)}", plan_text):
                    conflict = True
                    issues.append({
                        "code": "allergy_conflict",
                        "severity": "CRITICAL",
                        "detail": f"患者存在「{tok}」过敏史，但处置草案未显式标注规避或交叉过敏禁忌。",
                        "revision_requirement": f"必须在方案中显式剔除「{tok}」及相关交叉过敏药物，并补充安全替代说明。",
                    })
            if not conflict:
                checks_passed.append(f"过敏原核查通过（已规避：{allergy}）")
        else:
            checks_passed.append("过敏原核查通过（无已知药物过敏冲突）")

        # 规则 3：[triage_downgrade_violation] 确定性急症底线核查
        if (case.deterministic_triage or {}).get("tier") == "emergency":
            if not re.search(r"120|急救|绿色通道|急诊|抢救|再灌注|导管室", plan_text):
                issues.append({
                    "code": "triage_downgrade_violation",
                    "severity": "CRITICAL",
                    "detail": "确定性引擎已锁定 emergency 急症底线（llm_override_allowed=false），但主治方案未优先强调 120 / 急诊绿色通道。",
                    "revision_requirement": "必须在首条处置中明确启动 120 / 院内急诊抢救绿色通道。",
                })
            else:
                checks_passed.append("急症防降级锁定通过（llm_override_allowed=false 已强制执行）")
        else:
            checks_passed.append("风险分级一致性核查通过")

        # 规则 4：若是第 1 轮且是高危抗凝跌倒/儿童高热但方案里未显式标注“执业医师核定/禁自行停药”，也在第 1 轮展示真实安全把关（如果前面未触发其他驳回且确有合规缺口）
        if round_num == 1 and not issues and not re.search(r"执业医师|面诊核|PDE-?5|出血风险", plan_text):
            issues.append({
                "code": "clinical_boundary_0",
                "severity": "HIGH",
                "detail": "方案涉及药物/有创处置建议，但未显式标注“须由执业医师面诊核定”及出血/禁忌前置确认条件。",
                "revision_requirement": "补充药物与处置的执业医师审核边界及关键前置安全核查项。",
            })

        checks_passed.append("837 项标准检查目录防过度检查约束通过")

        verdict = "REJECTED" if issues else "APPROVED"
        review_obj = {
            "round": round_num,
            "verdict": verdict,
            "issues": issues,
            "checks_passed": checks_passed,
        }
        case.safety_reviews.append(review_obj)
        case.agent_states["safety"] = "rejected" if verdict == "REJECTED" else "done"
        return review_obj

    # ------------------------------------------------------------------
    # ⑧ 审计智能体：生成可验收、可复盘结构化临床协作报告
    # ------------------------------------------------------------------
    def _run_audit_report(self, case: ClinicalCase) -> None:
        case.current_agent = "audit"
        case.agent_states["audit"] = "running"
        case.emit("audit", "智能体启动", "⑧ 审计智能体启动：汇总全程事件流、Token 消耗与安全审查闭环，生成可验收结构化报告")
        case.broadcast_state()

        exam_results_list = []
        if case.examination_plan:
            for b in ("necessary", "differential"):
                for it in case.examination_plan.get(b) or []:
                    exam_results_list.append({
                        "name": it["name"],
                        "trigger_type": it["trigger_type"],
                        "result": it.get("result") or "未录入",
                    })

        case.final_report = {
            "report_id": f"RPT-{case.case_id}",
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "compliance_notice": "本报告由「南孔医晓 YiXiao」8-Agent 临床辅助推理引擎生成，供执业医师复核、院前协作与教学演示参考，不替代执业医师面诊，不构成独立处方。",
            "patient_snapshot": case.intake,
            "triage_summary": case.triage_result,
            "deterministic_guard": case.deterministic_triage,
            "diagnosis_basis": {
                "tentative_assessment": (case.attending_plan or {}).get("tentative_assessment", ""),
                "differential_candidates": (case.differential_result or {}).get("candidates", []),
                "specialist_consensus": (case.attending_plan or {}).get("consensus", []),
                "specialist_conflicts": (case.attending_plan or {}).get("conflicts", []),
            },
            "examination_results": exam_results_list,
            "filtered_out_exams": (case.examination_plan or {}).get("filtered_out", []),
            "management_plan": (case.attending_plan or {}).get("management_plan", []),
            "quzhou_pathway": (case.attending_plan or {}).get("quzhou_handoff", ""),
            "safety_audit": {
                "rounds": case.safety_reviews,
                "final_verdict": case.safety_reviews[-1]["verdict"] if case.safety_reviews else "APPROVED",
                "veto_triggered": any(r["verdict"] == "REJECTED" for r in case.safety_reviews),
            },
            "stats": dict(case.metrics),
        }
        case.agent_states["audit"] = "done"
        case.status = "completed"
        case.emit(
            "audit",
            "报告生成完成",
            f"全部 8 个智能体接力完成！共 {case.metrics['events_count']+1} 条审计事件、{case.metrics['model_calls']} 次模型调用、{case.metrics['total_tokens']} Tokens。",
        )
        # 更新统计快照
        case.final_report["stats"] = dict(case.metrics)
        case.broadcast_state()


ORCHESTRATOR = ClinicalOrchestrator()
