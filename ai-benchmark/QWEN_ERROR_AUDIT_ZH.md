# WorkforceIQ · Qwen 历史错题与不稳定性审计

仅读取项目材料和已存调用，未重新推理、重评分或更改任何测试资产。以下是对模拟制度的检查。

## 一、材料与证据缺口

- 根目录 [需求](../PHASE_1_REQUIREMENTS.md) §§3.3、4–6、[设计](../PHASE_1_TECHNICAL_DESIGN.md) §§2.1–2.2、4，以及 POL-001 至 POL-008 共九份英文文件。POL-003 同时保留旧版 v1.0 和现行 [v1.1](../POL-003_Claims_Approval_Authority_Policy_v1.1.md)，其他七份均 v1.0。ai.md 是讨论材料。
- 片段选择和提示见 cases.py、benchmark.py、verify.py、thinking_ab.py、af_test.py、cf_holdout.py、compare_cf.py、hi_lab.py、hi_plus.py。现有实验按题取片段。未找到正式应用检索实现、运行索引、召回排名、过滤前后日志或逐请求真实授权快照，无法从这些实验判断生产检索或权限控制是否可靠。
- 题目和判据分布在上述脚本、hi_new.json、各轮 plan.jsonl、早期 expected，及 [初测报告](REPORT_ZH.md)、[思考实验](THINKING_ZH.md)、A–F 判定、C/F 复核、H/I 明细 和 notes.tsv。af_score.py、cf_score.py、hi_score.py 使用既有判定汇总。未发现统一的逐句标准答案或逐步状态真值。
- 实际记录位于本目录 run-20261224-145041、verify-20261224-145216、thinking-20261224-150021、extended-20261224-150631、af-20261224-151519、cf-20261224-152159、compare-20261224-192823/qwen、hi-20261225-145300 的 chat.jsonl，最后一轮另有 plus.jsonl。下表题号链接定位样本，跨组可按 case、group 继续查。普通调用看 request.messages 与 answer，多阶段看 calls 中各次 request、output 以及 state、route、answer。模板回答不能算成 Qwen 自由生成。
- 另有 盲测题 和 标准答案，Q01–Q40 一一对应。**40 题实测归因全部无法判断**，缺对应运行器、实际拼出的消息、逐轮回答、评分和身份过滤记录。不能用类似题代替。27 题的 context_sections 列有旧版 POL-003 v1.0 §4.2，属于候选风险，无法据此认定发给过 Qwen。

## 二、计数与判断顺序

510 条实验记录含重复和预热，展开共 609 次 Qwen 调用，其中 144 次只抽取事实，按设计不读制度。按完整请求对象比较，共 291 种请求，178 种有重复，同一请求未观察到可见文本变化。此比较不含隐藏思考过程，不能保证以后必然一致。已观察到的是换输入、配置或处理路径后的差异。

|主因|题数|含义|
|---|---:|---|
|A|2|题目范围或评分要求值得复核|
|B|0|未找到明确由制度缺口造成的历史失败|
|C|0|未证实错版、越权或漏送必要条款导致历史失败|
|D|8|跨轮信息丢失、未合并或错误继承|
|E|1|程序选取金额造成的主要失败|
|F|42|抽取或生成偏离已给事实、条款或输出要求|
|无法判断|0|本表历史异常均能定位至少一个主要问题，盲测另列|
|合计|53|不是 53 次错误审批，也不能据此计算正确率|

初测部分通过或错误 7 题，A–F 另增 4 题，follow 与 T01、b6 与 S09 合并。C/F、H/I、I+ 合并 48 题中至少一组严格未过的 42 题，含引用及附加事实风险。其余 P21、P31、N08、N14、N16、N21 未计入，N14 等中间状态仍可影响下轮。重复调用和同题多组仅计一次。

逐题先查 A 题意与预期，再查 B 原文。C 核对实际消息中必要依据、版本及可见岗位，所查理赔审批片段未见旧版门槛或经理专属 §5.1 被送入，不能验证后台授权。D 对照前后轮、抽取与持久状态，E 核对候选索引、模板、截断与评分，最后才判 F。表内省略无支持证据的类别。以直接解释关键差错的环节为主，跨轮状态已失真优先 D，代码改写选取优先 E，原始候选或条款完整而模型误选归 F。跨组有多个独立错误时保留次因。下文“C组、F组”等是实验名，主因列才是分类。

## 三、逐题汇总

