# Telegram Price Bot

Telegram-бот с прайс-листом, каталогом брендов и моделей, корзиной и оформлением заказа.

Поддерживаемые источники прайса:

- локальный Excel `.xlsx`
- локальный CSV
- Google Sheets по публичной CSV-ссылке
- удалённый CSV на сервере
- удалённый JSON на сервере

## Что умеет

- показывает список брендов
- показывает категории и модели внутри бренда
- выводит карточки товаров с ценой
- добавляет товары в корзину
- оформляет заказ и отправляет его администратору
- показывает историю заказов пользователя
- позволяет обновить прайс командой `/refresh_prices`

## Формат прайса

Нужны колонки с понятными названиями. Бот поддерживает синонимы:

- `brand`, `бренд`
- `category`, `категория`
- `model`, `модель`, `артикул`, `sku`
- `name`, `product`, `товар`
- `price`, `цена`
- `currency`, `валюта`
- `description`, `описание` (опционально)
- `stock`, `остаток` (опционально)

Пример строки:

| brand | category | model | name | price | currency | stock |
| --- | --- | --- | --- | --- | --- | --- |
| Dyson | Стайлеры | HS-08 | Dyson HS-08 Ceramic Pink | 34400 | RUB | В наличии |

## Запуск

1. Создайте бота через `@BotFather`.
2. Скопируйте `.env.example` в `.env` и заполните значения.
3. Установите зависимости:

```bash
uv sync
```

или

```bash
pip install -e .
```

4. Для первого запуска можно оставить демо-прайс в `sample_data/pricelist.csv` или поменять источник в `.env`.
5. Запустите бота:

```bash
python -m app.bot
```

Для Vercel используйте:

- `APP_URL` - адрес проекта на Vercel, например `https://your-project.vercel.app`
- `TELEGRAM_WEBHOOK_SECRET` - секрет для Telegram webhook

## Команды

- `/start` - главное меню
- `/refresh_prices` - принудительно обновить кэш прайса

Команду обновления может использовать только `ADMIN_CHAT_ID`.

## Vercel

Проект уже подготовлен под Vercel:

- entrypoint: `api/index.py`
- конфиг: `vercel.json`
- webhook setup: `python -m scripts.set_webhook`

После деплоя нужно выставить переменные окружения в Vercel и выполнить установку webhook.

## Источники прайса

### 1. Excel

```env
PRICE_SOURCE=local_excel
PRICE_FILE_PATH=./sample_data/pricelist.xlsx
```

Поддерживается `.xlsx`. Если у вас старый `.xls`, лучше сохранить его как `.xlsx`.

### 1a. Локальный CSV

```env
PRICE_SOURCE=local_csv
PRICE_FILE_PATH=./sample_data/pricelist.csv
```

### 2. Google Sheets

Опубликуйте лист в CSV и вставьте ссылку:

```env
PRICE_SOURCE=google_sheets
GOOGLE_SHEETS_CSV_URL=https://docs.google.com/spreadsheets/d/FILE_ID/export?format=csv&gid=0
```

### 3. Файл на сервере

CSV:

```env
PRICE_SOURCE=remote_csv
PRICE_SOURCE_URL=https://example.com/pricelist.csv
```

JSON:

```env
PRICE_SOURCE=remote_json
PRICE_SOURCE_URL=https://example.com/pricelist.json
```

Для JSON ожидается массив объектов с теми же полями.
