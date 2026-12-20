"""Fail-closed regression tests for the local-only authenticated k6 harness."""
from unittest.mock import Mock

import pytest

from scripts.authenticated_k6_server import (
    EXPECTED,
    FORBIDDEN,
    QUESTION,
    QUESTION_ID,
    seed_isolated_fixture,
    validate_environment,
)


def test_only_exact_demo_environment_accepted():
    validate_environment(EXPECTED)


@pytest.mark.parametrize("key", EXPECTED)
def test_reject_wrong_or_missing_environment(key):
    env = dict(EXPECTED)
    del env[key]
    with pytest.raises(RuntimeError, match="loopback demo"):
        validate_environment(env)
    with pytest.raises(RuntimeError, match="loopback demo"):
        validate_environment({**EXPECTED, key: "unexpected"})


@pytest.mark.parametrize("key", FORBIDDEN)
def test_reject_any_cloud_or_provider_configuration(key):
    with pytest.raises(RuntimeError, match="Cloud credentials"):
        validate_environment({**EXPECTED, key: "forbidden"})


def test_seed_writes_only_one_synthetic_question_into_empty_emulator():
    db = Mock()
    db.collections.return_value = iter([])
    seed_isolated_fixture(db)
    db.collection.assert_called_once_with("questions")
    db.collection.return_value.document.assert_called_once_with(QUESTION_ID)
    db.collection.return_value.document.return_value.set.assert_called_once_with(QUESTION)
    assert QUESTION["source_document"].startswith("Synthetic test fixture")
    assert QUESTION["options"][0] == "4" and QUESTION["answer_key"] == "A"


def test_does_not_overwrite_or_delete_existing_data():
    db = Mock()
    db.collections.return_value = iter([object()])
    with pytest.raises(RuntimeError, match="fresh Firestore"):
        seed_isolated_fixture(db)
    db.collection.assert_not_called()


def test_only_matching_explicit_google_project_or_emulator_config_accepted():
    validate_environment({**EXPECTED, "GOOGLE_CLOUD_PROJECT": EXPECTED["FIREBASE_PROJECT_ID"]})
    validate_environment({**EXPECTED, "FIREBASE_CONFIG": '{"projectId":"demo-tayar-perf"}'})
    with pytest.raises(RuntimeError, match="alternate projects"):
        validate_environment({**EXPECTED, "GOOGLE_CLOUD_PROJECT": "real-cloud-project"})
    with pytest.raises(RuntimeError, match="alternate Firebase"):
        validate_environment({**EXPECTED, "FIREBASE_CONFIG": '{"projectId":"real-cloud-project"}'})
    with pytest.raises(RuntimeError, match="file-based"):
        validate_environment({**EXPECTED, "FIREBASE_CONFIG": "/tmp/service-config.json"})
