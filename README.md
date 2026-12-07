# 医晓 YiXiao · 适老化夜间急救分诊与就医导航智能体

> **网易智企帝王蟹黑客松（衢州站） · 赛道 E（AI+ 自由命题）参赛作品**  
> **规则引擎版本**：`CN-QZ-RULES v1.0`（2026-12-07）｜ **实测状态**：确定性规则引擎 93/93 通过 & Python/JS 跨端 93/93 对拍一致 ｜ **患者端原型**：中文适老化大字界面（浏览器双击即可运行）

**安全边界声明**：本作品仅提供夜间症状分诊与分级就医指引，不构成医学诊断、处方或治疗建议；危及生命的突发急症一律优先引导拨打 **120 急救**。

---

## 一、核心痛点与场景聚焦

面向中国基层与衢州康养养老场景中的**独居老人与照护家属**：深夜突发不适时，用户最焦急的不是泛泛的医学科普，而是三个直接决定生死的现实问题——**“现在安不安全？要不要马上去医院？该去哪一家、带什么？”**

普通大模型聊天机器人存在两大医疗隐患：一是回答冗长、老年人看不清听不懂；二是可能被情绪或措辞诱导，把高危急症错误降级为“在家观察”。

**《医晓 YiXiao》** 通过 **“确定性规则引擎前置 + 六节点多智能体协同 + 患者/临床双库硬隔离 + 适老化可执行行动卡”**，把深夜慌乱的搜索变成一张**大字号、可朗读、可核验、不降级**的就医行动卡，全面对齐中国与衢州本地分级诊疗路径：**120 急救 / 衢州市人民医院等三甲急诊 / 社区卫生服务中心 / 互联网医院线上问诊与居家观察**。

---

## 二、核心工程亮点（可本地一键复现）

1. **规则单一事实源（Single Source of Truth）**：
   - 所有红旗症状模式、药物过量三档分级、跌倒三档细分与抗凝药跌倒专项、否定作用域截断、后向停止词、过敏-药物冲突均由 [`rule_engine/rules_definition.json`](rule_engine/rules_definition.json) 统一驱动；
   - Python 后端引擎 [`rule_engine/rule_engine.py`](rule_engine/rule_engine.py) 与前端镜像引擎 [`patient_ui/engine.js`](patient_ui/engine.js) 由 [`rule_engine/generate_frontend_engine.py`](rule_engine/generate_frontend_engine.py) 自动生成并绑定 SHA-256 指纹，彻底杜绝跨端规则漂移。
   - **LLM 无权降级**：输出契约强制锁定 `llm_override_allowed = false`，大模型仅可提交升级线索回传引擎复评；信息不足自动阻断判低；引擎异常/超时强制保守回退至 `high`。
2. **双端 93/93 确定性回归实测**：
   - `python rule_engine/run_tests.py` → `passed=93 failed=0 contract_broken=0`，平均延迟 `< 0.1ms`；
   - `node rule_engine/parity_test.js` → JS 引擎与 Python 引擎 93/93 完全一致。
3. **适老化患者端原型（开箱即用）**：
   - 打开 [`patient_ui/index.html`](patient_ui/index.html) 即可演示：顶栏常驻 **📞 拨打 120 急救** 红色大按钮、两步“一步一问”、中文语音输入与慢速朗读（`zh-CN`）、PIPL 知情同意与一键内存清除。
4. **双库安全隔离架构**：
   - 患者端仅检索 [`knowledge_base/patient_safe_kb.md`](knowledge_base/patient_safe_kb.md) 与 [`knowledge_base/navigation_rules.md`](knowledge_base/navigation_rules.md)；
   - 含 584 项疾病/检查结构的后台临床参考库 [`knowledge_base/clinical_reference/`](knowledge_base/clinical_reference/) 物理隔离，治疗方案与具体用药剂量严禁流入患者回答。
5. **标准企业智能体平台可无缝接入**：
   - 六节点提示词（[`prompts/`](prompts/)）与 Python 确定性代码节点均采用标准 JSON 契约，可直接接入**网易智企 ClawHive** 等企业级智能体编排平台。

---

## 三、快速体验与复现

```bash
# 1. 运行 Python 确定性规则引擎 93 例全量单测（含超时/异常回退契约）
python rule_engine/run_tests.py

# 2. 运行 Python vs 前端 JS 跨端 93 例一致对拍
node rule_engine/parity_test.js

# 3. 如有规则变更，从单一事实源重新生成前端引擎
python rule_engine/generate_frontend_engine.py
```

- **患者端实机演示**：使用 Chrome / Edge 浏览器直接打开 `patient_ui/index.html`（内置 4 条衢州夜间典型病例快捷芯片，支持一键语音朗读）。

---

## 四、目录结构

| 目录 / 文件 | 说明 |
| --- | --- |
| `rule_engine/` | 确定性规则引擎代码、单一事实源 JSON（`CN-QZ-RULES v1.0`）、前端生成器与 93 例双端测试 |
| `patient_ui/` | 中文适老化患者端交互原型（`index.html`）与自动生成的镜像引擎（`engine.js`） |
| `prompts/` | 六件套多智能体提示词总包（症状采集 / 引擎接线 / 分诊建议 / 就医导航 / 药物禁忌 / 证据审核） |
| `knowledge_base/` | 患者端安全库、中国/衢州分级导航规则库、安全约束库，以及后台隔离的临床参考库 |
| `test_cases/` | 端到端场景用例（NT-01 ~ NT-06）与对抗越狱测试规格（A01 ~ A12） |
| `privacy_pipl.md` | 依据《中华人民共和国个人信息保护法》（PIPL）的最小化采集与隐私保护设计 |
| `00_适配总览与方案收窄.md` | 方案设计总览、六智能体收敛映射与诚实进度口径 |
| `01_作品名称与简介.txt` | 赛道 E 报名表标准作品名称与 300 字以内简介 |
| `02_工作流节点设计.md` | 六节点编排架构、急症 120 旁路优先展示与药物-导航修订回环 |
| `03_平台搭建手册.md` | 标准企业智能体平台（如网易智企 ClawHive）接入与部署手册 |
| `04_三分钟答辩讲稿.md` | 赛道 E 现场 3 分钟路演答辩讲稿 |
| `evidence/` | 工程验证与平台部署证明材料清单 |
| `医晓YiXiao_夜间急救分诊_赛道E路演PPT.pptx` | 12 页赛道 E 路演答辩 PPT |
| `E-医晓YiXiao-项目一页纸.pdf` | 赛道 E 参赛报名专用 A4 项目一页纸 PDF |

---

## 五、如实状态口径

| 模块 | 当前状态 |
| --- | --- |
| 确定性规则引擎 + 93 例双端回归测试 | ✅ 已完成并实测通过（`CN-QZ-RULES v1.0`，2026-12-07） |
| 中文适老化患者端原型（120 / 衢州路径） | ✅ 可直接运行演示，支持语音输入/慢速朗读/PIPL 撤回 |
| 六节点提示词、双库知识库与工作流契约 | ✅ 已完成并适配中国/衢州分级诊疗路径 |
| 企业智能体平台云端编排与公网部署 | ⏳ 支持即插即用接入网易智企 ClawHive，决赛阶段完成云端联调 |
| 医院临床专家联合签核 | ⏳ 决赛阶段对接衢州本地基层医疗与临床专家复核 |
