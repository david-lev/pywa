---
description: "Responsible WhatsApp broadcasts: consent-only imports, frozen audiences, paced and resumable sends, delivery reports and every opt-out honored."
---

--8<-- "examples/campaigns/README.md"

## Get it

```bash
pywa new examples campaigns
```

The full project (Docker files, `pyproject.toml`, `.env.example`) is on [GitHub](https://github.com/david-lev/pywa/tree/master/examples/campaigns).

## The code

<!-- fmt:off -->

=== "main.py"

    ```python linenums="1"
    --8<-- "examples/campaigns/main.py"
    ```

=== "sender.py"

    ```python linenums="1"
    --8<-- "examples/campaigns/sender.py"
    ```

=== "campaigns.py"

    ```python linenums="1"
    --8<-- "examples/campaigns/campaigns.py"
    ```

=== "client.py"

    ```python linenums="1"
    --8<-- "examples/campaigns/client.py"
    ```

=== "db.py"

    ```python linenums="1"
    --8<-- "examples/campaigns/db.py"
    ```

=== "config.py"

    ```python linenums="1"
    --8<-- "examples/campaigns/config.py"
    ```

=== "setup_template.py"

    ```python linenums="1"
    --8<-- "examples/campaigns/setup_template.py"
    ```

=== "tests/test_campaigns.py"

    ```python linenums="1"
    --8<-- "examples/campaigns/tests/test_campaigns.py"
    ```

<!-- fmt:on -->