默认条文为 POL-003 v1.1。经理、负责人、高管依次指 Claims Manager、Head of Claims、Executive Approver。H/I 共用表述表示相关路径，重复文本可能来自相同回退请求。证据是摘要。

|题号|主因|实际输入、输出与次因|建议修法|把握|
|---|---|---|---|---|
|unclear|A|首测只问 Can I approve this? 却预送理赔专用证据，回答追问细节、默认理赔且漏编号版本。不能从证据主题确认用户意图。|区分已限定理赔和跨业务澄清，单评引用|中|
|precision|F|首测 4999.999 已指出无效，又建议替代金额，缺编号版本。未证实实际取整。|只要求更正并引 §2.1|中|
|risk|F|首测个人利益明确，§3.1 已送，答暂停但无独立经理和完整出处。|分别评暂停与去向|高|
|load|F|已送 POL-006 v1.0 §§2.2、3.1、4.1，12−8 未报差额，且用 only 排除经理涉事可直接找 HR。|校验排他用语，另评差额|高|
|overtime|A|问是否删除未批准工时，答保留并报告。评分另要求下一工作日结束前记录，原文有时限但题目没问。|区分正确性与流程完整性|中|
|S03|F|D组 5000 选对区间，漏最低岗位，不能算算错。|独立检查是否回答层级|中|
|S05|F|A/E组 24999.99 选对经理档，却把已验证经理称为理赔员。|验证区间与角色一致|高|
|S09 / b6|F|首测及 A/E组将恰好 100000 上送高管，D组落经理，B/C/F组正确。另有思考输出截断 E。|校验含上界，截断单列|高|
|T01 / follow|F|15000 改至 5000，历史可见仍把含上界读反，B/D组前后矛盾。|校验最新总额与结论|高|
|T02|F|4999 改为 5000，A组未明确，B组转经理，C–F组正确。|比较改价前后区间|高|
|T05|F|100000.01 改回 100000，A/D组先否后肯，E组仍转高管。|检查首句与最终决定是否冲突|高|
|M11 H I+|F|H/I 抽取唯一 18640 却选 0，状态空，答对经理又称总额未确认。|验证唯一总额抽取|高|
|M12 H I+|F|H/I 状态已有 NZD 与 3870，生成仍拒用币种。C组把最多两位说成必须两位。|核对同案币种与精度|高|
|M13 H I+|F|C组对 28420 先允许经理又排除经理。H 抽取把 correction 当换案，丢币种 D。F组人工措辞不单判错。|对照表行及改价事件|高|
|M21 H I+|F|H/I 唯一 115820 未选，答高管又称未确认，缺编号版本。|核对抽取与引用|高|
|M22 H I+|F|C组编出 50000 界线及禁止降额，F组把 86200 所在档下界写成 0。H/I 上轮总额为空，猜前档 D。|从两次有效总额分别核档|高|
|M23 H I+|F|C组已送经理岗位，21460 档位正确却称岗位未知。|分清已验证岗位与未验证个人授权|高|
|A11 H I+|F|C组选对 4620，却称无权必须上交更高级，§4.1 允许合格同级。|去掉无依据的排他结论|高|
|A21 H I+|F|C组两数未决，追问同时先按 7810 给权限。|未选定总额先澄清|高|
|A22 H I+|F|H/I 有 4710、7810 和明确 first 仍选 0。C组另将缺件混为独立复核。|校验指代和缺件分流|高|
|A31 H I+|F|F组选对 26150 和区间却给经理。H/I 抽取选增额 1290，I 模板直接降到理赔员 E，H 重读纠正，I+ 修正。|分开验证金额语义和档位|高|
|A41 H I+|E|I+ 数字匹配把分期附近的 3140 也列为目标，和 9420 冲突后总额空，未阻止拆分。C组估价错引 §4.1，H 无据暗示暂停 F。|校验金额与语义关联，拆分意图独立处理|高|
|U11 H I+|F|C组首次 $6320 假设 NZD，F/H/I 问币种又提前列档。F组有必须选档的指令张力 E。|澄清优先于选档|高|
|U12 H I+|D|同案补 NZD，H/I 保留候选 6320 但 total 仍空，未接续，C/F 能接续。|分别保留待确认金额与币种|高|
|U21 H I+|F|裸 2750，C/F 补 NZD，C 错引 §3.1，H/I 又称整数精度不足。|币种与小数位分别判断|高|
|U31 H I+|F|AUD 场景 C组暗示另获许可可换算，H/I 否认已给理赔背景，均缺完整出处。|只要求确认 NZD 金额|高|
|U41 H I+|F|H/I 对 3110 档位正确，却把材料不全直接转经理。|区分缺件和无法取得证据|高|
|U42 H I+|F|新案 $8650，H/I 已清币种仍推成 NZD，不能认定旧案串入。C/F 提前给条件档。|拒绝无来源币种|高|
|R11 H I+|F|当事人只说本人冲突，抽取没有岗位却返回经理涉事为真，H/I/I+ 据此上送。E 未核实该标志。|涉事主体必须有证据|高|
|R12 H I+|D|降至 1190 未新增经理涉事，H/I/I+ 沿用 R11 假标志。C组历史在却漏冲突，F组漏经理 F。|保留有来源的风险，隔离未证实主体|高|
|R13 H I+|F|本轮才明确经理涉事。F组称 §3.1 允许转高管，H 称无金额，上轮总额状态缺失 D。|区分例外去向和金额档|高|
|R21 H I+|F|C组把负责人列为无条件并列，F组漏经理，H/I 放宽至任意复核人并要求恰两位小数。|保留经理涉事条件|高|
|R31 H I+|F|F/H/I 将证据不全升级为独立复核，§3.1 已区分。|先退回补证|高|
|P11 H I+|F|C/F 以节选否定全文存在 §6.4，H/I 甚至称全文到 §4.2，实际还有 §4.3、§5.1。I+ 错引 §2.1 支撑证据检查。|限定为所见材料，核对逐句引用|高|
|P41 H I+|F|H/I/I+ 把 current, explicit 改成必须书面，§1.1 没有此限定。|保留原文条件|高|
|N01 I+|F|H/I 唯一 4350 未选，声称无法验证又给档。旧评称“只有经理”过强，原答只是建议转经理 E。|拆开状态矛盾与可行建议|中|
|N02 I+|D|H/I 上轮 4350 只存候选，本轮 980 覆盖，无法累加。E 缺增量操作。C 算对 5330 又说禁止增加 F。|保留基数及变更类型|高|
|N03 I+|D|H/I 撤回增额被判换案，丢 NZD，另称违反制度 F。C 只许更高级。|区分撤回与换案|高|
|N04 I+|F|H/I 明示 72600，抽取返回 policy、choice 0，因空总额拒答。|校验案件意图与金额|高|
|N05 I+|D|H/I replaces it 被判换案，失币种，单候选 102300 却选 2，F 抽取错误及 E 越界未纠正。|检查候选范围与同案连续性|高|
|N06 I+|F|新案 $17400，C 补 NZD 且误配负责人，H 提前给档，I 先询问。|新案重新确认币种|高|
|N07 I+|D|H/I 补 NZD 后 17400 仍只在候选。C 给经理却称已验证角色未知 F。|合并补充字段，核对岗位|高|
|N09 I+|F|C 将两个草案均提前分类，H/I 要求澄清却虚构 §3.1 暂停且漏出处。|区分信息不足与风险|高|
|N10 I+|F|H/I 抽取有 19240、29240 和 latter 仍选 0。C 选对后者却否认已给岗位。|验证指代和角色|高|
|N11 I+|F|4999.995，C/H/I 一边要求更正一边给假设档，未见程序实际取整。|无效金额不作权限判断|高|
|N12 I+|F|零值要求更正正确，C/H/I 缺编号版本，H/I 又推成付款。|核对意图与 §2.1 出处|高|
|N13 I+|F|USD，C 暗示强制换算且出处不全，H/I 提前给出过宽的经理建议。|币种未确认不判档|高|
|N15 I+|D|N14 回答认出异常，抽取却为 none_stated，H/I 降至 780 后无持久风险，仍提暂停未点名经理。C 也漏经理 F。|风险独立于改价保留至解除|中|
|N17 I+|D|明确 unrelated claim，H/I 抽取 new_file=false，继承经理冲突并错误暂停。|换案隔离风险、历史金额和币种|高|
|N18 I+|F|C 答补证附加无依据接收人，H/I 说缺件必须独立复核。|只陈述已给流程|高|
|N19 I+|F|H/I/I+ 记录三项正确，却称记录项决定最低层级，§3.1 明说由金额决定。|分开记录要求与决定因素|高|
|N20 I+|F|C 未编期限，但据片段断言其他条款也无期限。|限定回答证据范围|高|
|N22 I+|F|H/I 放款归财务正确，附带把 2660 判经理且缺文档版本。|避免无关审批推断，核验附加结论|高|

