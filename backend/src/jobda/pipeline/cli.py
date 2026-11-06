from functools import partial
from pathlib import Path

import typer

from jobda.chat.faq import load_faq
from jobda.config import get_settings
from jobda.crawl.crawler import load_seed_sites
from jobda.db.session import SessionLocal
from jobda.index.embedder import make_embedder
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


def execute(steps: list[str], site: str) -> None:
    if site not in SITE_NAMES:
        raise typer.BadParameter("site must be saramin, jobkorea or all")
    previous = STEP_REGISTRY.get("crawl")
    STEP_REGISTRY["crawl"] = partial(crawl_step, site_name=SITE_NAMES[site])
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
def crawl(site: str = "all") -> None:
    execute(["crawl"], site)


@app.command("run-all")
def run_all(site: str = "all") -> None:
    execute(["crawl", "parse", "dedup", "refine", "index"], site)


@app.command()
def run(steps: str) -> None:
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
