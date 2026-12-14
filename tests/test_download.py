# -*- coding: utf-8 -*-
import hashlib
import threading

from launcher.download import (DownloadCancelled, DownloadError, DownloadJob,
                               Downloader)
from tests.harness import FakeServer, temp_workspace


def test_direct_json_accepts_gzip_and_reuses_proxy_probe():
    import gzip
    import io
    from unittest.mock import Mock, patch
    downloader=Downloader()
    def response(req,timeout):
        assert req.get_header('Accept-encoding')=='gzip'
        stream=io.BytesIO(gzip.compress(b'{"ok":true}'))
        stream.headers={'Content-Encoding':'gzip'}
        return stream
    opener=Mock()
    opener.open.side_effect=response
    with patch('urllib.request.getproxies',return_value={}) as detect, patch('urllib.request.build_opener',return_value=opener):
        for _ in range(3):
            assert downloader.fetch_json('https://example.com/catalog')=={'ok':True}
        detect.assert_called_once()


def test_pinned_download_switches_source_after_one_direct_timeout():
    import io
    from unittest.mock import Mock, patch
    data=b'complete payload'
    response=io.BytesIO(data[4:]);response.status=206
    response.headers={'Content-Range':f'bytes 4-{len(data)-1}/{len(data)}'}
    opener=Mock();opener.open.side_effect=[TimeoutError(),response]
    downloader=Downloader(use_system_proxy=False)
    with temp_workspace() as root, patch.object(downloader,'_opener',return_value=opener):
        path=root/'mod.jar'
        path.with_suffix('.jar.part').write_bytes(data[:4])
        job=DownloadJob('https://mirror.example/mod.jar',path,size=len(data),
                        sha1=hashlib.sha1(data).hexdigest(),fallback_urls=('https://official.example/mod.jar',))
        assert downloader.download_one(job) and path.read_bytes()==data
        assert [call.args[0].full_url for call in opener.open.call_args_list]==[job.url,*job.fallback_urls]
        assert opener.open.call_args.args[0].get_header('Range')=='bytes=4-'


def test_verified_complete_partial_can_finish_offline():
    from unittest.mock import patch
    data=b'complete download'
    with temp_workspace() as root:
        target=root/'pack.zip'
        target.write_bytes(b'x'*len(data))
        target.with_suffix('.zip.part').write_bytes(data)
        downloader=Downloader()
        job=DownloadJob('https://example.com/pack.zip',target,size=len(data),
                        sha512=hashlib.sha512(data).hexdigest())
        with patch.object(downloader,'_opener',side_effect=AssertionError('unexpected network request')):
            assert downloader.download_one(job)
            assert target.read_bytes()==data
            assert downloader.download_one(job)


def test_anonymous_https_retries_direct_after_system_proxy_failure():
    import io
    from unittest.mock import Mock, patch
    import urllib.error

    downloader = Downloader(retries=2)
    proxy, direct = Mock(), Mock()
    proxy.open.side_effect = urllib.error.URLError('proxy unavailable')
    direct.open.return_value = io.BytesIO(b'{"hits":[]}')
    url = 'https://api.modrinth.com/v2/search'
    with patch('urllib.request.getproxies', return_value={'https':'http://proxy.invalid'}), (
            patch.object(downloader, '_opener', side_effect=[proxy,direct])) as open_route, (
            patch.object(downloader, '_retry_wait')):
        assert downloader.fetch_json(url) == {'hits':[]}
        assert [call.kwargs for call in open_route.call_args_list] == [{},{'direct':True}]
        assert proxy.open.call_args.args[0] is not direct.open.call_args.args[0]


def test_stale_partial_range_restarts_even_with_one_attempt():
    import io
    import urllib.error
    from unittest.mock import Mock, patch

    body = b'valid payload'
    with temp_workspace() as root:
        path = root/'mod.jar'
        path.with_suffix('.jar.part').write_bytes(b'old data')
        response = io.BytesIO(body)
        response.status = 200
        response.headers = {'Content-Length':str(len(body))}
        opener = Mock()
        url = 'https://cdn.modrinth.com/test.jar'
        opener.open.side_effect = [urllib.error.HTTPError(url,416,'Range',{},None),response]
        downloader = Downloader(retries=1)
        with patch.object(downloader,'_opener',return_value=opener):
            assert downloader.download_one(DownloadJob(url,path,size=len(body),sha1=hashlib.sha1(body).hexdigest()))
        assert opener.open.call_args_list[0].args[0].get_header('Range') == 'bytes=8-'
        assert opener.open.call_args_list[1].args[0].get_header('Range') is None
        assert path.read_bytes() == body