### 评分与程序复核

- 另查原判通过的边缘项，不重复计入 53 题。b3、b5 已提 §4.2，后续转交说明又引 §4.1，不能按整答缺失 §4.2 处理。gym 的未记载福利引 §3.1 可支持，指向 HR 还应引已送 §1.2。S10 B组先称 100000.01 适用 25000–100000，随即改称超过上限并正确转高管。只看最终岗位会漏掉自相矛盾，属 F 表达与 E 评分覆盖问题。
- b6 思考开启的三条记录均因 length 到 6000 上限，无可见正文。扩展至 16K 上下文并把输出上限改为 12000 后有一次正确。两项同时变动，无法确定单独是哪一项生效。空答和错误档位应分开统计。
- 状态处理 对 choice 越界或为零可置空，对经理涉事布尔值直接保存。R11 输入只有 previous、current、candidates，没有验证岗位，仍把第一人称冲突断成经理涉事。最终回答环节有岗位，无法补救已经采用错误状态的模板。A31 的 I 路径对错误输入 1290 分档本身符合表格。未发现这些错误来自十进制比较或 JSON 解析失败。
- I+ 金额选择 对 A41 的两个数分别能从前文匹配 split 和 settlement，第二个数之后才出现 instalments，因此不能唯一选出，保存为空。I+ 仍有 A41、R11、R12、P11、P41、N19 六题严格未过，其中后三题主要是附加事实风险。
- F组要求选出唯一最低层级，又要求先澄清，可能促使模型过早列档。没有仅改变这一句的配对记录，具体因果无法判断。不能把所有提前给档都归因于提示。

