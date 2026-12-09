# Лабораторная работа №2. C4 model для проектирования архитектуры программной системы

## Титульный блок

| Поле | Значение |
|---|---|
| **Студент** | Бердников Андрей Константинович |
| **Группа** | РИС-23-3 |
| **Вариант** | Разработка автономного агента с навыками обучения и тестирования нейронных сетей (MLP) |
| **Ссылка на ЛР №1** | [Отчёт по лабораторной работе №1](<../../Lab Work №1/docs/lab1.md>) |
| **Репозиторий** | https://github.com/AndreyBerdnikov322/Software-system-architecture-design |
| **Инструмент диаграмм** | C4-PlantUML (PlantUML) |

**Тема:** Использование нотации C4 model для проектирования архитектуры программной системы.

**Цель:** Получить опыт использования графической нотации для фиксации архитектурных решений.

---

## Краткое описание системы

Автономный программный агент автоматизирует полный цикл ML-экспериментов с многослойными перцептронами (MLP): принимает задание, планирует эксперимент, готовит окружение, запускает обучение в изолированном окружении, следит за ресурсами, тестирует модель на отложенной выборке и формирует отчёт. Система не имеет собственного UI — пользователи работают через REST/gRPC API и SDK, а администратор разворачивает и настраивает систему. Требования и диаграмма вариантов использования подробно описаны в [ЛР №1](<../../Lab Work №1/docs/lab1.md>).

**Ключевые NFR из ЛР №1, влияющие на архитектуру:**

| NFR | Характеристика | Критерий |
|---|---|---|
| NFR-01 | Performance | API ≤ 300 мс (p95) при 200 RPS |
| NFR-02 | Scalability | рост параллельных экспериментов с 4 до 40: задержка постановки в очередь (p95) растёт не более чем на 20 % |
| NFR-03 | Reliability (recoverability) | RPO ≤ 5 мин, RTO ≤ 10 мин |
| NFR-04 | Security | OIDC, 2 роли, неизменяемый аудит, TLS 1.3 / AES-256, данные не покидают контур центра |
| NFR-05 | Reproducibility | повтор с тем же seed, версией данных и образом даёт метрики в пределах ±2 % |

Характеристики, не вошедшие в топ-5 ЛР №1 (п. 4.1), закрываются функциональными требованиями: наблюдаемость — FR-06, FR-24; подключаемые навыки — FR-04; развёртывание Docker Compose / Kubernetes — FR-19; контроль стоимости GPU — FR-13, FR-25.

---

## Оглавление

