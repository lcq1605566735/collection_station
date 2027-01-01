"""REQ-037：视频爆款拆解（解析映射、串行排队、下载约束、抽帧预算、临时目录清理、视觉回退）；REQ-039：片段截取与播放。"""

import json
from time import monotonic
from unittest.mock import Mock

import httpx
import pytest
from sqlalchemy import select

from app.core import video_analyze, video_clips, video_fetch, video_parse, video_temp
from app.core.config import settings
from app.core.responses import ApiError
from app.core.security import encrypt_secret
from app.models.material import Material, MaterialBreakdown, MaterialBreakdownTask, MaterialMedia, MaterialVideo
from app.models.model import BreakdownSetting, Model

COMMON = ("topic", "hook", "structure", "spread", "conversion", "data")
VIDEO = {key: f"内容-{key}" for key in COMMON + (
    "first3", "density", "emotion", "editing", "audiovisual", "persona", "ending",
)}
ARTICLE = {key: f"内容-{key}" for key in COMMON + (
    "headline", "layout", "density", "images", "value", "search", "comments",
)}
SEGMENTS = ["开场提问", "证据铺垫", "行动引导"]
MATERIALS = "/api/v1/materials"
META = {"容器": "mp4", "视频": {"编码": "h264", "宽": 720, "高": 960, "帧率": 29.97}, "音频": {"编码": "aac", "采样率": 44100.0}}
PARSED = {"video_url": "https://cdn.example.invalid/v.mp4", "title": "解析标题", "author": "解析作者",
          "cover_url": "", "images": []}


def reply(text):
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})


def assert_clean():
    root = video_temp.root()
    assert not (root.exists() and list(root.iterdir()))


def submit(client, path, **body):
    response = client.post(path, json=body)
    assert response.status_code == 200
    return client.get(path).json()["data"]


@pytest.fixture(autouse=True)
def temp_root(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "VIDEO_TEMP_ROOT", str(tmp_path / "video"))
    # @doc REQ-039：片段目录按用例隔离
    monkeypatch.setattr(settings, "VIDEO_CLIP_ROOT", str(tmp_path / "clips"))


@pytest.fixture
def chat(db, monkeypatch):
    model = Model(name="视觉模型", model_name="vision", api_key=encrypt_secret("fake"),
                  base_url="https://example.invalid/v1", enabled=False)
    db.add(model)
    db.flush()
    db.add(BreakdownSetting(model_id=model.id, prompt="自定义指令"))
    db.commit()
    mock = Mock(return_value=reply(json.dumps(dict(VIDEO, segments=SEGMENTS))))
    monkeypatch.setattr(httpx, "post", mock)
    return mock


@pytest.fixture
def pipeline(monkeypatch):
    """把解析、下载、分析、抽帧换成桩，只验证拆解链路与清理。"""
    calls = {}

    def download(url, target, referer):
        calls["download"] = {"url": url, "referer": referer}
        target.write_bytes(b"video-bytes")
        return target

    def frames(path, directory, out_dir, times, deadline):
        out_dir.mkdir(parents=True, exist_ok=True)
        sheet = out_dir / "sheet_1.jpg"
        sheet.write_bytes(b"jpeg")
        calls["frames"] = list(times)
        return [sheet]

    monkeypatch.setattr(video_fetch, "download", download)
    monkeypatch.setattr(video_parse, "parse", lambda link: dict(PARSED))
    monkeypatch.setattr(video_analyze, "probe", lambda path, directory, deadline: {"duration": 12.0, "meta": META})
    monkeypatch.setattr(video_analyze, "cuts", lambda path, directory, deadline: [0.9, 3.1])
    monkeypatch.setattr(video_analyze, "volume", lambda path, directory, deadline: {"平均": -27.3, "最大": -0.4})
    def cut(video, directory, out_dir, key, start, end, deadline):
        (out_dir / video_clips.filename(key)).write_bytes(b"clip")
        calls.setdefault("clips", []).append((key, start, end))
        return True

    monkeypatch.setattr(video_analyze, "frames", frames)
    monkeypatch.setattr(video_analyze, "data_url", lambda path: "data:image/jpeg;base64,ZmFrZQ==")
    monkeypatch.setattr(video_clips, "cut", cut)
    return calls


