"""Exercise public PR #364's actual Collections Browser with two retained runs."""

import json
from pathlib import Path
import subprocess
import tempfile

from monitoring.results.project import ROOT, project
from monitoring.results.review import collections

DESK = "7359030259e9d99854fc70b0f5de115f57dc77f4:personal/ivac/review-desk/"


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
    trial_runs("engineering-signals", ("20260914T123200Z", "20261127T153805Z"), "gap.qualification")
    trial_runs("industrial-constraints", ("20260914T123204Z", "20261127T153805Z"), "gap.bounded-acquisition")


if __name__ == "__main__":
    main()
