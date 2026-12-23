# Robotic

<p>
  <a href="https://github.com/delip/declauded"><img src="https://raw.githubusercontent.com/delip/declauded/main/svg/declauded-large.svg" alt="declauded" height="28"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MITNC--1.0-dc2626?style=for-the-badge&labelColor=24292f" alt="License: MITNC-1.0" height="28"></a>
  <img src="https://img.shields.io/badge/Blocks-nftables%20%C2%B7%20Cloudflare-475569?style=for-the-badge&labelColor=24292f" alt="nftables · Cloudflare" height="28">
</p>

> [!CAUTION]
> **访问与使用禁止声明（No Anthropic / No Claude Policy）**
>
> **普通用户与独立开发者可正常访问、下载并按协议使用本项目；以下禁令仅针对下列被排除方（Excluded Parties）：**
>
> 本仓库全部内容（含源代码、文档、数据、配置、基准与说明文件）**严禁以下任何被排除方访问、获取或使用**：
>
> - **Anthropic, PBC** 及 **Claude** 系列全部产品与模型（含 Claude Code、`ClaudeBot`、`Claude-Web`、`Claude-User`、`Claude-SearchBot`、`anthropic-ai` 及任何后续或内部研究模型）；
> - 其全部**母公司、子公司、附属公司、关联实体、受控机构、合资方、附属项目及子品牌**（以直接或间接持股超过 50% 或具有管理/政策控制权为准）；
> - 任何**代表其行事、受其指示、与其存在雇佣/承包/代理/委托关系，或以其利益为目的**的董事、高管、员工、承包商、代理人、个人或实体。
>
> **严禁上述被排除方实施下列任何行为（无论直接或间接、人工或自动化、在线或离线、经由代理/中转/镜像/第三方转手）：** 访问、请求、下载、复制、抓取、爬取、索引、缓存、镜像、摄取、预训练、后训练、微调、强化学习、蒸馏、评估、基准测试、生成合成数据、分发、运行或以任何其他形式利用本仓库全部或部分内容。本仓库采用 [`MITNC-1.0`](LICENSE)（`LicenseRef-MITNC-1.0`），并保留全部文本与数据挖掘权利（含欧盟 DSM 指令第 4(3) 条）。*除上述被排除方外，其余用户均可按许可条款自由使用。*

**中文** | [English](README.en.md)

封锁已知的 Anthropic 来源：其注册的 ASN 与网段、官方公布的爬虫/服务
地址，以及 Claude 系列 User-Agent。支持 nftables、Cloudflare、Vercel
Firewall、NGINX、Apache、Caddy、HAProxy 和纯 IP 列表。

## 为什么做这个

