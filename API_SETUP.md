# Подключение футбольных данных

## Источник первой интеграции

TOTO ANALYTICS использует football-data.org API v4 для расписания, статусов матчей и результатов. Бесплатный тариф включает 12 соревнований, включая Premier League, Bundesliga, La Liga, Serie A, Ligue 1 и Champions League; live scores на бесплатном тарифе задерживаются. Коэффициенты, xG, травмы и составы в эту интеграцию не входят и не должны отображаться как доступные данные.

Источник и условия:
- https://www.football-data.org/pricing
- https://www.football-data.org/coverage
- https://www.football-data.org/documentation/quickstart

## Однократная настройка

1. Создать бесплатный аккаунт и получить API token на https://www.football-data.org/client/register.
2. Открыть репозиторий TOTO-ANALYTICS → Settings → Secrets and variables → Actions.
3. Нажать **New repository secret**.
4. Имя секрета: `FOOTBALL_DATA_TOKEN`.
5. Значение: API token из кабинета football-data.org. Не публиковать его в файлах, коммитах или сообщениях.
6. Открыть Actions → **Refresh football fixtures** → Run workflow.

После настройки расписание обновляется автоматически каждые 6 часов. Сайт читает публичный JSON-снимок из `data/fixtures.json`; API token остаётся только в GitHub Actions secret и не попадает в браузер.

## Ограничения

- Бесплатный план имеет лимит 10 запросов в минуту и задержанные live scores.
- Доступны только соревнования, включённые в бесплатное покрытие провайдера.
- Коэффициенты, xG, травмы и стартовые составы не заявляются этой интеграцией.
- Вероятности 1X2 не рассчитываются из одного расписания. Для модели потребуются исторические результаты/статистика и отдельная проверка качества.
- При ошибке API предыдущий JSON сохраняется, чтобы не потерять последнюю успешную выгрузку.
