# Pywa plugin

Teaches coding agents to build WhatsApp bots with [pywa](https://github.com/david-lev/pywa), a typed Python framework
for the WhatsApp Cloud API.

It adds one skill, `pywa`, which the agent loads when you ask for a WhatsApp bot, webhooks, buttons or lists, message
templates or Flows, or when it edits code that imports `pywa` or `pywa_async`. It covers setup, the client, handlers
and filters, replies, listeners, error handling, testing without Meta, and running the bot.

## Install

In Claude Code:

```
/plugin marketplace add david-lev/pywa
/plugin install pywa@pywa
```

Other agents: copy [`skills/pywa`](skills/pywa) into the agent's skills folder.

## Links

- [Documentation](https://pywa.readthedocs.io)
- [Issues](https://github.com/david-lev/pywa/issues)
- License: MIT
