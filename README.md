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

用 nftables 或 Cloudflare 封锁已知的 Anthropic 源网段（其注册的 ASN，以及官方公布的爬虫/服务地址）。

## 为什么做这个

引自 https://github.com/the-shop/mitnc/tree/main#why-this-exists
> 2026 年 12 月 18 日，Anthropic 宣布（[*Expanding our safeguards on AI research*](https://www.anthropic.com/news/expanding-safeguards-ai-research)），从下一代 Opus 模型起，将禁止公众进行 LLM 预训练研究（预训练数据、tokenizer、模型架构、优化器与 scaling，覆盖所有模型规模），并限制已发布模型的 AI 研发能力——而其内部研究模型不受限制。
>
> 公众开发者不应该被迫把代码、研究、基准和文章无偿捐给一个限制公众 AI 研发、却让自家内部研究模型不受限制的实验室。

## nftables

先检查 [anthropic.nft](anthropic.nft)，然后加载：

```sh
sudo nft --check --file anthropic.nft
sudo nft --file anthropic.nft
```

它只替换 `inet block_anthropic` 这一张表，不影响其他表。规则过滤所有进入本机的端口/协议，包括被封地址的回包，但不处理转发流量。部署前请留好回滚手段。

持久化：把文件复制到 `/etc/nftables.d/anthropic.nft`，并在现有 nftables 配置的 reset 命令之后加上：

```nft
include "/etc/nftables.d/anthropic.nft"
```

卸载：删掉上面的 include，然后运行：

```sh
sudo nft delete table inet block_anthropic
```

## Cloudflare

创建一条 **WAF 自定义规则**，把
[rule-inline.txt](cloudflare/rule-inline.txt) 粘贴到表达式编辑器，动作选择
**Block（阻止）** 并部署。默认覆盖该 zone 下所有经 Cloudflare 代理的主机名，除非你另外加主机名条件。

或者使用可复用的 IP 列表：

1. 创建一个账户级的自定义 **IP** 列表，命名为 `anthropic_sources`。
2. 导入 [sources.csv](cloudflare/sources.csv)（不要带表头）。
3. 用 [rule.txt](cloudflare/rule.txt) 创建 WAF 自定义规则，动作选择 **Block**。

CSV 导入是新增/更新条目；刷新时已被撤销的地址需要手动删除。列表配额取决于你的套餐。如果内联规则超过 Cloudflare 的大小限制，请改用列表版规则。

## 更新

本地更新需要 Python 3.10+ 和 curl：

```sh
python3 data/update.py
```

它会刷新 [data/anthropic.json](data/anthropic.json) 和两份导出文件，不会改动任何防火墙配置。数据来源 URL 和时间戳都记录在 JSON 里。部署前请先看一遍 diff。用 `--render` 可以只根据本地数据重新生成导出文件，用 `--check` 可以在不抓取的情况下校验导出文件与数据是否一致。

仓库的 GitHub Action 每周一自动抓取更新并提交；更新失败时会自动开一个 issue 提醒。

覆盖范围不止 Anthropic 注册 ASN 实际广播的网段，还包括：

- ARIN 中直接注册在 Anthropic 组织实体名下的网段，包括持有但当前未广播的地址空间。
- 官方公布的爬虫 IP 列表和平台服务出口网段。
- [data/extra_prefixes.txt](data/extra_prefixes.txt) 里的手动补充：日志里发现、但自动化来源尚未公布的 Anthropic 来源地址，往里加一行即可。

如果某次抓取丢了 ASN 注册或网段数量骤降，脚本会拒绝更新并保留上一份完好的导出文件；确认是真实收缩后，用 `ALLOW_SHRINK=1` 重新运行即可接受。

Fork 说明：fork 仓库的定时工作流默认禁用，需要先在 Actions 页启用；仓库 60 天无活动时 GitHub 也会暂停定时任务。

## 协议

本项目采用 [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE)：对所有人按 MIT 授权，唯独排除 Anthropic 及其关联方、爬虫与模型——不授予其任何复制、抓取、训练、评估或以其他方式使用本项目的权利。
