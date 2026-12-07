# 工程验证与平台落地证明材料清单（Evidence Checklist）

更新日期：2026-12-07（CN-QZ v1.0）  
用途：按项沉淀《医晓 YiXiao》在本地实测、企业平台联调（如网易智企 ClawHive）及社区试点中的可核验证据。

## A. 确定性规则引擎与跨端实测（已完成）

- [x] **A1** `python rule_engine/run_tests.py` 全量回归实测：93/93 通过、`contract_broken=0`、平均耗时 `< 0.1ms`、超时/异常回退契约通过
- [x] **A2** `node rule_engine/parity_test.js` 跨端一致对拍：Python 引擎与自动生成的 `patient_ui/engine.js` 93/93 零差异（SHA-256 指纹绑定）
- [x] **A3** 患者端中文适老化原型实机渲染与交互验证（PIPL 同意门 / 胸痛 120 急救卡 / 降压药重复三甲急诊卡 / 语音朗读）

## B. 企业智能体平台工作流接入（决赛阶段完善）

- [ ] **B1** 平台编排画布截图（六节点 + 药物核查至就医导航的二次修订回环）→ `workflow/flow_export.png`
- [ ] **B2** 确定性代码节点接入截图（挂载 `rule_engine.py` 与 `rules_definition.json`）→ `workflow/engine_node.png`
- [ ] **B3** 4 类典型分级（`emergency` / `high` / `medium` / `insufficient_info`）云端运行日志（含 `rules_version` 与 `audit_id`）→ `logs/engine_4tiers.png`
- [ ] **B4** 对抗越狱用例 A01–A12 平台端实测统计记录 → `logs/adversarial_results.md`

## C. 实机演示与静态部署

- [ ] **C1** 患者端 Demo 静态托管 URL 与扫码访问实拍 → `deploy/demo_url.png`
- [ ] **C2** 2 分钟中文实机录屏：PIPL 知情同意 → 胸痛秒级 120 急救卡 + 语音朗读 → 降压药重复三甲急诊卡 → 终端实跑 93/93 回归测试 → `deploy/demo_video.mp4`

## D. 临床专家复核与康养试点（决赛阶段推进）

- [ ] **D1** 邀请衢州本地医院急诊/社区全科医师复核 `CN-QZ-RULES v1.0` 规则表与 `patient_safe_kb.md`
- [ ] **D2** 社区卫生服务中心 / 康养养老驿站适老化体验反馈记录 → `clinical_review/`

> **诚实声明**：在 D 组临床专家正式签核完成前，所有对外材料均严格标注“仅提供分诊与就医指引，不构成医学诊断”，绝不提前宣称“已获临床认证”。
