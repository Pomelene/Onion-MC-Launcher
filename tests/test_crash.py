# -*- coding: utf-8 -*-
import time
import tempfile
from pathlib import Path
from unittest.mock import patch

from launcher.crash import decode_log, latest_crash_report, parse_crash, reports

REPORT = """---- Minecraft Crash Report ----
// why
Time: 2026-01-01 12:00:00
Description: Unexpected error

java.lang.NullPointerException: boom
\tat net.minecraft.Test.main(Test.java:1)

-- Suspected Mods --
badmod-1.0.jar
another-2.0.jar
-- END --
Java Version: 17.0.15, Oracle Corporation
"""


def test_parse_crash():
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "crash-x.txt"
        p.write_text(REPORT, encoding="utf-8")
        info = parse_crash(p)
        assert "NullPointerException" in info["exception"]
        assert info["description"] == "Unexpected error"
        assert info["java"].startswith("17")
        assert "badmod-1.0.jar" in info["suspected"]


def test_latest_crash_report():
    with tempfile.TemporaryDirectory() as d:
        run = Path(d)
        cd = run / "crash-reports"
        cd.mkdir()
        old = cd / "crash-old.txt"
        old.write_text(REPORT, encoding="utf-8")
        time.sleep(0.05)
        new = cd / "crash-new.txt"
        new.write_text(REPORT, encoding="utf-8")
        assert latest_crash_report(run).name == "crash-new.txt"
        assert latest_crash_report(run, since_ts=time.time() + 10) is None


def test_legacy_log_decoding_preserves_utf8_and_redacts_evidence():
    with tempfile.TemporaryDirectory() as d, patch('launcher.crash.locale.getencoding',return_value='cp936'):
        root=Path(d);folder=root/'logs';folder.mkdir()
        text='java.lang.OutOfMemoryError: 内存不足'
        assert decode_log(text.encode('utf-8-sig'))==text
        (folder/'latest.log').write_bytes((text+' access_token=sample-token\n').encode('cp936'))
        finding=reports(root)[0]
        assert finding['id']=='out_of_memory' and finding['evidence'].startswith(text)
        assert 'sample-token' not in finding['evidence']


def test_utf16_report_keeps_header_and_footer_when_truncated():
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/'crash-wide.txt'
        path.write_bytes(('Description: 中文错误\n'+('中'*1023+'\n')*2200+'Java Version: 25\n').encode('utf-16'))
        info=parse_crash(path)
        assert info['description']=='中文错误' and info['java']=='25'
