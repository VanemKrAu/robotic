#!/usr/bin/env python3
"""Refresh Anthropic source data and render the nftables/Cloudflare exports."""

import argparse
import ipaddress
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data/anthropic.json"
# Optional manual supplement: one prefix per line, "#" comments allowed.
# Use for Anthropic source addresses observed in logs that none of the
# automated sources publish yet.
EXTRA = ROOT / "data/extra_prefixes.txt"
SOURCES = {
    "organization": "https://rdap.arin.net/registry/entity/AP-2440",
    "asn": "https://rdap.arin.net/registry/autnum/{asn}",
    "routing": "https://stat.ripe.net/data/announced-prefixes/data.json?resource=AS{asn}&min_peers_seeing=10",
    "crawlers": "https://claude.com/crawling/bots.json",
    "services": "https://platform.claude.com/docs/en/api/ip-addresses.md",
}


def utc(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)


def timestamp(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def networks(values):
    result = set()
    for value in values:
        network = ipaddress.ip_network(value, strict=True)
        minimum = 8 if network.version == 4 else 12
        if not network.is_global or network.is_multicast or network.prefixlen < minimum:
            raise ValueError(f"Refusing non-public or overly broad prefix: {value}")
        result.add(network)
    return sorted(result, key=lambda n: (n.version, int(n.network_address), n.prefixlen))


def collapsed(values):
    parsed = networks(values)
    return [
        str(network)
        for version in (4, 6)
        for network in ipaddress.collapse_addresses(n for n in parsed if n.version == version)
    ]


def fetch(url):
    return subprocess.run(
        ["curl", "--fail", "--silent", "--show-error", "--location",
         "--proto", "=https", "--proto-redir", "=https",
         "--connect-timeout", "15", "--max-time", "60", url],
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout


def fetch_json(url):
    return json.loads(fetch(url))


def service_prefixes(markdown):
    section = re.search(
        r"^## Outbound IP addresses\s*\n(.*?)(?=^## |\Z)", markdown, re.M | re.S
    )
    if not section:
        raise ValueError("Service documentation has no Outbound IP addresses section")
    blocks = re.findall(r"^```[^\n]*\n(.*?)^```[ \t]*$", section[1], re.M | re.S)
    values = [line.strip() for block in blocks for line in block.splitlines() if line.strip()]
    if not values:
        raise ValueError("Service documentation supplied no source prefixes")
    return [str(network) for network in networks(values)]


def crawler_prefixes(feed):
    utc(feed["creationTime"])
    values = []
    for entry in feed["prefixes"]:
        if len(entry) != 1 or next(iter(entry)) not in ("ipv4Prefix", "ipv6Prefix"):
            raise ValueError(f"Unexpected crawler prefix entry: {entry}")
        key, value = next(iter(entry.items()))
        if ipaddress.ip_network(value, strict=True).version != int(key[3]):
            raise ValueError(f"Wrong address family in crawler entry: {entry}")
        values.append(value)
    if not values:
        raise ValueError("Crawler feed supplied no prefixes")
    return [str(network) for network in networks(values)]


def registered_prefixes(organization):
    """Networks registered directly to the Anthropic organization entity.

    These cover address space Anthropic holds but may not currently route
    (or routes only in part), which the BGP view alone would miss.
    """
    values = []
    for network in organization.get("networks", []):
        for cidr in network.get("cidr0_cidrs", []):
            address = cidr.get("v4prefix") or cidr.get("v6prefix")
            if address is None or "length" not in cidr:
                raise ValueError(f"Unexpected registered network entry: {network}")
            values.append(f"{address}/{cidr['length']}")
    if not values:
        raise ValueError("Organization record supplied no registered networks")
    return [str(network) for network in networks(values)]


def extra_prefixes():
    if not EXTRA.exists():
        return []
    values = []
    for line in EXTRA.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            values.append(line)
    return [str(network) for network in networks(values)]


def refresh():
    organization = fetch_json(SOURCES["organization"])
    asns = set()
    for record in organization["autnums"]:
        if record["startAutnum"] != record["endAutnum"]:
            raise ValueError("Unexpected ASN range in organization record")
        asns.add(record["startAutnum"])
    if organization["handle"] != "AP-2440" or not asns:
        raise ValueError("Missing Anthropic organization/ASN registrations")
    records = []
    for asn in sorted(asns):
        registration = fetch_json(SOURCES["asn"].format(asn=asn))
        registrant = any(
            entity["handle"] == "AP-2440" and "registrant" in entity.get("roles", [])
            for entity in registration["entities"]
        )
        if not registrant or registration["startAutnum"] != asn or registration["endAutnum"] != asn:
            raise ValueError(f"AS{asn} is not registered to Anthropic")
        response = fetch_json(SOURCES["routing"].format(asn=asn))
        if response["status"] != "ok" or response["status_code"] != 200:
            raise ValueError(f"Routing query failed for AS{asn}")
        routing = response["data"]
        if int(routing["resource"]) != asn:
            raise ValueError(f"Routing response does not match AS{asn}")
        observed = min(utc(routing["query_endtime"]), utc(routing["latest_time"]))
        prefixes = [
            entry["prefix"] for entry in routing["prefixes"]
            if any(utc(t["starttime"]) <= observed <= utc(t["endtime"])
                   for t in entry["timelines"])
        ]
        records.append({
            "asn": asn,
            "name": registration["name"],
            "observed_at": timestamp(observed),
            "prefixes": [str(network) for network in networks(prefixes)],
        })
    crawlers = fetch_json(SOURCES["crawlers"])
    created = utc(crawlers["creationTime"])
    if datetime.now(timezone.utc) - created > timedelta(days=120):
        print(
            f"Warning: crawler feed is stale (created {crawlers['creationTime']}); "
            "check whether Anthropic moved it",
            file=sys.stderr,
        )
    return {
        "schema_version": 1,
        "updated_at": timestamp(datetime.now(timezone.utc)),
        "sources": SOURCES,
        "routing_min_peers_seeing": 10,
        "asns": records,
        "registered_prefixes": registered_prefixes(organization),
        "crawlers": crawlers,
        "service_prefixes": service_prefixes(fetch(SOURCES["services"])),
    }


def render(data):
    if data["schema_version"] != 1:
        raise ValueError("Unsupported data schema")
    utc(data["updated_at"])
    asns = [record["asn"] for record in data["asns"]]
    if (not asns or len(set(asns)) != len(asns)
            or any(type(asn) is not int or not 1 <= asn <= 4294967295 for asn in asns)):
        raise ValueError("Expected unique, valid ASN numbers")
    routes = [prefix for record in data["asns"] for prefix in record["prefixes"]]
    if not routes or not data["service_prefixes"]:
        raise ValueError("Refusing an empty routing or service dataset")
    registered = data.get("registered_prefixes", [])
    extra = extra_prefixes()
    sources = collapsed(
        crawler_prefixes(data["crawlers"]) + data["service_prefixes"] + registered + extra
    )
    all_prefixes = collapsed(routes + sources)
    sets = []
    for version in (4, 6):
        members = [prefix for prefix in all_prefixes if ipaddress.ip_network(prefix).version == version]
        block = f"    set source_ipv{version} {{\n        type ipv{version}_addr\n        flags interval\n"
        if members:
            block += "        elements = {\n" + ",\n".join("            " + p for p in members) + "\n        }\n"
        sets.append(block + "    }")
    nft = (
        "# Generated from data/anthropic.json; update with data/update.py.\n"
        "# Add first so replacing this table also works on the initial load.\n"
        "add table inet block_anthropic\n"
        "delete table inet block_anthropic\n\n"
        "table inet block_anthropic {\n" + "\n\n".join(sets) + "\n\n"
        "    chain input {\n"
        "        type filter hook input priority -10; policy accept;\n"
        "        ip saddr @source_ipv4 counter drop\n"
        "        ip6 saddr @source_ipv6 counter drop\n"
        "    }\n}\n"
    )
    asn_set = " ".join(str(asn) for asn in sorted(asns))
    rule = (
        "(\n"
        f"  ip.src.asnum in {{{asn_set}}}\n"
        "  or ip.src in $anthropic_sources\n)\n"
    )
    inline = rule.replace("$anthropic_sources", "{\n" + "\n".join("    " + p for p in sources) + "\n  }")
    if len(inline.encode("utf-8")) > 4096:
        print("Inline Cloudflare expression exceeds 4096 bytes; use sources.csv and rule.txt", file=sys.stderr)
    return {
        ROOT / "anthropic.nft": nft,
        ROOT / "cloudflare/sources.csv": "\n".join(sources) + "\n",
        ROOT / "cloudflare/rule.txt": rule,
        ROOT / "cloudflare/rule-inline.txt": inline,
    }


def sanity(previous, data):
    """Refuse a refresh that shrinks coverage implausibly.

    A source changing shape or going half-empty must fail the run and keep
    the last good exports, not silently unblock address space. Set
    ALLOW_SHRINK=1 to accept a genuine shrink after reviewing it.
    """
    if os.environ.get("ALLOW_SHRINK") == "1" or not previous:
        return
    old_asns = {record["asn"] for record in previous.get("asns", [])}
    new_asns = {record["asn"] for record in data["asns"]}
    if old_asns - new_asns:
        raise ValueError(
            f"ASN registrations disappeared: {sorted(old_asns - new_asns)}; "
            "review before accepting (ALLOW_SHRINK=1)"
        )

    def total(dataset):
        values = [p for record in dataset.get("asns", []) for p in record["prefixes"]]
        values += dataset.get("registered_prefixes", [])
        values += dataset.get("service_prefixes", [])
        try:
            values += crawler_prefixes(dataset["crawlers"])
        except (KeyError, TypeError, ValueError):
            pass
        return len(collapsed(values)) if values else 0

    old_total, new_total = total(previous), total(data)
    if old_total and new_total < old_total * 0.7:
        raise ValueError(
            f"Prefix count dropped from {old_total} to {new_total}; "
            "review before accepting (ALLOW_SHRINK=1)"
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--render", action="store_true", help="regenerate exports from local data without fetching")
    mode.add_argument("--check", action="store_true", help="check local data/export consistency without writing or fetching")
    args = parser.parse_args()
    previous = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else None
    if args.render or args.check:
        data = previous
    else:
        data = refresh()
        sanity(previous, data)
    outputs = render(data)
    outputs[DATA] = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if args.check:
        stale = [str(path.relative_to(ROOT)) for path, text in outputs.items()
                 if not path.exists() or path.read_text(encoding="utf-8") != text]
        if stale:
            raise ValueError("Files differ from local data: " + ", ".join(stale))
        print("Exports match data/anthropic.json")
        return
    # Complete all fetching and validation before changing checked-in files.
    for path, text in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    print("Updated data/anthropic.json, anthropic.nft, and cloudflare/")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as error:
        detail = error.stderr.strip() if isinstance(error, subprocess.CalledProcessError) else str(error)
        sys.exit(f"Update failed: {detail}")