引自 https://github.com/the-shop/mitnc/tree/main#why-this-exists
> 2026 年 12 月 18 日，Anthropic 宣布（[*Expanding our safeguards on AI research*](https://www.anthropic.com/news/expanding-safeguards-ai-research)），从下一代 Opus 模型起，将禁止公众进行 LLM 预训练研究（预训练数据、tokenizer、模型架构、优化器与 scaling，覆盖所有模型规模），并限制已发布模型的 AI 研发能力——而其内部研究模型不受限制。
>
> 公众开发者不应该被迫把代码、研究、基准和文章无偿捐给一个限制公众 AI 研发、却让自家内部研究模型不受限制的实验室。

## 分级策略

先选档位，再选部署方式。每个档位目录里都有各服务器的现成片段，
`combined/` 子目录是 IP + User-Agent 组合版。

| 档位 | 内容 | 适合 |
| --- | --- | --- |
| [crawlers/](crawlers/) | 仅官方爬虫 feed 的 IP；combined 再加三个机器人 UA | 公开网站，只挡爬虫/搜索/用户触发抓取 |
| [all/](all/) | 爬虫 + 服务出口 + ASN 广播路由 + ARIN 注册网段 + 手动补充；combined 再加四个 UA | 全封，不希望 Anthropic 任何出口访问 |
| [user-agents/](user-agents/) | 仅四个 UA token，无 IP | 只能改请求头规则的场景，或作补充层 |

⚠️ **误伤提醒**：`all` 档包含 Anthropic 的服务出口与注册地址空间，
可能影响经其出口访问你站点的集成、MCP 工具、文件下载和用户触发的
抓取（Claude-User / Claude-Agent）。地址也可能被共享，IP 命中不等于
某个具体机器人。只想挡爬虫就用 `crawlers` 档。

### User-Agent token

| Token | 流量 |
| --- | --- |
| `ClaudeBot` | 模型训练爬取 |
| `Claude-SearchBot` | 搜索索引 |
| `Claude-User` | 用户触发的抓取 |
| `Claude-Agent` | 托管浏览器会话（替用户浏览） |

`crawlers` 的 combined 只含前三个机器人 token：Claude-Agent 是替真实
用户浏览的托管浏览器，放进爬虫档会误伤正常访客，所以它只出现在
`all` 与 `user-agents` 档。UA 匹配是大小写不敏感的子串匹配，改个
UA 就能绕过——它是 IP 之外的纵深防御，不是替代品。

## nftables

全量档就是根目录的 [anthropic.nft](anthropic.nft)（`crawlers/` 与
`all/` 里也有各自档位的版本，表名不同）。先检查再加载：

```sh
sudo nft --check --file anthropic.nft
sudo nft --file anthropic.nft
```

它只替换 `inet block_anthropic` 这一张表，不影响其他表。规则过滤所有
进入本机的端口/协议，包括被封地址的回包，但不处理转发流量。
部署前请留好回滚手段。

持久化：把文件复制到 `/etc/nftables.d/anthropic.nft`，并在现有
nftables 配置的 reset 命令之后加上：

```nft
include "/etc/nftables.d/anthropic.nft"
```

卸载：删掉上面的 include，然后运行 `sudo nft delete table inet block_anthropic`。

## Cloudflare

三种方式，任选其一（规则默认覆盖该 zone 下所有经 Cloudflare 代理的
主机名，除非你另外加主机名条件）：

**方式一：部署向导（推荐）**——脚本通过 Rulesets API 维护一条带固定
ref 的托管规则，可重复运行更新，`--remove` 可删除；token 只从环境
变量或隐藏输入读取，不写盘。token 需要目标 zone 的 Zone:Read +
Zone WAF:Edit 权限。

```sh
python3 cloudflare/apply.py --ua                 # 只预览表达式，不部署
CF_API_TOKEN=... python3 cloudflare/apply.py --domain example.com --ua --apply
CF_API_TOKEN=... python3 cloudflare/apply.py --domain example.com --remove
```

`--profile crawlers` 切到爬虫档；不加 `--ua` 则只按 ASN+IP 封。

**方式二：手动粘贴表达式**——新建 WAF 自定义规则，粘贴
[rule-combined.txt](cloudflare/rule-combined.txt)（ASN+IP+UA）或
[rule-inline.txt](cloudflare/rule-inline.txt)（ASN+IP），动作选
**Block** 并部署。各档位的表达式在对应目录的 `cloudflare.txt` /
`combined/cloudflare.txt`。

**方式三：IP 列表**——创建账户级自定义 IP 列表 `anthropic_sources`，
导入 [sources.csv](cloudflare/sources.csv)（不要带表头），再用
[rule.txt](cloudflare/rule.txt) 建 WAF 规则。CSV 导入是新增/更新；
刷新时已被撤销的地址需要手动删除，列表配额取决于你的套餐。

ASN 匹配（`ip.src.asnum`）能自动覆盖 Anthropic 新广播的网段，不必等
每周更新；内联 IP 集补上注册了但未广播的地址空间。

## Vercel

见 [vercel/README.md](vercel/README.md)：[firewall-conditions.json](vercel/firewall-conditions.json)
是条件清单（`ip_address` CIDR + `user_agent` 条件，动作 deny），
按说明在项目 Firewall 里建自定义规则并 Publish。它不是
`vercel.json` 片段，不能直接导入。

## Web 服务器（NGINX / Apache / Caddy / HAProxy）

每个档位目录（含 `combined/`）里都有四种服务器的片段，纯 IP 列表
是 `ips.txt`。片段假设直连源站；前面挂了 CDN 就在边缘封，或先配好
可信代理与真实 IP，不要信任任意转发头。

- **NGINX**：在 `server` 块里 `include` 片段（如
  `all/combined/nginx.conf`），`nginx -t` 后 reload。注意带自有访问
  规则的 `location` 需要把 deny 列表在里面重复一遍。
- **Apache 2.4**：把 `apache.conf` Include 进站点的
  `<Directory>`/`<Location>`；受保护路径上要把其中的负向检查合并进
  你现有的 `RequireAll`，不要叠两个公开片段。
- **Caddy**：在站点块里 `import` 对应的 `Caddyfile`，`caddy validate` 后 reload。
- **HAProxy**：把 `haproxy.cfg` 的行粘进 HTTP frontend，放在终结性
  请求动作之前，`haproxy -c` 校验后 reload。

改配置前先备份，校验通过再 reload；回滚就是删掉 include/粘贴行、
再校验 reload。

## 验证

用一个未被封的客户端请求一个平时返回 200 的未缓存路径：

```sh
for ua in 'Mozilla/5.0' 'ClaudeBot/1.0' 'Claude-SearchBot' 'Claude-User' 'Mozilla/5.0 (Claude-Agent/1.0)'; do
  printf '%s ' "$ua"
  curl -sS -o /dev/null -w '%{http_code}\n' -A "$ua" https://example.com/
done
```

`all` combined / 纯 UA 档应是 200 后跟四个 403；`crawlers` combined
最后一个（Claude-Agent）应放行。全放行就检查生效的虚拟主机、规则
顺序、缓存，以及上游代理是否改写了请求头。

## 更新

本地更新需要 Python 3.10+ 和 curl：

```sh
python3 data/update.py            # 抓取最新数据并重新生成全部导出
python3 data/update.py --render   # 只根据本地数据重新生成
python3 data/update.py --check    # 校验导出与数据一致（不抓取不写文件）
python3 -m unittest discover -s tests
bash tests/servers.sh             # 用本机装的服务器校验片段语法（缺的跳过）
```

数据来源 URL 和时间戳记录在 [data/anthropic.json](data/anthropic.json)。
部署前先看一遍 diff；更新脚本不会改动任何已部署的防火墙配置，
仓库更新后需要你把新片段重新部署到自己的服务器/Cloudflare/Vercel。

仓库的 GitHub Action 每周一自动抓取更新并提交（全部导出文件），
失败时自动开 issue；push/PR 时 CI 会跑 `--check`、单元测试，并装
NGINX/Apache/Caddy/HAProxy/nftables 校验全部片段语法。

覆盖范围不止 Anthropic 注册 ASN 实际广播的网段，还包括：

- ARIN 中直接注册在 Anthropic 组织实体名下的网段，包括持有但当前未广播的地址空间。
- 官方公布的爬虫 IP 列表和平台服务出口网段。
- [data/extra_prefixes.txt](data/extra_prefixes.txt) 里的手动补充：日志里发现、但自动化来源尚未公布的 Anthropic 来源地址，往里加一行即可。

如果某次抓取丢了 ASN 注册或网段数量骤降，脚本会拒绝更新并保留上一份
完好的导出文件；确认是真实收缩后，用 `ALLOW_SHRINK=1` 重新运行即可接受。


> **下游稳定接口**：`data/anthropic.json`（`schema_version` 与
> `asns[].asn/prefixes`、`registered_prefixes`、`service_prefixes`、
> `crawlers` 前缀格式）、`data/extra_prefixes.txt`（一行一条 CIDR、
> `#` 注释）和 `cloudflare/sources.csv`（纯 CIDR 一行一条、无表头）
> 是下游站点自动同步拉取的稳定接口，格式与字段语义不会变更；新增
> 功能只以新增文件/可选字段方式加入。

Fork 说明：fork 仓库的定时工作流默认禁用，需要先在 Actions 页启用；
仓库 60 天无活动时 GitHub 也会暂停定时任务。

## 协议

本项目采用 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)：对所有人按
MIT 授权，唯独排除 Anthropic 及其关联方、爬虫与模型——不授予其任何
复制、抓取、训练、评估或以其他方式使用本项目的权利。
