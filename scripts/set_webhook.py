import asyncio

from app.config import get_settings
from app.runtime import bot


async def main() -> None:
    settings = get_settings()
    webhook_url = f"{settings.app_url.rstrip('/')}/api/telegram/webhook"
    try:
        await bot.set_webhook(
            url=webhook_url,
            secret_token=settings.telegram_webhook_secret,
            allowed_updates=["message", "callback_query"],
        )
        info = await bot.get_webhook_info()
        print(f"Webhook URL: {info.url}")
        print(f"Pending updates: {info.pending_update_count}")
    finally:
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
