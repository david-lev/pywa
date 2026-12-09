---
description: "A customer-support assistant on any OpenAI-compatible LLM: SQLite memory, tool calling scoped to the customer, rate limiting, failure fallbacks and human handoff."
---

--8<-- "examples/ai-assistant/README.md"

## Get it

```bash
pywa new examples ai-assistant
```

The full project (Docker files, `pyproject.toml`, `.env.example`) is on [GitHub](https://github.com/david-lev/pywa/tree/master/examples/ai-assistant).

## The code

<!-- fmt:off -->

=== "main.py"

    ```python linenums="1"
    --8<-- "examples/ai-assistant/main.py"
    ```

=== "assistant.py"

    ```python linenums="1"
    --8<-- "examples/ai-assistant/assistant.py"
    ```

=== "llm.py"

    ```python linenums="1"
    --8<-- "examples/ai-assistant/llm.py"
    ```

=== "db.py"

    ```python linenums="1"
    --8<-- "examples/ai-assistant/db.py"
    ```

=== "config.py"

    ```python linenums="1"
    --8<-- "examples/ai-assistant/config.py"
    ```

=== "tests/test_bot.py"

    ```python linenums="1"
    --8<-- "examples/ai-assistant/tests/test_bot.py"
    ```

<!-- fmt:on -->
