# 紧急风险确定性规则引擎（Emergency Risk Engine）实现说明

版本：`CN-QZ-RULES v1.0`（2026-12-07）  
性质：**纯 Python 确定性代码节点（零第三方依赖）**，全系统风险分级的唯一事实来源。

## 1. 为什么必须用确定性代码而非纯提示词

在夜间医疗分诊场景中，仅靠大模型提示词判断风险存在幻觉与被患者话术诱导降级的致命隐患。本引擎使用 Python 标准库构建确定性执行引擎，确保：
- **单一事实源**：所有症状正则、药物模式、否定作用域、过敏冲突与分级规则均集中定义在 `rules_definition.json`；前端 `patient_ui/engine.js` 由 `generate_frontend_engine.py` 自动编译生成并携带 SHA-256 指纹，彻底杜绝双端规则漂移。
- **确定性与防降级**：相同输入恒定产出相同分级；输出契约硬编码 `llm_override_allowed = false`，大模型只能提交升级线索回传引擎复评，严禁将高危降级。
- **超时与异常保守回退**：2.0 秒 deadline 在评估循环中真实执行；任何非法输入安全降级记录 `input_errors`，引擎异常或超时强制回退至 `high` 并标记 `fallback_used = true`，绝不输出 `low`。

## 2. 输入输出契约

### 输入示例
```json
{
  "age": 72,
  "symptom_text": "我父亲72岁，胸口像压了块石头，出汗很多",
  "symptoms": ["chest_pain_with_sweat"],
  "meds_involved": ["antihypertensive"],
  "allergies": "无"
}
```

### 输出示例
```json
{
  "tier": "emergency",
  "navigation": "call_120",
  "triggered_rules": [{"rule_id": "R02-EM-01a", "rule_name": "突发剧烈/压榨样胸痛（任何年龄）", "evidence": ["..."]}],
  "llm_override_allowed": false,
  "llm_may_escalate_only": true,
  "missing_fields": [],
  "fallback_used": false,
  "rules_version": "CN-QZ-RULES v1.0 (2026-12-07)",
  "audit_id": "a1b2c3d4e5f6",
  "allergy_conflict": false,
  "allergy_findings": [],
  "latency_ms": 0.08
}
```

### 风险等级与中国/衢州路径映射
- `emergency` → `call_120`（立即拨打 120 急救）
- `high` → `tertiary_er_tonight`（今晚前往衢州市人民医院等三甲医院急诊科）
- `medium` → `community_clinic_24_48h`（24–48 小时内前往社区卫生服务中心或医院门诊）
- `low` → `online_consult_or_self_monitor`（互联网医院线上问诊或居家观察）
- `insufficient_info` → `health_hotline_or_er_check`（拨打 12320 卫生热线或急诊预检，禁止自动判低）

## 3. 核心规则机制

1. **生命体征危象否定豁免（`R02-EM-00`）**：针对“不呼吸 / 呼吸停止 / 摸不到脉搏”等本身包含否定词的危象事实，采用 `negation_exempt=true` 防止被常规否定器误杀；同时对“无胸痛 / 血已止住”通过前向否定作用域（标点与转折词截断）与后向停止词精准过滤误报。
2. **药物过量三档分级**：
   - `R07-EM-08a`：高危药物（安眠、降糖、心脏病、抗凝、阿片等）过量或伴任意红旗症状 → `emergency`（120）；
   - `R07-EM-08b`：跌倒撞头合并症状或正在服用抗凝药 → `emergency`（120）；
   - `R07-HI-08c`：可监测药物（如降压药）单次重复服用且无红旗症状 → `high`（先测血压，当晚三甲急诊）。
3. **跌倒三档细分与抗凝药专项**：复杂受伤跌倒或任意跌倒叠加抗凝药（`R12-HI-12`）直接升至 `high`；未说明是否受伤归为 `medium` 追问；仅明确表述无伤才可 `low`。
4. **本地过敏-药物冲突拦截**：支持识别青霉素/磺胺/阿司匹林等过敏史与计划用药冲突，并正确过滤“无青霉素过敏 / 耐受良好”等否定与耐受表述。

## 4. 本地一键复现实测

```bash
# Python 确定性引擎 93 例全量回归 + 异常回退契约测试
python rule_engine/run_tests.py

# Python 与前端自动生成 JS 引擎 93 例跨端一致对拍
node rule_engine/parity_test.js
```

实测结果（2026-12-07，`CN-QZ-RULES v1.0`）：
- Python 引擎：`passed=93  failed=0  contract_broken=0  total=93`，平均延迟 `< 0.1ms`，`fallback contract: OK`；
- 前端 JS 镜像引擎：`passed=93  failed=0  total=93`（与 Python 100% 一致）。

## 5. 企业智能体平台接入方式（如网易智企 ClawHive）

在工作流中新建 Python 代码节点（或轻量 HTTP `POST /assess` 服务），直接调用：
```python
def main(payload: dict) -> dict:
    from rule_engine import assess
    return assess(payload)
```
下游 LLM 节点只读 `tier`、`navigation`、`triggered_rules`、`audit_id`，禁止修改分级结果。
