"""Exercise public PR #364's actual Collections Browser with two retained runs."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from monitoring.results.project import ROOT, STORE, decode, project
from monitoring.results.review import collections

DESK = "7359030259e9d99854fc70b0f5de115f57dc77f4:personal/ivac/review-desk/"
PUBLISHED_TARGETS = (
    "engineering-signals",
    "industrial-signals",
    "industrial-constraints",
    "canada-clean-energy",
    "canada-climate-readiness",
)


def verify_published_collections():
    """Verify published Wave-1 results produce valid non-empty review-desk/1 collections."""
    verified = {}
    for target in PUBLISHED_TARGETS:
        target_dir = STORE / target
        index = decode((target_dir / "index.json").read_bytes())
        latest = index["latest"]
        if not latest:
            raise ValueError(f"empty published history for {target}")
        run = decode((target_dir / f"{latest}.json").read_bytes())
        pack = collections([run])
        if pack["format"] != "review-desk/1" or not pack["sections"]["Records"]:
            raise ValueError(f"published {target}/{latest} produced empty review-desk records")
        verified[target] = len(pack["sections"]["Records"])
    return verified


def asset(name):
    return subprocess.check_output(["git", "show", DESK + name], cwd=ROOT, text=True)


def trial_runs(target, run_ids, expected_gap):
    runs = [project(target, t) for t in run_ids]
    pack = json.dumps(collections(runs)).replace("<", "\\u003c")
    daily = json.dumps(collections([project("canadian-surveillance", "20261127T153805Z")])).replace("<", "\\u003c")
    scripts = "\n".join(asset(name) for name in ("records.mjs", "public/matrix.js", "public/desk.js"))
    trial = """
    usePack(pack);
    selectCollection('Runs');
    const [first, second] = document.querySelectorAll('#rows button');
    first.click();
    document.querySelector('#detail-body button.related').click();
    if ($('detail-title').textContent !== second.querySelector('.row-title').textContent ||
        !$('detail-body').textContent.includes(expectedGap)) throw Error('history or gaps');
    [...document.querySelectorAll('#detail-body button.related')].at(-1).click();
    const row = pack.sections.Records[0], body = $('detail-body');
    if (!body.textContent.includes(row.description) || !body.textContent.includes('acquiredAt') ||
        row.urls.some(([, url]) => ![...body.querySelectorAll('a')].some(a => a.href === url)))
      throw Error('summary, provenance or source navigation');
    usePack(daily);
    selectCollection('Records');
    document.querySelector('#rows button').click();
    const cyberDetail = $('detail-body').textContent;
    if (!cyberDetail.includes('jurisdiction') || !cyberDetail.includes('revision') || cyberDetail.includes('acquiredAt'))
      throw Error('Cyber temporal scope or attribution');
    document.body.dataset.result = 'monitoring-pass';
    """
    html = asset("public/index.html").replace('<script defer src="/desk.js"></script>', '')
    html = html.replace("</body>", f"<script>{scripts}\nconst pack={pack}, daily={daily}, expectedGap={json.dumps(expected_gap)};\n{trial}</script></body>")
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "desk.html"
        page.write_text(html)
        dom = subprocess.check_output(["chromium", "--headless", "--disable-gpu", "--disable-background-networking",
                                       "--user-data-dir=" + tmp + "/profile", "--dump-dom", page.as_uri()],
                                      timeout=35, text=True)
    if 'data-result="monitoring-pass"' not in dom:
        raise SystemExit("Collections Browser trial failed")
    print(f"{target}: Collections Browser passed history, comparison links, coverage, summaries, provenance and source links")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--collections-only",
        action="store_true",
        help="verify published Wave-1 review-desk/1 collections offline without Chromium",
    )
    args = parser.parse_args()
    verified = verify_published_collections()
    print(f"Published Review Desk collections verified: {verified}")
    if args.collections_only:
        return
    trial_runs("engineering-signals", ("20260914T123200Z", "20261127T153805Z"), "gap.qualification")
    trial_runs("industrial-constraints", ("20260914T123204Z", "20261127T153805Z"), "gap.bounded-acquisition")


if __name__ == "__main__":
    main()
