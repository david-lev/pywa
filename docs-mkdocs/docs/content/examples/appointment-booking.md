---
description: "Book, remind and cancel appointments in WhatsApp: a dynamic Flow with real availability, double-booking prevented by the database, template reminders."
---

--8<-- "examples/appointment-booking/README.md"

## Get it

```bash
pywa new examples appointment-booking
```

The full project (Docker files, `pyproject.toml`, `.env.example`) is on [GitHub](https://github.com/david-lev/pywa/tree/master/examples/appointment-booking).

## The code

<!-- fmt:off -->

=== "main.py"

    ```python linenums="1"
    --8<-- "examples/appointment-booking/main.py"
    ```

=== "flow_json.py"

    ```python linenums="1"
    --8<-- "examples/appointment-booking/flow_json.py"
    ```

=== "scheduling.py"

    ```python linenums="1"
    --8<-- "examples/appointment-booking/scheduling.py"
    ```

=== "db.py"

    ```python linenums="1"
    --8<-- "examples/appointment-booking/db.py"
    ```

=== "config.py"

    ```python linenums="1"
    --8<-- "examples/appointment-booking/config.py"
    ```

=== "setup.py"

    ```python linenums="1"
    --8<-- "examples/appointment-booking/setup.py"
    ```

=== "tests/test_booking.py"

    ```python linenums="1"
    --8<-- "examples/appointment-booking/tests/test_booking.py"
    ```

<!-- fmt:on -->
