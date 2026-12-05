# 晨报图文投递契约 v3.1


## T4 直连生产路由

仅在当期启动清单固定新版 T4 直连时，遵循已冻结的 delivery.md 中“T4 直连生产路由”；本节只覆盖旧传输方式，不改变取证、预算、审计和送达标准。

首次认领先执行 client ALIAS day REQUEST，确认日期范围检查完整且为空，且 T4 无原任务、旧待入队操作和企微调度认领；不确定就先查账。认领后独立执行 inputs，收到 inputs_hash 持久化回执才交取证。只有原件与正式审核已归档且取得同范围许可证，才原样入队。Pages、企微正文和海报各自查实后才完成。历史 rN 不迁移。 领取前另查 control status，只在 not_found 时初始 claim；已有研究请求则续接原检查点。

### 冻结直连操作手册 本提示词版本只给已激活直连的新期固定；Slack 期保持上一个版本。

发 Research reserve 前，用当期固定 Brief 的 `preflight-research` 核对冻结输入。嵌套或精简来源传入 `--source-artifacts DIR`，只从按 SHA-256 命名的原件投影。Research 成功或部分结果入库前，复跑同一命令并绑定原 result 和 findings。发首版 Editor grant 前，对同一已结算 Research 的确切输入与输出追加 `--for-editor`，并通过 `--retained-timing-status` 传入从 T4 独立读取的 Research 已结单操作页。若有历史计时小计，同一修订还要加未派发操作的原生单操作页和原 grant，预约原额照计。保留摘要、未查项及首版不能刊发的事件键，按冻结覆盖合同判断能否接续。此检查不产生审签、发布许可或送达回执。