@pytest.fixture
def video_material(db):
    material = db.scalar(select(Material).order_by(Material.id))
    material.video = MaterialVideo(video_url="https://v.xhscdn.com/demo.mp4")
    material.media = MaterialMedia(viral_note_id="video-1", source_url="https://www.xiaohongshu.com/explore/demo",
                                   collects=25)
    db.commit()
    return material


@pytest.fixture
def article_material(db):
    material = db.scalar(select(Material).order_by(Material.id))
    material.video = None
    material.media = MaterialMedia(viral_note_id="article-1", source_url="https://www.xiaohongshu.com/explore/probe",
                                   collects=0)
    db.commit()
    return material


def test_probe_judges_video_without_video_row(client, db, auth_headers, chat, pipeline, article_material, monkeypatch):
    monkeypatch.setattr(video_parse, "probe", lambda link: dict(PARSED))
    path = f"{MATERIALS}/{article_material.id}/breakdown"
    client.headers.update(auth_headers)
    data = submit(client, path)
    assert data["task"] is None
    assert data["clips"]["visual"] is True
    assert data["clips"]["analysis"]["解析结果"] == {"标题": "解析标题", "作者": "解析作者"}
    assert pipeline["download"]["url"] == PARSED["video_url"]
    assert [part["type"] for part in chat.call_args.kwargs["json"]["messages"][1]["content"]] == ["text", "image_url"]
    assert_clean()
    # @doc BUG-012：判定结果落库，素材接口随后返回 isVideo，且不保存带签名的直链
    db.expire_all()
    assert db.get(MaterialVideo, article_material.id).video_url is None
    item = client.get(f"{MATERIALS}/{article_material.id}").json()["data"]
    assert item["isVideo"] is True and item["videoUrl"] is None


def test_xhs_note_api_judges_video_when_parse_fails(client, db, auth_headers, chat, pipeline, article_material, monkeypatch):
    # @doc BUG-012：parse-video 解析不了小红书，改由笔记详情接口判定；视频笔记走视频管线
    from app.core import xhs_note

    article_material.platform = "xhs"
    db.commit()
    monkeypatch.setattr(video_parse, "probe", lambda link: None)
    monkeypatch.setattr(xhs_note, "fetch_note", lambda session, link: {
        "is_video": True, "video_url": "https://sns-video.xhscdn.com/v.mp4", "title": "笔记", "author": "作者"})
    client.headers.update(auth_headers)
    data = submit(client, f"{MATERIALS}/{article_material.id}/breakdown")
    assert data["clips"]["visual"] is True
    assert pipeline["download"]["url"] == "https://sns-video.xhscdn.com/v.mp4"
    db.expire_all()
    assert db.get(MaterialVideo, article_material.id) is not None
    assert_clean()


@pytest.mark.parametrize("note", [{"images": ["https://x/i.jpg"]}, None])
def test_xhs_note_api_image_note_stays_text(client, db, auth_headers, chat, pipeline, article_material, monkeypatch, note):
    from app.core import xhs_note

    article_material.platform = "xhs"
    db.commit()

    def fetch(session, link):
        if note is None:
            raise ApiError("查询失败", 502)
        return note

    monkeypatch.setattr(video_parse, "probe", lambda link: None)
    monkeypatch.setattr(xhs_note, "fetch_note", fetch)
    client.headers.update(auth_headers)
    data = submit(client, f"{MATERIALS}/{article_material.id}/breakdown")
    assert "download" not in pipeline
    assert not data["clips"] or not data["clips"].get("visual")
    db.expire_all()
    assert db.get(MaterialVideo, article_material.id) is None


