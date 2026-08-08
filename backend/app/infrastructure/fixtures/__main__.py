import asyncio
import logging
import sys

from app.core.database import async_session
from app.infrastructure.fixtures.loader import load_fixture_set


async def main(fixture_set: str) -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    async with async_session() as db:
        created = await load_fixture_set(db, fixture_set)

    if not created:
        print(f"Fixtures {fixture_set!r} already present — nothing to do.")
        return
    for model, count in created.items():
        print(f"  {model}: {count}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "dev"))
