from core.configuration import settings as store


def test_missing_file_gives_defaults(tmp_path):
    assert store.load(tmp_path / "none.json") == (store.Settings(), [])


def test_round_trip(tmp_path):
    path = tmp_path / "config" / "local.json"
    saved = store.Settings(cooperation="alta", difficulty="facil", nci_port=50000)
    store.save(saved, path)
    assert store.load(path) == (saved, [])


def test_invalid_values_fall_back_and_are_reported(tmp_path):
    path = tmp_path / "local.json"
    path.write_text('{"cooperation": "nope", "nci_port": 5, "difficulty": "facil"}')
    settings, problems = store.load(path)
    assert settings == store.Settings(difficulty="facil")
    assert len(problems) == 2


def test_unreadable_file(tmp_path):
    path = tmp_path / "local.json"
    path.write_text("{broken")
    settings, problems = store.load(path)
    assert settings == store.Settings() and problems
