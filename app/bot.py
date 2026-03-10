import asyncio
import logging

from app.catalog import catalog
from app.db import Base, engine
from app.runtime import bot, dp


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    Base.metadata.create_all(bind=engine)
    await catalog.ensure_loaded()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