def test_is_video_link():
    assert video_parse.is_video_link("douyin", "https://www.douyin.com/video/1")
    assert video_parse.is_video_link("bili", "https://www.bilibili.com/video/BV1xx")
    assert not video_parse.is_video_link("bili", "https://www.bilibili.com/read/cv1")
    assert not video_parse.is_video_link("xhs", "https://www.xiaohongshu.com/explore/abc")
    assert not video_parse.is_video_link("douyin", "https://douyin.com.evil.test/video/1")
    assert not video_parse.is_video_link("douyin", None)


@pytest.mark.parametrize("probed", [
    {"video_url": "", "title": "图集", "author": "", "cover_url": "", "images": ["https://cdn.example.invalid/i.jpg"]},
    None,
])
def test_probe_non_video_stays_text(client, db, auth_headers, chat, pipeline, article_material, monkeypatch, probed):
    monkeypatch.setattr(video_parse, "probe", lambda link: probed)
    chat.return_value = reply(json.dumps(ARTICLE))
    path = f"{MATERIALS}/{article_material.id}/breakdown"
    client.headers.update(auth_headers)
    data = submit(client, path)
    # 图集或解析不了都不算失败：按现有图文拆解走，不下载、不抽帧
    assert data["task"] is None and data["clips"] is None and data["fields"] == ARTICLE
    assert "download" not in pipeline and "frames" not in pipeline
    assert isinstance(chat.call_args.kwargs["json"]["messages"][1]["content"], str)
    assert_clean()


def test_video_pipeline_persists_evidence(client, db, auth_headers, chat, pipeline, video_material):
    path = f"{MATERIALS}/{video_material.id}/breakdown"
    client.headers.update(auth_headers)
    data = submit(client, path, duration=30)
    assert data["task"] is None and data["fields"]["segments"] == SEGMENTS
    clips = data["clips"]
    # 时长优先用 ffprobe 实测值（12 秒），不是提交时的 30 秒
    assert clips["duration"] == 12.0 and clips["visual"] is True
    assert clips["segments"] == [[0, 5], [5, 10], [10, 12.0]]
    analysis = clips["analysis"]
    assert analysis["视频元数据"] == META
    assert analysis["场景切点（秒）"] == [0.9, 3.1]
    assert analysis["音量（dB）"] == {"平均": -27.3, "最大": -0.4}
    assert analysis["抽帧时间点（秒）"] == pipeline["frames"] == [0.5, 1.5, 2.5, 5.0, 10.0]
    assert "解析结果" not in analysis  # 素材已有直链时不调用 parse-video
    assert pipeline["download"] == {"url": "https://v.xhscdn.com/demo.mp4", "referer": "https://www.xiaohongshu.com/"}
    messages = chat.call_args.kwargs["json"]["messages"]
    content = messages[1]["content"]
    assert [part["type"] for part in content] == ["text", "image_url"]
    assert content[1]["image_url"]["url"] == "data:image/jpeg;base64,ZmFrZQ=="
    assert json.loads(content[0]["text"].split("\n", 1)[1])["视频证据"] == analysis
    assert "已附按时间顺序抽取的画面拼图" in messages[0]["content"]
    assert "仅有文字数据" not in messages[0]["content"]
    assert db.get(MaterialBreakdown, video_material.id).clips == clips
    assert_clean()


def test_parse_path_when_no_direct_link(client, db, auth_headers, chat, pipeline, video_material):
    video_material.video.video_url = None
    db.commit()
    path = f"{MATERIALS}/{video_material.id}/breakdown"
    client.headers.update(auth_headers)
    data = submit(client, path)
    assert data["task"] is None
    assert pipeline["download"] == {"url": PARSED["video_url"], "referer": "https://www.xiaohongshu.com/"}
    assert data["clips"]["analysis"]["解析结果"] == {"标题": "解析标题", "作者": "解析作者"}
    assert_clean()


