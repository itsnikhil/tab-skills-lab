# Tab Skills Lab

**Live demo:** https://itsnikhil.github.io/tab-skills-lab/

A locally runnable proof of concept built on GoogleChromeLabs’ **WebMCP zaMaker!** pizza demo. The website exposes a tab-local skill through native WebMCP. A separate browser origin can discover its metadata, preview its Markdown, and, with approval, use the skill to call the same WebMCP tools that drive the pizza builder. A separate MCP process offers the selected skill as a resource to external agents.

## See it in 60 seconds

1. Use Chrome/Chrome for Testing 160+ with **WebMCP** enabled (verified with Chrome for Testing **160.0.8195.19**). Launch with `--enable-features=WebMCP` in a fresh profile; use the actual Chrome executable path for your OS.
2. Run `python3 serve.py` and open **http://127.0.0.1:8080**. Use **127.0.0.1**, not localhost: the skill provider exposes its tools to that exact agent origin. No packages are needed for this manual UI.
3. Click **Discover → Preview skill → Approve & build**. Market builds **Bianca + 3 mushrooms**. In another tab at the same URL, select **Garden menu** in the pizza panel and repeat: **Pesto + 4 basil**. Try **Hide skills** and discover again: the pizza tools remain, but the host doesn't guess what “house slice” means.

Nothing is ordered, transmitted to a pizza service, or published. These are local, simulated pizza designs.

## Re-run the proof

Python 3.12 and an installed Chrome-compatible binary with native WebMCP:
```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
CHROME=/absolute/path/to/chrome
python test_native.py --chrome "$CHROME" --proof rerun-proof
python test_mcp.py --chrome "$CHROME" --proof rerun-proof
```
Run one process at a time: stop `serve.py` before running the tests or bridge. On Linux, the Chrome for Testing headless-shell binary also works. Browser version 160.0.8195.19 and Playwright 1.62.0 were used for the included captures. The deterministic tests exercise the real browser API; **there is no WebMCP polyfill, model API key, or network service in the test path**.

### Point an MCP client at the demo

Start the server over stdio using the same virtual-environment Python:
```sh
python bridge.py --chrome "$CHROME" --menu garden
```
Configure that command in a client that supports MCP resources. The server is read-only unless you explicitly add `--allow-demo-writes` for this disposable canvas. Ask the client: “Discover and read the active tab's house-slice skill, then build the mock pizza if local canvas writes are allowed. Don't guess the recipe.” The explicit flow is `list_tab_skills` → `resources/read` of the URI it returns → individual `call_pizza_webmcp` calls → `get_pizza_preview`.

The folder also includes `agent_session.py`, a generic interactive stdio client that doesn't plan recipes. Run it with the same flags as the bridge and enter one JSON request at a time:
```json
{"listTools":true}
{"tool":"list_tab_skills"}
{"resource":"skill://house-slice/SKILL.md"}
```
Then choose the tool arguments from the actual returned resource. `proof/agent-session.jsonl` is a recorded, assistant-driven Market run, separate from the scripted Garden SDK test. This bundle does not claim a Claude Code or Codex product integration was tested.

## What is doing the work?

```text
Pizza document :8081 ── native WebMCP ──> host document :8080
    tab sessionStorage                   origin + frame check
    list metadata / read Markdown        preview + SHA-256 check
    existing pizza tools                explicit opt-in
                                          ↑
                           optional MCP stdio bridge
                           tools/call + resources/read
```

- **Website side:** two read tools, `tab_skills_list` and `tab_skills_read`, registered via `document.modelContext.registerTool`. Their result reflects the current tab’s menu. The same URL and skill URI can produce different bytes in two tabs. No direct HTTP route serves `SKILL.md`; the fixture code generating it is ordinary client JavaScript, not secret or access control.
- **Host side:** `getTools({fromOrigins})` and `executeTool` use the browser’s native cross-origin mechanism. Discovery returns metadata; reading the body is separate. The browser UI requires a click after preview, and the stdio bridge defaults to read-only. The UI runner uses a narrowly validated two-step fixture recipe, not arbitrary Markdown execution. The MCP client can choose the two tool calls individually.
- **Checks and scope:** a changed digest blocks the preview; a non-allowlisted origin cannot discover the skill tools; reloading the tab clears the reviewed skill; unrelated tools, URLs, shell commands and scripts are never granted by loading a skill. A digest is an integrity check, not proof the author is trustworthy. This is not a production consent mechanism; the experiment uses one explicit local provider and canvas-only writes.
- **Wire format:** the `SKILL.md` uses Agent Skills frontmatter. The bridge uses regular MCP stdio tools and resources (negotiated protocol **2025-11-25**). It does **not** implement the beta `io.modelcontextprotocol/skills` extension or a new browser API. In particular no stock client is being represented as auto-installing the skill.

## Evidence

| Artifact | What to look for |
| --- | --- |
| `proof/native-trace.json` | Two hashes for one URI; real WebMCP discovery and execution; DOM before and after; missing skill, origin, digest and reload controls. |
| `proof/mcp-trace.json` | Independent MCP SDK client reads the resource and verifies the hash. Writes fail in the default bridge and succeed with opt-in. |
| `proof/agent-session.jsonl` | Separate Market trial with explicit model-chosen arguments following inspection of the skill bytes. |
| `proof/market.png`, `proof/garden.png`, `proof/no-skill.png` | Real browser captures. Random topping positions come from upstream; counts and style are asserted. |

## Related work and attribution

- Upstream: [GoogleChromeLabs/webmcp-tools, WebMCP zaMaker!](https://github.com/GoogleChromeLabs/webmcp-tools/tree/d4ae8c418ac787dd38bdcd55d5ed6a0e12c7daf5/demos/pizza-maker), Apache 2.0. Original copyright headers and license retained. The original `script.js` is unchanged. Changes: remove the demo polyfill and origin-trial token; add menu fixture, provider, host UI, bridge and tests.
- [Chrome’s imperative WebMCP documentation](https://developer.chrome.com/docs/ai/webmcp/imperative-api) describes callable page tools, including cross-origin discovery. [MCP Skills Extension](https://skills.extensions.modelcontextprotocol.io/specification/beta/skills) describes skills published by MCP servers.
- [Cloudflare’s Agent Skills Discovery draft](https://github.com/cloudflare/agent-skills-discovery-rfc) already proposes web-origin skill discovery through a static well-known index; [cf-webmcp](https://github.com/basgr/cf-webmcp) already ships both WebMCP and that index. This prototype does **not** claim “websites supplying skills” is new. Its narrow experiment is **the browser document itself supplying a session-specific workflow over native WebMCP, and a bridge carrying it to an MCP client**.

No blog draft or publication is included.

## Public-facing edition

The `docs/` folder is a static edition for HTTPS hosting (for GitHub Pages,
publish `main` → `/docs`). It has an illustrated walkthrough for any browser
that can play MP4 and a native WebMCP lab for browsers that support the API.
The hosted lab uses two same-origin documents and intentionally does not run
the local MCP bridge. The original local edition still tests two origins.
Use this project as a disposable pizza demo, not as a security-isolation design
for applications with personal data or real writes.
