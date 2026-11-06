
from jobda.db.models import ParsedPosting, PipelineRun, RawPosting, Site
from jobda.refine.dedup import content_hash, dedup_step


def test_hash_ignores_spacing():
    assert content_hash("A사", "백엔드 개발자", "본문", "") == content_hash(
        "a사", "백엔드  개발자!", "본 문", "")


def test_later_copy_cross_site(db):
    sites = [Site(name=str(i), base_domain=str(i), list_url="u") for i in range(2)]
    db.add_all(sites)
    db.flush()
    raws = [RawPosting(site_id=s.id, source_id="x", url="u", raw_hash="h", status="parsed") for s in sites]
    db.add_all(raws)
    db.flush()
    db.add_all([ParsedPosting(raw_id=r.id, fields={"company": "A", "title": "개발자", "body": "본문"})
                for r in raws])
    run = PipelineRun()
    db.add(run)
    db.flush()
    result = dedup_step(db, run, None)
    assert result.out_count == 1
    assert result.skipped_count == 1
    assert raws[0].status == "parsed"
    assert raws[1].status == "duplicate"
    assert raws[1].duplicate_of == raws[0].id
    assert dedup_step(db, run, None).out_count == 1