- 当期启动清单固定 Brief/Reports SHA、T4 入口和 SSH 别名、日期、原预算；transport 为 t4_direct_v1。只对尚未开始的当期使用。发现旧通道已启动时保留原路线，不双跑、不重写历史。
- 五角色调用同一 Reports SHA 的 scripts/direct-research-client.mjs。SSH 别名由本机配置提供，必须命中已验证主机密钥和专用受限入口。不在聊天、日志或参数中放密钥。Windows 使用二进制文件直传，不用文本管道。
- 控制：client ALIAS control REQUEST ABSOLUTE_COMMAND [ABSOLUTE_TIMING_RECEIPT]；保留原始 control_observed 回执，不重新编码或拼接。首次认领后，inputs 必须先结算。保留原 command_id、owner、epoch、revision 和预算。遇到未知先查询原指令和原操作的回执，不因断线派发第二份，不把未知当未开始。没有新鲜、绑定且未重放的 grant，不执行模型或来源。
- reserve 的原回执与计时文件分开保存。取证使用同一 Reports SHA 的脚本：direct-role-executor.mjs source ABSOLUTE_GRANT ABSOLUTE_TIMING OPERATION_ID URL。Research 走已有研究对话：先核对 T4 读回的冻结输入、续跑载荷及证据，再由已选定且空闲的 Research 对话自己用 client ALIAS research-claim REQUEST ABSOLUTE_GRANT ABSOLUTE_TIMING OPERATION_ID ABSOLUTE_FROZEN_INPUT [ABSOLUTE_FROZEN_PAYLOAD] 领取一次并立即开始。领取方就是执行方；不另开线程或二次派发。原生 stage-result.json 及其具名 outputs 不改写。
- 这个执行命令在 T4 对每个操作的原始授权只领取一次，随后立即发实际请求。角色使用 direct-role-archive.mjs ABSOLUTE_RECORD OPERATION_ID ARCHIVE_COMMAND_ID PREVIOUS_SHA ABSOLUTE_ARCHIVE 对 recorded 的证据核对正文 SHA-256 并生成原格式归档；空链用 head-none，已有链用 T4 head 的准确摘要。以 packed 的 result_sha256 和 elapsed_seconds 走原 settle；先 put 并核对 T4 已归档，才交下一阶段。重试只重送同一个归档 UUID 和完全相同的文件字节，不重新执行源站或模型。not_confirmed、只有空文件或回执丢失时只查询原操作、对账并保留未知，不重发已领取操作，也不把它写成零调用。不先领取再跨角色或跨工具自行派发。
- Research 在原操作目录用 direct-role-archive.mjs research ABSOLUTE_STAGE_RESULT OPERATION_ID ARCHIVE_COMMAND_ID PREVIOUS_SHA ABSOLUTE_ARCHIVE；打包器校验原 findings.json 和具名附件的字节、摘要、路径和操作绑定，再沿上述 put、读回、settle。部分结果保留原缺口和状态。
- 启动采用 T4 托管 Editor 时钟的新直连期时，先核对固定的 Brief 和生效的 Reports 都支持此协议。把 Brief Git 原件 `ai_brief/resources/editor-clock-v1.json` 作为额外固定输入加进当期 `plan.files`，按既有输入流程逐字节核对。每次 Editor reserve 只含一个操作，在 `args` 中附 `editor_clock_version: 1`，核对真实 grant 带同版本后交原 Editor。已结算的失败或符合资格的续作可在原预算内领取新的 reserve，绑定原操作和检查点。对未知操作先读回原结算。保留原账本和授权，读回只恢复已提交的计时原件。按旧协议冻结的请求沿用原 reserve 字段。
- 原命令纯读核对：`client ALIAS command-receipt REQUEST ORIGINAL_COMMAND_ID`。Audit 用这个入口独立取回 T4 的原授权摘要和结果；正式启动直连前必须证明所固定的 Reports 版本支持该能力，不以命令摘要代替回执摘要。
- 托管 Editor 的起点回执分别给出有效执行截止和当前租约。若需覆盖到结束提交，原 Delivery 在当前租约内按原流程为同一 owner 和 epoch 续租。续租不延长起点回执冻结的执行截止；终点仍未知时保留原预约，勿按估算实耗结算。
- 归档：client ALIAS put REQUEST OWNER EPOCH ABSOLUTE_ARCHIVE。随后 client ALIAS receipt REQUEST SHA 只读核对现有记录。确认未存且仍持有租约才可重送同 ID 同字节。以 head、manifest、file 读回原件，角色逐个直接交接已归档检查点。
- 拿到同一包的正式审计和许可后，Delivery 用固定 Reports 的包字节及 base 生成单父候选，分支名使用固定 `scripts/propose.mjs` 的 `publicationBranch(bundle.files, expectedBase)`。使用已安装 verified-git-push 的 `publish_gate.py` 及原保护规则完成精确候选的本地检查、独立审查、push、开 PR 与同 PR/head/base 的 validate.yml / validate。CI 已通过后使用 client ALIAS submit REQUEST OWNER EPOCH PERMIT_ID。T4 只读核对原包、PR、候选树和 CI 后入队一次，不能创建分支或 PR。随后仍经现有 Git 门禁 squash 合并同一候选；T4 等待实际合入及 Pages 读回。再用 client ALIAS publication REQUEST 查原件、Pages 与企微回执；不得并行运行旧 Slack stage/submit。
- 首版签核后若 Reports main 已推进，先只读核对原 PR 未合入，已有 PR 须确认已关闭且未合入。保留原 bundle、审计和 permit 的所有字节。只把原发布成员投影到 main 的新后继 SHA，使用该 SHA 生成单父候选、分支和派生索引，并按同一 Git 门禁重验候选及 CI。调用 `client ALIAS submit REQUEST OWNER EPOCH PERMIT_ID NEW_BASE_SHA` 后核对 T4 返回的新基线和原 bundle 摘要。T4 从 GitHub 验证祖先关系、原 PR 状态和新 PR，已入队的同一期仅能在仍等待合并时替换 PR 的指针。需预先确认支持该状态的回退版本。
- 同日修订仅用于当日首版已走直连、已验证上一版 Pages 对应原包且送达已结算的日期。已有更正尚未完成时先对账。针对同一更正原包同样先经过现有 Git 门禁及确切 PR 的 validate，再使用 client ALIAS revise REVISION_REQUEST COMMAND_UUID PREVIOUS_BUNDLE_SHA ABSOLUTE_BUNDLE 直传完整更正原包；固定修订 SHA、命令 ID 和原包文件，只重送同一 ID 同字节。成功入队后，仍通过原 Git 门禁 squash 合并同一 PR，再用 client ALIAS publication REVISION_REQUEST 查 Pages 和修订通知回执。修订使用其原授权，旧 Slack 首发的历史期沿原通道。
- 完成的证据是日期总览、六篇与横版海报上线，以及原企微群正文和海报各自 sent。入队、PR、Pages 或旧 Slack 消息都不等于企微送达。只报告实际覆盖，未知先查账，不盲重试。 直连期结算后的正式审核由 Audit 负责；候选或材料变动后重新审计，已经通过且输入未变时复用结果；Delivery 只核对已归档的正式结果。

