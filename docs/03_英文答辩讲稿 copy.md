# 答辩讲稿（中英对照）· 大学组决赛 12 页

按你这套 PPT 的顺序讲，不是夜间分诊那一版。赛道是 **AI + Super Agents Track · University Division · Final Pitch**。产品是 YiXiao Hospital Agent：多智能体临床思维训练平台。

上台只说每一段的 **English**。上面的 **中文** 用来记意思。全稿大约 **5 分钟**（英文约 640 词，每分钟 130 词左右）。第 6–8 页指着幻灯片上已经录好的这一次运行讲，不要切到 `patient_ui/index.html`，那个页面是另一个命题。

| 页 | 屏幕标题 | 建议时长 |
| --- | --- | --- |
| 1 | 封面 YiXiao Hospital Agent | 20 秒 |
| 2 | 01 · The Need | 30 秒 |
| 3 | 02 · Solution | 30 秒 |
| 4 | 03 · Architecture | 25 秒 |
| 5 | 04 · Knowledge & Safety | 25 秒 |
| 6 | 05 · Live Demo ① 问诊 | 30 秒 |
| 7 | 06 · Live Demo ② 安全闸门 | 35 秒 |
| 8 | 07 · Live Demo ③ 报告与回放 | 25 秒 |
| 9 | 08 · Evaluation | 30 秒 |
| 10 | 09 · Market | 20 秒 |
| 11 | 10 · Team & Roadmap | 20 秒 |
| 12 | 结束页 | 15 秒 |

超时就砍第 10 页的四个客户，只留最后那句蓝框；第 11 页中间期和长期并成一句。

## 读音

| 词 | 中文 | 英文读法 |
| --- | --- | --- |
| YiXiao | 医晓 | Yee-shyow |
| Taiyuan University of Technology | 太原理工大学 | tie-YWEN university of technology |
| Team DeX | 团队名 | Team decks |
| Lin Haoxiang | 林浩翔（幻灯片上的领队） | lin HOW-shyang |
| Liu Yuxuan | 刘宇轩 | lyoh YOO-shwen |
| Gao Yuanbo | 高远博 | gow YWEN-boh |
| Wang Zeyu | 王泽宇 | wahng DZUH-yoo |
| Wu Jiaqing | 吴佳庆 | woo JYAH-ching |
| Prof. Liu Xueyu | 刘学禹教授（顾问） | Professor lyoh SHWEH-yoo |
| CaseState | 病例状态 | CASE-state |
| JSONL | 一行一个事件的日志 | JAY-sawn |
| SSE | 服务器推送的事件流 | S-S-E |
| PDE-5 | 一类药，如西地那非 | P-D-E-five |
| sildenafil | 西地那非 | sil-DEN-uh-fil |
| vardenafil | 伐地那非 | var-DEN-uh-fil |
| tadalafil | 他达拉非 | tuh-DAL-uh-fil |
| nitrate | 硝酸酯类 | NYE-trate |
| hypotension | 低血压 | HY-poh-TEN-shun |

人名按幻灯片朗读。如果你不是领队，不要说 “I am Lin Haoxiang”。

## Slide 1 · 封面（约 20 秒）

**中文**

各位下午好。我们是太原理工大学 Team DeX。这是医晓 YiXiao Hospital Agent，一个多智能体临床思维训练平台，参加 AI 加超级智能体赛道、大学组决赛。一句主诉进去，八个智能体接力，出来一份可以回放的临床报告。背后是 8 个智能体、19 个科室、584 个疾病技能、837 个检查项目。

**English**

Good afternoon. We are Team DeX. This is YiXiao Hospital Agent, a multi-agent clinical reasoning training platform, in the AI plus Super Agents track, university division.

One chief complaint goes in. Eight agents take the case in relay. A replayable clinical report comes out. Behind it: eight agents, nineteen departments, five hundred eighty-four disease skills, and eight hundred thirty-seven exam items.

## Slide 2 · 需求（约 30 秒）

**中文**

临床思维训练卡在三个地方。第一，导师不够。学生很少自己做问诊、自己开检查，训练几乎全靠和上级医生一对一。第二，答案看得见，过程看不见。对照标准答案，学生说不清自己是漏问了、鉴别诊断没落地，还是检查开多了。第三，普通聊天机器人没法考核。它只给结论，过程是黑的，也没有老师能执行的安全边界。所以我们的判断是：教学过程本身必须变成产品。

