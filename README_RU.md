# ORBIT backend — пополнения Stars + CryptoPay

## Переменные окружения (обязательно)
- BOT_TOKEN — токен @BotFather
- DATABASE_URL — PostgreSQL
- TG_WEBHOOK_SECRET — случайная строка (защита вебхука Telegram)
- CRYPTOPAY_TOKEN — токен API из @CryptoBot (Crypto Pay)
- STARS_TO_ORBIT — сколько ORBIT за 1 ⭐ (по умолчанию 100)
- ASSET_RATES — JSON курсов к ORBIT, например {"TON":1500,"USDT":1000,"TRX":30}

## После деплоя
1. Установи вебхук Telegram (браузер/curl):
https://api.telegram.org/bot<BOT_TOKEN>/setWebhook?url=https://YOUR-SERVICE.onrender.com/api/telegram/webhook&secret_token=<TG_WEBHOOK_SECRET>
2. В @CryptoBot → Crypto Pay → My Apps → твоё приложение → Webhooks:
   URL: https://YOUR-SERVICE.onrender.com/api/cryptopay/webhook
3. В orbit_mini_app.html замени строку API_BASE на URL своего сервиса.
4. Проверь /health → {"ok":true}
5. Открой приложение в Telegram → Пополнить → 1 ⭐ для теста.

## Следующим этапом
- Вывод (withdrawals) с ручным апрувом
- Ограничить allow_origins до GitHub Pages
- Rate limits и wager requirement