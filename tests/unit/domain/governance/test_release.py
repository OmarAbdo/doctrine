from doctrine.domain.governance.release import release_problems


def test_a_fast_forward_with_a_higher_version_is_a_release() -> None:
    assert release_problems("0.3.4", "0.4.0", fast_forward=True) == []
    assert release_problems("0.3.9", "0.3.10", fast_forward=True) == []


def test_the_version_must_go_up() -> None:
    assert release_problems("0.3.4", "0.3.4", fast_forward=True) == [
        "The version is still 0.3.4: raise it in pyproject.toml for the release."
    ]
    assert release_problems("0.3.4", "0.3.3", fast_forward=True) == [
        "The version goes down from 0.3.4 to 0.3.3: raise it in pyproject.toml for the release."
    ]


def test_main_must_have_nothing_develop_lacks() -> None:
    assert release_problems("0.3.4", "0.4.0", fast_forward=False) == [
        "main has commits develop lacks: a release only moves main forward to develop."
    ]


def test_a_version_must_be_there_and_made_of_numbers() -> None:
    assert release_problems("0.3.4", None, fast_forward=True) == [
        "pyproject.toml names no version: the release is named after it."
    ]
    assert release_problems("0.3.4", "1.0.0rc1", fast_forward=True) == [
        "The version 1.0.0rc1 isn't numbers separated by dots."
    ]
    assert release_problems(None, "0.1.0", fast_forward=True) == []
