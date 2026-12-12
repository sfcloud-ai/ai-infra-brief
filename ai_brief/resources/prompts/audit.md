# 真实晨报私有审计包 v1.4


## T4 直连生产路由

Delivery-Transport: t4_direct_v1

Direct audit: read the expected audit.md SHA-256 from the original pinned launch inputs, outside the evidence directory, and pass it as --expected-audit-prompt-sha256 on every run. Direct cancellation audit: query T4 command-receipt once per distinct grant_command_id referenced by a not_dispatched source attempt, and never for successful-only grants. Pass those untouched control_observed responses through --grant-receipt outside the evidence directory. Match its original_grant_receipt_sha256 with the archived evidence. Independently read the settled T4 operation for each direct cancellation at the same native revision and pass each single-operation page via --retained-timing-status. Require the original result digest and the full retained reservation. When the original Research snapshot contains a measured subtotal, also read the settled Research operation at that same native revision and supply its single-operation page via --retained-timing-status. Do not create a replacement receipt or include private records in the public bundle.

仅在当期启动清单固定新版 T4 直连时，遵循已冻结的 delivery.md 中“T4 直连生产路由”；本节只覆盖旧传输方式，不改变取证、预算、审计和送达标准。

区分两次审核：Editor 操作仍开放时独立核对完整草稿，并签核匹配最终材料的哈希；Editor 结算后，使用原账本、正式规则和同一候选做正式审核。审计证据与候选原包绑定后直传 T4，交原 Delivery；不发企微。 直连期结算后的正式审核由 Audit 负责；候选或材料变动后重新审计，已经通过且输入未变时复用结果；Delivery 只核对已归档的正式结果。

首发直连的正式审计从已结算 Editor 的归档读回 stage-result.json、ai-brief-bundle.json、editor-review-request.json 和 checks/independent-fact-review.json。照原字节各存到私有审计包的 `stage_artifacts/<sha256>.json`。用同一 bundle 的 report.json 作 draft，审计摘要的 editor_publication 须由固定验证器输出，并由原 Delivery 核对操作、签核及包的摘要。禁止重新序列化原文件、替换页面或海报、手填审计摘要。

编辑首次交来完整私稿时即可逐篇预审事实。对照原始来源核对每条技术断言的适用版本、条件、执行时机及例外，并核对文章卡片、摘要、图中文字和替代文本。把异议连同具体文件、原文位置和适用边界立即交还仍在工作的编辑。复核变更后的文件，为事实通过的整套文件记录摘要值。Audit 随后按已结算的编辑结果运行正式审计，Delivery 只核对审计回执。

### 直连首发的编辑结算前诊断

收到仍在原授权内的 Editor 草稿后，另建私有诊断副本。复用冻结的研究原件、实际覆盖、原预算及适用的原生 source 取消回执；从候选包解码 report.json，逐字节比对当前 draft.json。用其 SHA-256 设置 inputs.draft_sha256，只在 model_calls 列已结算的 Research。使用本合同的原 audit-research 命令、冻结 audit.md 摘要及适用的原生回执参数。保留 stdout，核对其中的 inputs.draft_sha256 与同一候选一致。

结算前诊断预期退出 3，且唯一阻断为 model_stage_missing。原 Audit 先在不改稿的情况下排除诊断装包、冻结版本或回执读回错误，然后重跑同一稿。只有稿件自身问题才按具体页和证据退回原 Editor，由其只修问题部分并交回同一请求的新草稿。上游原证据未齐则如实报告阻断。对最终稿重跑诊断，并在独立事实核对后签核同一份完整候选。交付仍只采用 Editor 真实结算后的正式审计。结算后的稿件与原签核绑定。

## 当前跨仓发现合同（下一新期）

Coverage-Contract: daily_required_v2

使用本提示词冻结的新请求采用 `schema_version=1.4`、`coverage_contract=daily_required_v2`。原十九项固定检查继续保留，另加 `discovery_memory`、`discovery_scheduling`、`discovery_compute`、`discovery_data_path` 四项，分别审计显存容量/分层、共享调度隔离、计算吞吐/内核/驱动、通信数据路径。`source_matches` 的固定来源规则不因某个任意 GitHub URL 而放宽。冻结旧提示词的原包与续页仍按原合同审计，不改写历史。

元数据新增 `discovery`：`queries`（最多16条）、`backscan`、`followup`。每条查询保存 `id,family,mode,provider,query,since,until,source_id,attempt,response_sha256,result_limit,page,truncated,followup_of,results`；精确字段以同版本 research-audit.schema.json 为准。`source_id` 指向实际 GET 的既有 source 记录，保留 URL、原始 JSON/XML 响应哈希与预算 attempt_records；q 必须等于实际查询。不得把原生 web 工具搜索伪装成 GET、捏造 endpoint 或只存整理后的命中列表。同一 URL 重试保留同一 source ID 与累计 attempt_records，query 的 attempt 为1起始的实际尝试序号，response_sha256 绑定该次原响应；旧响应保存为 evidence/<sha256>.txt，旧 query 不改，追加新 query 与真实尝试，不拆 source 重置额度。当前窗口 `since=as_of-window_hours`、`until=as_of`；实际请求能表达的时间精度由 query 原样记录，候选日期仍单独核验。

