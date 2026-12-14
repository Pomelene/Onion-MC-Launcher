# -*- coding: utf-8 -*-
import json
import tempfile
from pathlib import Path

from launcher.config import Config


def test_defaults_and_coercion():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "settings.json"
        c = Config(p)
        assert c.get("min_memory") == 2048
        c.set("min_memory", "1024")
        assert c.get("min_memory") == 1024
        c.set("max_memory", "8192")
        assert c.get("max_memory") == 8192
        c.set("ui_scale", "1.5")
        assert abs(c.get("ui_scale") - 1.5) < 1e-9
        # 未知键不保存
        c.set("unknown_key", 123)
        assert c.get("unknown_key") is None


def test_bad_type_discarded():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "settings.json"
        p.write_text(json.dumps({"max_memory": "not-a-number"}), encoding="utf-8")
        c = Config(p)
        assert c.get("max_memory") == 4096


def test_unknown_field_ignored():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "settings.json"
        p.write_text(json.dumps({"hack": True, "max_memory": 100}), encoding="utf-8")
        c = Config(p)
        assert c.get("hack") is None
        assert c.get("max_memory") == 100

def test_batch_settings_validation_and_failed_save_rollback():
    from unittest.mock import patch

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'settings.json'
        cfg = Config(path)
        cfg.update({'ui_animations': 'false', 'ui_scale': 'nan', 'max_download_threads': 999,
                    'game_dir': {}, 'max_memory': float('inf'), 'unknown': True})
        assert cfg.get('max_download_threads') == 32
        assert cfg.get('ui_animations') is False
        assert cfg.get('ui_scale') == 0 and cfg.get('max_memory') == 4096
        assert cfg.get('game_dir') == '' and cfg.get('unknown') is None
        before = path.read_bytes()
        with patch('launcher.storage._replace', side_effect=PermissionError):
            try:
                cfg.update({'max_download_threads': 2, 'ui_animations': True})
            except PermissionError:
                pass
            else:
                raise AssertionError('Write failure was swallowed')
        assert path.read_bytes() == before
        assert cfg.data == Config(path).data
