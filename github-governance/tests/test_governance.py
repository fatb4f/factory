import copy
import io
import os
from email.message import Message
from http.client import IncompleteRead
from unittest.mock import Mock, patch

from factory_github_governance.adapter import Conflict, EvidenceSurfaces
from factory_github_governance import graphql
from factory_github_governance.mcp import RemoteMcp, rpc_result

import hashlib
import json
import unittest

from factory_github_governance.adapter import GitHub, Unavailable, criteria, cue, evaluate

HEAD = "a" * 40
OLD = "b" * 40
WEB = "https://github.com/fatb4f/factory"
ISSUE = WEB + "/issues/2"
PR = WEB + "/pull/3"
DECISION = ISSUE + "#issuecomment-9"
KEY = "engineering:contract:sample:integration:report"
STATEMENT = "An authorized reviewer accepts the result."
DIGEST = hashlib.sha256(STATEMENT.encode()).hexdigest()


def commit_page(*messages, total=1, after=None):
    return {
        "headRefOid": HEAD,
        "baseRefOid": OLD,
        "baseRefName": "main",
        "commits": {
            "totalCount": total,
            "nodes": [{"commit": {"oid": oid, "message": message}} for oid, message in messages],
            "pageInfo": {"hasNextPage": after is not None, "endCursor": after},
        },
    }


class Fixture(GitHub):
    def __init__(self):
        super().__init__("fatb4f/factory")
        self.claim = dict(
            issue=2,
            key=KEY,
            parent=1,
            parentKey=KEY + "-parent",
            milestone="ready",
            disposition="close-on-merge",
            issueComment=7,
            prComment=8,
            evidence={DIGEST: DECISION},
        )
        issue_comment = ISSUE + "#issuecomment-7"
        pr_comment = PR + "#issuecomment-8"
        stamp = "factory-milestone: ready " + HEAD + "\n"
        self.records = {
            "pulls/3": dict(
                head={"sha": HEAD}, base={"ref": "main", "sha": OLD}, draft=False, state="open"
            ),
            "issues/2": dict(
                html_url=ISSUE,
                state="open",
                body="## Acceptance\n- [ ] " + STATEMENT + "\n## References\nfactory-issue-key: " + KEY,
            ),
            "issues/2/parent": dict(
                html_url=WEB + "/issues/1", body="factory-issue-key: " + KEY + "-parent"
            ),
            "issues/comments/7": dict(html_url=issue_comment, body=stamp + pr_comment),
            "issues/comments/8": dict(html_url=pr_comment, body=stamp + issue_comment),
            "issues/comments/9": dict(
                html_url=DECISION,
                node_id="D9",
                user={"login": "fatb4f", "type": "User"},
                body=f"factory-accept: {DIGEST} {HEAD} {PR} close-on-merge",
            ),
        }
        self.pr_links = f"{ISSUE}\n{WEB}/issues/1\n"
        self.decision_edits = {"lastEditedAt": None, "editor": None}
        self.commit_pages = {None: commit_page((HEAD, "Report governance evidence"))}
        self.urls = {ISSUE}
        self.closes = True
        self.merge = "CLEAN"
        self.reads = 0
        self.move_head = False

    def get(self, path):
        if path not in self.records:
            raise Unavailable("HTTP 404")
        value = copy.deepcopy(self.records[path])
        if path == "pulls/3":
            self.reads += 1
            value["body"] = self.pr_links + "```factory-handoff\n" + json.dumps(self.claim) + "\n```"
            if self.move_head and self.reads > 1:
                value["head"]["sha"] = OLD
        return value

    def request(self, path, data, **kwargs):
        if path == "graphql" and data["query"] == graphql.DECISION:
            decision = next(d for d in self.records.values() if d.get("node_id") == data["variables"]["id"])
            return {
                "data": {
                    "repository": {"nameWithOwner": self.repo},
                    "node": dict(
                        self.decision_edits,
                        url=decision["html_url"],
                        body=decision["body"],
                        author={"__typename": decision["user"]["type"], "login": decision["user"]["login"]},
                    ),
                }
            }
        if path == "graphql" and data["query"] == graphql.COMMITS:
            return {"data": {"repository": {"pullRequest": self.commit_pages[data["variables"]["after"]]}}}
        raise AssertionError(path)

    def inverse_link(self, issue, pr_url, expected):
        raise Unavailable("Inverse connection unavailable")

    def links(self, number, expected=None):
        return (
            dict(headRefOid=HEAD, baseRefName="main", default="main", mergeStateStatus=self.merge),
            self.urls,
        )

    def closure(self, issue, pr_url):
        return self.closes


class GovernanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = cue("policy")

    def setUp(self):
        self.api = Fixture()

    def run_report(self):
        return evaluate(self.api, 3, HEAD, self.policy)

    def check(self, name, state):
        report = self.run_report()
        self.assertEqual(report["checks"][name]["state"], state, report)
        self.assertNotEqual(report["state"], "pass")

    def test_complete(self):
        report = self.run_report()
        self.assertEqual(report["state"], "pass", report)
        self.assertEqual(len(report["checks"]), 5)

    def test_parent(self):
        self.api.claim["parent"] = 50
        self.check("hierarchy", "fail")

    def test_absent_native_association(self):
        self.api.urls.clear()
        self.check("association", "unverified")

    def test_broken_backlink(self):
        self.api.records["issues/comments/7"]["body"] += "0"
        self.check("reciprocity", "fail")

    def test_unauthorized_decision(self):
        self.api.records["issues/comments/9"]["user"]["login"] = "visitor"
        self.check("acceptance", "fail")

    def test_revised_criterion(self):
        self.api.records["issues/2"]["body"] = self.api.records["issues/2"]["body"].replace(
            STATEMENT, "Changed"
        )
        self.check("acceptance", "fail")

    def test_missing_evidence(self):
        self.api.claim["evidence"].clear()
        self.check("acceptance", "unverified")

    def test_independent_failure(self):
        del self.api.records["issues/2/parent"]
        self.api.records["pulls/3"]["draft"] = True
        report = self.run_report()
        self.assertEqual(report["checks"]["hierarchy"]["state"], "unverified")
        self.assertEqual(report["checks"]["acceptance"]["state"], "pass")
        self.assertEqual(report["state"], "fail")

    def test_canonical_pr_links(self):
        for links, missing in [
            ("", [ISSUE, WEB + "/issues/1"]),
            (f"{ISSUE}0\n{WEB}/issues/1\n", [ISSUE]),
            (f"<{ISSUE}>\n{WEB}/issues/1#issuecomment-90\n", [WEB + "/issues/1"]),
        ]:
            with self.subTest(links=links):
                self.api.pr_links = links
                result = self.run_report()["checks"]["hierarchy"]
                self.assertEqual(result["state"], "fail")
                for url in missing:
                    self.assertIn(url, result["findings"][0]["detail"])
        self.api.pr_links = f"[work]({ISSUE}) and <{WEB}/issues/1>.\n"
        self.assertEqual(self.run_report()["checks"]["hierarchy"]["state"], "pass")

    def test_edited_decision(self):
        self.api.decision_edits["lastEditedAt"] = "2026-12-11T10:00:00Z"
        for editor, state in [
            (None, "unverified"),
            ({"__typename": "User", "login": "collaborator"}, "fail"),
            ({"__typename": "User", "login": "fatb4f"}, "pass"),
        ]:
            with self.subTest(editor=editor):
                self.api.decision_edits["editor"] = editor
                outcome = self.run_report()["checks"]["acceptance"]
                self.assertEqual(outcome["state"], state)
                item = outcome["findings"][0]
                self.assertEqual((item["criterion"], item["source"]), (DIGEST, DECISION))

    def test_supplied_but_unreadable_evidence(self):
        second = "The owner accepts packaging."
        digest = hashlib.sha256(second.encode()).hexdigest()
        self.api.records["issues/2"]["body"] = self.api.records["issues/2"]["body"].replace(
            STATEMENT, STATEMENT + "\n- [ ] " + second
        )
        url = ISSUE + "#issuecomment-10"
        self.api.claim["evidence"][digest] = url
        self.api.records["issues/comments/10"] = {"html_url": url}
        del self.api.records["issues/comments/9"]
        result = self.run_report()["checks"]["acceptance"]
        self.assertEqual(
            {(item["criterion"], item["source"], item["state"]) for item in result["findings"]},
            {(DIGEST, DECISION, "unverified"), (digest, url, "unverified")},
        )

    def test_commit_inventory(self):
        first = "c" * 40
        self.api.commit_pages = {None: commit_page((first, "Prepare release"), total=2, after="next")}
        for page, state in [
            (commit_page((HEAD, "Ship it"), total=2), "pass"),
            (commit_page((HEAD, "Ship it\n\nResolves fatb4f/factory#55"), total=2), "unverified"),
            (commit_page((HEAD, None), total=2), "unverified"),
            (commit_page((first, "Repeated"), total=2), "unverified"),
            (commit_page(total=2), "unverified"),
            (commit_page((HEAD, "Ship it"), total=2, after="next"), "unverified"),
            (dict(commit_page((HEAD, "Ship it"), total=2), baseRefOid=HEAD), "fail"),
        ]:
            with self.subTest(page=page):
                self.api.commit_pages["next"] = page
                self.assertEqual(self.run_report()["checks"]["disposition"]["state"], state)

    def test_conflicting_closure(self):
        self.api.closes = False
        self.check("disposition", "fail")

    def test_partial_native_nonclosing(self):
        self.api.closes = False
        self.api.claim["disposition"] = "keep-open"
        self.api.records["issues/comments/9"]["body"] = self.api.records["issues/comments/9"][
            "body"
        ].replace("close-on-merge", "keep-open")
        self.check("disposition", "fail")
        self.api.urls.clear()
        report = self.run_report()
        self.assertEqual(report["checks"]["disposition"]["state"], "pass")
        self.assertEqual(report["checks"]["association"]["state"], "unverified")

    def test_stale_head(self):
        self.api.move_head = True
        report = self.run_report()
        self.assertTrue(all(v["state"] == "unverified" for v in report["checks"].values()))

    def test_unsupported_criteria(self):
        with self.assertRaises(Unavailable):
            criteria("## Acceptance\n- [ ] first\n  continuation")

    def test_malformed_claim(self):
        self.api.claim["prComment"] = "8"
        self.check("reciprocity", "fail")

    def test_dismissed_review(self):
        url = PR + "#pullrequestreview-121"
        self.api.claim["evidence"][DIGEST] = url
        self.api.records["pulls/3/reviews/121"] = dict(
            self.api.records["issues/comments/9"],
            html_url=url,
            node_id="R121",
            commit_id=HEAD,
            state="APPROVED",
        )
        self.assertEqual(self.run_report()["state"], "pass")
        self.api.records["pulls/3/reviews/121"]["state"] = "DISMISSED"
        self.check("acceptance", "fail")

    def test_paginated_links_and_closure(self):
        pages = {
            None: (
                {"url": WEB + "/issues/20"},
                {"source": {"url": WEB + "/pull/30"}, "target": {"url": ISSUE}, "willCloseTarget": False},
            ),
            "next": (
                {"url": ISSUE},
                {"source": {"url": PR}, "target": {"url": ISSUE}, "willCloseTarget": True},
            ),
        }

        def request(path, data, **kwargs):
            cursor = data["variables"]["after"]
            link, event = pages[cursor]
            page = dict(endCursor="next" if cursor is None else None, hasNextPage=cursor is None)
            return {
                "data": {
                    "repository": {
                        "defaultBranchRef": {"name": "main"},
                        "pullRequest": dict(
                            headRefOid=HEAD,
                            baseRefName="main",
                            mergeStateStatus="CLEAN",
                            closingIssuesReferences=dict(nodes=[link], pageInfo=page),
                        ),
                        "issue": {"timelineItems": dict(nodes=[event], pageInfo=page)},
                    }
                }
            }

        api = GitHub("fatb4f/factory")
        api.request = request
        self.assertEqual(api.links(3)[1], {WEB + "/issues/20", ISSUE})
        self.assertTrue(api.closure(2, PR))

    def test_unstable_status_isolated(self):
        api = GitHub("fatb4f/factory")
        nodes = [
            {
                "context": self.policy["statusContext"],
                "state": "ERROR",
                "creator": {"login": "github-actions[bot]"},
            }
        ]
        rollup = dict(nodes=nodes, pageInfo={"hasNextPage": False})
        api.request = lambda *_: {
            "data": {"repository": {"object": {"statusCheckRollup": {"contexts": rollup}}}}
        }
        self.assertTrue(api.only_governance_unstable(HEAD, self.policy["statusContext"]))
        nodes.append({"status": "COMPLETED", "conclusion": "FAILURE"})
        self.assertFalse(api.only_governance_unstable(HEAD, self.policy["statusContext"]))

    def test_workflow_evidence(self):
        statement = "The suite passes. <!-- workflow: suite.yml -->"
        digest = hashlib.sha256(statement.encode()).hexdigest()
        self.api.records["issues/2"]["body"] = self.api.records["issues/2"]["body"].replace(
            STATEMENT, statement
        )
        url = WEB + "/actions/runs/99"
        self.api.claim["evidence"] = {digest: url}
        self.api.records["actions/runs/99"] = dict(
            html_url=url,
            head_sha=HEAD,
            event="pull_request",
            path=".github/workflows/suite.yml",
            pull_requests=[{"number": 3, "base": {"ref": "main", "sha": OLD}}],
            repository={"full_name": "fatb4f/factory"},
            status="completed",
            conclusion="success",
        )
        for sha in (OLD, HEAD):
            self.api.records["contents/.github/workflows/suite.yml?ref=" + sha] = {
                "type": "file",
                "sha": HEAD,
            }
        self.assertEqual(self.run_report()["state"], "pass")
        run = self.api.records["actions/runs/99"]
        for base, state in [
            ({}, "unverified"),
            ({"ref": "main"}, "unverified"),
            ({"ref": "old", "sha": OLD}, "fail"),
            ({"ref": "main", "sha": HEAD}, "fail"),
        ]:
            with self.subTest(base=base):
                run["pull_requests"][0]["base"] = base
                self.check("acceptance", state)
        run["pull_requests"][0]["base"] = {"ref": "main", "sha": OLD}
        self.api.records["actions/runs/99"]["head_sha"] = OLD
        self.check("acceptance", "fail")


class SurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = cue("policy")

    def setUp(self):
        self.api = EvidenceSurfaces("fatb4f/factory", self.policy["routing"])
        self.fixture = Fixture()
        self.issue = dict(self.fixture.records["issues/2"], number=2)

    def test_mcp_issue(self):
        callback = Mock(return_value={"structuredContent": {"issue": self.issue}})
        self.api.mcp = callback
        got = self.api.read("repos/fatb4f/factory/issues/2", None)
        self.assertEqual(got["html_url"], ISSUE)
        callback.assert_called_once_with(
            "issue_read", {"owner": "fatb4f", "repo": "factory", "method": "get", "issue_number": 2}
        )
        self.assertEqual(self.api.receipts[-1]["surface"], "github-mcp")

    def test_mcp_conflict_stops(self):
        self.api.mcp = Mock(return_value={"structuredContent": {"issue": dict(self.issue, number=5)}})
        with patch("factory_github_governance.transport.github_http") as fallback, self.assertRaises(
            Conflict
        ):
            self.api.read("repos/fatb4f/factory/issues/2", None)
        fallback.assert_not_called()

    def test_mcp_incomplete_falls_back(self):
        self.api.mcp = Mock(return_value={"content": [{"type": "text", "text": "{}"}]})
        with patch("factory_github_governance.transport.github_http", return_value=self.issue):
            result = self.api.read("repos/fatb4f/factory/issues/2", None)
        self.assertEqual(result["number"], 2)
        self.assertEqual([r["result"] for r in self.api.receipts], ["unavailable", "observed"])

    def test_interrupted_response_falls_back(self):
        for cause in (IncompleteRead(b"partial"), ConnectionResetError()):
            with self.subTest(cause=cause), patch(
                "factory_github_governance.transport.build_opener"
            ) as opener, patch("factory_github_governance.gh.api", return_value={"number": 1}):
                self.api.receipts.clear()
                opener.return_value.open.return_value.__enter__.return_value.read.side_effect = cause
                self.assertEqual(self.api.read("repos/fatb4f/factory/issues/2/parent", None), {"number": 1})
                self.assertEqual(
                    [(r["surface"], r["result"]) for r in self.api.receipts],
                    [("github-rest", "unavailable"), ("gh-api-rest", "observed")],
                )

    def test_gh_nonzero_partial_revision(self):
        api = GitHub("fatb4f/factory", {"graphql": ["github-graphql", "gh-api-graphql"]})
        for sha, exception, state in [(OLD, Conflict, "conflict"), (HEAD, Unavailable, "unavailable")]:
            partial = {
                "data": {"repository": {"pullRequest": {"headRefOid": sha}}},
                "errors": [{"message": "denied"}],
            }
            with self.subTest(sha=sha), patch(
                "factory_github_governance.graphql.read", side_effect=Unavailable("offline")
            ), patch(
                "factory_github_governance.gh.subprocess.run",
                return_value=Mock(returncode=1, stdout=json.dumps(partial)),
            ), self.assertRaises(
                exception
            ):
                api.links(3, (HEAD, "main"))
            self.assertEqual(
                (api.surfaces.receipts[-1]["surface"], api.surfaces.receipts[-1]["result"]),
                ("gh-api-graphql", state),
            )

    def test_gh_native_and_mcp_pr(self):
        view = dict(
            number=3,
            url=PR,
            headRefOid=HEAD,
            baseRefOid=OLD,
            baseRefName="main",
            state="OPEN",
            isDraft=False,
            body="",
        )
        with patch("factory_github_governance.gh.cli", return_value=view) as call:
            via_gh = self.api.read("repos/fatb4f/factory/pulls/3", None)
        self.assertEqual(call.call_args.args[0][:3], ["pr", "view", "3"])
        self.api.mcp = Mock(
            return_value={
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(
                            dict(self.fixture.records["pulls/3"], html_url=PR, number=3, body="")
                        ),
                    }
                ]
            }
        )
        with patch("factory_github_governance.gh.cli", side_effect=Unavailable("gh unavailable")):
            via_mcp = self.api.read("repos/fatb4f/factory/pulls/3", None)
        self.assertEqual(via_gh, via_mcp)

    def test_gh_api_rest_and_graphql(self):
        query = {"query": "query { viewer { login } }", "variables": {}}
        for operation, payload, result in [
            ("repos/fatb4f/factory/issues/2/parent", None, {"number": 1}),
            ("graphql", query, {"data": {"repository": {}}}),
        ]:
            with patch(
                "factory_github_governance.transport.github_http", side_effect=Unavailable("HTTP 403")
            ), patch("factory_github_governance.gh.cli", return_value=result) as call:
                self.assertEqual(self.api.read(operation, payload), result)
                args, body = call.call_args.args
                self.assertEqual(args[:4], ["api", "--hostname", "github.com", operation])
                self.assertEqual(args[4:], ["--input", "-"] if payload else ["--method", "GET"])
                self.assertEqual(body, payload)

    def test_partial_graphql(self):
        with patch(
            "factory_github_governance.transport.github_http", return_value={"data": {"repository": None}}
        ), patch("factory_github_governance.gh.cli", return_value={"errors": [{}]}), self.assertRaises(
            Unavailable
        ):
            self.api.read("graphql", {"query": "query {}"})
        self.assertEqual([r["result"] for r in self.api.receipts], ["unavailable", "unavailable"])

    def test_native_inverse_and_conflict(self):
        self.fixture.records["issues/2"]["closed_by_pull_requests"] = {
            "total_count": 1,
            "references": [{"url": PR}],
        }
        self.fixture.links = Mock(side_effect=Unavailable("No GraphQL"))
        report = evaluate(self.fixture, 3, HEAD, self.policy)
        self.assertEqual(report["checks"]["association"]["state"], "pass")
        self.fixture.links = Mock(return_value=({"headRefOid": HEAD, "baseRefName": "main"}, set()))
        self.assertEqual(
            evaluate(self.fixture, 3, HEAD, self.policy)["checks"]["association"]["state"], "fail"
        )

    def test_positive_inverse_cannot_override_wrong_head_or_base(self):
        self.fixture.inverse_link = Mock(return_value=True)
        self.fixture.records["issues/2"]["closed_by_pull_requests"] = {
            "total_count": 1,
            "references": [{"url": PR}],
        }
        for sha, branch in [(OLD, "main"), (HEAD, "other")]:
            with self.subTest(sha=sha, branch=branch):
                self.fixture.links = Mock(
                    return_value=({"headRefOid": sha, "baseRefName": branch}, {ISSUE})
                )
                self.assertEqual(
                    evaluate(self.fixture, 3, HEAD, self.policy)["checks"]["association"]["state"], "fail"
                )

    def test_unavailable_and_empty_connections(self):
        self.fixture.links = Mock(side_effect=Unavailable("no PR connection"))
        self.fixture.claim["disposition"] = "keep-open"
        for summary, message in [
            ({}, "Neither"),
            ({"total_count": 0}, "Neither"),
            ({"total_count": 0, "references": []}, "No matching"),
        ]:
            with self.subTest(summary=summary):
                self.fixture.records["issues/2"]["closed_by_pull_requests"] = summary
                result = evaluate(self.fixture, 3, HEAD, self.policy)["checks"]["association"]
                self.assertEqual(result["state"], "unverified")
                self.assertIn(message, result["findings"][0]["detail"])
        self.fixture.inverse_link = Mock(return_value=True)
        self.assertEqual(
            evaluate(self.fixture, 3, HEAD, self.policy)["checks"]["association"]["state"], "fail"
        )

    def test_inverse_pagination_binds_revision(self):
        def page(nodes, after=None):
            return {
                "data": {
                    "repository": {
                        "issue": {
                            "url": ISSUE,
                            "closedByPullRequestsReferences": {
                                "nodes": nodes,
                                "pageInfo": {"hasNextPage": after is not None, "endCursor": after},
                            },
                        }
                    }
                }
            }

        api = GitHub("fatb4f/factory")
        other = {"url": WEB + "/pull/19"}
        for revision in (HEAD, OLD):
            api.request = Mock(
                side_effect=[
                    page([other], "next"),
                    page([dict(url=PR, headRefOid=revision, baseRefName="main")]),
                ]
            )
            if revision == HEAD:
                self.assertTrue(api.inverse_link(2, PR, (HEAD, "main")))
            else:
                with self.assertRaises(Conflict):
                    api.inverse_link(2, PR, (HEAD, "main"))
            self.assertEqual(
                [call.args[1]["variables"]["after"] for call in api.request.call_args_list], [None, "next"]
            )
        api.request = Mock(return_value=page([other], "repeat"))
        with self.assertRaises(Unavailable):
            api.inverse_link(2, PR, (HEAD, "main"))

    def test_forward_revision_conflict_before_next_page(self):
        api = GitHub("fatb4f/factory")
        api.request = Mock(
            return_value={
                "data": {
                    "repository": {
                        "defaultBranchRef": {"name": "main"},
                        "pullRequest": {
                            "headRefOid": OLD,
                            "baseRefName": "main",
                            "mergeStateStatus": "CLEAN",
                            "closingIssuesReferences": {
                                "nodes": [],
                                "pageInfo": {"hasNextPage": True, "endCursor": "n"},
                            },
                        },
                    }
                }
            }
        )
        with self.assertRaises(Conflict):
            api.links(3, (HEAD, "main"))
        api.request.assert_called_once()

    def test_partial_graphql_cannot_hide_a_revision_conflict(self):
        api = GitHub("fatb4f/factory", {"graphql": ["github-graphql", "gh-api-graphql"]})
        for repository, read in [
            ({"pullRequest": {"headRefOid": OLD}}, lambda: api.links(3, (HEAD, "main"))),
            (
                {"issue": {"closedByPullRequestsReferences": {"nodes": [{"url": PR, "headRefOid": OLD}]}}},
                lambda: api.inverse_link(2, PR, (HEAD, "main")),
            ),
        ]:
            api.surfaces.receipts.clear()
            with patch(
                "factory_github_governance.graphql.read",
                return_value={
                    "data": {"repository": repository},
                    "errors": [{"message": "another field unavailable"}],
                },
            ), patch("factory_github_governance.gh.api") as fallback, self.assertRaises(Conflict):
                read()
            fallback.assert_not_called()
            self.assertEqual(
                [(r["surface"], r["result"]) for r in api.surfaces.receipts],
                [("github-graphql", "conflict")],
            )

    def test_routes_reject_unknown_or_unsupported_implementation(self):
        for route in ("fictional", "gh-api-graphql"):
            with self.assertRaises(ValueError):
                EvidenceSurfaces("fatb4f/factory", dict(self.policy["routing"], pr=[route]))

    def test_wrong_git_ref(self):
        result = Mock(returncode=0, stdout=OLD + "\trefs/pull/3/head\n")
        with patch("factory_github_governance.git.subprocess.run", return_value=result), self.assertRaises(
            Conflict
        ):
            self.api.git_head(3, HEAD)
        self.assertEqual(self.api.receipts[-1]["result"], "conflict")

    def test_mcp_http_json_and_stream(self):
        packet = json.dumps({"id": 2, "jsonrpc": "2.0", "result": {"ok": True}}).encode()
        stream = (
            b'event: message\ndata: {"jsonrpc":"2.0","method":"notifications/message"}\n\n'
            + b"data: "
            + packet
            + b"\n\n"
        )
        for content, mime in [(packet, "application/json"), (stream, "text/event-stream")]:
            response = io.BytesIO(content)
            response.headers = Message()
            response.headers["Content-Type"] = mime
            self.assertEqual(rpc_result(response, 2), {"ok": True})

    def test_remote_negotiation(self):
        client = RemoteMcp("fixture")
        result = {"structuredContent": {"issue": self.issue}}
        with patch.object(
            client,
            "post",
            side_effect=[
                {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}},
                {},
                result,
                result,
            ],
        ) as calls:
            for _ in range(2):
                self.assertEqual(client("issue_read", {"method": "get"}), result)
            self.assertEqual(
                [c.args[0] for c in calls.call_args_list],
                ["initialize", "notifications/initialized", "tools/call", "tools/call"],
            )
            self.assertEqual(client.headers["MCP-Protocol-Version"], "2025-06-18")