支持 `github_search`：`https://api.github.com/search/repositories` 或 `/search/issues`，显式 `q`、`per_page<=20`、`page<=2`；结果取原 `items[].html_url`；`incomplete_results=true` 时保留原结果与取舍、标记 `truncated=true`，只能作为真实缺口，不能据此完成检查或宣称无结果。备用 `web_search` 为可用的 `https://www.bing.com/search?q=...&format=rss&count<=20`，保存完整原始 RSS；RSS 没有可靠总量，`truncated=true`。每个返回 URL 都有且仅有一条原序取舍，不能只保留喜欢的结果。错误 JSON、空白页、HTML/动态壳不能标为成功空结果；失败按原 source 状态、failure_kind、重试与计时记录。有限排名/分页完成不等于穷尽 GitHub。

每条结果记录 `url,repository_url,disposition,novelty,source_ids,event_key,reason,next_step,baseline_url`。canonical repository 为 `https://github.com/owner/repo`；结果与项目必须对应。`disposition` 沿用候选取舍并增加 `watch`；`novelty` 为 `new_event/new_evidence/old_discovery/unverified`。入选/更新绑定真实候选 event_key、相同决策及一手项目正文；新证据增量保留 baseline_url 及其原文。旧发现不能入选为今日事件；watch 必须写具体下一步。机器检查来源结构、原字节和关联，维护者身份、事实、业务相关性、benchmark 可比性仍由独立内容审查确认。

每个 discovery check 的 source_ids 恰好列出本问题族所有 current 查询的去重来源ID；成功完成至少有一条完整的有限搜索响应。`not_checked` 必须没有 current 操作；失败记录不能伪装空结果。未完成的前三类映射到模型服务页，数据路径类映射到硬件页，沿原待补页/缺口说明规则处理，其他已核验页可以继续。backscan/followup 记录 `status,reason`；实际执行为 performed，各最多两条查询、最多90天；预算不足为 budget_deferred，无待追踪项可用 followup.none_due。定向 followup 引用此前保留的结果 URL 或冻结历史来源，不能代替当前四类跨仓发现。

续页保留原 discovery 查询/候选记录前缀不变，追加真实补证，保留原输入和预算；coverage_resolution 也必须保存原阶段输出中的 discovery。摘要不公开私有查询和理由。Reports 继续核对可信审计器的声明、原 plan 哈希、完整检查集合和归档元数据；宿主不独立重跑检索或解析固定 Prompt，不能把这一边界说成宿主独立事实核验或防伪审计证明。

## 六主题整期交付

Group-Delivery: complete_six_topics_v1
Evidence-Package: streamed_whole_edition_v1

首发私有审计逐件核验来源、阶段输入输出、检查点和控制回执。跨文件累计字节不设上限。保留每份原件及其摘要。来源与阶段大文件单件上限为 20,000,000 字节，普通元数据单件为 2,000,000 字节。各次 T4 归档沿用宿主单次上限。

对于额外取得、未用于任何候选、必查项、状态说明或稿件的备用 PDF，在同一来源清单中按原 HTTP 结果、耗时和正文哈希入账。把原 GET 回执放入 `stage_artifacts/<result_sha256>.json`，以来源的 `archive_followup` 记录操作 ID、回执与正文哈希、正文字节数。待归档状态只描述 PDF 副本。原来源的状态仍为成功。归档岗另行分片存放并从宿主读回校验整份 PDF，保留对应回执。凡用于报道或覆盖结论的材料均须走原证据核验。

独立内容审查以研究阶段的原始输出和交接清单为准，逐篇核对入选事件、专题归属及状态来源。补齐来源覆盖后，保留原研究记录，下游可引用 coverage_resolution 中已经核验且补齐对应缺口的新来源形成状态说明。独立内容审查按报告清单校验六篇 Markdown 的 SHA-256，逐篇核对正文、来源归属与原文。读取 inference-engines.md 的 vLLM、SGLang、DeepInfer 三小节，逐节核实新闻、实际检查的无新增状态或已披露的具体缺口。三小节的结论及正文哈希随现有审查回执交给交付。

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

本合同供真实云端研究任务使用，不把本地 mock runner 改成真实生成服务。研究、编辑的正常产物仍通过既有报告仓库流程发布；审计包只用于核对输入、证据、选择和失败状态。

## 启用与适用范围