没有直连授权有效期、明确未派发的可验证结算、模型续跑原始回执和日期范围检查能力，不能切换。对于已过期且绝对未派发的来源操作，保留未派发观察和未经改写的 control_observed 原始回执，证据使用 grant_transport=t4_direct_control_v1，grant_receipt_ts 来自 T4 的 direct_grant.issued_at，归档 SHA-256 原件。丢失回执且不能证明没开始时保持 unknown。切换前对原件、认领、归档响应丢失、原审计与许可、受限入口、入队、Pages 证明和 2/2 送达跑同一条隔离演练；用模拟外部接口，禁止发正式企微。切换后只对尚未启动的下一期生效。待核对的旧链路证据留存可查；既有日期不切换。 结果、观察和原授权回执必须同在 settle 引用的同一个 research_archive_v1 JSON 文件中，作为三个 files 条目；不用 ZIP 或 gzip。


## 六主题整期交付

当日日报首次对外发布时，六个专题按下表的固定顺序和 article-id 组成同一期。每个专题都要有经核验的事件或有来源支撑的状态说明；综合页「推理引擎」同时覆盖 vLLM 与 SGLang。

固定主题、顺序与稳定 article-id：

| 主题标题格式 | article-id | 必查内容 |
| --- | --- | --- |
| 模型服务与 GPU 超配：具体问题或进展 | model-serving-gpu | 独立权重、KV/运行状态、池化调度、多租户隔离、成本与 SLO |
| 硬件与算力平台：具体变化及适用条件 | hardware-status | GPU/异构硬件、通信/RDMA、存储路径；原始型号与实验条件 |
| 模型与架构：具体机制变化 | model-architecture-status | GLM/DeepSeek/Qwen 等模型卡及技术文章，MoE、状态/KV、引擎适配 |
| 制造业具身智能训练：具体训练方案或进展 | embodied-training | 训练论文/正文、数据与控制流程、实验机器人/任务、复现及工厂落地条件 |
| 前沿小模型：具体模型及质量成本边界 | small-model-status | 总权重与激活参数分开，任务质量、精度、延迟/吞吐、显存、硬件及实现 |
| 推理引擎每日变动：具体工程主题 | inference-engines | 同篇 vLLM、SGLang、DeepInfer 三小节；代码与博客分别核查 |

主题是必须研究的范围，不是必须凑出的六条新闻。每页正文依次包含：实际问题与例子；本次变化及原始日期/版本；核心机制与数据/控制流程；与现有实现区别；实验硬件、调优基线、负载、指标及限制；工程成熟度与复现条件；交付价值和下一步；原始来源与具体 PR/commit。适用时配原创机制图。完整核查确无合格新项，可简述实际检索窗口与结果；未查完不能写成无新项。

发现页/列表只是入口。发现相关候选后必须续读正文、PR 说明与实际 diff、论文和模型卡，核验日期、变更状态及后续 revert；有合理候选不得仅因已有其他栏目可发而停止。引擎 release 成功不等于 commits/PR 已覆盖。入口异常时记录实际失败，在既有权限下尝试官方网页/API/raw Git、论文或项目官网等能回答同一事实的可用入口；不得绕过明确权限拒绝，也不得将未尝试记作访问失败。

