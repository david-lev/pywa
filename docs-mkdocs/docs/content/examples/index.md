---
description: "Code recipes and complete example bots for Pywa: sending messages and media, interactive messages, templates, Flows and sign-up forms."
---

# 💡 Examples

Welcome to the examples gallery! Here you can find practical code recipes and complete bot implementations showcasing various features of Pywa.

## 🤖 Full Example Bots

Looking for something more complete than a code snippet? Pywa ships a gallery of full, ready-to-run example bots — order taking, OTP verification, WhatsApp Flows, calls, groups, and more — in the [examples](https://github.com/david-lev/pywa/tree/master/examples) directory of the repository. Browse and download them straight from the CLI, no cloning required:


```bash
pywa new                            # Generate a basic echo-bot template
pywa new examples                   # List the official example bots
pywa new examples 02-order-bot      # Download one — ready to run with `pywa dev`
```


See the [CLI guide](../cli.md#browsing-and-downloading-example-bots) for all the options (`--async`, `--out`, `--ref`).

----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 📝 Code Recipes

The rest of this page contains smaller, practical code recipes and snippets showcasing individual Pywa features.


!!! note

    Some of these examples use older patterns. For the latest recommended design patterns and best practices, please refer to the main guides (like [Get Started](../getting-started.md) and [Handlers](../handlers/index.md)).

- [Template Examples](template.md)
- [Flows Examples](flows.md)
- [🤖 Demo Bots](demo-bots.md)
- [Sending Messages](message.md)
- [📲 Sending Interactive Messages](interactive.md)
- [Sending Media Messages](media.md)
- [Sign Up Flow](sign_up_flow.md)