正式新日报采用 v1.3 完整覆盖合同；接入时核对同版本验证器、私有目录、原宿主发布许可及调用路径。仅合入代码或完成 relay CD 不算接入成功。`scope=new_daily` 只支持历史中尚无当日报告的 revision 1 新日报。同日修订、沿用既有条目与历史替换不在首版验收范围，不能改名成新日报；它们继续走既有修订和发布校验，不能宣称本审计已覆盖。历史 v1.0—v1.2 原件仍可只读核验，新的正式日报不能降级使用历史合同。部署、接入和实际生产验收分别记录。

## 保存范围与文件绑定

审计包放在任务的**私有目录**，不加入公开 Git 仓库、PR、Pages 或通知附件。原始来源文本、淘汰候选和运行信息不会因本合同获得公开授权。不要复制私人消息、凭据或无关数据。旧报告不补造当时没有保存的证据、模型版本或读取时间。

目录包含：

- `audit.json`：符合同一版本的 `schemas/research-audit.schema.json`。
- `candidates.json`：沿用 `candidates.schema.json`，真实记录使用 `mode=live`。记录实际核验的候选，包括最后淘汰项；搜索线索或读取失败不能冒充已核验候选，保留在来源/覆盖记录中。
- `history.json`：实际读取的 `ai-infra-reports/reports/index.json` 原字节，记录对应的完整 Git commit 与 SHA-256。
- `prompts/research.md`、`editor.md`、`sources.md`、`delivery.md`、`audit.md`：同一固定 Git commit 下实际读取的原字节，各自计算 SHA-256。不要把 main 的后续内容混入本期。
- `evidence/<source_id>.txt`：实际读取到的来源正文文本的 UTF-8 字节，计算内容 SHA-256。仅保存真实读取的范围，不把搜索摘要当正文，不声称这是完整网页或独立复现实验。候选的 `evidence` 采用该文本中一段短的逐字摘录，事实归纳另写 `summary`。
- `draft.json`：待发布的真实 `report.json` 原字节，记录 SHA-256；失败且尚未形成草稿时不创建，`draft_sha256=null`。

哈希针对文件原字节，不是重新格式化后的 JSON。完成后不可改动其中单个文件而继续沿用旧结果。`audit.json` 内的 Git commit 是任务记录的读取版本，验证器不联网确认其来源，不能把本地一致性检查冒充远程版本证明。最终正文、图片、索引、敏感信息检查仍由既有报告发布门禁及实际审校负责。

元数据、历史、候选、提示词和草稿各自最多 2,000,000 字节。单份文本来源与阶段大文件最多 20,000,000 字节。逐份按完整原字节验证 SHA-256、UTF-8 和候选摘录。单件超限时保留原包并报告错误。

## 新日报完整覆盖合同

以下十九项是两个覆盖版本共用的固定检查。仅历史冻结的 `schema_version=1.3` 必须声明 `coverage_contract=daily_required_v1`，并逐项填写以下十九个 `checks`。研究方向与来源检查相互补充，最终入选篇数不设配额。

- 六个方向：`model_serving`（模型服务与超配）、`hardware`（硬件）、`model_architecture`（模型架构）、`embodied_training`（具身训练）、`small_models`（小模型）、`inference_engines`（推理引擎）。
- 十三组来源：`vllm`、`sglang`、`deepinfer`、`vllm_blog`、`sglang_blog`、`lmsys_blog`、`deepseek_articles`、`deepinfer_articles`、`glm_blog`、`qwen_blog`、`glm_models`、`deepseek_models`、`qwen_models`。

`checked` / `no_qualifying_items` 引用对应来源组的实际成功读取。发现页、分页和时间范围由研究与内容审查核对；域名匹配不证明主题相关或窗口完整。一条引擎 PR 不能填满其他方向或博客检查。模型卡与博客分别记录，模型卡可补事实，不自动补齐文章覆盖。

`not_checked` 或遗漏必查项始终阻断新日报，不能作为“允许部分晨报”的例外。真实请求已发起但来源不可用时用 `failed`，引用累计尝试记录并填写 `failure_kind`：`transport`、`access_denied`、`unusable_response` 或 `incomplete_listing`。前两类须有真实失败源；后两类须保存实际收到的正文、空响应或已读分页的原始 UTF-8 字节与哈希，解释不能完成核查的范围。HTTP 200 空壳不等于成功研究；已失败的字节不能支撑入选事实。

采用 `coverage_policy=publish_verified_with_gaps` 时，真实失败可允许非零项部分晨报，事实、来源、去重、原预算及草稿绑定保持严格。`coverage_notice.checks` 完整列出失败项，subtitle 以 `部分晨报｜覆盖缺口：` 开头，按服务、硬件、架构、具身、小模型、引擎顺序列出受影响方向（来源组归入架构或引擎），以 `。` 结束后补充简明原因，最多 180 UTF-8 字节；相关正文逐项说明具体来源与未核验范围。未经检查不写成“无新进展”。完整覆盖时 notice 为 null。

