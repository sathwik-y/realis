"""The run owner's encrypted bring-your-own LLM key round-trips: Java-style envelope encrypt here,
then resolve_user_llm_key decrypts it for the run. Proves the per-user key is threaded into runs.
"""

import base64
import uuid

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import vic.db.models as m
from vic.adapters.keymanager.local_envelope import LocalEnvelopeKeyManager
from vic.jobs.run_pipeline import resolve_user_llm_key

_MASTER_KEY = base64.b64encode(bytes(range(32))).decode()


async def test_resolve_user_llm_key_round_trips(pg_url):
    engine = create_async_engine(pg_url)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    km = LocalEnvelopeKeyManager(_MASTER_KEY)

    user_id, vendor_id, run_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    secret = "sk-ant-api03-user-key"
    async with sf() as s:
        s.add(m.User(id=user_id, email=f"{user_id}@e.com", password_hash="x",
                     llm_api_key_encrypted=km.encrypt(str(user_id), secret.encode())))
        s.add(m.Vendor(id=vendor_id, user_id=user_id, name="Acme", docs_url="http://d"))
        await s.commit()
        s.add(m.Run(id=run_id, vendor_id=vendor_id, status="PENDING_CONFIRM"))
        await s.commit()

    assert await resolve_user_llm_key(sf, run_id, km) == secret

    # a user with no key resolves to None
    u2, v2, r2 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    async with sf() as s:
        s.add(m.User(id=u2, email=f"{u2}@e.com", password_hash="x"))
        s.add(m.Vendor(id=v2, user_id=u2, name="B", docs_url="http://d"))
        await s.commit()
        s.add(m.Run(id=r2, vendor_id=v2, status="PENDING_CONFIRM"))
        await s.commit()
    assert await resolve_user_llm_key(sf, r2, km) is None

    await engine.dispose()
