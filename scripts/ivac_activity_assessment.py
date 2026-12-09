"""Project a private assessment. All relationships are computed by CUE."""
import json
from pathlib import Path
import subprocess
import tempfile

from ivac_longitudinal import verify_sources
from ivac_annex_corpus import verified
from ivac_workbench import PACKAGE, regulatory
from personal.ivac.workbench.generated.activity_assessment import ActivityAssessmentTransport


def validate_input(assessment):
    model = ActivityAssessmentTransport.model_validate(assessment)
    if model.model_dump(mode='json', exclude_unset=True, by_alias=True) != assessment:
        raise ValueError('lossy assessment transport')
    return model


def _compute(data, corpus, assessment):
    bundle = {'activityAssessment': {'index': {'input': data, 'corpus': corpus},
                                     'input': assessment}}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'bundle.json'
        path.write_text(json.dumps(bundle))

        def run(*args):
            return subprocess.run(['cue', *args], cwd=regulatory.ROOT,
                                  capture_output=True, check=True).stdout

        run('vet', '-c', PACKAGE, str(path), '-d', '{activityAssessment: #ActivityAssessment}')
        return json.loads(run('export', PACKAGE, str(path), '-e', 'activityAssessment.projection'))


def project(data, baseline, blobs, assessment):
    """Use the repository's verified public corpus. Baseline bytes are opaque."""
    validate_input(assessment)
    verify_sources(data, baseline, blobs)
    corpus = verified()[0].model_dump(mode='json', exclude_unset=True)
    return _compute(data, corpus, assessment)