v1.3 摘要带 `coverage_checked`、`coverage_unchecked`、全部 `required_checks`、固定输入版本/哈希（含 `inputs.draft_sha256`）和原 `limits`。原宿主核对这些绑定后，沿已授权流程继续独立内容审查、合入、Pages 验证与投递；审计程序本身只读，不新增发送动作。以下历史条款在与本节冲突时不适用于新日报。

## 研究、筛选与异常

- `sources` 对每次逻辑来源读取记录 URL、实际读取时间、可核实的发布时间、状态、尝试次数、耗时、内容哈希或错误。抓取时间不能填入发布时间；只用于覆盖核查的索引页允许 `published_at=null`，入选候选必须有可核实的事件发布时间。
- `checks.vllm`、`sglang`、`deepinfer` 分别记录三个引擎的代码变动覆盖；`vllm_blog`、`sglang_blog`、`deepseek_articles`、`deepinfer_articles` 分别记录官方博客/技术文章覆盖。每项引用真实读取记录并解释结果，不能用仓库已核查代替文章已核查。`no_qualifying_items` 需要实际成功读取，不从空候选列表推断。来源失败保留失败记录；只有明确的替代一手入口补齐了必需证据，才能将该项标为已核查。
- 每个候选恰有一条 `decisions`，写明 `selected`、`update`、`duplicate`、`insufficient_evidence` 或 `out_of_scope`、来源 ID 和具体理由。实质更新与重复项引用固定历史索引中已有的条目 ID；`update` 还应保留报告的 `update_of`，其引用必须属于同一历史 `event_key`；已报事件不能重新作为 `selected` 入报。内容比较和结论仍需研究者实际判断，不能只靠哈希判断同一事件。
- 非新闻的来源覆盖/静态规格条目单独记入 `status_entries`，绑定 `event_key`、实际读取的 `source_ids` 和说明。它们不能与新闻候选或历史事件混用，不要求伪造发布时间，不计入入选新进展数量；草稿中的每条状态记录必须绑定到成功读取的证据，不得带 `update_of`。不能把证据不足或过期新闻改名为状态条目绕过筛选。
- 开始运行前明确 `limits`：每来源/每模型阶段最多尝试次数、单操作总耗时上限、整轮时间预算。记录的尝试数包含首次请求，操作耗时包含等待和重试。不要事后提高预算来掩盖超限；按既有任务允许的有限重试执行，本验证器不会发起重试或修改调度。
- `model_calls` 分别记录真实研究和编辑阶段的结果、尝试次数、耗时及可见的模型标识。环境未暴露确切模型名或版本时使用 `null` 并填写 `unavailable_reason`，不得猜测。未完成、失败和超时不记录为成功；显式采用 v1.2 部分晨报政策时，已完成候选核验但覆盖不全的研究用下述独立 `partial` 状态。
- 合格候选为零、三家必需核查完成、研究和编辑成功且零项草稿完整时，才可给出零项成功。默认必需核查未完成会阻断；只有下述显式 v1.2 政策允许发布非零项部分晨报。真实模型失败、预算超限或缺草稿仍停在待处理状态，不进入发布步骤。

## 中断后的计时恢复

`schema_version=1.0` 保持原规则，所有操作耗时必须是实际数值。只有任务明确采用“缺失耗时告警、不单独阻止发布”政策时，才使用 `schema_version=1.1` 或继承该计时政策的 `1.2` / `1.3`：

- 原进程或计时记录丢失且无法从真实记录恢复时，来源或模型阶段的 `elapsed_seconds` 填 `null`，同时填写非空的 `timing_unavailable_reason`。不填 0、平均值、请求超时参数或整轮时间冒充实际累计耗时。已经记录的真实数值，特别是超限值，不得改成 `null`。
- 内容结果和计时分开记录。成功正文、哈希与实际读取时间仍可保留 `status=ok`；没有取得正文的请求不能因此变成成功。首次失败后重试被中断时，在错误中保留首次失败及后续结果未知的事实。尝试次数包含所有已发起请求，未知次数、缺少必需时间或缺少证据仍不能通过。
- 验证摘要通过 `warnings` 返回固定字段路径，并在有未知计时时返回 `budget_unknown=true`。这表示无法证明全部操作耗时合规，不代表零耗时或预算通过；未知耗时本身不阻断已核实内容。实测操作超限、尝试次数超限和整轮预算超限仍保持原阻断，事实、来源、覆盖、去重、成稿绑定和模型阶段要求不变。
- 此政策不授予额外重试额度。执行端在请求前持久记录尝试、起始时间和原预算，结束或中断时持久记录结果与实际耗时；限流按真实响应规定的时间退避。代理 CONNECT 拒绝、权限拒绝及原因未知的 403 不能当作普通瞬时错误自动重放；继续其他获准来源，保留具体覆盖缺口。验证器只读，不负责网络重试。