1. [Диаграмма системного контекста](#1-диаграмма-системного-контекста)
2. [Диаграмма контейнеров](#2-диаграмма-контейнеров)
3. [Диаграмма компонентов](#3-диаграмма-компонентов-контейнер-api-service)
4. [Компоненты второго контейнера](#4-компоненты-второго-контейнера-контейнер-agent-orchestrator)
5. [Чек-лист самопроверки](#5-чек-лист-самопроверки)

---

## 1. Диаграмма системного контекста

На диаграмме показана ровно одна проектируемая система (подписана `[System]`), оба актора из ЛР №1 и внешние системы, с которыми есть интеграция. Технологии внутренних контейнеров (СУБД, кэш, очередь) и внутренние модули на этом уровне не показываются.

### Диаграмма

![System Context](./c4/01-context.png)

### Описание элементов

| Элемент | Тип | Назначение |
|---|---|---|
| Пользователь | Person | ML-инженер, исследователь, аналитик, руководитель центра (SH-01, SH-02, SH-03, SH-05) и внешние интеграторы (SH-07): ставят задания, следят за ходом, подтверждают критические действия |
| Администратор | Person | DevOps и служба безопасности (SH-04, SH-06): развёртывание, квоты, политики, управление доступом и аудитом |
| Автономный агент ML-экспериментов (MLP) `[System]` | System | Планирует и выполняет MLP-эксперименты, тестирует модель и формирует отчёт |
| Корпоративный OIDC-провайдер | External System | Аутентификация сотрудников и выпуск токенов (A-12) |
| Объектное хранилище | External System | S3-совместимое хранилище датасетов, чекпоинтов и артефактов (A-05, A-11) |
| Шлюз уведомлений | External System | Email/SMTP и webhooks/мессенджеры для уведомлений и запросов подтверждения |
| GPU-кластер | External System | Kubernetes-кластер с GPU-нодами для изолированных training jobs (A-04) |
| Внутренний LLM-сервис | External System | LLM в контуре центра для планировщика агента и RAG (A-17) |
| Платформа наблюдаемости | External System | Сбор метрик, логов и трассировки экспериментов |

Поставщики GPU-инфраструктуры (SH-08) актором не являются (см. ЛР №1, п. 1.1), поэтому на диаграмме показан только сам GPU-кластер как внешняя система.

### Внешние интеграции

| Внешняя система | Протокол | Назначение |
|---|---|---|
| OIDC-провайдер | HTTPS/OIDC | Проверка JWT, получение ролей |
| Объектное хранилище | HTTPS/S3 | Чтение датасетов, запись чекпоинтов и артефактов |
| Шлюз уведомлений | SMTP, HTTPS webhooks | Уведомления о завершении, ошибках и запросы подтверждения (FR-11, FR-13) |
| GPU-кластер | HTTPS/Kubernetes API | Запуск изолированных training jobs (FR-05) |
| Внутренний LLM-сервис | HTTPS/REST | План эксперимента, эмбеддинги, подсказки (FR-03, FR-15) |
| Платформа наблюдаемости | OTLP | Экспорт метрик, логов и трейсов |

---

## 2. Диаграмма контейнеров

Система состоит из 8 контейнеров: пять сервисов (API, оркестратор, исполнитель навыков, обучающий воркер, RAG-сервис), одна очередь событий и два хранилища (PostgreSQL, Redis). Сервисы общаются по gRPC/HTTP, события и задачи передаются через AMQP, доступ к данным — по SQL, телеметрия — по OTLP.

### Диаграмма

![Containers](./c4/02-containers.png)

### Описание контейнеров

| Контейнер | Тип | Технология | Назначение | Какие FR покрывает |
|---|---|---|---|---|
| API Service | Container: API | Python 3.12, FastAPI | REST/gRPC API и SDK: валидация, управление экспериментами, подтверждения, отчёты, админ-настройки, аудит | FR-01, FR-02, FR-06, FR-07, FR-09, FR-12, FR-13, FR-14, FR-18, FR-21, FR-22, FR-23, FR-25 |
| Agent Orchestrator | Container: Service | Python 3.12, asyncio | Планирование, durable workflow, квоты, approval gate, повторы, контроль метрик и аномалий, уведомления | FR-03, FR-05, FR-07, FR-11, FR-13, FR-20, FR-24 |
| Skill Executor | Container: Service | Python 3.12, plugin runtime | Навыки: подготовка данных, HPO, тестирование, отчёт; запуск training jobs, работа с кэшем | FR-04, FR-08, FR-10, FR-16, FR-17 |
| Training Worker | Container: Worker | PyTorch 2.x, CUDA (ephemeral) | Обучение и тестирование MLP в изолированном контейнере на GPU, отправка метрик, чекпоинты | FR-05, FR-06, FR-08, FR-20 |
| RAG Service | Container: Service | Python 3.12, FastAPI | Эмбеддинги и поиск по документации, логам и лучшим практикам | FR-15 |
| Metadata DB | Container: Database | PostgreSQL 16 + pgvector | Эксперименты, версии, журнал аудита, эмбеддинги RAG | FR-10, FR-22, FR-15 |
| Cache | Container: Cache | Redis 7 | Кэш повторяющихся операций и счётчики квот | FR-16, FR-25 |
| Event Bus | Container: Queue | RabbitMQ 3.13 | События шагов, метрики воркера, очередь задач обучения | FR-03, FR-04, FR-06 |

FR-19 (локальное развёртывание в Docker Compose / Kubernetes) относится ко всем контейнерам сразу и реализуется манифестами развёртывания, а не отдельным контейнером.

### Основные сетевые взаимодействия

| От → к | Протокол | Назначение |
|---|---|---|
| API Service → Agent Orchestrator | gRPC | Команды старта, остановки и подтверждения |
| Agent Orchestrator → Skill Executor | gRPC | Вызов навыков шагов эксперимента |
| Skill Executor → Event Bus → Training Worker | AMQP | Постановка и доставка задач обучения |
| Training Worker → Event Bus → Agent Orchestrator | AMQP | Метрики и логи не реже 1 раза в 30 с (FR-06, FR-24) |
| Skill Executor → GPU-кластер | HTTPS/Kubernetes API | Создание training job, в котором запускается Training Worker |
| Agent Orchestrator → RAG Service | HTTP/REST | Подсказки для гиперпараметров и диагностики |
| Agent Orchestrator, RAG Service → LLM-сервис | HTTPS/REST | План эксперимента, эмбеддинги |
| Сервисы → Metadata DB / Cache | SQL / Redis protocol | Состояние, версии, аудит, кэш, квоты |

### Внешние системы на уровне контейнеров

| Система | Тип | Назначение | Связанные FR / NFR |
|---|---|---|---|
| OIDC-провайдер | External System | Корпоративная аутентификация | FR-12, NFR-04 |
| Объектное хранилище | External System | Датасеты, чекпоинты, артефакты | FR-08, FR-10, FR-20 |
| Шлюз уведомлений | External System | Email и webhooks | FR-11, FR-13 |
| GPU-кластер | External System | Изолированные training jobs | FR-05, FR-19 |
| Внутренний LLM-сервис | External System | Планирование и RAG | FR-03, FR-15, NFR-04 |
| Платформа наблюдаемости | External System | Метрики, логи, трассировка | FR-06, FR-24 |

### Выбор архитектурного стиля — сравнение

Выбран сервис-ориентированный стиль с событийной интеграцией и изолированными GPU-воркерами: синхронные операции обслуживает API, долгие эксперименты — асинхронный оркестратор, задачи и события идут через RabbitMQ, а обучение масштабируется независимо от API. Монолит и слоистый монолит отклонены: GPU-нагрузку нужно масштабировать и изолировать отдельно, а длинные задачи в одном процессе плохо переживают сбои; serverless — из-за холодных стартов, ограничений GPU и непредсказуемой стоимости; чистая хореография без оркестратора — из-за сложности отслеживания состояния эксперимента и пауз на подтверждение. Стиль обеспечивает NFR-01 (тяжёлая работа вынесена из API), NFR-02 (воркеры масштабируются независимо через очередь), NFR-03 (повторы и возобновление с чекпоинта, RPO ≤ 5 мин, RTO ≤ 10 мин), NFR-04 (изоляция обучения, единая точка входа с RBAC и аудитом, LLM и данные остаются в контуре) и NFR-05 (версионирование конфигураций, данных и образа окружения).

---

## 3. Диаграмма компонентов (контейнер `API Service`)

API Service выбран для детализации, потому что в нём сосредоточена основная бизнес-логика приёма, валидации, версионирования, подтверждений, администрирования и экспорта. Контейнер работает в request-response стиле и является единственной точкой входа для пользователя и администратора.

### Диаграмма

![Components API](./c4/03-components-api.png)

### Описание компонентов

| Компонент | Роль | Технология | Покрываемые FR |
|---|---|---|---|
| API Controllers | Controller / API Layer | FastAPI Routers | FR-07, FR-14, FR-21, FR-23 |
| Auth & RBAC Guard | Security | FastAPI middleware, OIDC client | FR-12 |
| Experiment Service | Application Service | Python | FR-01, FR-06, FR-07, FR-09, FR-21 |
| Validation Service | Domain Service | Python | FR-02 |
| Approval Service | Application Service | Python | FR-13 |
| Versioning Service | Domain Service | Python | FR-10 |
| Report & Export Service | Application Service | Python | FR-08, FR-18 |
| Admin Config Service | Application Service | Python | FR-25 |
| Experiment Repository | Repository | SQLAlchemy | — (хранение FR-10) |
| Orchestrator Client | Integration | gRPC client | FR-03 |
| Audit Logger | Cross-cutting / Integration | Python, transactional outbox | FR-22 |

Всего 11 компонентов (в пределах 5–12).

**Ключевые связи.** API Controllers → Auth & RBAC Guard → Experiment Service / Approval Service / Admin Config Service — in-process вызовы; Auth & RBAC Guard → OIDC-провайдер — HTTPS/OIDC; Experiment Service → Validation, Versioning, Report и Orchestrator Client — in-process; Approval Service → Orchestrator Client — передача решения approve/reject; Experiment Repository → PostgreSQL — SQL; Orchestrator Client → Agent Orchestrator — gRPC; Report & Export Service → Объектное хранилище — HTTPS/S3; API Controllers → Платформа наблюдаемости — OTLP; Experiment, Approval и Admin Config Service фиксируют действия в Audit Logger, который пишет журнал через Experiment Repository.

---

## 4. Компоненты второго контейнера (контейнер `Agent Orchestrator`)

Agent Orchestrator выбран вторым, потому что он сильно отличается от API по стилю: это event-driven/async-контейнер, который управляет долгими workflow, повторными попытками, чекпоинтами, паузами на подтверждение и реагирует на поток метрик воркера. Это показывает применение C4 к разным типам компонентов.

### Диаграмма

![Components Orchestrator](./c4/04-components-orchestrator.png)

### Описание компонентов

| Компонент | Роль | Технология | Покрываемые FR |
|---|---|---|---|
| Experiment Workflow | Application Workflow | Python asyncio state machine | FR-03, FR-07, FR-21 |
| Experiment Planner | Domain Service | Python | FR-03 |
| Policy & Quota Guard | Domain Service | Python | FR-05, FR-13, FR-25 |
| Approval Gate | Workflow Gate | asyncio Future / DB polling | FR-13 |
| Skill Dispatcher | Integration | gRPC client | FR-04 |
| Retry & Checkpoint Manager | Domain Service | Python | FR-20 |
| Metrics Monitor | Event Consumer | Python, AMQP consumer | FR-06, FR-24 |
| State Repository | Repository | SQLAlchemy | FR-20 |
| Event Publisher | Message Publisher | RabbitMQ client | FR-03, FR-04 |
| RAG Client | Integration | HTTP client | FR-15 |
| LLM Client | Integration | HTTP client | FR-03 |
| Notification Publisher | Integration | SMTP/HTTPS client | FR-11 |

Всего 12 компонентов (максимум по заданию).

**Ключевые связи.** API Service → Experiment Workflow — gRPC-команды старта, остановки и подтверждения; Experiment Workflow вызывает Planner, Policy & Quota Guard, Approval Gate, Skill Dispatcher, Retry & Checkpoint Manager, Event Publisher и Notification Publisher — in-process; Planner → RAG Client и LLM Client — in-process; Metrics Monitor получает метрики воркера из Event Bus (AMQP) и при аномалии или «зависании» останавливает эксперимент через Experiment Workflow; State Repository → PostgreSQL — SQL; Policy & Quota Guard → Redis — счётчики квот; Skill Dispatcher → Skill Executor — gRPC; Event Publisher → Event Bus — AMQP publish; RAG Client → RAG Service — HTTP; LLM Client → LLM-сервис — HTTPS/REST; Experiment Workflow → Платформа наблюдаемости — OTLP; Notification Publisher → Шлюз уведомлений — SMTP/HTTPS.

---

## 5. Чек-лист самопроверки

- [x] Все три уровня C4 на месте: Context → Containers → Components.
- [x] Context: ровно одна проектируемая система (`[System]`), оба актора из ЛР №1 и все внешние системы, включая внутренний LLM-сервис (A-17).
- [x] Context не содержит технологий внутренних контейнеров (СУБД, кэш, очередь) и внутренних модулей.
- [x] Containers: пять отдельных сервисов, сетевые протоколы (gRPC, HTTP, AMQP, OTLP) и хранилища с указанием технологий.
- [x] Все связи на диаграммах подписаны: направление, протокол/механизм и назначение.
- [x] В подписях контейнеров и компонентов указаны тип и технология.
- [x] Обоснование архитектурного стиля приведено в 3 предложениях и связано с NFR-01…NFR-05 из ЛР №1.
- [x] Components: 11 компонентов в API Service и 12 в Agent Orchestrator (в пределах 5–12), у компонентов указаны FR из ЛР №1; все FR-01…FR-25 распределены по контейнерам.
- [x] Нумерация FR и NFR совпадает с ЛР №1.
- [x] PNG встроены в отчёт, исходники PlantUML приложены в `docs/c4/` (вместе с библиотеками C4-PlantUML для сборки без сети).
- [x] Уровни не смешаны: акторы не показаны на компонентных диаграммах как внутренние элементы, СУБД — не на контексте.
