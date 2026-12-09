# Лабораторная работа №3. Принципы проектирования на уровне методов и классов

## Титульный блок

| Поле | Значение |
|---|---|
| **Учащийся** | Бердников Андрей Константинович |
| **Группа** | РИС-23-3 |
| **Вариант** | Разработка автономного агента с навыками обучения и тестирования нейронных сетей (MLP) |
| **Ссылка на работу №1** | [Отчёт по лабораторной работе №1](<../../Lab Work №1/docs/lab1.md>) |
| **Ссылка на работу №2** | [Отчёт по лабораторной работе №2](<../../Lab Work №2/docs/lab2.md>) |
| **Хранилище** | https://github.com/AndreyBerdnikov322/Software-system-architecture-design |
| **Выбранный вариант использования** | UC-01 [FR-01, FR-02] Отправить задание на обучение |

**Тема:** Использование принципов проектирования на уровне методов и классов.

**Цель:** Получить опыт проектирования и реализации модулей с использованием принципов KISS, YAGNI, DRY, SOLID и других.

---

## Краткое описание выбранного варианта использования

UC-01 «Отправить задание на обучение» — точка входа всей системы: Пользователь передаёт датасет, архитектуру MLP, гиперпараметры, метрики и лимиты ресурсов, а система проверяет задание, версионирует конфигурацию, фиксирует эксперимент и аудит и передаёт команду старта оркестратору. Сценарий выбран потому, что в нём больше всего деловой логики среди сценариев API Service: аутентификация и роли (FR-12), валидация (FR-02), квоты, версионирование (FR-10), аудит (FR-22) и три альтернативных исхода (ошибка валидации, отклонение, сбой оркестратора). В нём участвуют восемь компонентов контейнера API Service из ЛР №2, а контейнер Agent Orchestrator представлен заглушкой за портом.

Код реализован на Python (стек ЛР №2: Python, FastAPI, SQLAlchemy), поэтому примеры ниже даны на Python, а не на TypeScript из шаблона.

---

## Оглавление

