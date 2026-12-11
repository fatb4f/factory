from . import transport
from .transport import Object


def read(payload: Object) -> Object:
    return transport.github_http("graphql", payload)


ROLLUP = """query GovernanceRollup($owner:String!, $repo:String!, $oid:GitObjectID!) {
          repository(owner:$owner,name:$repo) { object(oid:$oid) { ... on Commit {
            statusCheckRollup { contexts(first:100) {
              pageInfo { hasNextPage }
              nodes {
                ... on StatusContext { context state creator { login } }
                ... on CheckRun { status conclusion }
              }
            } }
          } } }
        }"""


CLOSURE = """query GovernanceClosure($owner:String!, $repo:String!, $issue:Int!, $after:String) {
          repository(owner:$owner,name:$repo) { issue(number:$issue) {
            timelineItems(itemTypes:[CROSS_REFERENCED_EVENT],first:100,after:$after) {
              nodes { ... on CrossReferencedEvent { willCloseTarget
                source { ... on PullRequest { url } } target { ... on Issue { url } }
              } }
              pageInfo { hasNextPage endCursor }
            }
          } }
        }"""


ASSOCIATION = """query GovernanceAssociation($owner:String!, $repo:String!, $pr:Int!, $after:String) {
          repository(owner:$owner,name:$repo) { defaultBranchRef { name }
            pullRequest(number:$pr) { headRefOid baseRefName mergeStateStatus
              closingIssuesReferences(first:100, after:$after) {
                nodes { url } pageInfo { endCursor hasNextPage }
              }
            }
          }
        }"""


INVERSE = """query GovernanceInverse($owner:String!, $repo:String!, $issue:Int!, $after:String) {
          repository(owner:$owner,name:$repo) { issue(number:$issue) { url
            closedByPullRequestsReferences(first:100, after:$after) {
              nodes { url headRefOid baseRefName } pageInfo { endCursor hasNextPage }
            }
          } }
        }"""
