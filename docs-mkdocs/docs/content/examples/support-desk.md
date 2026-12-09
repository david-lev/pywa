---
description: "A shared WhatsApp inbox: customers write to one number, agents answer from their own WhatsApp. Race-free claiming, reply routing, media relay, 24h window and CSAT."
---

--8<-- "examples/support-desk/README.md"

## Get it

```bash
pywa new examples support-desk
```

The full project (Docker files, `pyproject.toml`, `.env.example`) is on [GitHub](https://github.com/david-lev/pywa/tree/master/examples/support-desk).

## The code

<!-- fmt:off -->

=== "main.py"

    ```python linenums="1"
    --8<-- "examples/support-desk/main.py"
    ```

=== "db.py"

    ```python linenums="1"
    --8<-- "examples/support-desk/db.py"
    ```

=== "config.py"

    ```python linenums="1"
    --8<-- "examples/support-desk/config.py"
    ```

=== "setup_template.py"

    ```python linenums="1"
    --8<-- "examples/support-desk/setup_template.py"
    ```

=== "tests/test_desk.py"

    ```python linenums="1"
    --8<-- "examples/support-desk/tests/test_desk.py"
    ```

<!-- fmt:on -->
