"""Initial PostgreSQL schema, frozen at revision 0001."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute(
        """CREATE TABLE chat_logs (
	id BIGSERIAL NOT NULL, 
	session_id TEXT NOT NULL, 
	user_message TEXT NOT NULL, 
	route TEXT NOT NULL, 
	route_confidence FLOAT NOT NULL, 
	router_name TEXT NOT NULL, 
	slots JSONB NOT NULL, 
	retrieved_job_ids BIGINT[] NOT NULL, 
	answer_job_ids BIGINT[] NOT NULL, 
	answer TEXT NOT NULL, 
	latency_ms JSONB NOT NULL, 
	cost_usd FLOAT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id)
)"""
    )
    op.execute(
        """CREATE TABLE faq_items (
	id BIGSERIAL NOT NULL, 
	question TEXT NOT NULL, 
	answer TEXT NOT NULL, 
	tags TEXT[] NOT NULL, 
	embedding VECTOR(1024) NOT NULL, 
	PRIMARY KEY (id)
)"""
    )
    op.execute(
        """CREATE TABLE pipeline_runs (
	id BIGSERIAL NOT NULL, 
	trigger TEXT NOT NULL, 
	started_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	status TEXT NOT NULL, 
	PRIMARY KEY (id)
)"""
    )
    op.execute(
        """CREATE TABLE sites (
	id BIGSERIAL NOT NULL, 
	name TEXT NOT NULL, 
	base_domain TEXT NOT NULL, 
	list_url TEXT NOT NULL, 
	enabled BOOLEAN DEFAULT true NOT NULL, 
	request_delay_sec FLOAT DEFAULT '3.0' NOT NULL, 
	max_requests_per_run INTEGER DEFAULT '100' NOT NULL, 
	cache_ttl_hours INTEGER DEFAULT '24' NOT NULL, 
	robots_checked_at TIMESTAMP WITH TIME ZONE, 
	robots_allowed BOOLEAN, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (base_domain)
)"""
    )
    op.execute(
        """CREATE TABLE crawl_patterns (
	id BIGSERIAL NOT NULL, 
	site_id BIGINT NOT NULL, 
	page_type TEXT NOT NULL, 
	version INTEGER NOT NULL, 
	fields JSONB NOT NULL, 
	sample_url TEXT NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	last_test JSONB, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (site_id, page_type, version), 
	FOREIGN KEY(site_id) REFERENCES sites (id)
)"""
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_crawl_patterns_active ON crawl_patterns (site_id, page_type) WHERE is_active"
    )
    op.execute(
        """CREATE TABLE pipeline_step_runs (
	id BIGSERIAL NOT NULL, 
	run_id BIGINT NOT NULL, 
	site_id BIGINT, 
	step TEXT NOT NULL, 
	in_count INTEGER NOT NULL, 
	out_count INTEGER NOT NULL, 
	failed_count INTEGER NOT NULL, 
	skipped_count INTEGER NOT NULL, 
	duration_ms INTEGER NOT NULL, 
	cost_usd FLOAT, 
	meta JSONB NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(run_id) REFERENCES pipeline_runs (id), 
	FOREIGN KEY(site_id) REFERENCES sites (id)
)"""
    )
    op.execute(
        """CREATE TABLE raw_postings (
	id BIGSERIAL NOT NULL, 
	site_id BIGINT NOT NULL, 
	source_id TEXT NOT NULL, 
	url TEXT NOT NULL, 
	html_path TEXT, 
	image_paths TEXT[] NOT NULL, 
	raw_hash TEXT NOT NULL, 
	crawl_status TEXT NOT NULL, 
	status TEXT NOT NULL, 
	duplicate_of BIGINT, 
	pattern_version INTEGER NOT NULL, 
	run_id BIGINT, 
	error TEXT, 
	fetched_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (site_id, source_id), 
	FOREIGN KEY(site_id) REFERENCES sites (id), 
	FOREIGN KEY(duplicate_of) REFERENCES raw_postings (id), 
	FOREIGN KEY(run_id) REFERENCES pipeline_runs (id)
)"""
    )
    op.execute(
        """CREATE TABLE jobs (
	id BIGSERIAL NOT NULL, 
	raw_id BIGINT NOT NULL, 
	site_id BIGINT NOT NULL, 
	company TEXT NOT NULL, 
	title TEXT NOT NULL, 
	job_category TEXT NOT NULL, 
	location_sido TEXT, 
	location_sigungu TEXT, 
	career_type TEXT NOT NULL, 
	career_min INTEGER, 
	career_max INTEGER, 
	education TEXT, 
	employment_type TEXT, 
	salary_text TEXT, 
	required_skills TEXT[] NOT NULL, 
	preferred_skills TEXT[] NOT NULL, 
	responsibilities TEXT NOT NULL, 
	requirements TEXT NOT NULL, 
	preferences TEXT NOT NULL, 
	deadline DATE, 
	source_url TEXT NOT NULL, 
	refine_model TEXT NOT NULL, 
	refine_prompt_version TEXT NOT NULL, 
	content_hash TEXT NOT NULL, 
	refined_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (raw_id), 
	FOREIGN KEY(raw_id) REFERENCES raw_postings (id), 
	FOREIGN KEY(site_id) REFERENCES sites (id)
)"""
    )
    op.execute("CREATE INDEX ix_jobs_career ON jobs (career_type, career_min)")
    op.execute("CREATE INDEX ix_jobs_content_hash ON jobs (content_hash)")
    op.execute("CREATE INDEX ix_jobs_deadline ON jobs (deadline)")
    op.execute("CREATE INDEX ix_jobs_location ON jobs (location_sido, location_sigungu)")
    op.execute("CREATE INDEX ix_jobs_skills ON jobs USING gin (required_skills)")
    op.execute(
        """CREATE TABLE parsed_postings (
	id BIGSERIAL NOT NULL, 
	raw_id BIGINT NOT NULL, 
	fields JSONB NOT NULL, 
	missing_fields TEXT[] NOT NULL, 
	text_from_ocr TEXT NOT NULL, 
	ocr_engine TEXT NOT NULL, 
	ocr_confidence FLOAT, 
	norm_text_hash TEXT NOT NULL, 
	parsed_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (raw_id), 
	FOREIGN KEY(raw_id) REFERENCES raw_postings (id)
)"""
    )
    op.execute(
        """CREATE TABLE events (
	id BIGSERIAL NOT NULL, 
	session_id TEXT NOT NULL, 
	type TEXT NOT NULL, 
	job_id BIGINT NOT NULL, 
	chat_log_id BIGINT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(job_id) REFERENCES jobs (id), 
	FOREIGN KEY(chat_log_id) REFERENCES chat_logs (id)
)"""
    )
    op.execute(
        """CREATE TABLE job_chunks (
	id BIGSERIAL NOT NULL, 
	job_id BIGINT NOT NULL, 
	chunk_type TEXT NOT NULL, 
	content TEXT NOT NULL, 
	embedding VECTOR(1024) NOT NULL, 
	embed_model TEXT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(job_id) REFERENCES jobs (id) ON DELETE CASCADE
)"""
    )


def downgrade() -> None:
    op.drop_table("job_chunks")
    op.drop_table("events")
    op.drop_table("parsed_postings")
    op.drop_table("jobs")
    op.drop_table("raw_postings")
    op.drop_table("pipeline_step_runs")
    op.drop_table("crawl_patterns")
    op.drop_table("sites")
    op.drop_table("pipeline_runs")
    op.drop_table("faq_items")
    op.drop_table("chat_logs")