1. [Диаграмма контейнеров](#1-диаграмма-контейнеров)
2. [Диаграмма компонентов](#2-диаграмма-компонентов)
3. [Диаграмма последовательности](#3-диаграмма-последовательности)
4. [Модель базы данных](#4-модель-базы-данных)
5. [Применение основных принципов разработки](#5-применение-основных-принципов-разработки)
6. [Дополнительные принципы разработки](#6-дополнительные-принципы-разработки)
7. [Запуск и проверка](#7-запуск-и-проверка)

---

## 1. Диаграмма контейнеров

Ниже диаграмма контейнеров из ЛР №2 (изменений в составе контейнеров и связей нет). Оранжевым выделены контейнеры, код которых приведён в этой работе: **API Service** и **Metadata DB** (схема БД реализована в SQLAlchemy). Жёлтым выделен Agent Orchestrator: его вызов реализован заглушкой за портом.

![Диаграмма контейнеров](./c4/02-containers.png)

**Детализируемый контейнер: API Service** (Python, FastAPI). Исходник диаграммы — [`c4/02-containers.puml`](./c4/02-containers.puml).

---

## 2. Диаграмма компонентов

Диаграмма компонентов API Service из ЛР №2; оранжевым выделены 7 компонентов, реализованных в коде, жёлтым — Orchestrator Client (заглушка). Компоненты Approval Service, Report & Export Service и Admin Config Service относятся к другим вариантам использования (UC-13, UC-06/UC-07, UC-11) и в этот срез не входят. Исходник — [`c4/03-components.puml`](./c4/03-components.puml).

![Диаграмма компонентов](./c4/03-components.png)

| № | Компонент | Роль | Функциональное требование | Файл с кодом |
|---|---|---|---|---|
| [1] | API Controllers | Controller / API Layer | FR-14, FR-01 | [`src/mlagent/api/controllers.py`](../src/mlagent/api/controllers.py), [`schemas.py`](../src/mlagent/api/schemas.py), [`errors.py`](../src/mlagent/api/errors.py) |
| [2] | Auth & RBAC Guard | Security | FR-12 | [`src/mlagent/api/guard.py`](../src/mlagent/api/guard.py), [`infrastructure/security.py`](../src/mlagent/infrastructure/security.py) |
| [3] | Experiment Service | Application Service | FR-01 | [`src/mlagent/application/experiment_service.py`](../src/mlagent/application/experiment_service.py) |
| [4] | Validation Service | Domain Service | FR-02 | [`src/mlagent/domain/validation.py`](../src/mlagent/domain/validation.py) |
| [5] | Versioning Service | Domain Service | FR-10 | [`src/mlagent/domain/versioning.py`](../src/mlagent/domain/versioning.py) |
| [6] | Experiment Repository | Repository | — (хранение FR-10) | [`src/mlagent/infrastructure/repositories.py`](../src/mlagent/infrastructure/repositories.py), [`db.py`](../src/mlagent/infrastructure/db.py) |
| [7] | Audit Logger | Cross-cutting / Integration | FR-22 | [`src/mlagent/application/audit.py`](../src/mlagent/application/audit.py) |
| [8] | Orchestrator Client | Integration (заглушка) | FR-03 | [`src/mlagent/infrastructure/orchestrator.py`](../src/mlagent/infrastructure/orchestrator.py) |

Доменные модели и порты лежат в [`domain/models.py`](../src/mlagent/domain/models.py), [`domain/ports.py`](../src/mlagent/domain/ports.py) и [`domain/errors.py`](../src/mlagent/domain/errors.py); точка сборки — [`main.py`](../src/mlagent/main.py).

---

## 3. Диаграмма последовательности

Показан UC-01 от запроса Пользователя до ответа с участием реальных компонентов [1]–[8] из диаграммы компонентов, БД и оркестратора. У каждого вызова указан метод с параметрами. Альтернативные ветви: токен недействителен (401), недостаточно прав (403), задание некорректно (422), задание отклонено — датасет недоступен или превышена квота (409), оркестратор недоступен (503). Исходник — [`sequence.puml`](./sequence.puml).

![Диаграмма последовательности](./sequence.png)

**Пояснения к сценарию:**

Контроллер [1] передаёт токен Guard [2], который проверяет подпись JWT и роль; при ошибке сразу возвращаются 401 или 403. Затем Experiment Service [3] получает внутренний идентификатор владельца и вызывает Validation Service [4]; тот через репозиторий [6] проверяет доступность датасета и квоту. Здесь основная точка ветвления `alt`: если есть ошибки в самом задании — записывается аудит и клиенту возвращается 422 со списком `{field, code, message}`; если задание корректно, но нарушает политику (датасет недоступен, квота исчерпана) — эксперимент сохраняется в статусе `rejected` и возвращается 409. В успешной ветви Versioning Service [5] считает версию конфигурации, репозиторий сохраняет эксперимент, Audit Logger [7] добавляет запись, транзакция фиксируется, и только после этого Orchestrator Client [8] отправляет команду старта; клиент получает 201 с `id`, `status` и `config_version`. Если оркестратор недоступен, клиент получает 503, а эксперимент остаётся в статусе `accepted` (это известное ограничение среза, см. п. 6.3).

---

## 4. Модель базы данных

Исходник — [`db-classes.puml`](./db-classes.puml) (PlantUML, нотация Crow's Foot); ниже тот же ERD на Mermaid. Схема реализована в [`infrastructure/db.py`](../src/mlagent/infrastructure/db.py).

![Базы данных](./db-classes.png)

```mermaid
erDiagram
    users {
        bigint id PK
        varchar_255 oidc_subject UK "NOT NULL"
        varchar_16 role "NOT NULL"
    }
    quotas {
        bigint user_id PK, FK
        int max_active_experiments "NOT NULL"
    }
    datasets {
        bigint id PK
        varchar_255 name UK "NOT NULL"
        varchar_1024 uri "NOT NULL"
        timestamptz created_at "NOT NULL"
    }
    experiment_configs {
        bigint id PK
        char_64 content_hash UK "NOT NULL"
        jsonb payload "NOT NULL"
        timestamptz created_at "NOT NULL"
    }
    experiments {
        bigint id PK
        bigint owner_id FK "NOT NULL"
        bigint dataset_id FK "NOT NULL"
        bigint config_id FK "NOT NULL"
        bigint cloned_from_id FK "NULL"
        varchar_16 status "NOT NULL"
        text reject_reason "NULL"
        timestamptz created_at "NOT NULL"
    }
    audit_log {
        bigint id PK
        bigint actor_id FK "NULL"
        varchar_64 action "NOT NULL"
        varchar_128 target "NOT NULL"
        varchar_32 outcome "NOT NULL"
        jsonb details "NOT NULL"
        timestamptz created_at "NOT NULL"
    }
    users ||--o| quotas : "has"
    users ||--o{ experiments : "owns"
    users |o--o{ audit_log : "acts"
    datasets ||--o{ experiments : "used by"
    experiment_configs ||--o{ experiments : "versions"
    experiments |o--o{ experiments : "cloned from"
```

**Пояснения:**

В модели шесть сущностей. Пользователь (`users`) хранит только идентификатор из OIDC и роль, без паролей (A-12); квота (`quotas`) — необязательная запись «один к нулю или одному», при её отсутствии действует значение по умолчанию. Эксперимент связан обязательной связью «многие к одному» с владельцем, датасетом и версией конфигурации; версия (`experiment_configs`) уникальна по хэшу содержимого, поэтому одинаковые задания разделяют одну запись (FR-10, NFR-05). Самосвязь `cloned_from_id` (0..1) нужна для клонирования (FR-09, UC-04), в этом срезе колонка не заполняется. Журнал аудита связан с пользователем необязательно (`actor_id` допускает `NULL` для системных событий) и устроен как «только добавление» (FR-22). Связи «многие ко многим» в срезе нет: эксперимент использует ровно один датасет и одну версию конфигурации.

**Обоснование выбора хранилища.** Реляционная БД (PostgreSQL 16, выбрана в ЛР №2) подходит потому, что нужны целостность ссылок, транзакция «эксперимент + аудит» и запросы по квотам (`count` по владельцу и статусу). Конфигурация хранится как JSONB, потому что её структура меняется вместе с навыками, а искать нужно по хэшу, а не по полям. В тестах и демо та же схема работает на SQLite через SQLAlchemy.

---

## 5. Применение основных принципов разработки

Сводная таблица (по одному примеру на принцип; ниже каждый пример разобран с фрагментом кода):

| Принцип | Где применён | Что даёт |
|---|---|---|
| KISS | [`domain/versioning.py`](../src/mlagent/domain/versioning.py): версия = SHA-256 от канонического JSON | Четыре строки вместо схемы нумерации версий; одинаковая конфигурация всегда даёт одну версию |
| YAGNI | [`infrastructure/orchestrator.py`](../src/mlagent/infrastructure/orchestrator.py) и состав статусов | Нет gRPC-клиента, повторов, клонирования, HPO: в срез они не входят |
| DRY | [`api/errors.py`](../src/mlagent/api/errors.py): один преобразователь ошибок в HTTP | Единый формат ответа для всех ошибок, контроллер без `try/except` |
| SRP | [`application/audit.py`](../src/mlagent/application/audit.py) и [`domain/validation.py`](../src/mlagent/domain/validation.py) | У каждого класса одна причина для изменения |
| OCP | [`domain/validation.py`](../src/mlagent/domain/validation.py): правила проверки как отдельные классы | Новое правило не требует правки `ValidationService` |
| LSP | [`DatasetCatalog`](../src/mlagent/domain/ports.py): `SqlDatasetCatalog` и `InMemoryDatasetCatalog` | Реализации взаимозаменяемы; это проверяет контрактный тест |
| ISP | [`domain/ports.py`](../src/mlagent/domain/ports.py): узкие порты вместо одного «репозитория» | Правило квоты зависит от двух методов, а не от всего хранилища |
| DIP | [`application/experiment_service.py`](../src/mlagent/application/experiment_service.py) и [`main.py`](../src/mlagent/main.py) | Сервис не знает о SQL и HTTP; сборка в одном месте; сервис тестируется на фейках |

### 5.1 KISS — «делай проще»

**Где:** `src/mlagent/domain/versioning.py`.

```python
class ConfigVersioning:
    def fingerprint(self, config: ExperimentConfig) -> str:
        """Одинаковая конфигурация всегда даёт одну и ту же версию (NFR-05, воспроизводимость)."""
        canonical = json.dumps(asdict(config), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
```

**Что даёт:** версионирование конфигурации (FR-10) сведено к одной чистой функции без счётчиков, блокировок и таблицы последовательностей; результат не зависит от порядка полей и одинаков на любом узле. Проверяется тестом `test_fingerprint_is_stable_and_sensitive`.

### 5.2 YAGNI — «не понадобится — не делай»

**Где:** `src/mlagent/infrastructure/orchestrator.py` и список того, что сознательно не реализовано.

```python
class LoggingOrchestratorClient:
    def start(self, experiment_id: int) -> None:
        log.info("orchestrator.start experiment_id=%s", experiment_id)
```

Порт `OrchestratorClient` содержит единственный метод `start`. Не реализованы: gRPC-клиент к оркестратору (он вне среза UC-01), повторные попытки и очередь исходящих команд, клонирование и остановка экспериментов (UC-03, UC-04), подбор гиперпараметров, RAG, уведомления, универсальный `BaseRepository`. Из статусов эксперимента заведены только три; колонка `cloned_from_id` есть в схеме, но логика клонирования не написана.

**Что даёт:** меньше кода, который нужно сопровождать и тестировать, а граница расширения уже зафиксирована портом: настоящий клиент подключается заменой одной строки в `main.py`.

### 5.3 DRY — «не повторяйся»

**Где:** `src/mlagent/api/errors.py`.

```python
def _body(exc: DomainError) -> tuple[int, dict]:
    if isinstance(exc, InvalidToken):
        return 401, {"error": "unauthorized"}
    if isinstance(exc, Forbidden):
        return 403, {"error": "forbidden"}
    if isinstance(exc, ValidationFailed):
        return 422, {"error": "validation_failed", "issues": _issues(exc.issues)}
    ...

@app.exception_handler(RequestValidationError)
async def _schema(_: Request, exc: RequestValidationError) -> JSONResponse:
    issues = [Issue(".".join(str(p) for p in e["loc"][1:]) or "body", e["type"], e["msg"]) for e in exc.errors()]
    status, body = _body(ValidationFailed(issues))
    return JSONResponse(body, status_code=status)
```

**Что даёт:** соответствие «исключение → HTTP-ответ» описано один раз. Ошибки схемы (pydantic) и ошибки правил предметной области выходят в одном формате `{field, code, message}` (FR-02), а контроллер не содержит ни одного `try/except`. Там же, в `validation.py`, создание ошибок вынесено в два помощника `_invalid` и `_rejected`.

### 5.4 SRP — принцип единственной ответственности

**Где:** `src/mlagent/application/audit.py`, `src/mlagent/domain/validation.py`, `src/mlagent/domain/versioning.py`.

```python
class AuditLogger:
    def __init__(self, trail: AuditTrail, clock: Callable[[], datetime] = utc_now) -> None: ...

    def record(self, actor_id, action, target, outcome, details=None) -> None:
        self._trail.append(actor_id, action, target, outcome, details or {}, self._clock())
```

**Что даёт:** `AuditLogger` отвечает только за формирование записи аудита; `ValidationService` — только за проверку; `ConfigVersioning` — только за версию; `ExperimentService` лишь координирует их порядок; DTO (`api/schemas.py`) отделены от доменных моделей. Изменение формата аудита, правил проверки или алгоритма версии затрагивает ровно один класс.

### 5.5 OCP — принцип открытости/закрытости

**Где:** `src/mlagent/domain/validation.py` и сборка правил в `src/mlagent/main.py`.

```python
class Rule(Protocol):
    def check(self, config: ExperimentConfig, owner_id: int) -> list[Issue]: ...

class ValidationService:
    def __init__(self, rules: list[Rule]) -> None:
        self._rules = rules

    def validate(self, config, owner_id) -> ValidationReport:
        report = ValidationReport()
        for rule in self._rules:
            for issue in rule.check(config, owner_id):
                (report.invalid if issue.kind is IssueKind.INVALID else report.rejected).append(issue)
        return report
```

**Что даёт:** новое правило (например, запрет GPU для малых сетей) — это новый класс и одна строка в списке правил. Тест `test_new_rule_plugs_in_without_changing_service` добавляет такое правило, не изменяя `ValidationService`. Это важно для требования о расширяемости (WN-01: другие архитектуры сетей добавляются как новые правила).

Подключение правил в точке сборки (`main.py`):

```python
validation = ValidationService([
    ArchitectureRule(), HyperparametersRule(), MetricsRule(), LimitsRule(),
    DatasetAvailableRule(SqlDatasetCatalog(session)),
    QuotaRule(SqlQuotaProvider(session, self.settings.default_quota), experiments),
])
```

### 5.6 LSP — принцип подстановки Барбары Лисков

**Где:** порт `DatasetCatalog` (`src/mlagent/domain/ports.py`), реализации `SqlDatasetCatalog` (`infrastructure/repositories.py`) и `InMemoryDatasetCatalog` (`infrastructure/catalog.py`), контрактный тест `tests/test_principles.py`.

```python
@pytest.fixture(params=["sql", "memory"])
def catalog(request):
    return _sql_catalog() if request.param == "sql" else InMemoryDatasetCatalog({1})

def test_catalog_contract(catalog):
    assert catalog.exists(1) is True
    assert catalog.exists(404) is False  # не исключение и не None
```

**Что даёт:** контракт («`exists` всегда возвращает `bool` и не бросает исключение для неизвестного id») выполняют обе реализации, поэтому `DatasetAvailableRule` работает с любой из них без проверок типа. Тот же тест защитит будущую реализацию на S3.

### 5.7 ISP — принцип разделения интерфейсов

**Где:** `src/mlagent/domain/ports.py`.

```python
class DatasetCatalog(Protocol):
    def exists(self, dataset_id: int) -> bool: ...

class QuotaProvider(Protocol):
    def max_active_experiments(self, owner_id: int) -> int: ...

class ActiveExperimentCounter(Protocol):
    def count_active(self, owner_id: int) -> int: ...

class ExperimentStore(Protocol):
    def add(self, experiment: Experiment) -> Experiment: ...
```

**Что даёт:** `QuotaRule` получает только `QuotaProvider` и `ActiveExperimentCounter`, а `DatasetAvailableRule` — только `DatasetCatalog`; правила не видят метод `add` и не могут случайно изменить данные. В тестах для каждого порта хватает фейка из одного метода (`FakeQuota`, `FakeCounter`). Один класс `SqlExperimentRepository` при этом реализует сразу два узких порта (`ExperimentStore` и `ActiveExperimentCounter`), и каждый клиент видит только свой.

### 5.8 DIP — принцип инверсии зависимостей

**Где:** `src/mlagent/application/experiment_service.py` (зависит от портов) и `src/mlagent/main.py` (точка сборки).

```python
class ExperimentService:
    def __init__(self, users: UserDirectory, validation: ValidationService, versioning: ConfigVersioning,
                 experiments: ExperimentStore, audit: AuditLogger, orchestrator: OrchestratorClient,
                 tx: Transaction, clock: Callable[[], datetime] = utc_now) -> None: ...
```

```python
def build_experiment_service(self, session: Session) -> ExperimentService:
    experiments = SqlExperimentRepository(session)
    ...
    return ExperimentService(users=SqlUserDirectory(session), validation=validation,
                             versioning=self.versioning, experiments=experiments,
                             audit=AuditLogger(SqlAuditTrail(session)),
                             orchestrator=self.orchestrator, tx=session)
```

**Что даёт:** слои `domain` и `application` не импортируют ни FastAPI, ни SQLAlchemy (это проверяет тест `test_domain_and_application_do_not_import_frameworks`). Конкретные реализации выбираются только в `main.py`; тесты `test_service_happy_path_with_fakes` и `test_service_rejected_does_not_start_orchestrator` проверяют весь сценарий на фейках, без БД и HTTP.

---

## 6. Дополнительные принципы разработки

### 6.1 BDUF — масштабное проектирование прежде всего

**Что это:** полное проектирование системы (все модули, интерфейсы, схемы) до начала написания кода.
**Применимость в проекте:** требования ЛР №1 и три уровня C4 ЛР №2 уже описывают всю систему (25 FR, 8 контейнеров), но проект зависит от неизвестных вещей: как поведёт себя запуск обучения на GPU-кластере, какими окажутся нагрузки, какой формат у навыков. Детально расписывать все компоненты (Approval, Report, RAG, HPO) заранее значило бы проектировать вслепую; код среза UC-01 показал, что, например, колонка `cloned_from_id` и статусы эксперимента уточняются только при реализации.
**Заключение:** отклоняем в полном виде. Применяем «достаточное проектирование»: заранее фиксируем границы (контейнеры, порты, ключевые таблицы), а внутреннее устройство остальных компонентов проектируем перед их реализацией.

### 6.2 SoC — разделение ответственности

**Что это:** система делится на части, каждая из которых решает свою задачу и мало знает о других.
**Применимость в проекте:** контейнеры ЛР №2 (API, оркестратор, исполнитель навыков, воркер) уже разделены по ответственности, а внутри API Service код разложен по четырём слоям: `api` (HTTP, DTO, ошибки), `application` (сценарий UC-01), `domain` (правила, модели, порты), `infrastructure` (SQL, JWT, заглушка оркестратора). Зависимости направлены внутрь, что проверяется тестом на запрет импорта фреймворков в `domain` и `application`.
**Заключение:** применяем. Для системы с несколькими сервисами и заменяемыми внешними системами (OIDC, S3, GPU-кластер) разделение ответственности — основа сопровождаемости и тестируемости (NFR-01…NFR-05 легче проверять по слоям).

### 6.3 MVP — минимально жизнеспособный продукт

**Что это:** первая версия с минимальным набором функций, позволяющим получить ценность и обратную связь.
**Применимость в проекте:** ЛР №1 уже разделила требования по MoSCoW; ядро (Must) — приём и проверка задания, изоляция, чекпоинты, отчёт, RBAC, аудит. Срез UC-01 — первый вертикальный кусок MVP: Пользователь отправляет задание и получает ответ о принятии, а все решения сохраняются. Остальное (RAG, HPO, экспорт MLflow, уведомления) — Should/Could и откладывается. Осознанные упрощения среза: заглушка оркестратора и отсутствие outbox для команды старта; при сбое оркестратора эксперимент остаётся `accepted`, и надёжная доставка команды старта (outbox или сверка статусов) потребуется в следующих итерациях.
**Заключение:** применяем. MVP-подход позволяет быстро получить рабочий сквозной сценарий и не тратить GPU-время и силы на второстепенные функции.

### 6.4 PoC — доказательство концепции

**Что это:** небольшой эксперимент, который проверяет, что рискованная идея технически осуществима.
**Применимость в проекте:** срез UC-01 использует знакомые технологии (REST, SQL, JWT) и рисков не несёт, поэтому PoC для него не нужен. Рискованные места проекта другие: запуск изолированных training jobs с лимитами GPU через Kubernetes API, durable workflow с паузой на подтверждение, поиск через pgvector в RAG.
**Заключение:** применяем точечно: делаем короткие PoC для запуска training job на GPU-кластере и durable workflow оркестратора до начала их реализации; для UC-01 PoC отклоняем как лишний.

---

## 7. Запуск и проверка

```bash
pip install -r requirements.txt
python -m pytest -q          # 20 passed
python scripts/demo.py       # четыре сценария UC-01 через HTTP-слой
```

Результат тестов: **20 passed** (11 сквозных тестов API и 9 модульных на принципы). Вывод демо-скрипта (сохранён в [`demo-output.txt`](./demo-output.txt)):

```text
1. Корректное задание
  HTTP 201
  {"id": 1, "status": "accepted", "config_version": "7be06a77...971fe9"}

2. Неизвестная активация
  HTTP 422
  {"error": "validation_failed", "issues": [{"field": "architecture.hidden_layers[0].activation", "code": "unknown_activation", ...}]}

3. Датасет недоступен
  HTTP 409
  {"error": "experiment_rejected", "experiment_id": 2, "status": "rejected", "issues": [{"field": "dataset_id", "code": "dataset_unavailable", ...}]}

4. Без токена
  HTTP 401
```

Запуск сервиса: `MLAGENT_JWT_PUBLIC_KEY_FILE=<файл с открытым ключом OIDC> uvicorn --factory --app-dir src mlagent.main:create_app`.

---

## Чек-лист самопроверки

- [x] Диаграммы C4 из работы №2 присутствуют, детализируемый контейнер (API Service) и компоненты обозначены цветом.
- [x] Диаграмма последовательности использует действительные компоненты C4 [1]–[8], есть ветви `alt` (401, 403, 422, 409, 503).
- [x] Модель БД: 6 сущностей, типы, обязательность и уникальность, PK/FK, кратности в нотации Crow's Foot; хранилище обосновано.
- [x] Код: сквозной срез UC-01 через слои API → приложение → домен → хранилище → БД.
- [x] Таблица «принцип → где → что даёт» и разбор с фрагментами для восьми принципов.
- [x] По BDUF, SoC, MVP и PoC даны заключения с привязкой к проекту.
- [x] Исходники диаграмм (`.puml`) приложены.
- [x] Код собирается и запускается: 20 тестов проходят, демо-скрипт выполняется.