迁移已有失败包时，先保留原审计 JSON、原验证结果及文件哈希；在独立私有恢复记录中写明政策采用时间、原包位置/哈希和新验证器的完整 Git SHA。保留原研究 `prompt_commit`、五份实际使用的提示词、来源正文、读取时间、累计尝试数和原预算；不要为了匹配新验证器重写历史输入。只在新的审计记录中显式采用 v1.1 并说明真实计时缺口。新验证器版本单独记在恢复记录中，不冒充原研究版本；正式任务启用这种版本迁移后才应用于该任务。新日报仍使用同一新版本的规则与验证器。

## 历史 v1.2 的部分晨报合同

v1.0、v1.1 保持原覆盖门槛。只有任务明确采用“发布已核实条目，并公开说明覆盖缺口”的政策时，才使用 v1.2 的 `coverage_policy=publish_verified_with_gaps`。v1.2 必须填写 `coverage_policy`（也可为 `strict`）和 `coverage_notice`，不从升级版本推断政策同意。

- `checks` 继续如实记录 `failed` 或 `not_checked` 及原因，来源失败、原始错误与尝试数原样保留。已成功读取的其他来源可支撑独立核验的候选；缺失详情的候选排除，不能用标题或失败读取支撑入选结论，不能把缺口写成“没有更新”。缺口本身不授权额外请求或新一轮预算。
- 研究已真实完成现有候选的核验、选择和排除，仅因来源覆盖未完成而不能称完整研究时，`model_calls` 的 research 可写 `status=partial`、`partial_reason=coverage_incomplete`，并以非空 `error` 说明实际限制。真正未完成、崩溃、超时或输出无效的模型阶段仍用 `failed`/`timeout`，不能改名为 partial；editor 仍须成功。部分晨报至少有一个经完整证据核验的入选/更新条目，不能给零项报告套用此例外。
- `coverage_notice.checks` 必须恰好列出全部未完成的 check，无遗漏或重复；`coverage_notice.text` 是最终 report.json 的完整 `subtitle`，两者必须逐字一致。沿用报告仓库限制：最多 **180 个 UTF-8 字节**（不是 180 个中文字），不含控制字符或 `<`、`>`。开头固定为 `部分晨报｜覆盖缺口：`，依次列出未完成项的名称，以 `、` 连接并以 `。` 结束，然后补充具体缺失范围或原因。顺序及名称是：vLLM 代码、SGLang 代码、DeepInfer 代码、vLLM 博客、SGLang 博客、DeepSeek 文章、DeepInfer 文章。只列实际未完成的项。例如：`部分晨报｜覆盖缺口：vLLM 代码。后续提交页读取失败，未核验范围不代表无新进展。`
- 该 subtitle 在报告索引页可见，相关子文章正文也须说明实际范围；正文、海报与通知由原发布流程和内容审查继续核对。不要把诊断日志、代理信息或私有错误原文带入公开说明。覆盖完整时 `coverage_notice=null`，不能无故称为部分晨报。
- 结构、事实证据、时间、去重和草稿绑定要求不变；已知预算超限、实际模型失败、缺少阶段仍阻断。验证结果用 `readiness=partial`、`coverage_incomplete` 和固定字段路径的 warnings 表明范围有限；`budget_unknown` 仍只表示计时未知，不由覆盖缺口触发。退出码 0 不表示覆盖完整或已经投递。

恢复旧包仍遵守前述原件留存和版本迁移要求，在独立恢复记录中写明 v1.2 政策采用时间及新验证器 SHA。若旧研究仅因覆盖不全而被标 failed，必须基于真实已完成的候选产物说明改用 partial 的理由，并保留旧记录；不得掩盖真正执行失败。追加公开缺口说明时保存原草稿及哈希，并绑定新草稿。政策迁移/审校时间单独记录，不倒填为原研究或编辑时间；新增研究、重新执行或补充抓取继续受原累计预算约束。

## 执行验证

在已安装同一版本项目及锁定依赖的 Linux 环境运行：

`ai-brief audit-research /absolute/private/task-directory --expected-audit-prompt-sha256 <frozen-launch-audit-sha256>`

从独立冻结的启动输入取 SHA。若有直连的未执行授权，逐条追加 `--grant-receipt /absolute/private/receipt.json`，逐笔读取同一修订的原生结算状态，单操作页用 `--retained-timing-status` 传入。核对原结果摘要和完整保留的预约秒数。有历史计时小计时，追加同一修订的 Research 已结算单操作页到 `--retained-timing-status`。两类回执都保存在包外。

验证没有独立摘要的旧 Slack 留档时，仍可运行 `ai-brief audit-research /absolute/private/task-directory`。冻结策略为直连的档案必须明确传入独立冻结的审计摘要。

该命令只读文件、不联网、不发消息、不写投递账本。返回摘要不包含证据正文或模型信息：