def test_stale_direct_link_reparses_once(client, db, auth_headers, chat, pipeline, video_material, monkeypatch):
    calls, parsed = [], []

    def download(url, target, referer):
        calls.append(url)
        if len(calls) == 1:
            raise ApiError("视频下载被拒绝（HTTP 403），请检查 Referer 配置或重新解析", status=502)
        target.write_bytes(b"video-bytes")
        return target

    monkeypatch.setattr(video_fetch, "download", download)
    monkeypatch.setattr(video_parse, "parse", lambda link: parsed.append(link) or dict(PARSED))
    path = f"{MATERIALS}/{video_material.id}/breakdown"
    client.headers.update(auth_headers)
    data = submit(client, path)
    assert data["task"] is None
    # 素材里的直链约 2 小时过期：下载被拒后重新解析一次再下载
    assert calls == ["https://v.xhscdn.com/demo.mp4", PARSED["video_url"]]
    assert parsed == ["https://www.xiaohongshu.com/explore/demo"]
    assert_clean()


def test_vision_fallback_annotates_result(client, db, auth_headers, chat, pipeline, video_material):
    path = f"{MATERIALS}/{video_material.id}/breakdown"
    client.headers.update(auth_headers)
    chat.side_effect = [httpx.Response(400, json={"error": {"message": "image not supported"}}),
                        reply(json.dumps(dict(VIDEO, segments=SEGMENTS)))]
    data = submit(client, path)
    assert data["task"] is None and data["clips"]["visual"] is False
    assert data["clips"]["analysis"]["画面分析"].startswith("拆解模型不支持图片输入")
    assert chat.call_count == 2
    messages = chat.call_args.kwargs["json"]["messages"]
    assert isinstance(messages[1]["content"], str)
    assert "本次未做画面分析" in messages[0]["content"] and "仅有文字数据" in messages[0]["content"]
    assert_clean()


@pytest.mark.parametrize("stage,message", [
    ("parse", "解析阶段失败：视频解析失败，请确认链接后重试"),
    ("download", "下载阶段失败：视频下载失败，请稍后重试"),
    ("analyze", "分析阶段失败：视频分析失败，请确认视频文件完整"),
    ("frames", "抽帧阶段失败：抽帧拼图生成失败"),
])
def test_stage_failures_clean_temp(client, db, auth_headers, chat, pipeline, video_material, monkeypatch, stage, message):
    if stage == "parse":
        video_material.video.video_url = None
        db.commit()

        def parse(link):
            raise ApiError("视频解析失败，请确认链接后重试", status=502)

        monkeypatch.setattr(video_parse, "parse", parse)
    elif stage == "download":
        def download(url, target, referer):
            raise ApiError("视频下载失败，请稍后重试", status=502)

        monkeypatch.setattr(video_fetch, "download", download)
    elif stage == "analyze":
        def probe(path, directory, deadline):
            raise ApiError("视频分析失败，请确认视频文件完整", status=502)

        monkeypatch.setattr(video_analyze, "probe", probe)
    else:
        def frames(path, directory, out_dir, times, deadline):
            raise ApiError("抽帧拼图生成失败", status=502)

        monkeypatch.setattr(video_analyze, "frames", frames)
    path = f"{MATERIALS}/{video_material.id}/breakdown"
    client.headers.update(auth_headers)
    data = submit(client, path)
    assert data["fields"] is None and data["task"] == {"status": "failed", "error": message}
    assert db.get(MaterialBreakdown, video_material.id) is None
    chat.assert_not_called()
    assert_clean()


def test_video_without_source_stays_text_only(client, db, auth_headers, chat):
    material = db.scalar(select(Material).order_by(Material.id))
    material.video = MaterialVideo(video_url=None)
    material.url = None
    db.commit()
    path = f"{MATERIALS}/{material.id}/breakdown"
    client.headers.update(auth_headers)
    data = submit(client, path, duration=11.2)
    assert data["clips"] == {"duration": 11.2, "first3": [0, 3], "segments": [[0, 5], [5, 10], [10, 11.2]]}
    content = chat.call_args.kwargs["json"]["messages"][1]["content"]
    assert isinstance(content, str) and "视频证据" not in content
    assert_clean()