某个来源访问失败时，记录原操作、已尝试的替代来源、缺口及其对结论的影响。每条入选事件须引用本专题研究或跨仓发现所核验的主源原文；状态说明须引用本专题查实的官方来源或发现查询。论点与来源的语义关联由事实审查核对。六个专题均有依据且至少有一条核实的新事件或重要更新时，可以带缺口交付；审计把完整声明绑定到草稿副标题。整期都是状态说明时，须完成全部来源检查。尚无正文依据的专题保留为内部待补页，不生成占位 URL。

缺页时保留原 report_date、检查点、来源和已经完成的正文，交给下一责任角色继续。研究或编辑准备消耗模型次数前，核对冻结计划、原账本中的剩余次数、续作资格和时间。材料尚缺且这次会用尽该阶段可用次数时，先补取来源并保留已有正文。材料齐全且有可用次数时立即交给该阶段。下一次定时触发（例如下一小时的 :20）先读原账本，再按实际余额接续。交付角色在六篇正文和对应证据齐全后走整期入口，首发报告采用 schema_version=1.0、revision=1 和完整 articles 清单，报告省略 page_delivery 和 revision_notice，审计元数据省略 page_scope；跨日按原请求核对，次日任务照常运行。

恢复对话或接班时，先读最新用户授权和现有任务检查点、角色交接、操作回执。收到任务或目标变更时把当前目标与禁止项、唯一负责人和下一动作写入本期原交接记录。审查或写入完成后随即登记候选 SHA、审查和操作回执。用实际工作区、审查记录和发布状态核对进度。已有匹配回执则接下一步；结果未知先对账；候选变更后核对审查覆盖。角色初始化说明只说明职责。仍有未完成目标时继续执行获准步骤，遇到阻断报出具体缺失项。

正常运行以冻结的输入为准。研究和编辑交接六页的证据与正文清单；首次群发前由审计核对整期，随后由发布器核验文章文件和投递回执。

长期文字格式为**本期每篇子文章的子标题及对应 Pages URL**，同一条顶层消息附**一张横版分区总海报**。不是整期一个主题标题，也不是逐篇另发多张图片。文字不另加各篇摘要；海报分区承载各篇的精简文字说明或架构说明；完整机制、实验条件、限制、来源和详细图解回到报告站阅读。此契约不授予发送、建仓库、改定时任务、部署或扩权的权限。

## 首次投递

按候选清单核对独立内容审查回执中的六篇正文哈希与引擎三节结论。正文或哈希变化时把变更交原审查角色复核，沿当日入口继续。

派发编辑前，核对原输入含 `request_id`、`stage`、`sources` 和已结算的研究结果。每项来源指向原操作、结果和响应正文摘要。首份完整私稿出现时即请独立审计角色预审，预留同一次编辑操作内修稿和复核的时间。事实签核绑定最后一版正文、卡片、摘要和图片后，由 Editor 结算后交 Audit 运行正式程序；Delivery 核对原审计回执后再申请发布许可。

从 2026-11-19 报告日起，首次实际群通知须包含六个稳定文章链接。首次发送前发生修订时，对即将发送的修订版核对同一清单及正文回执。已发送后的修订沿用原更正和更新规则。

首次图文通知引用六个已核验的文章 URL，沿用当日入口与原请求。审计认定某些来源有缺口时在日报中保留完整的晨报说明；缺页时继续内部交接。实际重要修订依既有修订通知规则处理。相同页及内容哈希已送达则跳过；未知上传/发送先按原操作对账。

## 顶层图文消息

首行使用 `AI Infra 晨报 · YYYY-MM-DD` 保留机器识别标识；空行后按 `report.json` 的 `articles` 原顺序列出每篇子标题，下一行只放该篇已核验的完整 URL，各篇间空一行。无编号、无 Markdown 列表标记，不追加摘要段。例：

