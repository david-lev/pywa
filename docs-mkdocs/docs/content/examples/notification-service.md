---
description: "A small HTTP API any backend can call to send approved templates: idempotency keys, an outbox, retries with backoff, delivery tracking and opt-out."
---

--8<-- "examples/notification-service/README.md"

## Get it

```bash
pywa new examples notification-service
```

The full project (Docker files, `pyproject.toml`, `.env.example`) is on [GitHub](https://github.com/david-lev/pywa/tree/master/examples/notification-service).

## The code

<!-- fmt:off -->

=== "main.py"

    ```python linenums="1"
    --8<-- "examples/notification-service/main.py"
    ```

=== "catalog.py"

    ```python linenums="1"
    --8<-- "examples/notification-service/catalog.py"
    ```

=== "db.py"

    ```python linenums="1"
    --8<-- "examples/notification-service/db.py"
    ```

=== "config.py"

    ```python linenums="1"
    --8<-- "examples/notification-service/config.py"
    ```

=== "setup_templates.py"

    ```python linenums="1"
    --8<-- "examples/notification-service/setup_templates.py"
    ```

=== "tests/test_service.py"

    ```python linenums="1"
    --8<-- "examples/notification-service/tests/test_service.py"
    ```

<!-- fmt:on -->