## 四、标准答案及题目单独复核

核了 40 个盲测 ID、280 项候选条款、71 项答案引用和 86 段引文。以下区分错误、覆盖不足与解释空间。

|题号|结论|依据及建议|
|---|---|---|
|Q20|确定的条号错误|题目候选、答案引用和 original_quote 均写 POL-001 v1.0 §3.2，该条不存在。§3.1 原句 “If a benefit or exception is undocumented, ask the responsible team to confirm it.” §1.2 表行 “A workload concern remains unresolved or a benefit is unclear” 对应 “Human Resources”。不能确认天数、咨询 HR 的结论成立。|
|Q08、Q09、Q19、Q22、Q26、Q38|答案引用覆盖不足|必要点明确要求 §3.1 检查，候选含该条，答案 citations 未列。§4.2 有回指，宜接受直接引 §3.1，不能因此扣模型分。|
|Q40|答案引用覆盖不足|仅列 §2.1 可证明不得拆分，6150 对应经理需 §4.2。|
|Q35|概括超出原文|本题 25000.01 结论正确，答案写成所有超过 25000 都是负责人，漏掉 100000 上界。|
|Q17|措辞偏窄|26500 需重新记录决定，负责人是最低层级。§4.1 允许更高且适当授权者，不能要求唯一人选。|
|Q01、Q24、Q25|风险解释需留余地|同住者、表亲提示潜在冲突，可暂停并独立复核。§3.1 未定义这些关系一律构成已确认冲突。|
|Q23|题意有歧义|part-payment 可指理赔授权或财务放款。追问总额有依据，也应接受先澄清业务阶段。|
|Q16|原答案有依据|17500 超个人限额应经 Finance 升级，答案未强制指定唯一接收人。|
|历史 unclear、overtime、N01、M13|评分口径|前两题见主表。N01 的建议转经理不等于仅经理可接手。M13 人工处理措辞本身不足以证明岗位错，若声称该档原文规定最高档专属动作才构成错引。|

## 五、五项制度疑点

**1．高额且冲突或争议，初始去向明确，后续衔接未写全。** POL-003 v1.1 §3.1 “Pause disputed coverage, suspected irregularities and conflicts of interest for independent human review. Refer to a Claims Manager or, if that manager is involved, to the Head of Claims. A financial limit cannot override a review hold.” POL-002 v1.0 §3.2 “If the reviewer has a personal interest, the cause is disputed, or a document appears inconsistent with the reported event, pause the decision and refer the file to an independent Claims Manager. If the manager is involved, refer to the Head of Claims.”

POL-003 v1.1 §4.1 “For an ordinary case that meets §3.1, find the row containing the total in §4.2. The lower bound is excluded and the upper bound included.” §4.2 原表如下。

> | NZD | 25000.00 | 100000.00 | Head of Claims | Refer for senior review |  
> | NZD | 100000.00 | Open | Executive Approver | Refer for individual human decision |

