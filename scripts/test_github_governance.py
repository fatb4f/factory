import copy
import hashlib
import json
import unittest

from github_governance import GitHub, Unavailable, criteria, cue, evaluate

HEAD = "a" * 40
OLD = "b" * 40
WEB = "https://github.com/fatb4f/factory"
ISSUE = WEB + "/issues/2"
PR = WEB + "/pull/3"
DECISION = ISSUE + "#issuecomment-9"
KEY = "engineering:contract:sample:integration:report"
STATEMENT = "An authorized reviewer accepts the result."
DIGEST = hashlib.sha256(STATEMENT.encode()).hexdigest()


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
                user={"login": "fatb4f", "type": "User"},
                body=f"factory-accept: {DIGEST} {HEAD} {PR} close-on-merge",
            ),
        }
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
            value["body"] = "```factory-handoff\n" + json.dumps(self.claim) + "\n```"
            if self.move_head and self.reads > 1:
                value["head"]["sha"] = OLD
        return value

    def links(self, number):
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

    def test_conflicting_closure(self):
        self.api.closes = False
        self.check("disposition", "fail")

    def test_partial_native_nonclosing(self):
        self.api.closes = False
        self.api.claim["disposition"] = "keep-open"
        self.api.records["issues/comments/9"]["body"] = self.api.records["issues/comments/9"][
            "body"
        ].replace("close-on-merge", "keep-open")
        self.assertEqual(self.run_report()["state"], "pass")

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
            self.api.records["issues/comments/9"], html_url=url, commit_id=HEAD, state="APPROVED"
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

        def request(path, data):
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
            pull_requests=[{"number": 3}],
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
        self.api.records["actions/runs/99"]["head_sha"] = OLD
        self.check("acceptance", "fail")


if __name__ == "__main__":
    unittest.main()