- 退出码 `0`：文件/记录一致，`readiness=ready`、`zero_items` 或显式部分晨报政策的 `partial`；v1.1/v1.2/v1.3 还必须保留并报告 `warnings`，不能把带计时告警的结果说成预算全部合规，也不能把 partial 说成覆盖完整。
- 退出码 `3`：审计结构有效但有运行阻断，`readiness=blocked` 和具体阻断类别。
- 退出码 `2`：文件、schema、哈希、时间、引用或成稿绑定无效，不能继续发布。

所有结果均为 `delivery_allowed=false`。退出码 0 只允许在已有授权范围内继续内容审查，不是事实真实性、完整网站核查、已公开、已合入或已送达的证明，也不新增任何外发权限。环境不能运行验证器时保留包并报告该缺口，不宣称审计已通过，不用人工改为成功。

## v1.4 分层预算与按小时接续

metadata 和 summary 必须显式绑定 `budget_policy=successful_work_hourly_continuation_v1`。

仅在对应 T4 `research_plan_v4`（或旧计划已追加宿主批准的 recovery grant）、恢复策略和验证器已部署时启用；`1.0`–`1.3` 和原计划不可事后改写。v1.4 的覆盖版本由原冻结提示词标记决定：本版本新期为 `daily_required_v2`，包含全部二十三项 checks；旧冻结输入继续 `daily_required_v1` 的十九项检查。事实/草稿/提示词绑定以及 partial 条件均保留。

`limits` 精确包含 `source_attempts`、`model_attempts`（成功次数额度，各最多 2）、`source_attempt_seconds`（单次网络读取上限，最多 180 秒）、`model_stage_seconds`（成功阶段操作上限，最多 3600 秒）、`run_seconds`（累计成功操作耗时额度，最多 3600 秒），值必须与 T4 原计划或已批准 grant 所提供的有效预算逐项一致。旧计划恢复在独立归档记录采用时间、grant SHA、新验证器 SHA 与原输入 SHA，不修改原计划、原失败或原提示词。真实失败和 timeout 保留实际耗时及次数，但不扣成功额度；不能把未知结果标为失败释放额度。未知结果或未知耗时保守保留该操作原 reserved_seconds 与实际已知耗时两者中的较大额度，不补零。网络有限重试与阶段接续由 T4 原授权策略控制，按下一可执行小时 :20 恢复未完成任务，不绕过授权或无限热循环。

每条 source 和 model_calls 均须 `attempt_records`，长度等于 attempts；attempts 始终为历史授权尝试总数（包括已认证的未派发预留）而非成功计费次数。顺序保留所有实际尝试。共同字段为 `status`、`elapsed_seconds`、`error`、`reserved_seconds`（原 T4 操作真实预留，必须大于零且不超过对应类型上限；恢复旧记录逐项读回，不猜测）；null 时间必须另有 `timing_unavailable_reason`。来源 status 为 ok/failed/timeout/unknown/not_dispatched；模型还可 partial。成功 error 为空，其他状态保留具体原因。最后一项状态与累计记录一致。来源在前次结果及耗时均已知、原宿主授权和剩余额度成立时可再次读取，例如 HTTP 成功但仅取得动态空壳后补读渲染页面；同一来源保留全部尝试，原成功照常计费，后次未知耗时照常保留预留。模型同轮接续仍须原明确失败/超时已经核验；未知结果或计时不能直接重放。权限拒绝与外部写入结果未知不按普通网络波动重试。

source 累计 elapsed_seconds 包含请求、等待和退避，不与单次网络上限混用。model 累计 elapsed_seconds 保留所有实际尝试耗时，不因以前失败累计超过成功操作上限而阻断。成功操作本身超过相应上限仍阻断；网络超时作为失败事实保留，允许其他证据合规的非零项部分晨报。started_at、finished_at 与整轮墙钟时间保持真实，跨小时等待不消耗成功研究额度。summary 的 budget_accounting 分别列出 successful_attempts/seconds、failed_attempts/seconds、unknown_attempts、reserved_unknown_seconds 和 charged_seconds；run_elapsed_seconds 是实际跨小时墙钟，不冒称模型推理耗时。

模型每次尝试另有 `input_sha256`、`checkpoint_sha256`、`result_sha256`；后两者无产物时为 null。非 null 哈希对应私有包 `stage_artifacts/<sha256>.json` 的实际原字节，并随原研究 archive 持久保存、读回。恢复保留前次输入原件与哈希；补齐正文或证据可生成新 input artifact，明确记录新增证据与输入变化，不覆盖原输入。后一次 checkpoint_sha256 必须等于前次已保存 result_sha256，前次耗时必须已知；T4 原操作已 acknowledged、原检查点 stored 且成功额度与接续窗口许可成立后才能 reserve。不得用任意文件替代前次结果，也不得重放未知结果。此验证器只审核原记录，不自行发起重试或授予新窗口。

