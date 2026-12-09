"""Collect the public metadata used for a bounded OSS baseline. Emit JSON to stdout."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import subprocess
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from landscape_registration import acquire_schedule

REPOSITORY_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    url visibility defaultBranchRef { target { oid } }
    latestRelease { url tagName publishedAt }
    refs(refPrefix: "refs/tags/", last: 1, orderBy: {field: TAG_COMMIT_DATE, direction: ASC}) {
      nodes { name target { oid } }
    }
    pullRequests(first: 1, states: OPEN, orderBy: {field: UPDATED_AT, direction: DESC}) {
      nodes { url updatedAt }
    }
  }
}
"""


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def github(*args):
    response = subprocess.run(['gh', 'api', '--hostname', 'github.com', *args],
                              capture_output=True, check=True, timeout=45)
    return json.loads(response.stdout)


def sample(source):
    row = {'source': source, 'startedAt': now()}
    try:
        url = urlsplit(source)
        if url.hostname == 'github.com':
            owner, name = url.path.strip('/').split('/')
            response = github('graphql', '-f', 'query=' + REPOSITORY_QUERY,
                              '-f', 'owner=' + owner, '-f', 'name=' + name)
            repo = response['data']['repository']
            if repo['visibility'] != 'PUBLIC' or repo['url'].lower() != source.lower():
                raise ValueError('Registered repository visibility or canonical identity differs.')
            row['metadata'] = repo
            endpoint = f'repos/{owner}/{name}/security-advisories?state=published&per_page=1'
            row['advisoryEndpoint'] = 'https://api.github.com/' + endpoint
            row['advisories'] = [{k: r[k] for k in ('ghsa_id', 'published_at', 'html_url')}
                                 for r in github(endpoint)]
        else:
            request = Request(source, method='HEAD', headers={'User-Agent': 'Factory-Monitoring/1 metadata'})
            with urlopen(request, timeout=12) as response:
                row['statusCode'] = response.status
            row['gap'] = 'Origin reachable. Release, pending and advisory channels remain incomplete.'
    except HTTPError as exc:
        row['gap'] = f'HTTP {exc.code}'
    except (OSError, URLError, subprocess.SubprocessError, KeyError, TypeError, ValueError) as exc:
        # Command errors can contain machine-local paths and provider details.
        row['gap'] = f'Incomplete public metadata acquisition ({type(exc).__name__}).'
    row['completedAt'] = now()
    return row


def main():
    plan = acquire_schedule()
    sources = sorted({source for entry in plan['landscapes'].values() for source in entry['sources']})
    with ThreadPoolExecutor(max_workers=4) as executor:
        rows = list(executor.map(sample, sources))
    print(json.dumps(rows, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