def test_article_has_no_video_evidence(client, db, auth_headers, chat):
    material = db.scalar(select(Material).order_by(Material.id))
    path = f"{MATERIALS}/{material.id}/breakdown"
    client.headers.update(auth_headers)
    chat.return_value = reply(json.dumps(ARTICLE))
    data = submit(client, path)
    assert data["clips"] is None and data["fields"] == ARTICLE
    assert "视频证据" not in chat.call_args.kwargs["json"]["messages"][1]["content"]
    assert_clean()


def test_stage_exposed_only_while_running(client, db, auth_headers):
    from app.core.breakdown import set_stage

    material = db.scalar(select(Material).order_by(Material.id))
    db.add(MaterialBreakdownTask(material_id=material.id, status="running"))
    db.commit()
    client.headers.update(auth_headers)
    path = f"{MATERIALS}/{material.id}/breakdown"
    assert client.get(path).json()["data"]["task"] == {"status": "running", "error": None}
    set_stage(material.id, "download")
    assert client.get(path).json()["data"]["task"]["stage"] == "download"
    set_stage(material.id, None)
    assert "stage" not in client.get(path).json()["data"]["task"]


def test_parse_maps_payload_and_errors(monkeypatch):
    monkeypatch.setattr(settings, "PARSE_VIDEO_BASE_URL", "http://parse.invalid")
    monkeypatch.setattr(video_parse, "MIN_INTERVAL", 0.0)
    monkeypatch.setattr(video_parse, "sleep", lambda seconds: None)
    payload = {"status": "success", "data": {
        "title": "标题", "video_url": "https://cdn.example.invalid/v.mp4?upsig=abc&deadline=1",
        "cover_url": "https://cdn.example.invalid/c.jpg", "author": {"name": "作者"},
        "images": [{"url": "https://cdn.example.invalid/i.jpg"}, {"live_photo_url": "x"}],
    }}
    get = Mock(return_value=httpx.Response(200, json=payload))
    monkeypatch.setattr(httpx, "get", get)
    share = "分享文案 https://www.bilibili.com/video/BV1"
    assert video_parse.parse(share) == {
        "video_url": "https://cdn.example.invalid/v.mp4?upsig=abc&deadline=1", "title": "标题", "author": "作者",
        "cover_url": "https://cdn.example.invalid/c.jpg", "images": ["https://cdn.example.invalid/i.jpg"],
    }
    assert get.call_args.kwargs["params"] == {"url": share}
    for code, message in [("UNSUPPORTED_URL", "视频链接无法识别或平台不支持"),
                          ("ID_PARSE_NOT_SUPPORTED", "该平台不支持按 ID 解析，请提供分享链接"),
                          ("PARSE_FAILED", "视频解析失败，请确认链接后重试"),
                          ("UNAUTHORIZED", "视频解析服务鉴权失败，请检查配置")]:
        get.return_value = httpx.Response(400, json={"status": "error", "error": {"code": code, "message": "x"}})
        with pytest.raises(ApiError) as exc:
            video_parse.parse(share)
        assert exc.value.message == message
    get.return_value = httpx.Response(200, json={"status": "success", "data": {"title": "图集", "images": []}})
    with pytest.raises(ApiError) as exc:
        video_parse.parse(share)
    assert exc.value.message == "解析结果没有视频直链（可能是图集或直播）"


def test_parse_retries_on_rate_limit(monkeypatch):
    monkeypatch.setattr(settings, "PARSE_VIDEO_BASE_URL", "http://parse.invalid")
    monkeypatch.setattr(video_parse, "MIN_INTERVAL", 0.0)
    monkeypatch.setattr(video_parse, "sleep", lambda seconds: None)
    limited = httpx.Response(429, headers={"Retry-After": "1"},
                             json={"status": "error", "error": {"code": "RATE_LIMITED"}})
    get = Mock(side_effect=[limited, httpx.Response(200, json={"status": "success", "data": PARSED})])
    monkeypatch.setattr(httpx, "get", get)
    assert video_parse.parse("https://www.bilibili.com/video/BV1")["video_url"] == PARSED["video_url"]
    assert get.call_count == 2
    get.side_effect = [limited] * 3
    with pytest.raises(ApiError) as exc:
        video_parse.parse("https://www.bilibili.com/video/BV1")
    assert exc.value.message == "视频解析服务限流，请稍后重试"
    assert get.call_count == 5


