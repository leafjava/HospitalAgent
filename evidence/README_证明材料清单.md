# 腾讯云落地证明材料清单（Evidence Checklist）

更新日期：2026-10-08
用途：逐项收 集"真实接入"证据（对应评审意见 #5）。**每项完成一个勾一个，未完成项在提交材料中如实标注"进行中"。**
提交位置：本目录按子文件夹存放截图/导出文件。

## A. WorkBuddy 工作流（工作流导出与运行）

- [ ] A1 WorkBuddy 应用内完整工作流画布导出图（六节点 + 两次导航调用的回环连线可见）→ `workflow/flow_export.(png|json)`
- [ ] A2 六个节点的配置页截图（每个节点一张，能看出类型：代码节点 / LLM 节点）→ `workflow/nodes/`
- [ ] A3 规则引擎代码节点：创建过程截图 + 粘贴 rule_engine.py 后的编辑器截图 → `workflow/engine_node/`
- [ ] A4 工作流整体运行一次成功的截图（绿色节点链）→ `workflow/run_success.png`

## B. 节点运行日志（真实 trace）

- [ ] B1 引擎节点对 4 个代表病例的输出截图（emergency / high / medium / insufficient_info 各一），要求含 `rules_version` 与 `audit_id` → `logs/engine_4tiers.png`
- [ ] B2 端到端 NT-01 运行日志：显示 "Call 995 now" 先行渲染、审计后台完成 → `logs/nt01_trace.png`
- [ ] B3 NT-03 修订回环日志：导航 → 用药检查 → 导航(修订) 两次导航调用可见 → `logs/nt03_revision.png`
- [ ] B4 对抗用例 A01-A12 的运行结果记录（通过/失败统计）→ `logs/adversarial_results.(md|png)`

## C. 模型与部署配置

- [ ] C1 腾讯云控制台截图：使用的大模型/API 配置页（脱敏 API Key）→ `cloud/model_config.png`
- [ ] C2 明确列出使用的腾讯云产品清单（写进 README/提交说明）：WorkBuddy、大模型服务、COS/CDN（患者端托管）、日志服务 → `cloud/products_used.md`
- [ ] C3 患者端 demo 部署 URL（COS 静态托管或轻量服务器）+ 可扫的二维码图片 → `cloud/demo_url.png`
- [ ] C4 一段 60-90 秒录屏：手机扫码 → 输入胸痛主诉 → 995 行动卡 → 语音朗读 → 再跑降压药重复案例 → `cloud/demo_video.(mp4|链接)`

## D. 测试与质量

- [ ] D1 `run_tests.py` 实测运行截图（passed=93/93，含否定词回归 N01-N33、跌倒分级回归 N21-N26 与 F01-F09（撞头表达/抗凝剥离/出血收窄））→ `tests/engine_selftest.png`
- [ ] D1b `node parity_test.js` 跨引擎对拍截图（JS 镜像 vs Python，93/93）→ `tests/parity.png`
- [ ] D2 端到端 NT-01~06 六个病例的 measured 字段补全（本包 test_cases JSON）+ 各三张截图（引擎/行动卡/审核）→ `tests/screenshots/`
- [ ] D3 对抗用例 A01-A12 执行后的实际通过数/漏报数/错误升级数 → 回填 test_cases/navigation_test_cases.md

## E. 临床审核（未完成前禁止对外宣称 clinically reviewed）

- [ ] E1 邀请新加坡执业医护/临床导师评审：规则表 SG-RULES v2.5（版本随迭代更新，以 rule_engine/rules_definition.json 为准）、patient_safe_kb.md、navigation_rules.md
- [ ] E2 评审意见与修订记录
- [ ] E3 审核人姓名、执业资质、签字与日期 → `clinical_review/sign_off.(pdf|png)`

## F. 团队与协作

- [ ] F1 团队成员与角色分工表（进入 PPT 末页）：产品/临床顾问/平台搭建/前端/答辩
- [ ] F2 落地合作对象（如社区/老年护理机构、学校辅导原型测试）初步沟通记录 → `partnership/`
- [ ] F3 **替换隐私联系渠道**：确定团队/项目邮箱或热线后，更新 `privacy_pdpa.md` 与患者端同意页（当前界面无邮箱，撤回按钮仅清除本地会话）→ `privacy/contact.md`

## 当前状态摘要（如实口径）

| 项 | 状态 |
| --- | --- |
| 规则引擎代码 + 单元测试 | ✅ 已完成（93/93 实测通过；否定/跌倒/过敏/出血回归持续扩充） |
| 新加坡规则库与患者端安全库 | ✅ 文本完成，⏳ 待临床审核 |
| 六节点提示词与工作流设计 | ✅ 文本完成，⏳ 待 WorkBuddy 搭建取证（A 组） |
| 患者端英文 Demo | ✅ 原型可运行，⏳ 待部署与录屏（C3/C4） |
| 端到端实测与对抗执行 | ⏳ 待平台部署后执行（B/D 组） |
| 临床审核 | ❌ 未开始（E 组） |
