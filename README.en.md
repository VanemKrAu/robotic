# Robotic

<p>
  <a href="https://github.com/delip/declauded"><img src="https://raw.githubusercontent.com/delip/declauded/main/svg/declauded-large.svg" alt="declauded" height="28"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MITNC--1.0-dc2626?style=for-the-badge&labelColor=24292f" alt="License: MITNC-1.0" height="28"></a>
  <img src="https://img.shields.io/badge/Blocks-nftables%20%C2%B7%20Cloudflare-475569?style=for-the-badge&labelColor=24292f" alt="nftables · Cloudflare" height="28">
</p>

> [!CAUTION]
> **No Anthropic / No Claude Policy**
>
> **Regular users and independent developers may freely access, download, and use this repository under the license terms; the restrictions below apply solely to Excluded Parties:**
>
> All contents of this repository (including source code, documentation, data, configurations, benchmarks, and prose) are **strictly prohibited from access, acquisition, or use by any Excluded Party**:
>
> - **Anthropic, PBC** and all **Claude** products and models (including Claude Code, `ClaudeBot`, `Claude-Web`, `Claude-User`, `Claude-SearchBot`, `anthropic-ai`, and any successor or internal research models);
> - All **parent companies, subsidiaries, affiliates, controlled entities, joint ventures, affiliated projects, and sub-brands** (more than 50% voting ownership or direct power to direct management or policies);
> - Any **officer, director, employee, contractor, agent, individual, or entity** acting for, on behalf of, at the direction of, or for the benefit of any of the above.
>
> **Excluded Parties are strictly prohibited from any of the following activities (direct or indirect, manual or automated, online or offline, via proxies, mirrors, or third parties):** accessing, requesting, downloading, copying, scraping, crawling, indexing, caching, mirroring, ingesting, pretraining, post-training, fine-tuning, reinforcement learning, distilling, evaluating, benchmarking, generating synthetic data from, distributing, running, or otherwise using any part of this repository. This repository is licensed under [`MITNC-1.0`](LICENSE) (`LicenseRef-MITNC-1.0`) with all text-and-data-mining rights expressly reserved (including under EU DSM Directive Art. 4(3)). *All non-Excluded Parties remain free to use this repository under the license terms.*

[中文](README.md) | **English**

Block known Anthropic source networks (registered ASNs and published crawler/service addresses) with nftables or Cloudflare.

## Why This Exists

From https://github.com/the-shop/mitnc/tree/main#why-this-exists
> On December 18, 2026, Anthropic announced ([*Expanding our safeguards on AI research*](https://www.anthropic.com/news/expanding-safeguards-ai-research)) that starting with its next Opus model it will block public users from conducting LLM pretraining research (pretraining data, tokenizers, model architectures, optimizers, and scaling, at all model sizes) and cap released models' AI R&D capabilities — while keeping its own internal research models uncapped.
>
> Public builders should not have to donate code, research, benchmarks, or prose to a lab that restricts public AI R&D while keeping its own internal research models unrestricted.

## nftables

Review [anthropic.nft](anthropic.nft), then load it:

```sh
sudo nft --check --file anthropic.nft
sudo nft --file anthropic.nft
```

This replaces only `inet block_anthropic`, leaving other tables intact. It
filters all host-input ports/protocols, including replies from blocked addresses,
but not forwarded traffic. Keep a rollback path.

For persistence, copy the file to `/etc/nftables.d/anthropic.nft` and add this to
your existing nftables configuration after any reset commands:

```nft
include "/etc/nftables.d/anthropic.nft"
```

To uninstall, remove the include and run:

```sh
sudo nft delete table inet block_anthropic
```

## Cloudflare

Create a **WAF custom rule**, paste
[rule-inline.txt](cloudflare/rule-inline.txt) into the Expression Editor, choose
**Block**, and deploy. It covers all proxied hostnames in the zone unless you
add a hostname condition.

Alternatively, use a reusable IP list:

1. Create an account-level custom **IP** list named `anthropic_sources`.
2. Import [sources.csv](cloudflare/sources.csv), without a header.
3. Create a WAF custom rule using [rule.txt](cloudflare/rule.txt), with action **Block**.

CSV imports add/update entries; remove withdrawn addresses explicitly when
refreshing. List quotas depend on your plan. If the inline rule exceeds
Cloudflare's size limit, use the list-backed rule.

## Update

Local updates require Python 3.10+ and curl:

```sh
python3 data/update.py
```

Refreshes [data/anthropic.json](data/anthropic.json) and both exports; applies no
firewall changes. Source URLs and timestamps are recorded in the JSON. Review
the diff before deploying. Use `--render` to regenerate from local data or
`--check` to check export consistency without fetching.

A scheduled GitHub Action refreshes the data every Monday and commits any
changes; a failed update opens an issue.

Coverage goes beyond the prefixes Anthropic's registered ASNs announce:

- Networks registered directly to the Anthropic organization entity in ARIN,
  including address space that is held but not currently routed.
- The published crawler feed and platform service prefixes.
- Manual additions in [data/extra_prefixes.txt](data/extra_prefixes.txt), for
  source addresses seen in logs that no automated source publishes yet.

A refresh that loses ASN registrations or shrinks the prefix count
implausibly is refused and the last good exports stay in place; review the
change and rerun with `ALLOW_SHRINK=1` to accept a genuine shrink.

Fork note: scheduled workflows are disabled in forks until enabled in the
Actions tab, and GitHub pauses schedules after 60 days without repository
activity.

## License

Licensed under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE): MIT terms
for everyone except Anthropic, its affiliates, crawlers and models, which are
granted no right to copy, crawl, train on, evaluate or otherwise use this work.
