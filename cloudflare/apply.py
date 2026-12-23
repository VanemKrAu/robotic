#!/usr/bin/env python3
"""Preview or deploy the Robotic block rule to a Cloudflare zone.

Stdlib only. The API token is read from CF_API_TOKEN or a hidden prompt and
is never written to disk. Without --apply/--remove this only previews the
expression that would be deployed.

Examples:
    python3 cloudflare/apply.py                       # preview (all, IP+ASN)
    python3 cloudflare/apply.py --ua                  # preview (all, + UA tokens)
    python3 cloudflare/apply.py --profile crawlers --ua
    CF_API_TOKEN=... python3 cloudflare/apply.py --domain example.com --ua --apply
    CF_API_TOKEN=... python3 cloudflare/apply.py --domain example.com --remove

The token needs Zone:Read and Zone WAF:Edit on the target zone. The script
manages exactly one WAF custom rule, identified by a fixed ref; other rules
are left untouched. The rule covers every proxied hostname in the zone.
"""

import argparse
import getpass
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.cloudflare.com/client/v4"
PHASE = "http_request_firewall_custom"
REF = "robotic_anthropic_block"
RULE_NAME = "Robotic: block Anthropic sources"


def expression_path(profile, ua):
    if profile == "all":
        # ASN matching catches newly announced routes between refreshes;
        # the inline IP set covers registered-but-unrouted space.
        return ROOT / "cloudflare" / ("rule-combined.txt" if ua else "rule-inline.txt")
    return ROOT / "crawlers" / ("combined/cloudflare.txt" if ua else "cloudflare.txt")


def load_expression(profile, ua):
    path = expression_path(profile, ua)
    if not path.exists():
        raise SystemExit(f"Missing {path.relative_to(ROOT)}; run python3 data/update.py --render first")
    return path.read_text(encoding="utf-8").strip()


class Cloudflare:
    def __init__(self, token):
        self.token = token

    def call(self, method, path, body=None):
        request = urllib.request.Request(
            API + path,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": f"Bearer {self.token}",
                     "Content-Type": "application/json"},
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 404 and path.endswith("/entrypoint"):
                return None  # zone has no custom-rules ruleset yet
            hints = {401: "token rejected; check CF_API_TOKEN",
                     403: "forbidden; the token needs Zone:Read and Zone WAF:Edit on this zone",
                     429: "rate limited; wait and retry"}
            raise SystemExit(f"Cloudflare HTTP {error.code}: {hints.get(error.code, 'see dashboard audit log')}")
        except urllib.error.URLError as error:
            raise SystemExit(f"Cannot reach Cloudflare API: {error.reason}")
        if not payload.get("success"):
            errors = "; ".join(e.get("message", "?") for e in payload.get("errors", []))
            raise SystemExit(f"Cloudflare rejected the request: {errors}")
        return payload.get("result")


def zone_id(client, domain):
    query = urllib.parse.urlencode({"name": domain})
    zones = client.call("GET", f"/zones?{query}") or []
    matches = [z for z in zones if z.get("name") == domain]
    if len(matches) != 1:
        raise SystemExit(f"Expected exactly one zone named {domain}, found {len(matches)}; "
                         "check the domain and the token's zone scope")
    return matches[0]["id"]


def managed_rule(client, zone):
    entrypoint = client.call("GET", f"/zones/{zone}/rulesets/phases/{PHASE}/entrypoint")
    if not entrypoint:
        return None, None
    rules = [r for r in entrypoint.get("rules", []) if r.get("ref") == REF]
    if len(rules) > 1:
        raise SystemExit("Multiple rules carry the Robotic ref; clean up manually in the dashboard")
    return entrypoint, (rules[0] if rules else None)


def deploy(client, zone, expression):
    entrypoint, existing = managed_rule(client, zone)
    rule = {"ref": REF, "description": RULE_NAME, "expression": expression,
            "action": "block", "enabled": True}
    if existing:
        if existing.get("expression") == expression and existing.get("enabled"):
            return "Unchanged: the managed rule already has this expression"
        client.call("PATCH", f"/zones/{zone}/rulesets/{entrypoint['id']}/rules/{existing['id']}", rule)
        return "Updated the managed WAF rule"
    if entrypoint:
        client.call("POST", f"/zones/{zone}/rulesets/{entrypoint['id']}/rules", rule)
    else:
        client.call("PUT", f"/zones/{zone}/rulesets/phases/{PHASE}/entrypoint", {"rules": [rule]})
    return "Created the managed WAF rule"


def remove(client, zone):
    entrypoint, existing = managed_rule(client, zone)
    if not existing:
        return "Nothing to remove: no managed rule in this zone"
    client.call("DELETE", f"/zones/{zone}/rulesets/{entrypoint['id']}/rules/{existing['id']}")
    return "Removed the managed WAF rule"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--domain", default=os.environ.get("CF_DOMAIN"),
                        help="zone domain, e.g. example.com (or CF_DOMAIN)")
    parser.add_argument("--profile", choices=("all", "crawlers"), default="all",
                        help="all = ASN + registered/service/crawler space; crawlers = crawler feed only")
    parser.add_argument("--ua", action="store_true",
                        help="also block the Claude User-Agent tokens")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--apply", action="store_true", help="deploy/update the rule (default: preview only)")
    action.add_argument("--remove", action="store_true", help="delete the managed rule")
    parser.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    args = parser.parse_args()

    if not (args.apply or args.remove):
        print(f"Profile: {args.profile}{' + User-Agent tokens' if args.ua else ''}")
        print("Action: block (preview only; add --apply to deploy)")
        print(load_expression(args.profile, args.ua))
        return

    domain = args.domain
    if not domain and sys.stdin.isatty():
        domain = input("Zone domain (example.com): ").strip()
    if not domain:
        raise SystemExit("Pass --domain or set CF_DOMAIN")
    token = os.environ.get("CF_API_TOKEN")
    if not token:
        if not sys.stdin.isatty():
            raise SystemExit("Set CF_API_TOKEN (no interactive terminal for a hidden prompt)")
        token = getpass.getpass("Cloudflare API token (hidden): ").strip()
    if not token:
        raise SystemExit("Empty token")

    expression = load_expression(args.profile, args.ua)
    verb = "Remove the managed rule from" if args.remove else \
        f"Deploy profile={args.profile}{' +UA' if args.ua else ''} (block) to"
    print(f"{verb} zone {domain} (all proxied hostnames)")
    if not args.remove:
        print(expression)
    if not args.yes:
        if not sys.stdin.isatty() or input("Type y to continue: ").strip().lower() != "y":
            raise SystemExit("Cancelled")
    client = Cloudflare(token)
    zone = zone_id(client, domain)
    print(remove(client, zone) if args.remove else deploy(client, zone, expression))


if __name__ == "__main__":
    main()
