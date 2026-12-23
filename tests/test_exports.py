#!/usr/bin/env python3
"""Offline tests for the generated exports. Run: python3 -m unittest discover -s tests"""

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("update", ROOT / "data/update.py")
update = importlib.util.module_from_spec(spec)
spec.loader.exec_module(update)

DATA = json.loads((ROOT / "data/anthropic.json").read_text(encoding="utf-8"))
OUTPUTS = update.render(DATA)


def text(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


class TestRenderConsistency(unittest.TestCase):
    def test_checked_in_files_match_render(self):
        for path, expected in OUTPUTS.items():
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertTrue(path.exists(), f"missing {path}")
                self.assertEqual(path.read_text(encoding="utf-8"), expected)

    def test_all_profile_keeps_full_coverage(self):
        ips = text("all/ips.txt").splitlines()
        # Registered-but-unrouted space and announced routes must stay covered.
        for prefix in ("153.61.0.0/16", "160.79.104.0/21", "209.249.57.0/24",
                       "216.73.216.0/22", "2607:6bc0::/32"):
            self.assertIn(prefix, ips)

    def test_crawlers_profile_is_feed_only(self):
        ips = text("crawlers/ips.txt").splitlines()
        self.assertIn("153.61.208.192/27", ips)
        self.assertNotIn("153.61.0.0/16", ips)
        self.assertNotIn("209.249.57.0/24", ips)
        self.assertLess(len(ips), len(text("all/ips.txt").splitlines()))


class TestUserAgents(unittest.TestCase):
    def test_tokens_file(self):
        self.assertEqual(text("user-agents/tokens.txt").splitlines(),
                         ["ClaudeBot", "Claude-SearchBot", "Claude-User", "Claude-Agent"])

    def test_crawlers_combined_excludes_hosted_browser(self):
        combined = text("crawlers/combined/nginx.conf")
        for token in ("ClaudeBot", "Claude-SearchBot", "Claude-User"):
            self.assertIn(token, combined)
        self.assertNotIn("Claude-Agent", combined)

    def test_all_combined_and_ua_only_include_all_tokens(self):
        for relative in ("all/combined/nginx.conf", "user-agents/nginx.conf",
                         "all/combined/haproxy.cfg", "user-agents/Caddyfile"):
            body = text(relative)
            for token in update.UA_TOKENS:
                self.assertIn(token, body, f"{token} missing from {relative}")


class TestCloudflare(unittest.TestCase):
    def test_expressions_within_size_limit(self):
        for relative in ("cloudflare/rule-inline.txt", "cloudflare/rule-combined.txt",
                         "crawlers/cloudflare.txt", "crawlers/combined/cloudflare.txt",
                         "all/cloudflare.txt", "all/combined/cloudflare.txt",
                         "user-agents/cloudflare.txt"):
            self.assertLessEqual(len(text(relative).encode()), 4096, relative)

    def test_combined_rule_has_asn_ip_and_ua(self):
        body = text("cloudflare/rule-combined.txt")
        self.assertIn("ip.src.asnum in {4167 60808 399358 400243 401551}", body)
        self.assertIn("153.61.0.0/16", body)
        self.assertIn('lower(http.user_agent) contains "claude-agent"', body)

    def test_apply_preview_runs_without_token(self):
        result = subprocess.run(
            [sys.executable, "cloudflare/apply.py", "--ua"],
            cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("preview only", result.stdout)
        self.assertIn("claudebot", result.stdout)


class TestServerSnippets(unittest.TestCase):
    def test_every_profile_has_every_server(self):
        for profile in ("crawlers", "all"):
            for name in ("ips.txt", "anthropic.nft", "nginx.conf", "apache.conf",
                         "Caddyfile", "haproxy.cfg", "cloudflare.txt",
                         "combined/nginx.conf", "combined/apache.conf",
                         "combined/Caddyfile", "combined/haproxy.cfg",
                         "combined/cloudflare.txt"):
                self.assertTrue((ROOT / profile / name).exists(), f"{profile}/{name}")
        for name in ("tokens.txt", "nginx.conf", "apache.conf", "Caddyfile",
                     "haproxy.cfg", "cloudflare.txt"):
            self.assertTrue((ROOT / "user-agents" / name).exists(), f"user-agents/{name}")

    def test_snippets_contain_expected_prefix(self):
        for relative in ("all/nginx.conf", "all/apache.conf", "all/Caddyfile",
                         "all/haproxy.cfg", "all/anthropic.nft"):
            self.assertIn("153.61.0.0/16", text(relative), relative)
        self.assertIn("block_anthropic_crawlers", text("crawlers/anthropic.nft"))


class TestVercel(unittest.TestCase):
    def test_condition_checklist(self):
        payload = json.loads(text("vercel/firewall-conditions.json"))
        self.assertIn("not a vercel.json", payload["description"])
        profiles = payload["profiles"]
        self.assertEqual(set(profiles), {"crawlers", "all", "user_agents"})
        for profile in profiles.values():
            self.assertEqual(profile["action"], "deny")
        all_ips = profiles["all"]["conditions"][0]
        self.assertEqual(all_ips["type"], "ip_address")
        self.assertIn("153.61.0.0/16", all_ips["values"])
        ua = profiles["user_agents"]["conditions"][0]
        self.assertEqual(ua["type"], "user_agent")
        self.assertEqual(ua["values"], update.UA_TOKENS)


if __name__ == "__main__":
    unittest.main()