def test_parse_queue_waits_between_calls(monkeypatch):
    waits = []
    monkeypatch.setattr(settings, "PARSE_VIDEO_BASE_URL", "http://parse.invalid")
    monkeypatch.setattr(video_parse, "MIN_INTERVAL", 1.0)
    monkeypatch.setattr(video_parse, "_next_at", 0.0)
    monkeypatch.setattr(video_parse, "sleep", lambda seconds: waits.append(seconds))
    monkeypatch.setattr(httpx, "get", Mock(return_value=httpx.Response(
        200, json={"status": "success", "data": PARSED})))
    for _ in range(3):
        video_parse.parse("https://www.bilibili.com/video/BV1")
    # 第一次不等，之后每次都等到距上次请求满 1 秒
    assert len(waits) == 2 and all(0 < value <= 1.0 for value in waits)


def test_probe_returns_none_or_empty_video(monkeypatch):
    monkeypatch.setattr(settings, "PARSE_VIDEO_BASE_URL", "http://parse.invalid")
    monkeypatch.setattr(video_parse, "MIN_INTERVAL", 0.0)
    monkeypatch.setattr(video_parse, "sleep", lambda seconds: None)
    get = Mock(return_value=httpx.Response(400, json={"status": "error", "error": {"code": "UNSUPPORTED_URL"}}))
    monkeypatch.setattr(httpx, "get", get)
    assert video_parse.probe("https://example.invalid/x") is None
    get.return_value = httpx.Response(200, json={"status": "success", "data": {
        "title": "图集", "images": [{"url": "https://cdn.example.invalid/i.jpg"}]}})
    assert video_parse.probe("https://www.xiaohongshu.com/explore/x") == {
        "video_url": "", "title": "图集", "author": "", "cover_url": "", "images": ["https://cdn.example.invalid/i.jpg"],
    }
    monkeypatch.setattr(settings, "PARSE_VIDEO_BASE_URL", "")
    assert video_parse.probe("https://www.xiaohongshu.com/explore/x") is None


def _client(monkeypatch, handler):
    real = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: real(transport=httpx.MockTransport(handler), **kwargs))


def test_download_headers_and_atomic_rename(monkeypatch, tmp_path):
    seen = {}

    def handler(request):
        seen["headers"] = request.headers
        return httpx.Response(200, content=b"video-bytes")

    _client(monkeypatch, handler)
    target = tmp_path / "video.mp4"
    assert video_fetch.download("https://cdn.example.invalid/v.mp4?upsig=abc", target,
                                "https://www.bilibili.com/") == target
    assert target.read_bytes() == b"video-bytes"
    assert not (tmp_path / "video.mp4.part").exists()
    assert seen["headers"]["referer"] == "https://www.bilibili.com/"
    assert seen["headers"]["user-agent"].startswith("Mozilla/5.0")


@pytest.mark.parametrize("status,message", [
    (403, "视频下载被拒绝（HTTP 403），请检查 Referer 配置或重新解析"),
    (200, "视频文件超过大小上限"),
])
def test_download_rejects_and_cleans_part(monkeypatch, tmp_path, status, message):
    monkeypatch.setattr(settings, "VIDEO_MAX_BYTES", 1024)
    _client(monkeypatch, lambda request: httpx.Response(status, content=b"x" * 4096))
    target = tmp_path / "video.mp4"
    with pytest.raises(ApiError) as exc:
        video_fetch.download("https://cdn.example.invalid/v.mp4", target, "")
    assert exc.value.message == message
    assert not target.exists() and not (tmp_path / "video.mp4.part").exists()


