# Skills

Optional [Claude Code](https://claude.com/claude-code) skills bundled with this tool.

## `storeconnect/`

A general StoreConnect reference: the data model, Liquid templating, `{% query %}` behaviour, custom forms, theme management, and the gotchas that cost the most time.
It is not agenda-specific - it applies to any StoreConnect build - but it is the knowledge an AI assistant needs to install and adapt this tool confidently.

To make it available to Claude Code globally, copy the `storeconnect/` folder into `~/.claude/skills/`:

```bash
cp -r event-agenda/skills/storeconnect ~/.claude/skills/
```

Claude then loads it automatically when you work on StoreConnect tasks.
You can also just read [`storeconnect/SKILL.md`](storeconnect/SKILL.md) directly.
