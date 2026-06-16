"""The run owner's active encrypted BYO LLM keys round-trip: Java-style envelope encrypt here,
then resolve_user_llm_keys decrypts them (active only, oldest first) for the run's rotation pool.
"""

import base64
import datetime
import uuid

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

import vic.db.models as m
from vic.adapters.keymanager.local_envelope import LocalEnvelopeKeyManager
from vic.jobs.run_pipeline import resolve_user_llm_keys

_MASTER_KEY = base64.b64encode(bytes(range(32))).decode()


async def test_resolve_user_llm_keys_returns_active_only_oldest_first(pg_url):
    engine = create_async_engine(pg_url)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    km = LocalEnvelopeKeyManager(_MASTER_KEY)

    user_id, vendor_id, run_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    t0 = datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC)
    async with sf() as s:
        s.add(m.User(id=user_id, email=f"{user_id}@e.com", password_hash="x"))
        s.add(m.Vendor(id=vendor_id, user_id=user_id, name="Acme", docs_url="http://d"))
        # two active keys (different providers) + one inactive — inactive must be excluded.
        s.add(m.UserLlmKey(user_id=user_id, name="gem", provider="gemini",
                           model="gemini-2.5-flash",
                           key_encrypted=km.encrypt(str(user_id), b"AIza-one"),
                           is_active=True, created_at=t0))
        s.add(m.UserLlmKey(user_id=user_id, name="claude", provider="anthropic",
                           model="claude-opus-4-8",
                           key_encrypted=km.encrypt(str(user_id), b"sk-ant-two"),
                           is_active=True, created_at=t0 + datetime.timedelta(hours=1)))
        s.add(m.UserLlmKey(user_id=user_id, name="off", provider="openai", model="gpt-5.5",
                           key_encrypted=km.encrypt(str(user_id), b"sk-three"),
                           is_active=False, created_at=t0 + datetime.timedelta(hours=2)))
        await s.commit()
        s.add(m.Run(id=run_id, vendor_id=vendor_id, status="PENDING_CONFIRM"))
        await s.commit()

    keys = await resolve_user_llm_keys(sf, run_id, km)
    assert keys == [
        ("gemini", "AIza-one", "gemini-2.5-flash"),
        ("anthropic", "sk-ant-two", "claude-opus-4-8"),
    ]

    # a user with no keys resolves to an empty list (engine falls back to its provider).
    u2, v2, r2 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    async with sf() as s:
        s.add(m.User(id=u2, email=f"{u2}@e.com", password_hash="x"))
        s.add(m.Vendor(id=v2, user_id=u2, name="None", docs_url="http://d"))
        await s.commit()
        s.add(m.Run(id=r2, vendor_id=v2, status="PENDING_CONFIRM"))
        await s.commit()
    assert await resolve_user_llm_keys(sf, r2, km) == []

    await engine.dispose()