def test_download_rejects_internal_address(tmp_path):
    with pytest.raises(ApiError) as exc:
        video_fetch.download("http://127.0.0.1:8080/v.mp4", tmp_path / "video.mp4", "")
    assert exc.value.message == "视频直链指向内网地址"


def test_referer_for():
    assert video_fetch.referer_for("bili", "") == "https://www.bilibili.com/"
    assert video_fetch.referer_for("unknown", "https://www.example.com/a?b=1") == "https://www.example.com/"
    assert video_fetch.referer_for("", "") == ""


def test_frame_times_budget(monkeypatch):
    assert video_analyze.frame_times(None) == [0.5, 1.5, 2.5]
    assert video_analyze.frame_times(55.5) == [
        0.5, 1.5, 2.5, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 40.0, 45.0, 50.0, 55.0,
    ]
    long_times = video_analyze.frame_times(3600)
    assert len(long_times) <= settings.VIDEO_FRAME_MAX_COUNT and long_times[:3] == [0.5, 1.5, 2.5]
    monkeypatch.setattr(settings, "VIDEO_FRAME_INTERVAL", 10)
    assert video_analyze.frame_times(25)[3:] == [10.0, 20.0]


def test_cleanup_retries_then_queues(monkeypatch):
    directory = video_temp.create_dir()
    (directory / "video.mp4").write_bytes(b"x")
    attempts = []
    real = video_temp.shutil.rmtree

    def busy(path, *args, **kwargs):
        attempts.append(path)
        raise OSError("busy")

    monkeypatch.setattr(video_temp.shutil, "rmtree", busy)
    monkeypatch.setattr(video_temp, "sleep", lambda seconds: None)
    video_temp.cleanup(directory)
    assert len(attempts) == 3 and directory.exists()
    assert video_temp._pending == [directory]
    monkeypatch.setattr(video_temp.shutil, "rmtree", real)
    video_temp.sweep_expired()
    assert not directory.exists() and video_temp._pending == []


def test_sweep_all_and_capacity_limit(monkeypatch):
    first = video_temp.create_dir()
    (first / "video.mp4").write_bytes(b"x" * 10)
    assert video_temp.sweep_all() == 1 and not first.exists()
    monkeypatch.setattr(settings, "VIDEO_TEMP_MAX_TOTAL_BYTES", 1)
    kept = video_temp.create_dir()
    (kept / "video.mp4").write_bytes(b"x" * 10)
    with pytest.raises(ApiError) as exc:
        video_temp.create_dir()
    assert exc.value.status == 503 and kept.exists()


def test_startup_scan_clears_temp_root():
    from fastapi.testclient import TestClient

    from app.main import create_app

    directory = video_temp.create_dir()
    (directory / "video.mp4").write_bytes(b"x")
    with TestClient(create_app()):
        pass
    assert not directory.exists()


def test_clips_are_cut_and_served(client, db, auth_headers, viewer_headers, chat, pipeline, video_material):
    path = f"{MATERIALS}/{video_material.id}/breakdown"
    assert client.get(f"{path}/clips/first3").status_code == 401
    client.headers.update(auth_headers)
    data = submit(client, path)
    clips = data["clips"]
    files = clips["files"]
    assert clips["clipNote"] == ""
    assert list(files) == ["first3", "0", "1", "2"]
    assert pipeline["clips"] == [("first3", 0.0, 3.0), (0, 0.0, 5.0), (1, 5.0, 10.0), (2, 10.0, 12.0)]
    assert all(video_clips.resolve(value) for value in files.values())
    # @doc REQ-039 R8：片段路径只写进结果，不进提示词
    context = json.loads(chat.call_args.kwargs["json"]["messages"][1]["content"][0]["text"].split("\n", 1)[1])
    assert "files" not in context["时间区间（秒）"] and "clipNote" not in context["时间区间（秒）"]
    response = client.get(f"{path}/clips/first3")
    assert response.status_code == 200 and response.content == b"clip"
    assert response.headers["content-type"] == "video/mp4"
    assert client.get(f"{path}/clips/9").status_code == 404
    client.headers.update(viewer_headers)
    assert client.get(f"{path}/clips/0").status_code == 200
    assert_clean()