def test_transfer_bytes_propagate_to_parallel_workers_and_skip_cached_files():
    payload=b'a'*140000;server=FakeServer({'/one':payload,'/two':payload}).start()
    try:
        with temp_workspace() as root:
            downloader=Downloader(retries=1);received=[];event=threading.Event()
            jobs=[DownloadJob(server.url('/'+name),root/name,size=len(payload)) for name in ('one','two')]
            with downloader.cancellable(event,received.append):
                ok,failed=downloader.download_many(jobs)
            assert len(ok)==2 and not failed and sum(received)==len(payload)*2
            received.clear()
            with downloader.cancellable(event,received.append):
                downloader.download_many(jobs)
            assert received==[], 'Local cache checks must not count as network bytes'
            # Context exit cannot leak telemetry into later unrelated operations.
            downloader.fetch(server.url('/one'),binary=True);assert received==[]
    finally:server.stop()


def test_download_ok():
    data = b"hello world"
    srv = FakeServer({"/f": data}).start()
    try:
        with temp_workspace() as d:
            dl = Downloader(retries=1)
            job = DownloadJob(srv.url("/f"), d / "out.bin",
                              sha1=hashlib.sha1(data).hexdigest(), size=len(data))
            assert dl.download_one(job) is True
            assert (d / "out.bin").read_bytes() == data
            assert not (d / "out.bin.part").exists()
    finally:
        srv.stop()


def test_sha1_mismatch():
    srv = FakeServer({"/f": b"corrupt"}).start()
    try:
        with temp_workspace() as d:
            dl = Downloader(retries=1)
            job = DownloadJob(srv.url("/f"), d / "o.bin", sha1="0" * 40)
            try:
                dl.download_one(job)
                assert False, "应当抛出 DownloadError"
            except DownloadError:
                pass
            assert not (d / "o.bin").exists()
    finally:
        srv.stop()


def test_size_mismatch():
    srv = FakeServer({"/f": b"abc"}).start()
    try:
        with temp_workspace() as d:
            dl = Downloader(retries=1)
            job = DownloadJob(srv.url("/f"), d / "o.bin", size=999)
            try:
                dl.download_one(job)
                assert False
            except DownloadError:
                pass
    finally:
        srv.stop()


def test_cancel_before_start():
    with temp_workspace() as d:
        dl = Downloader(retries=1)
        ev = threading.Event()
        ev.set()
        job = DownloadJob("http://127.0.0.1:1/nope", d / "x.bin", cancel_event=ev)
        try:
            dl.download_one(job)
            assert False
        except DownloadCancelled:
            pass


def test_resume_from_part():
    data = b"0123456789"
    srv = FakeServer({"/f": data}).start()
    try:
        with temp_workspace() as d:
            dl = Downloader(retries=1)
            job = DownloadJob(srv.url("/f"), d / "r.bin",
                              sha1=hashlib.sha1(data).hexdigest())
            (d / "r.bin.part").write_bytes(b"01234")
            dl.download_one(job)
            assert (d / "r.bin").read_bytes() == data
            assert srv.ranges, "续传应发送 Range 请求"
    finally:
        srv.stop()


def test_existing_valid_skips():
    data = b"skip-me"
    with temp_workspace() as d:
        dl = Downloader(retries=1)
        target = d / "e.bin"
        target.write_bytes(data)
        job = DownloadJob("http://127.0.0.1:1/nope", target, sha1=hashlib.sha1(data).hexdigest())
        assert dl.download_one(job) is True  # 不联网直接通过

def test_reusing_cancelled_batch_job_does_not_keep_old_event():
    with temp_workspace() as root:
        path = root / 'cached.jar'
        path.write_bytes(b'data')
        job = DownloadJob('https://example.org/a', path, size=4)
        downloader = Downloader()
        cancel = threading.Event()
        cancel.set()
        assert downloader.download_many([job], cancel_event=cancel) == ([], [job])
        assert downloader.download_many([job]) == ([job], [])
        assert job.cancel_event is None


def test_wrong_range_retries_cleanly_without_mixing_files():
    import io
    from unittest.mock import Mock, patch

    with temp_workspace() as root:
        path = root / 'mod.jar'
        (root / 'mod.jar.part').write_bytes(b'bad')
        partial = io.BytesIO(b'zz')
        partial.status = 206
        partial.headers = {'Content-Range': 'bytes 2-3/4', 'Content-Length': '2'}
        full = io.BytesIO(b'good')
        full.headers = {'Content-Length': '4'}
        opener = Mock()
        opener.open.side_effect = [partial, full]
        downloader = Downloader(retries=1, use_system_proxy=False)
        with patch.object(downloader, '_opener', return_value=opener):
            downloader.download_one(DownloadJob('https://example.org/a', path, size=4))
        assert opener.open.call_args.args[0].get_header('Range') is None
        assert path.read_bytes() == b'good'
