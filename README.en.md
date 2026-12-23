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

Block known Anthropic sources: its registered ASNs and networks, the
published crawler/service addresses, and the Claude User-Agent tokens.
Exports for nftables, Cloudflare, Vercel Firewall, NGINX, Apache, Caddy,
HAProxy, and plain IP lists.

## Why This Exists

From https://github.com/the-shop/mitnc/tree/main#why-this-exists
> On December 18, 2026, Anthropic announced ([*Expanding our safeguards on AI research*](https://www.anthropic.com/news/expanding-safeguards-ai-research)) that starting with its next Opus model it will block public users from conducting LLM pretraining research (pretraining data, tokenizers, model architectures, optimizers, and scaling, at all model sizes) and cap released models' AI R&D capabilities — while keeping its own internal research models uncapped.
>
> Public builders should not have to donate code, research, benchmarks, or prose to a lab that restricts public AI R&D while keeping its own internal research models unrestricted.

## Profiles

Pick a profile first, then a deployment target. Each profile directory
holds ready-made snippets per server; its `combined/` subdirectory adds
User-Agent matching on top of IP matching.

| Profile | Contents | For |
| --- | --- | --- |
| [crawlers/](crawlers/) | Official crawler-feed IPs only; combined adds three robot UAs | Public sites; block crawling/search/user-triggered fetches |
| [all/](all/) | Crawlers + service egress + announced routes + ARIN-registered networks + manual extras; combined adds all four UAs | Full block; no Anthropic egress at all |
| [user-agents/](user-agents/) | Four UA tokens only, no IPs | Header-only setups, or an extra layer |

⚠️ **Collateral damage**: the `all` profile includes Anthropic's service
egress and registered address space, which can break integrations, MCP
tools, file downloads, and user-triggered fetches (Claude-User /
Claude-Agent) coming from that egress. Addresses can be shared, so an IP
match does not identify a specific bot. Use `crawlers` if you only want
the robots gone.

### User-Agent tokens

| Token | Traffic |
| --- | --- |
| `ClaudeBot` | Training crawl |
| `Claude-SearchBot` | Search indexing |
| `Claude-User` | User-triggered fetch |
| `Claude-Agent` | Hosted browser sessions (browsing for a user) |

The `crawlers` combined rules carry only the three robot tokens:
Claude-Agent is a hosted browser acting for a real user, so it belongs
only in the `all` and `user-agents` profiles. UA matching is a
case-insensitive substring check and trivially spoofed — defense in
depth behind the IP rules, not a replacement.

## nftables

The full profile is [anthropic.nft](anthropic.nft) at the root
(`crawlers/` and `all/` carry their own, with distinct table names).
Review, then load:

```sh
sudo nft --check --file anthropic.nft
sudo nft --file anthropic.nft
```

This replaces only `inet block_anthropic`, leaving other tables intact.
It filters all host-input ports/protocols, including replies from blocked
addresses, but not forwarded traffic. Keep a rollback path.

For persistence, copy the file to `/etc/nftables.d/anthropic.nft` and add
`include "/etc/nftables.d/anthropic.nft"` to your nftables configuration
after any reset commands. To uninstall, remove the include and run
`sudo nft delete table inet block_anthropic`.

## Cloudflare

Three options; rules cover all proxied hostnames in the zone unless you
add a hostname condition.

**Wizard (recommended)** — maintains one managed WAF rule (fixed ref)
through the Rulesets API; rerun to update, `--remove` to delete. The
token comes from the environment or a hidden prompt and is never written
to disk. It needs Zone:Read + Zone WAF:Edit on the target zone.

```sh
python3 cloudflare/apply.py --ua                 # preview only
CF_API_TOKEN=... python3 cloudflare/apply.py --domain example.com --ua --apply
CF_API_TOKEN=... python3 cloudflare/apply.py --domain example.com --remove
```

`--profile crawlers` switches to the crawler profile; without `--ua` it
blocks by ASN+IP only.

**Manual expression** — create a WAF custom rule and paste
[rule-combined.txt](cloudflare/rule-combined.txt) (ASN+IP+UA) or
[rule-inline.txt](cloudflare/rule-inline.txt) (ASN+IP), action **Block**.
Per-profile expressions live in each directory's `cloudflare.txt` /
`combined/cloudflare.txt`.

**IP list** — create an account-level custom IP list named
`anthropic_sources`, import [sources.csv](cloudflare/sources.csv)
without a header, and build a WAF rule from [rule.txt](cloudflare/rule.txt).
CSV imports add/update; remove withdrawn addresses explicitly when
refreshing. List quotas depend on your plan.

ASN matching (`ip.src.asnum`) covers newly announced Anthropic routes
automatically between refreshes; the inline IP set adds registered but
unrouted space.

## Vercel

See [vercel/README.md](vercel/README.md):
[firewall-conditions.json](vercel/firewall-conditions.json) is a condition
checklist (`ip_address` CIDRs + `user_agent` conditions, action deny) to
transcribe into a project Firewall custom rule and Publish. It is not a
`vercel.json` fragment and cannot be imported directly.

## Web servers (NGINX / Apache / Caddy / HAProxy)

Every profile directory (including `combined/`) has snippets for all
four servers, plus a plain `ips.txt`. Snippets assume a direct origin
connection; behind a CDN, filter at the edge or configure trusted proxies
and real client IPs first — never trust arbitrary forwarded headers.

- **NGINX**: `include` the snippet (e.g. `all/combined/nginx.conf`)
  inside a `server` block; `nginx -t`, then reload. Locations with their
  own access rules need the deny list repeated inside them.
- **Apache 2.4**: Include `apache.conf` inside the site's
  `<Directory>`/`<Location>`. On protected paths, merge its negative
  checks into your existing `RequireAll` instead of stacking snippets.
- **Caddy**: `import` the `Caddyfile` inside a site block;
  `caddy validate`, then reload.
- **HAProxy**: paste the `haproxy.cfg` lines into an HTTP frontend before
  terminal request actions; validate with `haproxy -c`, then reload.

Back up configs first, validate before reloading; rollback is removing
the include/pasted lines and reloading again.

## Verify

From an unblocked client, request an uncached path that normally
returns 200:

```sh
for ua in 'Mozilla/5.0' 'ClaudeBot/1.0' 'Claude-SearchBot' 'Claude-User' 'Mozilla/5.0 (Claude-Agent/1.0)'; do
  printf '%s ' "$ua"
  curl -sS -o /dev/null -w '%{http_code}\n' -A "$ua" https://example.com/
done
```

`all` combined / UA-only should print 200 followed by four 403s;
`crawlers` combined should let the last one (Claude-Agent) through. If
everything passes, check the active virtual host, rule order, caches,
and whether an upstream proxy rewrites the header.

## Update

Local updates require Python 3.10+ and curl:

```sh
python3 data/update.py            # fetch fresh data, regenerate all exports
python3 data/update.py --render   # regenerate from local data only
python3 data/update.py --check    # verify exports match data (no fetch/write)
python3 -m unittest discover -s tests
bash tests/servers.sh             # syntax-check snippets (skips missing servers)
```

Source URLs and timestamps are recorded in
[data/anthropic.json](data/anthropic.json). Review the diff before
deploying; the updater never touches deployed firewall configuration, so
after a repository update you redeploy the snippets yourself.

A scheduled GitHub Action refreshes weekly and commits all exports,
opening an issue on failure. CI on push/PR runs `--check`, the unit
tests, and validates every snippet with NGINX/Apache/Caddy/HAProxy/
nftables installed.

Coverage goes beyond the prefixes Anthropic's registered ASNs announce:

- Networks registered directly to the Anthropic organization entity in
  ARIN, including address space that is held but not currently routed.
- The published crawler feed and platform service prefixes.
- Manual additions in [data/extra_prefixes.txt](data/extra_prefixes.txt),
  for source addresses seen in logs that no automated source publishes yet.

A refresh that loses ASN registrations or shrinks the prefix count
implausibly is refused and the last good exports stay in place; review
the change and rerun with `ALLOW_SHRINK=1` to accept a genuine shrink.


> **Stable downstream interface**: `data/anthropic.json` (its
> `schema_version` and the `asns[].asn/prefixes`, `registered_prefixes`,
> `service_prefixes`, and `crawlers` prefix formats),
> `data/extra_prefixes.txt` (one CIDR per line, `#` comments), and
> `cloudflare/sources.csv` (plain CIDRs, one per line, no header) are
> pulled automatically by downstream sites. Their formats and field
> semantics will not change; new features arrive only as new files or
> optional fields.

Fork note: scheduled workflows are disabled in forks until enabled in
the Actions tab, and GitHub pauses schedules after 60 days without
repository activity.

## License

Licensed under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE): MIT
terms for everyone except Anthropic, its affiliates, crawlers and
models, which are granted no right to copy, crawl, train on, evaluate or
otherwise use this work.