恢复后最终成功且其余检查成立，可通过审计。最终失败、成功额度超限、editor 缺失、未检查覆盖、草稿或事实证据不足仍阻断。模型输入尚待取证时不先启动模型计时；模型返回后立即保存真实结果与结束时间，后续协调/等待/归档单独记录。

### 已完成研究的覆盖补证

v1.4 的研究阶段因真实来源缺口完成为 `partial/coverage_incomplete` 后，后续获准读取可以补齐覆盖，无须重放已完成的模型阶段。保留原状态、错误、输入、结果、结束时间和累计预算；在该 model call 增加 `coverage_resolution: {"source_ids": ["实际补证来源ID"]}`，不把原 `partial` 改成 `ok`。

此路径要求原冻结覆盖合同的全部检查均有实际结果（v1 十九项、v2 二十三项），并保存原结果所绑定的原研究输出为 `stage_artifacts/<output_sha256>.json`。原输出须有真实 `failed` 检查、完整候选和来源尝试。当前候选不变，原尝试逐项保留。每个标为已补齐的原缺口都须绑定研究结束后成功读取的对应来源正文。整期六专题合同允许逐项补证，余下的真实缺口仍逐项写入覆盖说明。审计保留 `research_partial`，根据实际覆盖返回 `research_coverage_resolved` 或 `research_coverage_partially_resolved`。内容审查核实各来源的覆盖范围。

复用来源 ID 的补读必须追加实际计费尝试。若响应内容变化，旧正文另存为 `evidence/<原content_sha256>.txt` 并校验原哈希；未变化时复用原证据文件。原研究开始、结束和耗时须与审计运行区间一致，结束不能早于原输出中的来源读取时间。旧覆盖失败类型也须与当时对应来源记录一致。

该路径不授权新读取、不扩张预算，不支持用旧结果承接新候选，也不豁免失败阶段、未知操作、缺失检查、编辑或页级交付要求。草稿及公开覆盖说明随实际补证更新，审校时间另记，原件不覆盖。

发现线索的后续追踪以本次已保存查询结果或冻结 history 的 source_urls 为依据；这次合同不自动导入昨日未入选的私有 watchlist。需追踪未入选旧项目时，在本期有限回扫中重新取得真实命中并保存原响应，再进行 followup，不伪造历史或今日新事件。续页可为原 failed discovery source 追加实际尝试，旧查询和响应、原 source ID 与累计预算均保留；已发布页的检查和其他旧来源不变。

## 重点模型发布与超配评估（2026-11-17 新期规则）

本节适用于下一新期，不改写已冻结的旧期输入、预算、已发布内容或发送记录；保留原六主题、十三来源组、四类跨仓发现及所有证据、审计和去重门禁。不因本节新增未知 schema 字段或新增投递动作。

- 内容审校逐家核对 DeepSeek、Qwen、GLM/Z.ai 官方发布公告、博客与模型入口的实际检查范围；仅有 source group 记录或成功 HTTP 不证明发现链完整。仍使用现有覆盖合同，不伪造新的检查 ID。
- 检查总参数 30–80B、200–500B 高优先级模型是否进入候选及取舍记录；未知参数的重大发布也不能遗漏。已核验新模型不能仅因缺 benchmark、闭源或“纯开放权重”被静默过滤。
- 遇到日期冲突须能追溯交叉核验及最终采用依据，未解决明确待核验。不得填假时区/午夜，不把抓取时间当发布，不能将证据不足新闻改名 status_entries 绕过现有 schema。
- 对新模型核对 GPU 资源分配与隔离组件 + 权重共享 + kvcached 三层分析：共享前提、精度/内核/版本、状态布局与生命周期、TP/PP、native/managed 边界、预算与隔离风险；实际测试、官方声明、代码证据与推断分开。没有具体组合证据不可写“直接兼容/已支持”。
- 模型正式发布与部署评估证据分开：新闻事实已核验而兼容性未知时，可报道发布并明确具体适配缺口；不得因后者未知抹掉前者，也不放宽事实/时间/隐私/原包绑定门禁。


## 已过期但未派发的来源预留

仅在原调度授权已经过期、确实没有发出来源请求，并由原 Host 协议认证归档及结算后，来源可记录 `not_dispatched`。它不是失败、成功或已检查的覆盖，不得用它伪造响应或退款。`attempts` 统计保留的授权尝试，包括这类未派发预留；模型不得使用此状态。