```text
AI Infra 晨报 · YYYY-MM-DD

模型服务与 GPU 超配：本期经核验的子标题
https://sfcloud-ai.github.io/ai-infra-reports/YYYY-MM-DD/model-serving-gpu/

硬件与算力平台：本期经核验的子标题
https://sfcloud-ai.github.io/ai-infra-reports/YYYY-MM-DD/hardware-status/

模型与架构：本期经核验的子标题
https://sfcloud-ai.github.io/ai-infra-reports/YYYY-MM-DD/model-architecture-status/

具身智能与训练：本期经核验的子标题
https://sfcloud-ai.github.io/ai-infra-reports/YYYY-MM-DD/embodied-training/

小模型：本期经核验的子标题
https://sfcloud-ai.github.io/ai-infra-reports/YYYY-MM-DD/small-model-status/

推理引擎：本期经核验的子标题
https://sfcloud-ai.github.io/ai-infra-reports/YYYY-MM-DD/inference-engines/
```

同一条顶层消息直接附一张 Slack 托管 PNG/JPEG 海报。原机器人路径使用 `file_share`；固定身份的 `notice_connector` 路径允许实际 history 不含 subtype，或为 `file_share`，不得补造字段。发布工具关闭链接/媒体 unfurl，不添加 section accessory 或额外 attachments。实际读取必须证实子标题、链接与原生附件可见，离线模板不能替代真实连接器结构验证。

文字经实际 relay 渲染后不超过 1,900 UTF-8 字节，使全部子标题与完整 URL 保持在一片中。过长应在发布前精简同一 report.json 中的标题，不截断 URL，不设计跨消息长文重组，不擅用第三方短链。

报告站使用独立仓库，每天只有一份当前网页：日期总页为 `/YYYY-MM-DD/`，子文章为 `/YYYY-MM-DD/<article-id>/`，公开图片为 `/reports/YYYY-MM-DD/assets/<name>`。对外链接、canonical、站内导航、搜索结果和新通知正文不含 `/rN/` 版本段，不在界面展示“修订版”。引擎动态按真实内容组织，不为了栏目制造空文章；消息直接链接每篇子文章，不必额外放日期总页。网页修正后仍使用相同日期和文章入口，不复制一套版本网页。

旧 `/YYYY-MM-DD/rN/` 及其文章 URL 只保留兼容跳转，不保留旧正文；仍存在的文章跳到相同 article-id 的稳定 URL，已移除文章跳到该日期总页。跳转壳使用 noindex 和稳定 canonical，不进入导航或搜索。未知日期、非法路径不得被通配跳转伪装成有效页面。Git 历史和原发布证据继续保存；公开网页合一不表示删除发送记录或覆盖已绑定原包。

`revision`、`request_id`、原文件哈希、提交和发送账本仍是内部发布与去重身份，不能从无版本的公开 URL 推导或重置它们。报告、子文章、图片与去重索引必须对应同一获准内容；网页哈希、内部 revision 增加或 URL 迁移本身不决定重发；经内容审查的 `schema_version: "1.1"` 与 `revision_notice` 按下述修订策略产生独立通知。

## 发布先于通知

1. 完整内容经过证据、隐私和公开范围审查，在指定报告仓库合入。Git 合入不等于 Pages 上线。
2. 站点构建、发布成功，记录发布 commit、内部报告版本和稳定规范 URL；实际读取日期总页、子文章、图片、根 publication.json 及当前报告源/清单，核对实际内容、哈希与同一发布提交。迁移时还须实际验证旧版本 URL 跳到正确稳定入口，且导航和搜索只出现当前内容。HTTP 成功状态、空页面、登录页或错误页都不能单独作为验证依据；访问范围须适合消息接收者。
3. 只有上述验证成功，已获授权的通知步骤才可发送。发布失败、链接未验证、版本不符或访问范围不明时，停留在待发布状态并报告具体失败，不假称链接可用。
4. Pages 首次上线前，既有完整正文仅作明确选择的过渡兜底，主要内容不得再次藏在线程 MD。兜底不固化为长期标准，不增加长期分段协议，也不自动改当前调度。上线后临时故障默认暂停通知；不能未经核对另发同一期的“成功”消息。