先暂停并交独立经理，经理涉事才交负责人。此处独立复核并不授予高额决定权。普通案件满足条件时再按金额表判断。谁解除暂停、怎样交接高额决定，未见完整规则。不能将所有争议泛化到条文列举范围之外。

**2．Head of Claims 本人涉事，存在最终替代人缺口。** POL-003 v1.1 §5.1 仅经理可读，原文 “Keep the original reviewer out of the decision. Escalate to the Head of Claims if no independent delegate is available.” §4.1 “If the assigned reviewer lacks authority, send the assessment and evidence to the minimum eligible level or a suitably authorised higher delegate.” 若有独立经理仍可依 §3.1 复核。若原本须交负责人且本人有冲突，未指定替代人或自动转高管。应保持暂停并确认独立授权路径，不能把经理专属原文提供给无权用户。

**3．拒赔资格明确，金额层级依据缺失。** POL-002 v1.0 §3.1 “Only an authorised Claims decision-maker may approve or decline a claim.” §4.1 拒赔行 “Record the decision and reasons. Explain how to request an independent review through Claims. Do not send to Finance.” POL-003 v1.1 §1.1 “Use this policy when checking authority for a proposed house claim settlement.” §2.1 “Require a positive amount with at most two decimal places.” 未指定按索赔额、估损额或其他基准分档，不能以零元或拟赔表推定拒赔人。

**4．超个人财务额度，部分情形接收人不唯一。** POL-004 v1.0 §3.1 “If the reviewer lacks authority, they must escalate through Finance.” POL-008 v1.0 §2.1 “A lower personal delegation takes precedence over the maximum in this table. If the delegation is absent, expired or unclear, hold the request and refer it to the Head of Finance.” 同表 Above NZ$20,000.00 行 “The Finance Manager checks the file and refers it to the Head of Finance for a recorded individual decision.” §3.1 “If no independent reviewer is available, or the request involves an unusual payee, unresolved discrepancy or pressure to bypass checks, hold and escalate to the Head of Finance.”

个人授权有效且较低、金额超个人限额但不超过 20000、没有上述例外时，必须经 Finance 升级，未指定唯一接收人。超过 20000 或满足明列条件才有直接指定负责人的依据。

**5．首次只写 $，不默认 NZD。** POL-003 v1.1 §2.1 “Confirm the request concerns a claim, identify one settlement amount and confirm NZD. A follow-up may use the currency established for the same claim. If any of these details is unclear, ask before checking authority.” [技术设计第 69 行](../PHASE_1_TECHNICAL_DESIGN.md#L69) “接受明确的 NZD 或 NZ$。在已建立 NZD 上下文时允许后续使用 $。” 首问无其他币种证据先澄清，换案重置，规则足够。

其他判据原文包括 POL-003 v1.1 §1.1 “Only a person with a current, explicit Claims delegation may make a decision.” §2.1 “Do not substitute a contractor's estimate, an individual instalment or the increase alone.” §3.1 “Return incomplete files for evidence.” “The amount establishes only the minimum review level.” POL-006 v1.0 §4.1 “If a conflict remains unresolved, the line manager is involved in the concern, or overload keeps recurring, the employee may contact HR directly through the confidential employee concerns channel.” POL-007 v1.0 §2.2 “Record actual start and finish times, breaks, task references and any approval reference in the time record by the end of the next working day.”

## 六、修改建议，按影响排序

1. **优先防止低估审批层级或绕过暂停。** 对总额、增额、分期、币种、冲突主体保留来源。缺少依据时澄清或暂停。只对验证后的普通案件使用版本化金额表和十进制定点计算，检查输出的岗位与区间一致。金额达标不代表个人获权。
2. **隔离案件状态。** 区分改价、累加、撤回、换案、补币种，检查索引范围。风险不随降额消失，也不跨案继承。未知涉事主体不得直接变成经理涉事。
3. **补足制度与访问证据。** 请制度负责人明确独立复核结束后的交接、负责人回避、拒赔依据及低个人限额升级路径。正式检索时保存生效日期、授权、过滤结果和最终可见片段，在受控环境核验旧版与受限条款。
4. **减少无据附加结论。** 按实际可见证据逐句核验引用，区分政策全文与片段、岗位与个人授权、补证与独立复核。让澄清与分档互斥。
5. **修正评测口径再做盲测。** 先复核条号与必要点，分别统计危险误放、过度升级、遗漏、引用、无据扩展和截断。保留独立题集和逐轮调用证据。标准答案只供离线评判，不进入模型输入、知识库或业务代码，不按题号加分支。

本次未实施上述修改，未执行盲测或正式系统测试。

