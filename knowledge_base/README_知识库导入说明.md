# 知识库双库隔离与导入说明（中国/衢州适老化版 CN-QZ v1.0）

版本：2026-12-07

## 一、双库物理隔离架构

```text
knowledge_base/
├── patient_safe_kb.md            ← 患者端安全库：唯一进入患者 RAG 检索链路
├── navigation_rules.md           ← 中国/衢州分级导航规则库：就医导航智能体检索源
├── medical_safety_rules.md       ← 患者端安全红线库：规则引擎说明与审核智能体检索源
└── clinical_reference/           ← 后台临床参考库：19 科室 / 584 疾病 / 837 检查项（物理隔离，后台专用）
    ├── hospital_agent_knowledge_base.md
    ├── hospital_agent_skills_flat.csv
    ├── departments.json
    ├── diseases_catalog.json
    └── examinations_catalog.json
```

**为什么要做双库隔离**：临床参考库包含具体治疗方案、检查处方及专业医学术语；一旦进入面向患者的普通 RAG 检索，大模型极易将专业治疗内容带入患者回复，越过分诊边界。因此本系统强制规定：
- 面向患者的智能体应用**只挂载前三个安全文件**；
- `clinical_reference/` 绝不挂载至患者问答链路，仅作后台证据核对或未来医生辅助模式使用。

## 二、企业智能体平台挂载清单（适用于网易智企 ClawHive 等平台）

| 顺序 | 知识库文件 | 挂载目标节点 |
| --- | --- | --- |
| 1 | `patient_safe_kb.md` | 症状采集与分诊建议主知识库 |
| 2 | `navigation_rules.md` | 就医导航智能体专属检索源 |
| 3 | `medical_safety_rules.md` | 证据审核与安全闸门检索源 |
| 4 | `clinical_reference/`（隔离） | 仅独立内部应用使用，严禁挂载至患者端 |

## 三、检索参数建议

- 按二级标题（`##`）切分切片，每次召回 3–5 段，保证红旗与路径规则高召回；
- 将模型 `temperature` 设为 `≤ 0.3`，要求严格引用规则编号（如 `R02-EM-01a`）与行动卡固定模板，禁止自由发挥诊断结论。