## 海报承载信息

一张横版总海报按本期子文章分区，用少量可读文字概括关键机制、判断或架构关系，不是装饰图。不把密集技术笔记拼成长图，不用绿色整页底色。保留影响判断的条件；不同模型独立权重。没有可靠数值时画结构说明，不编造性能柱状图。完整证据和限制放在对应子文章，海报与站内报告版本一致。

只接受消息自身 `files` 中的一张 PNG/JPEG，最多 2,000,000 字节，满足实际 `images.validate_file` 对 MIME、filetype、工作区、文件 ID、访问模式和可信下载地址的校验。SVG 须先栅格化并检查移动端可读性。网页预览、文件链接、Block Kit image、线程图片、无合格标题的独立图或后补附件不能替代原生海报。

上传/共享后读取实际消息：上传工具的身份可能不等于固定发送者。现有 `forward_images` 和 `files:read` 必须已经有效；格式变更不等于开启权限。工具不能形成合格顶层图文事件时，明确报告不支持，不伪造文件 ID 或回执。

## 校验、回执与去重

- Slack：从已认证工作区和固定目的地读取消息，核对 sender、顶层、未编辑、规范标题、完整 URL 和单张附件 ID。支持的 blocks 必须包含相同可见正文；fallback 有 URL 而 blocks 仅有摘要或不可验证控件时，不能宣称可见内容合格。
- 本仓库的 `prepare_article_notice_preview`、`prepare_notice_preview` 和旧原生 `check_received_notice` 保留历史版本 URL 的默认契约，不是新稳定 URL 发布能力。定时链路显式构建并校验稳定 manifest，历史已绑定通知仍按原版次、原字节和原账本验证，不将旧意图改写为稳定 URL。新日报使用已经部署并验证的报告仓库发布器与 scheduled_delivery 路径，不能通过手改旧模板、清单或已绑定字节绕过校验；实际部署尚不支持稳定路径时报告具体阻断，不退回生成新版本网页。离线模板始终为`delivery_allowed=false`、`publication_status=not_checked`；不访问 Pages、不上传图片，也不是 Slack API 参数。历史校验仍须提供实际认证得到的 `read_context={channel_id, team_id}`，已有 channel/team 字段必须一致。
- 核对历史原生连接器时，向 `check_received_notice` 传入与部署状态一致的 `notice_connector`：精确用户、App、工具归属、报告站根 URL 和启用截止游标。实际用户、App、无 bot_id、未编辑顶层消息、可见正文与回退文字、归属块、同一期全部文章 URL 及单张附件所有者均须通过校验。分项标题、顺序、数量及 URL 逐项匹配同源构建的 notice.json，不仅检查域名。工具自动加入归属，调用方不手动补写。只有通过全部校验才从企微正文移除工具归属。配置和结构细节见 `integrations/slack_wecom/NOTICE_CONNECTOR.md`；未启用该配置不能假定连接器消息会被转发。
- 新报告的当前源使用 `reports/YYYY-MM-DD/` 下的 report.json、articles 和 assets；从相同源生成稳定 `/reports/YYYY-MM-DD/notice.json` 与发布证明。内部 `/reports/YYYY-MM-DD/rN/notice.json`、publication-proof.json 可按已部署协议保留为当前证据的技术别名，不能因此生成第二套网页或版本化公开文章链接。绑定正文、文章清单、原报告和海报 SHA256、构建 commit；历史原包及旧回执不改写。转发器只读配置中固定的报告站，证据读取禁止重定向且不携带 Slack 凭据，前后读取 publication.json 核对 commit；访问失败保留消息和游标，不能当成非法消息跳过。网页兼容跳转不放宽机器证据读取规则。清单读取设总期限，未知写入仍禁止自动重发。
- 校验返回真实 Slack ts 与 `auto:<ts>`，始终保留 `wecom_status=not_checked`、`publication_status=not_checked`。标题匹配、附件元数据通过、离线假传输成功均不代表企微送达或网页可访问。
- 企微：已有权限的执行者核对对应 relay 请求的文字和图片状态，文字 `parts_sent == parts_total`、海报为 `sent`；再在获准目的地检查可见内容、顺序和图中文字。缺回执、`partial`、`failed`、`unknown` 均不算完整成功。
- 通知账本继续关联内部报告版本、原 request_id、发布 commit、海报摘要、目的地与真实 Slack ts，保留原日期和版次去重关系；历史连接器的原版次 URL 映射与原机器人源消息去重记录不重置。同一期换 ts、附件 ID、网页路径或内部版本都不重置原发送意图。同日重要修订使用新 rN 请求，按经过审查的 `revision_notice` 发送短文，普通维护以网页更新结束。未知结果先核对已有回执，不自动重发、补发历史，不靠编辑旧消息期待补转发。