@unittest.skipUnless(
    os.environ.get("FACTORY_GOVERNANCE_SMOKE_PR"), "requires a live PR and read-only GitHub access"
)
class LiveSurfaceTests(unittest.TestCase):
    def test_hosted_read_transports(self):
        repo = os.environ["GITHUB_REPOSITORY"]
        number = int(os.environ["FACTORY_GOVERNANCE_SMOKE_PR"])
        expected = os.environ["FACTORY_GOVERNANCE_SMOKE_HEAD"]
        routing = cue("policy.routing")
        git_api = GitHub(repo, routing)
        git_api.surfaces.git_head(number, expected)
        self.assertEqual(git_api.surfaces.receipts[-1]["result"], "observed")
        print(f"git-ls-remote: observed PR #{number} at {expected}", flush=True)
        # Exercise each route in isolation so fallback cannot mask a broken integration.
        for surface in routing["pr"]:
            if surface == "github-mcp":
                continue  # Connected-host qualification is recorded separately.
            with self.subTest(surface=surface):
                api = GitHub(repo, dict(routing, pr=[surface]))
                self.assertEqual(api.get(f"pulls/{number}")["head"]["sha"], expected)
                self.assertEqual(
                    (api.surfaces.receipts[-1]["result"], api.surfaces.receipts[-1]["surface"]),
                    ("observed", surface),
                )
                print(f"{surface}: observed PR #{number} at {expected}", flush=True)
        for surface in routing["graphql"]:
            with self.subTest(surface=surface):
                api = GitHub(repo, dict(routing, graphql=[surface]))
                metadata, _ = api.links(number)
                self.assertEqual(metadata["headRefOid"], expected)
                self.assertEqual(
                    (api.surfaces.receipts[-1]["result"], api.surfaces.receipts[-1]["surface"]),
                    ("observed", surface),
                )
                print(f"{surface}: observed PR #{number} at {expected}", flush=True)


if __name__ == "__main__":
    unittest.main()
