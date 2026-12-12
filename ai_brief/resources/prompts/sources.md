# AI Infra 数据源与社区发现目录 v1.3


## T4 直连生产路由

仅在当期启动清单固定新版 T4 直连时，遵循已冻结的 delivery.md 中“T4 直连生产路由”；本节只覆盖旧传输方式，不改变取证、预算、审计和送达标准。

只有 T4 确认冻结输入且授权仍有效才执行取证。把原始响应和证明直传、核对并逐项结算，再以原请求交既有 Research。直连正式审计依赖可按 UTF-8 核验的原始来源正文。遇到只有 PDF 直链的候选时，优先用已批准的作者 HTML 或同版官方文字页；没有可核验的替代正文时，记录这项覆盖缺口。旧链路的完整 PDF 分片规则继续有效。

## 六主题整期交付

六篇的主题、顺序、article-id 和首发条件见同一请求冻结的[整期合同 audit.md](audit.md#六主题整期交付)。落实目录、候选原文及必要续页的取证。沿原检查点续跑，只查询仍缺证据的来源。区分成功读取、实际访问失败和尚未检查；用替代来源补证时保留原尝试和仍存在的缺口。

本目录供研究 Prompt 在每次真实研究前读取；是公开一手来源的发现入口，不是已经抓取的数据集。与 research.md、editor.md 一起版本管理，并读取同一仓库 ref。初次核验日期：2026-10-30；博客与技术文章入口补充核验于 2026-11-06。后续仍须检查页面可读性、官方归属和实际发布时间，不能把本次核验当成永久可用保证。

## 来源评估与使用方法

此前研究规则只有“官方发布、代码/PR、论文、基准”等来源类别，没有集中登记具体入口。本目录补齐重点硬件、三个推理引擎、模型架构、缓存系统、制造业具身与前沿小模型，优先少量可解释的一手源，不追求订阅数量。

- 组织主页、发布列表和模型索引用于发现；最终 `source_url` 落到具体官方技术文章、版本、PR、commit、技术报告或模型卡。读取正文及必要的实现/评测附件，不能拿索引页替代事件证据。
- 官方源也可能只有营销或缺少实验条件；“官方”不是自动入选理由。二手文章只作线索，不替代一手核验；论文须确认作者/项目归属，不能把整个论文分类订阅都当相关证据。
- 静态产品页和指南用于核对规格/兼容性，不因当天读取或页面更新就算新事件。博客、PR、release、模型卡的发布时间分别核实；PR 创建、合并与发布版本的日期不可互换。
- 博客/技术文章与 release/PR/commit 分开记录覆盖结果；只检查代码仓库不能声称博客已检查。每次记录读取成功、无合格变化、尚未读取或读取失败；迁移/失效时回到官方入口确认，不静默替换为第三方镜像。目录不可读、网络失败与无合格新项分别处理。
- 按 research.md 的 24 → 72 → 168 小时窗口和历史去重筛选；每次固定核查 vLLM、SGLang、LMSYS、GLM、Qwen 官方博客，DeepSeek/DeepInfer 官方技术文章、三个引擎代码变动，以及 GLM/DeepSeek/Qwen 模型入口；同时完成模型服务与超配、硬件、模型架构、具身训练、小模型、推理引擎六个方向的发现。选题按技术价值和需求相关性排序，有机制与实测的技术文章可以优先于零散 PR/commit；表中来源都不是固定产出配额。

## 官方入口与适用边界

本表是固定巡检入口，不是项目白名单，也不证明未知项目已被发现。每期另按 research.md 的显存容量与分层、共享调度隔离、计算吞吐/内核/驱动、通信与数据路径四个问题族做跨组织 GitHub 发现。通过真实的仓库/issue 搜索或结构化 web 搜索获取候选，再回到项目一手源码、维护者报告和 benchmark；不以组织名、热度或目标 GPU 型号排除发现。查询记录与固定来源覆盖分开审计，旧项目回扫和后续进展追踪遵守原预算、原日期和历史去重规则。

| source_id | 一手入口 | 关注点与过滤规则 |
| --- | --- | --- |
| `nvidia_gpu_specs` | [H100](https://www.nvidia.com/en-us/data-center/h100/) · [H200](https://www.nvidia.com/en-us/data-center/h200/) | 核对 SKU、显存、互联等静态事实；实际内核/精度支持仍需对应软件版本证据。Pro5500 原词保留，型号待核实，不映射为其他产品。 |
| `nvidia_technical_blog` | [NVIDIA 技术博客](https://developer.nvidia.com/blog/) | Hopper、推理内核、显存与带宽；只选有实现或评测证据的技术变化，排除纯宣传。 |
| `nvidia_mig` | [MIG 官方指南](https://docs.nvidia.com/datacenter/tesla/mig-user-guide/latest/) | 隔离、资源划分、硬件支持与限制；MIG 不等于显存超配。 |
| `tensorrt_llm` | [TensorRT-LLM 发布记录](https://github.com/NVIDIA/TensorRT-LLM/releases) | NVIDIA 推理优化及可替代方案；确认模型、GPU、版本和对比负载。 |
| `vllm_blog` | [vLLM 官方博客](https://vllm.ai/blog) · [完整归档](https://vllm.ai/blog/archive) | 固定核查机制、算子/库接入、融合、并行与服务性能技术文章；从正文追溯实现和 benchmark。当前文章可经页面的 View Markdown Source 核对 front matter 发布时间，不用 Git 提交时间代替。 |
| `sglang_blog` | [SGLang 官方博客](https://www.sglang.io/blog) · [LMSYS 历史博客](https://www.lmsys.org/blog/) | 固定核查内核融合、推测解码、缓存与端到端服务分析；历史入口作为补充，需确认作者与项目归属。区分真实生成、固定接受长度模拟和只计 decode 的测量。 |
| `lmsys_blog` | [LMSYS 博客](https://www.lmsys.org/blog/) | 与 SGLang 当前博客分别核查、按事件去重；确认作者和项目归属。 |
| `deepseek_research` | [DeepSeek 研究与动态](https://www.deepseek.com/news/) | 固定核查官方技术文章、模型机制和发布说明，沿正文读取原始论文与实现。API 生效时间不等于文章发布时间，重点厂商已核验的新模型发布按下文专项规则优先处理；单纯重传已有权重不视为新模型事件。 |
| `deepseek_infra_articles` | [DeepSeek 官方基础设施文章索引](https://github.com/deepseek-ai/open-infra-index) | 固定核查系统设计、算子库与推理基础设施文章，沿索引进入具体论文、技术说明和官方项目；索引年月或仓库更新时间不是文章精确发布时间。 |
| `vllm` | [发布](https://github.com/vllm-project/vllm/releases) · [PR](https://github.com/vllm-project/vllm/pulls) · [提交](https://github.com/vllm-project/vllm/commits) | 统一引擎文章内的小节：KV/状态、调度、适配、内核、正确性及性能回归；区分提案、合并和已发布。 |
| `sglang` | [发布](https://github.com/sgl-project/sglang/releases) · [PR](https://github.com/sgl-project/sglang/pulls) · [提交](https://github.com/sgl-project/sglang/commits) | 统一引擎文章内的小节：缓存、分离部署、内核与新架构；不照抄全部 changelog。 |
| `deepinfer` | [DeepInfer 官方仓库](https://github.com/deepseek-ai/DeepInfer) · [PR](https://github.com/deepseek-ai/DeepInfer/pulls) · [提交](https://github.com/deepseek-ai/DeepInfer/commits) | 统一引擎文章内的小节及官方技术说明入口：以当前 README、关联技术文章和实现支持矩阵核对 GPU、模型和离线/在线边界；不假定有稳定发布包或完整在线 KV/调度系统。 |
| `glm_blog` | [Z.ai 官方技术文章](https://z.ai/blog) · [官方站点目录](https://z.ai/sitemap.xml) | 与模型卡分别核查。入口返回 404、动态空壳或目录不完整时保留实际失败；从官方目录定位并读取具体文章。搜索摘要只作线索，旧文章不能证明当前窗口查全。 |
| `glm` | [zai-org 官方项目](https://github.com/zai-org) · [官方模型卡](https://huggingface.co/zai-org) | 从组织入口定位具体 GLM 模型、配置、报告与实现；核对架构及引擎适配，不将全组织动态入选。 |
| `deepseek_models` | [DeepSeek 官方项目](https://github.com/deepseek-ai) · [官方模型卡](https://huggingface.co/deepseek-ai) | 注意力/缓存机制、MoE、草稿验证和新架构；模型声明不等于三引擎均已实现。 |
| `qwen_blog` | [Qwen 官方博客](https://qwen.ai/research) · [历史官方博客](https://qwenlm.github.io/blog/) | 独立记录当前窗口的文章覆盖。2026-11-14 核验旧站官方迁移链接指向 qwen.ai/research；历史站仅用于历史溯源。HTTP 200 的 JavaScript 空壳不等于正文读取成功；须取得具体文章正文及日期，新站不可读时保留实际失败，模型卡只能补模型事实，不能代替博客覆盖或证明没有文章。 |
| `qwen` | [Qwen 官方项目](https://github.com/QwenLM) · [官方模型卡](https://huggingface.co/Qwen) · [官方博客](https://qwen.ai/research) | 新架构、部署与小模型；旧博客已提示迁移至 qwen.ai。新站正文不可读时明确记录，并以可读的官方模型卡/代码补证，不宣称该入口已检索成功。 |
| `lmcache` | [LMCache 官方仓库](https://github.com/LMCache/LMCache) | KV 生命周期、卸载、传输及引擎集成；不能据此推断不同模型可任意共享 KV。 |
| `isaac_gr00t` | [Isaac-GR00T 官方仓库](https://github.com/NVIDIA/Isaac-GR00T) | 具身训练/数据效率与部署资源；区分实验室、仿真、真实机器人及工厂证据。 |
| `lerobot` | [LeRobot 官方仓库](https://github.com/huggingface/lerobot) | 数据采集、训练/评测闭环和策略适配；只选与制造业操作及资源效率相关的变化。 |
| `openpi` | [Physical Intelligence 官方仓库](https://github.com/Physical-Intelligence/openpi) | VLA、微调资源和数据需求；说明机器人形态、任务与实机泛化边界。 |
| `gemma` | [Gemma 官方文档与模型卡入口](https://ai.google.dev/gemma/docs) | 前沿小模型的任务能力和部署成本；核对具体版本、尺寸、许可与质量基线。 |
| `microsoft_small_models` | [Microsoft 官方模型卡](https://huggingface.co/microsoft) | 仅跟踪 Phi 等相关小模型的具体卡片/报告，避免组织级噪声；不把自称 SOTA 当结论。 |
| `smol_models` | [Hugging Face 团队官方模型卡](https://huggingface.co/HuggingFaceTB) | SmolLM/SmolVLM 等小模型与数据效率；仅权重重传或采样配置变化通常不占正文。 |

## 尚未确认或需要逐次检查的事项

- **Pro5500**：初次核验未找到能够确认该精确型号的一手产品资料；不代表证明其不存在。继续保留用户原文，在取得确切产品页前不补写规格。
- **DeepInfer**：官方项目可确认为 `deepseek-ai/DeepInfer`，与 FlashInfer 是不同项目；按原文辨认外部库接入和引擎自研融合，不擅自替换项目名。硬件/模型支持和开源范围会变化，必须读取当期版本，不能将离线推理组件默认当作 vLLM/SGLang 等在线服务的等价替代。
- **发布时间精度**：部分 SGLang/DeepSeek 正文只公开日期，部分基础设施索引只公开年月。先查官方文章元数据或原始发布记录；无法确认带时区时间时保留已知精度并记为待核验线索，不编造午夜、时区，不以检索时间替代。当前候选 schema 要求完整时间戳，未补齐前不得伪造字段纳入候选，也不能把访问成功但时间待核验说成无合格新项。
- 本目录不新增爬虫、RSS、API 凭据、定时器或投递动作；本地 mock 仅将目录作为随包资源纳入实现指纹，不执行联网读取。真实晨报任务按 research.md 的明确要求读取目录；不得把“文件已打包”描述成“采集已接通”。

## 重点模型发布与超配评估（2026-11-17 新期规则）

本节适用于下一新期，不改写已冻结的旧期输入、预算、已发布内容或发送记录；保留原六主题、十三来源组、四类跨仓发现及所有证据、审计和去重门禁。不因本节新增未知 schema 字段或新增投递动作。

- 每期分别检查 DeepSeek、Qwen、GLM/Z.ai 的官方模型发布渠道：官网的新闻/发布页和技术博客、官方 GitHub 项目/release，以及官方 Hugging Face/ModelScope 权重和配置。官方社交公告用于交叉核对发布事实和时间，账号归属须从官网或已确认官方项目验证，不把同名账号或第三方镜像当官方。博客检查、发布公告检查和权重检查不能互相替代。
- 从本目录的厂商官网和官方组织入口继续定位当前发布渠道；渠道迁移、动态空壳、接口分页不全时核对其他官方入口，记录实际范围，不以一个旧列表证明没有新发布。不存在或未确认的渠道明确记为未知，不猜 URL。
- Qwen 的 [Research](https://qwen.ai/research) 可能返回 JavaScript 外壳。[官方英文文章接口](https://qwen.ai/api/v2/article/retrieval?language=en-US&type=qwen_ai) 返回列表与正文。按本期原始响应核对条目、正文和时间，中文文章及未能定时的记录分别注明范围。可用 [Qwen4-Max 文章](https://qwen.ai/blog?id=qwen4-max) 和[对应官方新闻稿](https://www.alibabacloud.com/en/press-room/alibaba-unveils-qwen4-max) 交叉核对具体事件。
- GLM 的博客入口失效或站点地图只列服务页面时，接着读取[智谱研究](https://www.zhipuai.cn/zh/research)和[官方更新记录](https://docs.z.ai/release-notes/new-released.md)。分别记录最新可见条目和可核验的范围；单篇旧文章不能补齐当期公告覆盖。
- 权重渠道逐家分页。Hugging Face 的 author 分别为 zai-org、deepseek-ai、Qwen，沿响应的下一页链接直到本窗口下界或列表结束，记录排序字段、页数和终止依据。lastModified 只反映公开模型的修改时间。ModelScope 的官方 HubApi.list_models 通过 PUT https://modelscope.cn/api/v1/models/ 查询，Path 分别为 ZhipuAI、deepseek-ai、Qwen，PageNumber 从 1 递增，PageSize 为 100。冻结的原生来源操作若只支持 GET，记录该列表的覆盖缺口和成功读取的其他渠道，保留原方法与预算。
- 引擎文章若只标日历日且没有时区，保留原文日期、精度和可能覆盖的区间。跨过窗口边界的文章标明时间待核验；引用的 PR 合并时间另记为代码事件。成功取得正文的文章不计作网络失败。
- 特别优先总参数 30–80B（含端点）和 200–500B（含端点）的新模型；MoE 必须同时记录总参数和激活参数，按总参数分组，不能把 A3B 等激活规模作为驻留权重大小。其他规模和参数未公开的重大发布仍检查，不因未落入两个区间而跳过。
- 区分公告发布、API 上线、架构公开、正式权重可下载和后续量化版本。闭源/API 模型也记录发布事实，但不据此声称能本地部署。
- 发布时间冲突时保留各来源日期、字段含义与时区精度，继续核对官网发布页、具体官方公告及权重首次发布记录。不得因单个 OG/模板日期直接淘汰重大已发现事件，也不得编造完整时间戳满足 schema。无法解决则交接为明确待核验事件及下一步，不写成无更新。