## 责任边界

云端任务读取同一 commit 的研究、编辑及本契约；本地应用的演练仍是 mock runner；Slack 发布工具、relay、报告仓库机器人和 Pages 发布是独立步骤。更新契约不会自行修改定时任务、生产服务或权限，也不把离线模板接成真实发布器。真实 Slack→企微联调须在明确授权的测试范围进行。

回归采用合成消息、合成图片和假传输，验证标题、blocks、URL、精确身份、图片计划、版次与源消息去重。报告站和机器人在独立报告仓库接入。relay 继续使用原 SQLite 账本并保存独立连接器身份摘要与版次映射；原时间戳来源键兼容旧版。启用时保留游标与历史，不重置投递状态。

分项通知海报采用原字节契约：上传前核对本地实际字节的 SHA256 与已发布 manifest 一致，并使用已验证不会改写字节的原生上传路径。正式生产路径未经实测不能宣称支持；不得以像素相同替代字节摘要。历史原生连接器读回后必须下载该实际 file ID 的原图字节并传给 `check_received_notice`，不符则停止并核对，不能换 file ID 重发。企微转发器必须在任何文字发送前先验证海报，复用同一份已验字节；partial/unknown 不得报成功。

## 同日修订通知

首次发布继续使用完整标题列表和原海报。首次通知后，事实纠错 `correction` 或重要新增 `material_update` 发送一条日期、简短说明与稳定日期页链接；排版、链接维护与措辞调整 `maintenance` 更新网页，记录 `web_only / skipped` 零发送。说明非空单行，最多 600 UTF-8 字节，概括首次发布以来仍有效的重要变化。完整修订包使用 `schema_version: "1.1"`、递增 revision 和新 `morning-YYYYMMDD-rN`，由原 Publisher→scheduler→relay 执行；首次尚未发送时最新版本仍承担完整首发。已进入发送边界的原请求与未知回执保留，后续请求不重复尝试未知的同一文字。编辑与接入细节见同 commit 的 [editor.md](editor.md#同日修订与通知)。

## 重点模型发布与超配评估（2026-11-17 新期规则）

本节适用于下一新期，不改写已冻结的旧期输入、预算、已发布内容或发送记录；保留原六主题、十三来源组、四类跨仓发现及所有证据、审计和去重门禁。不因本节新增未知 schema 字段或新增投递动作。

- 对照审计通过的最终 report/文章/海报，确认高优先级 DeepSeek、Qwen、GLM/Z.ai 新模型（尤其总参数 30–80B、200–500B）没有在投递阶段被标题裁剪或隐去。发布、API、架构、权重状态及 GPU 资源分配与隔离组件 + 权重共享 + kvcached 的条件化判断与正文一致。
- 不在投递阶段自行研究或补写兼容性，不把“待验证”改成“可部署”。仍沿原 Pages→T4 正式链路、原日期与分项去重，不为模型事件新增频道、订阅、定时器或重复通知。
