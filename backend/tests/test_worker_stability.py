import json
import threading
from copy import deepcopy
from threading import Barrier, Event, Thread

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core import worker
from app.core.collector import CollectItem, PageResult
from app.core.config import settings
from app.core.db import Base
from app.core.responses import ApiError
from app.core.screening import ScreenResult, prompt_version
from app.core.security import decrypt_secret
from app.models.batch import CollectBatch
from app.models.job import CollectJob
from app.models.review import ReviewItem
from app.routers import collect


def _config():
    return {
        "id": 123,
        "name": "固定模型",
        "vendor": "offline",
        "base_url": "https://offline.invalid/v1",
        "model_name": "offline-original",
        "api_key": "offline-secret-original",
        "prompt": "固定提示词",
        "params": {"temperature": 0.2, "maxTokens": 100},
    }


@pytest.fixture
def sessions(tmp_path, monkeypatch):
    engine = create_engine(
        f"sqlite+pysqlite:///{(tmp_path / 'worker.db').as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 5},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(worker, "SessionLocal", factory)
    monkeypatch.setattr(worker, "load_model_config", lambda db: (_config(), ""))
    monkeypatch.setattr(worker, "fetch_payload", lambda *args: ({}, None))
    monkeypatch.setattr(worker, "parse_page", lambda *args: _page(1, 2))
    monkeypatch.setattr(worker, "screen", lambda *args: ScreenResult("pass", 0.9, "离线通过"))
    monkeypatch.setattr(collect, "start_batch", worker.start_batch)
    yield factory
    assert not worker._RUNNERS
    engine.dispose()


def _batch(sessions, **values):
    with sessions() as db:
        batch = CollectBatch(
            name="并发隔离批次", platform="douyin", content_type="article", mode="api",
            status=values.pop("status", "running"), total=10, collected=0,
            tool_name="离线工具", endpoint="/offline/search",
            conds={"keyword": "离线"}, owner="测试", **values,
        )
        db.add(batch)
        db.commit()
        return batch.id


def _page(*ids):
    return PageResult(
        items=[CollectItem(title=f"条目-{i}", url=f"https://offline.invalid/{i}") for i in ids],
        has_more=False, state={"cursor": 0},
    )


def _control(sessions, batch_id, action):
    with sessions() as db:
        return getattr(collect, f"{action}_batch")(batch_id, db=db, _=None)


def _records(sessions, batch_id):
    with sessions() as db:
        return (
            db.get(CollectBatch, batch_id),
            db.scalar(select(CollectJob).where(CollectJob.batch_id == batch_id)),
            db.scalars(select(ReviewItem).where(ReviewItem.batch_id == batch_id).order_by(ReviewItem.id)).all(),
        )


def _thread(target):
    errors = []

    def run():
        try:
            target()
        except BaseException as exc:
            errors.append(exc)

    thread = Thread(target=run)
    thread.start()
    return thread, errors


def _join(handle):
    thread, errors = handle
    thread.join(10)
    assert not thread.is_alive()
    assert not errors


@pytest.mark.parametrize("phase", ["fetch", "screen"])
def test_active_worker_quick_pause_and_concurrent_resume(sessions, monkeypatch, phase):
    batch_id = _batch(sessions)
    entered, release = Event(), Event()
    calls, screens, outcomes = [], [], []

    def fetch(*args):
        calls.append(args[-1])
        if phase == "fetch":
            entered.set()
            assert release.wait(10)
        return {}, None

    def screen(cfg, title, *args):
        screens.append(title)
        if phase == "screen" and len(screens) == 1:
            entered.set()
            assert release.wait(10)
        return ScreenResult("pass", 0.8, "离线")

    monkeypatch.setattr(worker, "fetch_payload", fetch)
    monkeypatch.setattr(worker, "screen", screen)
    running = _thread(lambda: worker.run_batch(batch_id))
    gate = Barrier(5)

    def resume():
        gate.wait(5)
        try:
            outcomes.append(_control(sessions, batch_id, "resume")["data"]["status"])
        except ApiError as exc:
            outcomes.append(exc.status)

    competitors = []
    try:
        assert entered.wait(5)
        paused = _control(sessions, batch_id, "pause")["data"]
        assert paused["status"] == "paused"
        assert paused["diagnostics"]["stopReason"] == "paused"
        competitors = [_thread(resume) for _ in range(4)]
        gate.wait(5)
        for handle in competitors:
            _join(handle)
        assert outcomes.count("running") == 1
        assert outcomes.count(400) == 3
        duplicate = _thread(lambda: worker.run_batch(batch_id))
        _join(duplicate)
        assert len(calls) == 1
        assert worker._RUNNERS[batch_id] is True
    finally:
        release.set()
        _join(running)
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == "done"
    assert len(calls) == job.diagnostics["counts"]["requestedPages"] == 1
    assert screens == ["条目-1", "条目-2"]
    assert batch.collected == job.collected == len(items) == 2
    assert job.diagnostics["stopReason"] == "upstream_exhausted"


@pytest.mark.parametrize("page_limit", [1, 2])
def test_resume_after_worker_observed_pause_is_handed_off(sessions, monkeypatch, page_limit):
    monkeypatch.setattr(settings, "COLLECT_MAX_PAGES", page_limit)
    batch_id = _batch(sessions)
    exiting, release = Event(), Event()
    calls = []
    original_pause = worker._pause_job

    def fetch(*args):
        calls.append(args[-1])
        if len(calls) == 1:
            _control(sessions, batch_id, "pause")
        return {}, None

    def pause(db, job):
        exiting.set()
        assert release.wait(10)
        original_pause(db, job)

    monkeypatch.setattr(worker, "fetch_payload", fetch)
    monkeypatch.setattr(worker, "_pause_job", pause)
    running = _thread(lambda: worker.run_batch(batch_id))
    try:
        assert exiting.wait(5)
        monkeypatch.setattr(settings, "COLLECT_MAX_PAGES", 20)
        assert _control(sessions, batch_id, "resume")["data"]["status"] == "running"
    finally:
        release.set()
        _join(running)
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == ("done" if page_limit == 2 else "failed")
    assert len(calls) == job.diagnostics["counts"]["requestedPages"] == page_limit
    assert job.diagnostics["pageLimit"] == page_limit
    if page_limit == 2:
        assert calls[0] == calls[1]
        assert len(items) == 2
    else:
        assert job.diagnostics["stopReason"] == "page_cap"
        assert not items


def test_pause_before_finalization_does_not_get_overwritten(sessions, monkeypatch):
    batch_id = _batch(sessions)
    finishing, release = Event(), Event()
    original_finalize = worker._finalize

    def finalize(*args):
        finishing.set()
        assert release.wait(10)
        original_finalize(*args)

    monkeypatch.setattr(worker, "_finalize", finalize)
    running = _thread(lambda: worker.run_batch(batch_id))
    try:
        assert finishing.wait(5)
        _control(sessions, batch_id, "pause")
    finally:
        release.set()
        _join(running)
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == "paused"
    assert batch.finished_at is job.finished_at is None
    assert job.diagnostics["stopReason"] == "paused"
    assert len(items) == 2
    monkeypatch.setattr(collect, "start_batch", worker.run_batch)
    _control(sessions, batch_id, "resume")
    batch, job, _ = _records(sessions, batch_id)
    assert batch.status == job.status == "done"
    assert job.diagnostics["counts"]["requestedPages"] == 1


def test_start_batch_reserves_before_thread_starts(sessions, monkeypatch):
    batch_id = _batch(sessions)
    queued = []

    class QueuedThread:
        def __init__(self, **kwargs):
            queued.append(kwargs)

        def start(self):
            pass

    monkeypatch.setattr(threading, "Thread", QueuedThread)
    try:
        worker.start_batch(batch_id)
        worker.start_batch(batch_id)
        worker.run_batch(batch_id)
        assert len(queued) == 1
    finally:
        if queued:
            queued[0]["target"](*queued[0]["args"])
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == "done"
    assert job.diagnostics["counts"]["requestedPages"] == 1
    assert len(items) == 2


def test_thread_start_failure_closes_batch(sessions, monkeypatch):
    batch_id = _batch(sessions)

    class BrokenThread:
        def __init__(self, **kwargs):
            pass

        def start(self):
            raise RuntimeError("offline-secret-must-not-leak")

    monkeypatch.setattr(threading, "Thread", BrokenThread)
    worker.start_batch(batch_id)
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == "failed"
    assert job.diagnostics["stopReason"] == "worker_error"
    assert "secret" not in batch.error
    assert not items


def test_two_batches_collect_same_url_without_stalling(sessions, monkeypatch):
    ids = [_batch(sessions), _batch(sessions)]
    gate = Barrier(2)

    def fetch(*args):
        gate.wait(5)
        return {}, None

    monkeypatch.setattr(worker, "fetch_payload", fetch)
    handles = [_thread(lambda batch_id=batch_id: worker.run_batch(batch_id)) for batch_id in ids]
    for handle in handles:
        _join(handle)
    rows = [_records(sessions, batch_id) for batch_id in ids]
    assert all(batch.status == job.status == "done" for batch, job, _ in rows)
    assert sum(len(items) for _, _, items in rows) == 2
    assert sum(job.diagnostics["counts"]["inserted"] for _, job, _ in rows) == 2
    assert sum(job.diagnostics["counts"]["deduplicated"] for _, job, _ in rows) == 2
    assert sum(job.total for _, job, _ in rows) == 4


def test_real_unique_conflict_rolls_back_savepoint_only(sessions, monkeypatch):
    owner, contender = _batch(sessions), _batch(sessions)
    item = CollectItem(title="同一 URL", url="https://offline.invalid/same")
    with sessions() as db:
        assert worker._insert_item(db, db.get(CollectBatch, owner), item)
        db.commit()
    with sessions() as db:
        batch = db.get(CollectBatch, contender)
        job = worker._ensure_job(db, batch)
        db.commit()
        job.total = 7
        scalar = db.scalar
        hidden = False

        def hide_first_lookup(statement, *args, **kwargs):
            nonlocal hidden
            if not hidden and "review_items.id" in str(statement):
                hidden = True
                return None
            return scalar(statement, *args, **kwargs)

        monkeypatch.setattr(db, "scalar", hide_first_lookup)
        assert worker._insert_item(db, batch, item) is False
        assert db.is_active
        assert worker._insert_item(db, batch, CollectItem(title="后续", url="https://offline.invalid/next"))
        db.commit()
    _, job, items = _records(sessions, contender)
    assert job.total == 7
    assert [item.title for item in items] == ["后续"]


@pytest.mark.parametrize("stage", ["fetch", "parse", "insert", "screen", "commit"])
def test_unexpected_error_rolls_back_and_records_terminal_state(sessions, monkeypatch, stage):
    batch_id = _batch(sessions)
    calls = []

    def fail(*args):
        calls.append(stage)
        raise RuntimeError("offline-secret-must-not-leak")

    if stage in ("fetch", "parse", "screen"):
        monkeypatch.setattr(worker, {"fetch": "fetch_payload", "parse": "parse_page", "screen": "screen"}[stage], fail)
    elif stage == "insert":
        original = worker._insert_item

        def insert(db, batch, item):
            result = original(db, batch, item)
            if item.title == "条目-2":
                fail()
            return result

        monkeypatch.setattr(worker, "_insert_item", insert)
    else:
        def before_commit(db):
            if not calls and any(isinstance(row, ReviewItem) and row.ai_status == "pass" for row in db.dirty):
                fail()

        event.listen(sessions, "before_commit", before_commit)
    try:
        worker.run_batch(batch_id)
    finally:
        if stage == "commit":
            event.remove(sessions, "before_commit", before_commit)
    batch, job, items = _records(sessions, batch_id)
    assert len(calls) == 1
    assert batch.status == job.status == ("partial_done" if items else "failed")
    assert batch.collected == job.collected == len(items)
    assert len(items) == {"fetch": 0, "parse": 0, "insert": 1, "screen": 2, "commit": 2}[stage]
    assert batch.finished_at is not None and job.finished_at is not None
    assert job.diagnostics["stopReason"] == "worker_error"
    assert "secret" not in json.dumps(job.diagnostics) + batch.error
    assert job.total == job.diagnostics["counts"]["processed"] == len(items)
    assert all(item.ai_status == "pending" for item in items)
    worker.run_batch(batch_id)
    assert len(calls) == 1


def test_non_duplicate_integrity_error_is_not_swallowed(sessions, monkeypatch):
    batch_id = _batch(sessions)
    monkeypatch.setattr(worker, "parse_page", lambda *args: PageResult(
        items=[CollectItem(title=None, url="https://offline.invalid/invalid")], has_more=False, state={},
    ))
    worker.run_batch(batch_id)
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == "failed"
    assert not items
    assert job.diagnostics["counts"]["deduplicated"] == 0
    assert job.diagnostics["stopReason"] == "worker_error"


@pytest.mark.parametrize("code,message,duplicate", [
    (1062, "Duplicate entry for key 'review_items.uq_review_platform_url'", True),
    (1062, "Duplicate entry for key 'PRIMARY'", False),
    (1048, "Column 'title' cannot be null", False),
])
def test_mysql_duplicate_classification(sessions, monkeypatch, code, message, duplicate):
    batch_id = _batch(sessions)
    with sessions() as db:
        batch = db.get(CollectBatch, batch_id)
        flush = db.flush

        def collision(*args, **kwargs):
            if any(isinstance(row, ReviewItem) for row in db.new):
                raise IntegrityError("INSERT", {}, Exception(code, message))
            return flush(*args, **kwargs)

        monkeypatch.setattr(db, "flush", collision)
        item = CollectItem(title="重复", url="https://offline.invalid/duplicate")
        if duplicate:
            assert worker._insert_item(db, batch, item) is False
            assert db.is_active
        else:
            with pytest.raises(IntegrityError):
                worker._insert_item(db, batch, item)


@pytest.mark.parametrize("phase", ["collection", "screening"])
def test_resume_pins_encrypted_model_prompt_credentials_and_params(sessions, monkeypatch, phase):
    batch_id = _batch(sessions)
    original = _config()
    fetched, screened, loaded = [], [], []

    def load(db):
        loaded.append(True)
        return deepcopy(original), ""

    def fetch(*args):
        fetched.append(True)
        if phase == "collection" and len(fetched) == 1:
            _control(sessions, batch_id, "pause")
        return {}, None

    def screen(cfg, *args):
        screened.append(deepcopy(cfg))
        if phase == "screening" and len(screened) == 1:
            _control(sessions, batch_id, "pause")
        return ScreenResult("pass", 0.8, "离线")

    monkeypatch.setattr(worker, "load_model_config", load)
    monkeypatch.setattr(worker, "fetch_payload", fetch)
    monkeypatch.setattr(worker, "screen", screen)
    worker.run_batch(batch_id)
    batch, job, _ = _records(sessions, batch_id)
    assert batch.status == "paused"
    stored = json.dumps(job.diagnostics, ensure_ascii=False)
    assert original["api_key"] not in stored
    assert original["prompt"] not in stored
    assert original["base_url"] not in stored
    assert json.loads(decrypt_secret(job.diagnostics["_modelSnapshot"]))["config"] == original

    def replaced(db):
        pytest.fail("续采不能读取当前模型")

    monkeypatch.setattr(worker, "load_model_config", replaced)
    monkeypatch.setattr(collect, "start_batch", worker.run_batch)
    _control(sessions, batch_id, "resume")
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == "done"
    assert loaded == [True]
    assert screened == [original, original]
    assert len(fetched) == (2 if phase == "collection" else 1)
    assert batch.ai_model_id == original["id"]
    assert batch.prompt_version == prompt_version(original["prompt"])
    assert all(item.ai_model_snap["prompt_snapshot"] == original["prompt"] for item in items)
    with sessions() as db:
        output = collect.batch_detail(batch_id, db=db, _=None)
        public = json.dumps(output, ensure_ascii=False)
        assert "_modelSnapshot" not in public
        assert original["api_key"] not in public
        assert original["base_url"] not in public


def test_initial_missing_model_is_pinned_on_resume(sessions, monkeypatch):
    batch_id = _batch(sessions)
    monkeypatch.setattr(worker, "load_model_config", lambda db: (None, "没有启用的初筛模型"))

    def fetch(*args):
        _control(sessions, batch_id, "pause")
        return {}, None

    monkeypatch.setattr(worker, "fetch_payload", fetch)
    worker.run_batch(batch_id)
    monkeypatch.setattr(worker, "load_model_config", lambda db: (_config(), ""))
    monkeypatch.setattr(worker, "fetch_payload", lambda *args: ({}, None))
    monkeypatch.setattr(worker, "screen", lambda *args: pytest.fail("不能切换到新启用模型"))
    monkeypatch.setattr(collect, "start_batch", worker.run_batch)
    _control(sessions, batch_id, "resume")
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == "done"
    assert all(item.ai_status == "timeout" and item.ai_reason == "没有启用的初筛模型" for item in items)


@pytest.mark.parametrize("damage", ["missing", "corrupt", "rotated_key"])
def test_unusable_snapshot_fails_without_fetch_or_model_switch(sessions, monkeypatch, damage):
    batch_id = _batch(sessions)

    def fetch(*args):
        _control(sessions, batch_id, "pause")
        return {}, None

    monkeypatch.setattr(worker, "fetch_payload", fetch)
    worker.run_batch(batch_id)
    with sessions() as db:
        job = db.scalar(select(CollectJob).where(CollectJob.batch_id == batch_id))
        diagnostics = deepcopy(job.diagnostics)
        if damage == "missing":
            del diagnostics["_modelSnapshot"]
        elif damage == "corrupt":
            diagnostics["_modelSnapshot"] = "invalid-ciphertext"
        else:
            monkeypatch.setattr(settings, "MODEL_KEY_SECRET", "invalid-key")
        job.diagnostics = diagnostics
        db.commit()
    monkeypatch.setattr(worker, "fetch_payload", lambda *args: pytest.fail("无快照不能发收费请求"))
    monkeypatch.setattr(worker, "load_model_config", lambda db: pytest.fail("无快照不能切模型"))
    monkeypatch.setattr(collect, "start_batch", worker.run_batch)
    _control(sessions, batch_id, "resume")
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == "failed"
    assert job.diagnostics["stopReason"] == "model_snapshot_error"
    assert "快照" in batch.error
    assert job.diagnostics["counts"]["requestedPages"] == 1
    assert not items


def test_stale_pause_session_refreshes_diagnostics(sessions, monkeypatch):
    batch_id = _batch(sessions)
    with sessions() as stale:
        stale.get(CollectBatch, batch_id)
        with sessions() as db:
            batch = db.get(CollectBatch, batch_id)
            job = worker._ensure_job(db, batch)
            job.diagnostics = {"counts": {"requestedPages": 1}, "_modelSnapshot": "opaque"}
            db.commit()
        stale_job = stale.scalar(select(CollectJob).where(CollectJob.batch_id == batch_id))
        with sessions() as db:
            fresh = db.get(CollectJob, stale_job.id)
            fresh.diagnostics = {"counts": {"requestedPages": 7}, "_modelSnapshot": "new-opaque"}
            db.commit()
        result = collect.pause_batch(batch_id, db=stale, _=None)
        assert result["data"]["diagnostics"]["counts"]["requestedPages"] == 7
    _, job, _ = _records(sessions, batch_id)
    assert job.diagnostics["_modelSnapshot"] == "new-opaque"


def test_snapshot_encryption_failure_prevents_paid_work(sessions, monkeypatch):
    batch_id = _batch(sessions)
    monkeypatch.setattr(settings, "MODEL_KEY_SECRET", "")
    monkeypatch.setattr(worker, "fetch_payload", lambda *args: pytest.fail("加密失败不能发请求"))
    worker.run_batch(batch_id)
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == "failed"
    assert job.diagnostics["stopReason"] == "model_snapshot_error"
    assert job.diagnostics["counts"]["requestedPages"] == 0
    assert "加密" in batch.error
    assert not items


def test_legacy_job_without_snapshot_preserves_committed_items(sessions, monkeypatch):
    batch_id = _batch(sessions)
    with sessions() as db:
        batch = db.get(CollectBatch, batch_id)
        worker._insert_item(db, batch, CollectItem(title="历史", url="https://offline.invalid/legacy"))
        job = worker._ensure_job(db, batch)
        job.total = 9
        job.collected = batch.collected = 1
        db.commit()
    monkeypatch.setattr(worker, "load_model_config", lambda db: pytest.fail("历史模型未知不能切换"))
    monkeypatch.setattr(worker, "fetch_payload", lambda *args: pytest.fail("历史任务不能发请求"))
    worker.run_batch(batch_id)
    batch, job, items = _records(sessions, batch_id)
    assert batch.status == job.status == "partial_done"
    assert len(items) == batch.collected == job.collected == 1
    assert items[0].title == "历史" and items[0].ai_status == "pending"
    assert job.total == 9
    assert job.diagnostics["completeHistory"] is False
    assert job.diagnostics["stopReason"] == "model_snapshot_error"