- `attempt_records` 追加 `status=not_dispatched`、`elapsed_seconds=null`、非空 `error`/`timing_unavailable_reason`、原数值 `reserved_seconds`、`operation_id`、`not_dispatched_evidence_sha256`。保留原尝试顺序和全部前缀；取消仅计原保留预算、未知尝试和次数上限，不计真实失败或成功。后续重试须取得新的原始 grant，原 reservation 先按 Host 协议结算；重试真实 `retrieved_at` 不可早于未派发观察时间，按字段实际记录精度比较时间区间，同一精度区间不推断更细顺序；尾部取消观察不得早于最后真实读取，连续取消观察依尝试顺序保留。
- 证据保存为 `stage_artifacts/<sha256>.json` 原字节。结果为 `source_not_dispatched_v1`，包含 `request_id,operation_id,url,input_sha256,status,dispatch_started=false,source_requests=0,elapsed_seconds=null,reserved_seconds,observation_sha256,grant_command_id,grant_receipt_ts`。`input_sha256` 必须来自原 Host 的 GET URL canonical identity，保留原 URL 和原证据字节，不把原字符串散列冒充已排序归一化身份。
- 原观察文件 `artifact_kind=local_dispatch_observation_not_settlement`、`status=not_dispatched_grant_expired`，绑定同一 `request_id,operation_ids,dispatch_started=false,source_requests=0,command_id,receipt_ts,observed_at`。它只是本地观察，不能自称权威结算。观察时间不得早于其原回执；通常也不得早于回执后 60 秒；若原 grant lease 更早过期，结果还需 `grant_receipt_sha256`，对应完整原始 `!ai-research control-receipt ` 加 JSON 字节，由 Host 对账本验证，不能自报 lease。
- 取消后的有效来源结果仍是最近一次真实执行结果。若没有真实执行，`content_sha256=null,retrieved_at=null`、无响应证据，覆盖仍为未检查；真实失败后取消仍是实际失败，成功后取消可保留既有证据，但不可改变正文哈希、检索时间、发布时间、URL 等来源事实。只追加取消不能补齐原缺口。
- Discovery 保留取消 query，`response_sha256=null,results=[]`；含取消的 source 的每个保留尝试（含取消、真实成功、失败或超时）都必须绑定原 query 和 mode，不能只列末尾取消来隐藏前次失败。`backscan/followup` 各最多两次真实查询；取消保留预算与总记录限制但不算已执行辅助查询。

本节只作用于新冻结的提示词版本。既有任务冻结的提示词、原始 grant、结果与账本不得重写；本期兼容由已批准的协议及真实原证据承接。

原研究结果中的来源尝试前缀还须保留当时的观察时间；取消观察不得晚于原研究 finished_at，后续真正新增的尝试才可发生在其后。

含未派发记录的来源在 page successor 追加真实读取时，retrieved_at 还须不早于认证前一轮 finished_at，按记录精度比较。取消观察使用带秒和时区的 ISO 时间（T/t/空格分隔，Z 或 ±hh:mm），保留全部小数精度。旧冻结合同中不含取消的来源仍按原查询记录规则核验，不追补或改写原证据。


### 首发前追加模型证据（仅新版已批准协议）

同一首发轮次的普通失败恢复仍只接受前次 failed/timeout；前次 ok/partial 只能通过已验证的首发前增量续接。不得重置预算、覆写旧 attempt 或复用过期 grant。该路径必须保留 attempt 的 `prepublication_continuation_sha256`，指向 `model_prepublication_continuation_evidence_v1` 原始证明。

- 证明包含真实当前 operation_id、原 reserve/settle command 与 control_observed receipt 的 SHA 引用，以及每项新增来源的 source_id/attempt_index 映射；已知当前结果也必须保留其原结算回执。所有原字节置于 `stage_artifacts/<sha256>.json`，离线自洽不能替代 Host 对真实账本的最终许可核验。
- 输入 manifest 为 `model_prepublication_continuation_v1`，绑定原 result checkpoint、真实新增 evidence 和 payload。保留原输入原字节；payload 可仅列增量，但未列为新增的上下文必须与原输入一致，不得夹带未经证明的新来源。
- 首稿带 `findings.json#/source_records` 时，续接归档和审计包都保留原编辑输入、其引用的研究结果和该结果声明的 findings.json 原字节。用三者的 SHA 核对来源数和原正文摘要，再比对增量。保留原读取记录和计时字段。
- 当前轮次的 research 结果须声明并保留最终 candidates 文件，或现有包含 candidates 的真实研究输出；editor 结果须声明并保留最终 draft 原字节。失败后的同轮普通重试仍继承这些要求。后续已认证页面继续保留旧前缀，不用新稿覆写旧轮输出。
- editor-only 续接不能新增研究候选；必须从旧 editor 输入所引用且确属已保留 research attempt 的结果核对候选 items（不限制 notes 等无关元信息）。两阶段都续接时，editor 需实际引用产生最终候选的新 research 结果。仅 research 续接时，旧 editor 已声明输出必须仍能证明最终 draft，否则需要新的 editor 工作。
- 首次模型 attempt 的 recovery `checkpoint_sha256` 可为 null；run-level 归档 checkpoint 与模型恢复 checkpoint 不是同一字段。不得修改已冻结的历史前缀、原 result 内字段或账本。新续接必须指向真实上一模型 result，而不是擅自重写原输入。

本节仅供新提示词版本使用；历史冻结提示词和原文件保持原字节，不能为本期迁移重新序列化。