def test_clip_cut_failure_keeps_result(client, db, auth_headers, chat, pipeline, video_material, monkeypatch):
    attempts = []

    def cut(video, directory, out_dir, key, start, end, deadline):
        attempts.append(key)
        if len(attempts) > 2:
            return False
        (out_dir / video_clips.filename(key)).write_bytes(b"clip")
        return True

    monkeypatch.setattr(video_clips, "cut", cut)
    path = f"{MATERIALS}/{video_material.id}/breakdown"
    client.headers.update(auth_headers)
    data = submit(client, path)
    # @doc REQ-039 R5：截取中断不影响拆解，已截取的片段照常播放
    assert data["fields"]["segments"] == SEGMENTS and data["task"] is None
    assert list(data["clips"]["files"]) == ["first3", "0"]
    assert data["clips"]["clipNote"] == "片段截取在第 3 个片段中断"
    assert client.get(f"{path}/clips/0").status_code == 200
    assert client.get(f"{path}/clips/2").status_code == 404
    assert_clean()


def test_failed_breakdown_removes_new_clips(client, db, auth_headers, chat, pipeline, video_material):
    path = f"{MATERIALS}/{video_material.id}/breakdown"
    client.headers.update(auth_headers)
    chat.return_value = httpx.Response(500, json={"error": "boom"})
    data = submit(client, path)
    assert data["task"]["status"] == "failed" and data["fields"] is None
    # @doc REQ-039 R7：拆解失败时本次新建的片段目录随临时目录一起删除
    assert not list(video_clips.root().iterdir())
    assert_clean()


def test_delete_result_removes_clips(client, db, auth_headers, chat, pipeline, video_material):
    path = f"{MATERIALS}/{video_material.id}/breakdown"
    client.headers.update(auth_headers)
    data = submit(client, path)
    directory = video_clips.root() / data["clips"]["files"]["first3"].split("/")[0]
    assert directory.is_dir()
    assert client.delete(path).status_code == 200
    assert not directory.exists()
    assert client.get(f"{path}/clips/first3").status_code == 404


def test_startup_sweep_keeps_referenced_clips(client, db, auth_headers, chat, pipeline, video_material):
    from fastapi.testclient import TestClient

    from app.main import create_app

    path = f"{MATERIALS}/{video_material.id}/breakdown"
    client.headers.update(auth_headers)
    data = submit(client, path)
    kept = video_clips.root() / data["clips"]["files"]["first3"].split("/")[0]
    orphan = video_clips.create_dir()
    (orphan / "first3.mp4").write_bytes(b"x")
    with TestClient(create_app()):
        pass
    assert kept.is_dir() and not orphan.exists()


def test_clip_ranges_limit_and_resolve(monkeypatch, tmp_path):
    assert video_clips.ranges(12.0) == [("first3", 0.0, 3.0), (0, 0.0, 5.0), (1, 5.0, 10.0), (2, 10.0, 12.0)]
    monkeypatch.setattr(settings, "VIDEO_CLIP_MAX_COUNT", 2)

    def cut(video, directory, out_dir, key, start, end, deadline):
        (out_dir / video_clips.filename(key)).write_bytes(b"clip")
        return True

    monkeypatch.setattr(video_clips, "cut", cut)
    out_dir = video_clips.create_dir()
    files, note = video_clips.cut_all(tmp_path / "video.mp4", tmp_path, out_dir, 12.0, monotonic() + 60)
    assert list(files) == ["first3", "0"] and note == "片段数超过上限 2，只截取了前 2 个"
    assert video_clips.resolve(files["first3"]) == out_dir / "first3.mp4"
    assert video_clips.resolve("../../etc/passwd") is None
    assert video_clips.resolve("abc/first3.mp4") is None
    assert video_clips.resolve(None) is None
    assert video_clips.resolve(f"{'0' * 32}/first3.mp4") is None
