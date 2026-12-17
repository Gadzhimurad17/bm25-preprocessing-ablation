# Архитектура

```mermaid
flowchart TD
 UI[Браузер] --> API[FastAPI]
 API --> Service[Поисковый сервис]
 Service --> Repo[Репозиторий данных]
 Repo --> Data[JSONL и TSV]
 Service --> Model[Индекс и ранжирование]
 Model --> Pipeline[Обработка текста]
 CLI[CLI] --> Study[Эксперимент]
 Study --> Repo
 Study --> Model
 Study --> Eval[Метрики и статистика]
 Eval --> Files[Отчёты]
 API --> Files
```

GET /api/report и /api/search?q=bm25&mask=11 сохранены. GET /api/health, /api/datasets, /api/configurations описывают среду. GET /api/experiments/extended возвращает закреплённый прогон. Суффиксы /effects, /interactions, /errors и /export дают отдельные представления. POST /api/explain, /api/compare и /api/preprocess используют схемы backend/schemas.py. Интерактивный OpenAPI доступен по /docs при наличии доступа к ресурсам Swagger. Сам интерфейс работает без CDN.

Сервер для локального запуска. Лимиты — 300 символов запроса, K до 20, шесть индексов в LRU. Ключ содержит настройки, алгоритм и контрольную сумму корпуса. Корпус читается при первом обращении. После изменения данных или алгоритма пересчитайте отчёт и перезапустите процесс. Изменение корпуса между запусками проверяется по SHA-256. Версию алгоритма для сохранённых отчётов надо контролировать вручную. Тяжёлые вычисления запускаются через CLI.
