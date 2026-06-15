"""SCHEDULED_RERUN handler glue: a scheduled job carries only a vendor_id, so the engine first
creates the run row (trigger SCHEDULED, budget from settings defaults) and then drives it like a
manual run. Here we test just the row-creation step against a real Postgres; the drive itself is
covered by test_run_orchestrator.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import vic.db.models as m
from vic.config import Settings
from vic.jobs.run_pipeline import create_scheduled_run


async def test_create_scheduled_run_inserts_scheduled_run(pg_url):
    engine = create_async_engine(pg_url)
    sf = async_sessionmaker(engine, expire_on_commit=False)

    user_id, vendor_id = uuid.uuid4(), uuid.uuid4()
    async with sf() as s:
        s.add(m.User(id=user_id, email="sched@example.com", password_hash="x"))
        s.add(m.Vendor(id=vendor_id, user_id=user_id, name="Acme", docs_url="http://docs"))
        await s.commit()

    settings = Settings(scheduled_max_usd=3.5, scheduled_max_probes=42)
    run_id = await create_scheduled_run(sf, vendor_id, settings)

    async with sf() as s:
        run = await s.get(m.Run, run_id)
        assert run is not None
        assert run.vendor_id == vendor_id
        assert run.trigger == "SCHEDULED"
        assert run.status == "PENDING_CONFIRM"
        assert float(run.max_usd) == 3.5
        assert run.max_probes == 42

        runs = (await s.execute(
            select(m.Run).where(m.Run.vendor_id == vendor_id))).scalars().all()
        assert len(runs) == 1

    await engine.dispose()
