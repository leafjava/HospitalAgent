# 02_EmergencyRiskEngine 紧急风险规则引擎节点说明（CN-QZ v1.0）

版本：2026-12-07

**核心工程约束：本节点为确定性 Python 代码节点，严禁用纯提示词替代。** 分级由 `rule_engine/rule_engine.py`（`CN-QZ-RULES v1.0`）毫秒级产出，任何 LLM 节点均无权改写或降级。

## 节点类型
企业智能体平台 Python 代码节点（或标准 HTTP `POST /assess` 微服务）。详细实现与 93/93 回归测试见 `rule_engine/README_规则引擎实现说明.md`。

## 工作流行为
```text
症状采集 Agent ──► [代码节点 rule_engine.assess()] ──┬─ tier=emergency ────────► 前端立即置顶“立即拨打 120 急救”（审计后台异步继续）
                                                     ├─ tier=high/medium/low ──► 分诊建议 Agent
                                                     └─ tier=insufficient_info ─► 12320 卫生热线或急诊预检指引（禁止判低）
```

- 命中 `emergency` 时优先秒级渲染“立即拨打 120 急救”，不因后续 LLM 或审计耗时阻塞急救；
- 引擎输出锁定 `llm_override_allowed=false`，任何下游 LLM 不得降级。

## LLM 的合法角色：只升不降回环（Escalation-Only）
若下游 LLM 发现遗漏的高危线索（如口语中的“说话含糊”未被前置结构化），严禁自行改级，必须：
1. 输出新的标准症状代码（取自 01 号节点代码表）；
2. 回传本代码节点重新执行 `assess()`；
3. 以引擎第二次输出为准。

若编排平台暂不支持回环，LLM 仅可追加“建议立即联系 12320 卫生热线或医院急诊预检复核”，不得给出低于引擎定级的就医路径。

## 输入输出契约
- **输入**：`age`、`symptom_text`、`symptoms`、`meds_involved`、`allergies`、`planned_med`
- **输出**：`tier`、`navigation`、`triggered_rules`、`llm_override_allowed=false`、`llm_may_escalate_only=true`、`missing_fields`、`fallback_used`、`rules_version`、`audit_id`、`allergy_conflict`、`allergy_findings`
