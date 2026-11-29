---
name: complementary-plugins
description: List and install plugins that complement screenshotting: obfuscation-tools. Use on "what goes with this plugin", "related plugins".
---

# Complementary plugins

Plugins that split a job with `screenshotting` or hand work to and from it.

| Plugin | Marketplace | What it adds | Repo |
|--------|-------------|--------------|------|
| `obfuscation-tools` | `danielrosehill` | Obfuscate logs, bug reports and sensitive documents: swap identifying details for plausible stand-ins at a chosen closeness | https://github.com/danielrosehill/Obfuscation-Tools |

## Procedure

1. Show the table above. Mark any plugin already installed (`claude plugins list`).
2. For each one the user wants, install it:
   ```bash
   claude plugins marketplace add danielrosehill/Claude-Code-Plugins   # once per machine
   claude plugins install obfuscation-tools@danielrosehill
   ```
3. If the user's setup discovers skills on demand instead of installing plugins (a skills catalogue or
   gateway), say so and don't install: search the catalogue for the plugin name instead.

## How they fit

- screenshotting captures and OCRs the screen, obfuscation-tools scrubs identifying details before sharing.
