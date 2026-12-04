import logging
from functools import partial
from pathlib import Path

import typer
from sqlalchemy import select

from jobda.chat.faq import load_faq
from jobda.config import get_settings
from jobda.crawl.browser import FakeDriver, SeleniumDriver
from jobda.crawl.cache import PageCache
from jobda.crawl.crawler import load_seed_sites
from jobda.crawl.documents import make_policy
from jobda.crawl.pattern_test import active_patterns, format_result, test_site_patterns
from jobda.crawl.rules import SiteConfig
from jobda.crawl.saramin_html import site_driver
from jobda.db.models import Site
from jobda.db.session import SessionLocal
from jobda.index.embedder import make_embedder
from jobda.pipeline.fixtures import fixture_driver
from jobda.pipeline.runner import STEP_REGISTRY, build_deps, run_pipeline
from jobda.pipeline.steps import crawl_step

app = typer.Typer()
SITE_NAMES = {"saramin": "사람인", "jobkorea": "잡코리아", "all": None}


@app.command()
def seed(fixtures: bool = False) -> None:
    marker = get_settings().data_dir / ".fixture-mode"
    marker.parent.mkdir(parents=True, exist_ok=True)
    if fixtures:
        marker.touch()
    else:
        marker.unlink(missing_ok=True)
    with SessionLocal() as db:
        sites = load_seed_sites(db, Path("seeds/fixtures.json" if fixtures else "seeds/sites.json"))
        db.commit()
        typer.echo(f"Seeded {len(sites)} sites")


MAX_PAGES = typer.Option(1, "--max-pages", min=1, max=5, help="목록 페이지 수(기본 첫 페이지만)")


def execute(steps: list[str], site: str, max_pages: int = 1) -> None:
    if site not in SITE_NAMES:
        raise typer.BadParameter("site must be saramin, jobkorea or all")
    previous = STEP_REGISTRY.get("crawl")
    STEP_REGISTRY["crawl"] = partial(crawl_step, site_name=SITE_NAMES[site], max_pages=max_pages)
    try:
        with SessionLocal() as db:
            result = run_pipeline(db, steps, build_deps(get_settings()))
            typer.echo(f"run={result.id} status={result.status}")
            if result.status == "failed":
                raise typer.Exit(1)
    finally:
        if previous is not None:
            STEP_REGISTRY["crawl"] = previous


@app.command()
def crawl(site: str = "all", max_pages: int = MAX_PAGES) -> None:
    execute(["crawl"], site, max_pages=max_pages)


@app.command("pattern-test")
def pattern_test(
    site: str = typer.Option(..., "--site"), save: bool = False, cache_only: bool = False
) -> None:
    if site not in ("saramin", "jobkorea"):
        raise typer.BadParameter("site must be saramin or jobkorea")
    settings = get_settings()
    with SessionLocal() as db:
        model = db.scalar(select(Site).where(Site.name == SITE_NAMES[site], Site.enabled.is_(True)))
        if model is None:
            raise typer.BadParameter("활성 사이트가 없습니다. seed와 사이트 설정을 확인하세요.")
        if model.fetch_mode == "api":
            raise typer.BadParameter("API 사이트는 pattern-test 대상이 아닙니다.")
        fixtures = (settings.data_dir / ".fixture-mode").exists()
        cache = PageCache(settings.data_dir / ("fixtures" if fixtures else "raw") / str(model.id),
                          model.cache_ttl_hours)
        policy = make_policy(SiteConfig.from_model(model), cache, fixtures=fixtures)
        driver = FakeDriver({}) if cache_only else site_driver(
            model.base_domain, fixture_driver if fixtures else SeleniumDriver
        )
        try:
            result = test_site_patterns(db, model, driver, policy, cache, cache_only=cache_only)
            typer.echo(format_result(result))
            if save:
                active_patterns(db, model)["detail"].last_test = result.summary()
                db.commit()
            if result.error or result.blocked or result.budget_exhausted:
                raise typer.Exit(1)
        finally:
            driver.close()


@app.command("run-all")
def run_all(site: str = "all", max_pages: int = MAX_PAGES) -> None:
    execute(["crawl", "parse", "refine", "index"], site, max_pages=max_pages)


@app.command()
def schedule(
    at: str = typer.Option(
        "08:00,10:00,12:00,14:00,16:00,18:00", "--at", help="매일 실행할 한국 시각 목록 (HH:MM, 쉼표로 구분)"
    ),
    site: str = "all",
    max_pages: int = MAX_PAGES,
) -> None:
    """매일 정해진 시각에 run-all을 실행한다. 실패한 날은 기록만 남기고 다음 날 다시 시도한다."""
    from jobda.pipeline.schedule import run_daily

    logging.basicConfig(level=logging.INFO)
    run_daily(lambda: run_all(site, max_pages), at)


@app.command()
def run(steps: str = typer.Option(..., "--steps")) -> None:
    execute(steps.split(","), "all")

faq_app = typer.Typer()
app.add_typer(faq_app, name="faq")


@faq_app.command("load")
def faq_load() -> None:
    settings = get_settings()
    with SessionLocal() as db:
        count = load_faq(db, settings.data_dir / "faq/faq.yaml", make_embedder(settings))
        db.commit()
        typer.echo(f"Loaded {count} FAQ items")