**English**

Clinical reasoning training is stuck in three places.

First, mentorship is scarce. Training depends on one-on-one time with a senior doctor. Students rarely run an interview, or order tests, themselves.

Second, the answer is visible, and the process is hidden. Against a model answer, a student cannot tell whether they missed a question, failed to ground the differential, or ordered too many tests.

Third, a generic chatbot cannot be assessed. It returns a conclusion, hides the process, and has no safety boundary a teacher can enforce.

Our view: the teaching process itself has to become the product.

## Slide 3 · 方案（约 30 秒）

**中文**

一句主诉进去，一份可回放的报告出来。八个角色按顺序接力：分诊、问诊、鉴别诊断、检查、两名专科并行、主治写计划、安全闸门、审计。问诊是按信息缺口来的，每一轮只问两到三个关键问题，画面完整了就停。安全闸门有否决权。发现问题就驳回，强制修订，最多两次。

**English**

A complaint goes in. A replayable report comes out.

Eight roles, in order: Triage, Interview, Differential, Exams and more

The interview is gap-driven. Only two or three key questions each round, and it stops once the picture is complete.

Safety holds a veto. A problem triggers a rejection and a forced revision, at most twice.
## Slide 4 · 架构（约 25 秒）

**中文**

这是真正的多智能体协作，不是把提示词堆在一起。编排器持有一份病例状态：症状、病史、检查、计划和当前阶段。智能体只返回结构化补丁，按写权限合并，失败就重试。每一次交接都是一条事件：谁交给谁、任务、风险、证据。历史不会被覆盖。

**English**

This is real multi-agent collaboration, not a stack of prompts.

An orchestrator holds one CaseState: symptoms, history, exams, the plan, and the stage. Agents return structured patches only. Patches merge by write permission, and a failed call retries.

Every handoff is an event: who sent it, who receives it, the task, the risk, and the evidence. History is never overwritten.

## Slide 5 · 知识与安全（约 25 秒）

**中文**

知识库框住医学内容，安全闸门框住风险。19 个临床科室。584 个标准疾病技能，每一条都有表现、问诊指引、检查策略和治疗要点。837 个检查项目，用来约束开单、压住过度检查。安全闸门有否决权，盯四件事：过敏和禁忌、漏掉的急症、用药前提、过度检查。任何一条有问题，结论就不能放出，退回主治强制修订。安全不是一句提示词，它是一道流程。

**English**

Knowledge bounds the medicine. The Safety Gate bounds the risk.

Nineteen clinical departments. Five hundred eighty-four disease skills, each with presentation, an interview guide, an exam strategy, and treatment points. Eight hundred thirty-seven exam items ground the orders and curb over-testing.

The Safety Gate holds a veto on four things: allergies and contraindications, missed emergencies, medication preconditions, and over-testing.

Any problem blocks the conclusion and sends it back to the attending for a forced revision. Safety is not a prompt. It is a process.

## Slide 6 · 现场这一跑 · 问诊（约 30 秒）

指着左侧对话和右侧四行。患者回答来自固定病例，由模型扮演，幻灯片底部写了这一点，被问到就承认。

**中文**

这是同一次真实运行：问一个胸痛病例。主诉：男性，56 岁，胸痛伴气短 30 分钟，有高血压病史。分诊结果是急症，导向心内科和呼吸科。问诊跑了三轮，每轮两到三个问题，然后停止。屏幕上这一轮在确认：疼痛现在还在吗、休息有没有缓解；近几周有没有发热、咽痛、咳嗽或腹泻；脚踝有没有肿、睡觉要不要垫高枕头。检查结果由人录入。系统不会编造化验和影像。

**English**

This is one real run: a chest-pain case.

The complaint: male, fifty-six. Chest pain with shortness of breath for thirty minutes, and a history of hypertension.

Triage marks it an emergency, and routes the case to cardiology and respiratory.

The interview runs three gap-driven rounds, two or three questions each, then it stops. On screen, this round checks whether the pain is still there at rest, whether a recent infection could explain it, and whether the legs are swelling.

Exam results are entered by a person. The system never invents them. The patient's replies are role-played by a model, from a fixed case.

## Slide 7 · 现场这一跑 · 安全闸门（约 35 秒）

这是全场最重要的一页。先指左侧红框 “Round 1 · rejected”，再指中间绿框 “Round 2 · approved”，最后点右侧四个数字。药名按读音表慢慢说。

**中文**

安全闸门不是一张示意图，它是这次运行留下来的记录。第一轮被驳回。计划里写了硝酸酯，但没有排除患者在过去 24 到 48 小时用过 PDE-5 抑制剂，也就是西地那非、伐地那非或他达拉非。这两类药合用，可能导致严重低血压。病例退回主治。第二轮才通过。这一跑的真实数字：47 条事件，13 次模型调用，大约 6 万 5 千 token，2 次安全复核。约束发生在结论形成之前，不是事后补一句提醒。

**English**

The safety gate is not a diagram. It is a recorded run.

Round one was rejected. The plan included a nitrate, but it had not ruled out a PDE-5 inhibitor in the last twenty-four to forty-eight hours: sildenafil, vardenafil, or tadalafil. Combined, those drugs can cause severe hypotension.

The case went back to the attending. Round two was approved, only after that precondition was handled.

Real numbers from this run: forty-seven events, thirteen model calls, about sixty-five thousand tokens, and two safety reviews. The base model was DeepSeek, through an OpenAI-compatible API.

The constraint acts before the conclusion is released. It is not a reminder added afterwards.

## Slide 8 · 现场这一跑 · 报告与回放（约 25 秒）

指三块：左边报告、中间审计、右边绿框。不要念时间戳。

**中文**

每一步都有日志，报告可以核对，也可以回放。左边是教学用的临床报告。处理计划里，硝酸酯被扣住：先问清、先记录过去 24 到 48 小时有没有用过 PDE-5 抑制剂；没排除之前，硝酸酯只作为可选项，不能直接用。中间是审计轨迹，每一次交接、每一次模型调用各一条事件：主治、安全、审计，然后是「临床报告已交付」。页面上的每个状态都来自后端病例数据和事件流。没有用计时器假装进度。

**English**

Every step is logged. The report can be checked, and it can be replayed.

On the left is the teaching report. In the plan, nitrates are withheld. The report asks whether a PDE-5 inhibitor was used in the last twenty-four to forty-eight hours. Until that is ruled out, nitrates stay on the list only as an option.

The middle is the audit trail: one event for each handoff, and one event for each model call. Attending, Safety, Audit, then "clinical report delivered."

Every state on this page comes from the backend case and the live event stream. There is no timer faking the progress.

## Slide 9 · 评估（约 30 秒）

数字要说完整：最好 0.90，平均 0.62，不是「准确率达到 90%」。检查精确率低，要主动解释成有意保守。

**中文**

我们在自己的评估环境里跑了 15 轮迭代。虚拟病人来自那 584 个疾病目录，15 轮一共 75 例，另外还有 296 例的流水线校验。诊断准确率从第 1 轮的 0，到最好一轮的 0.90。15 轮的平均是 0.62。治疗安全平均 0.89，最好一轮是 1.00。检查精确率平均只有 0.28，最好 0.43。这是有意保守：有创检查和高辐射检查会被避开。下一步是给开单做一个获益–风险分，而不是把「开得更多」当成更好。

**English**

We ran fifteen iterative batches in our own evaluation environment. The virtual patients come from the five-hundred-eighty-four-disease catalog: seventy-five cases across those batches, plus a two-hundred-ninety-six-case check of the pipeline.

Diagnostic accuracy starts at zero in batch one. The best batch reaches zero point nine zero. The mean across fifteen batches is zero point six two.

Treatment safety averages zero point eight nine, and the best batch is one point zero.

Exam precision stays low: a mean of zero point two eight, a best of zero point four three. That is deliberate. Invasive tests and high-radiation tests are avoided. The next metric is a benefit-risk score for ordering, not "more tests."

## Slide 10 · 市场（约 20 秒）

**中文**

从一间训练实验室，走到一条可以复制的市场路径。医学院：按座位的年度软件授权，带病例库和教师工作台。教学医院和住院医师基地：订阅加定制，用脱敏病例一起建。学生个人：按月订阅，用来练习和看复习报告。教育出版方：授权加分成，一起做结构化临床知识。真正能迁走的是这套框架：多角色、权限、审计。一对一教学，用软件的成本放大。

**English**

From one training lab, to a lane we can replicate.

Medical schools: an annual per-seat license, with the case library and a teacher workbench.

Teaching hospitals and residency bases: a subscription plus customization, built on de-identified cases.

Individual students: a monthly plan, for practice and for review reports.

Education publishers: a license and a revenue share, co-building structured clinical knowledge.

What carries over is the framework: many roles, permissions, and an audit trail. That is how one-on-one teaching scales at software cost.

时间紧，这一页改说这一句：

English: Four buyers, one framework: roles, permissions, and audit. That is what scales one-on-one teaching at software cost.

中文：四个买家，同一套框架：角色、权限、审计。一对一教学用软件成本来放大。

## Slide 11 · 团队与路线（约 20 秒）

**中文**

我们是一个小团队，而且已经在交付。领队林浩翔，负责协调和答辩。刘宇轩、高远博负责产品与工程。王泽宇、吴佳庆负责运营。顾问是刘学禹教授。近一到三个月：把检查精确率做扎实，做教师工作台，把 584 个疾病的病例补齐。现在已经在跑的是：Docker 部署、26 个自动化测试、完整评估框架。

**English**

We are a small team, and we ship.

Lin Haoxiang leads, and owns coordination and the pitch. Liu Yuxuan and Gao Yuanbo build the product. Wang Zeyu and Wu Jiaqing run operations. Our advisor is Professor Liu Xueyu.

Over the next one to three months: the exam-precision work, the teacher workbench, and cases for all five hundred eighty-four diseases.

Already running today: Docker deployment, twenty-six automated tests, and the full evaluation framework.

时间紧，路线图补一句即可：

English: Further out, we add school-system integration, an assessment mode, and a low-risk primary-care pilot.

中文：再往后是对接学校系统、考核模式，以及一个低风险的基层问诊试点。

## Slide 12 · 收束（约 15 秒）

**中文**

每一个医学生，都应该有一支随时在岗的数字临床团队。医晓只用于教学和临床思维支持。它不能代替真实的诊断、处方或急救。刚才的演示病例都是脱敏的沙盒数据。谢谢。欢迎提问。

**English**

Every medical student deserves a digital clinical team, on call at all times.

YiXiao is for teaching, and for clinical-reasoning support. It is not a substitute for a real diagnosis, a prescription, or emergency care. The cases you saw are de-identified sandbox data.

Thank you. Questions are welcome.

## 卡壳时只用这四句

**1**

中文：医晓训练医学生的临床思维。一句主诉进去，八个智能体接力，出来一份可以回放的报告。

English: YiXiao trains clinical reasoning. One complaint goes in, eight agents take the case, and a replayable report comes out.

**2**

中文：安全闸门有否决权。这一跑里，硝酸酯计划因为没排除西地那非这一类药物，第一轮被驳回，第二轮才通过。

English: The Safety Gate has a veto. In this run, a nitrate plan was rejected until a PDE-5 inhibitor was ruled out. Round two was the one that passed.

**3**

中文：诊断准确率最好一轮是 0.90，十五轮平均是 0.62。这是我们自己的评估环境，不是外部考试。

English: The best batch reached zero point nine zero diagnostic accuracy. The mean is zero point six two. That is our own evaluation environment, not an external exam.

**4**

中文：它是教学工具。不代替诊断、处方或急救。检查结果由人录入，系统不编造。

English: It is a teaching tool. It does not replace a diagnosis, a prescription, or emergency care. A person enters exam results. The system does not invent them.

## 不要说的话

| 不要说 | 中文意思 | 为什么 |
| --- | --- | --- |
| Our accuracy is ninety percent. | 我们的准确率是 90%。 | 最好一轮是 0.90，平均是 0.62。要两个数字一起说 |
| It diagnoses real patients. | 它能给真实患者下诊断。 | 结束页写了：只用于教学，病例是脱敏沙盒 |
| The model ordered the lab tests and filled in the results. | 模型自己开了检查并填了结果。 | 检查结果由人录入，系统不编造 |
| Exam precision is low because the model is weak. | 检查精确率低是因为模型不行。 | 幻灯片写的是有意保守，避开有创和高辐射检查 |
| Safety is a sentence in the prompt. | 安全就是提示词里的一句话。 | 这一页的重点是驳回被记录下来，而且发生在结论放出之前 |
| Call 995 / this is the night-triage app. | 打 995 / 这是夜间分诊产品。 | 那是另一套命题。这套 PPT 不要提 |
| Doctors have signed this for clinical use. | 医生已经签字，可以临床使用。 | 幻灯片没有这项声明 |
