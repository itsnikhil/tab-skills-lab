# Tab Skills Lab — browser-hosted MCP Skills

The pizza iframe runs the official TypeScript SDK's MCP server and attaches the MCP Skills Extension (SEP-2640). It generates `house-slice/SKILL.md` from the current tab's sessionStorage and gives it to the SDK as an in-memory file. The SDK answers `server/discover`, `skills/list`, `skills/get`, and `resources/read` **inside that Chrome document**. The SDK's in-page Request/Response handler never performs a network fetch.

The WebMCP tool `mcp_exchange` is just a transport carrying JSON-RPC between the host and the iframe. There are no custom list/read skill tools. The optional Node relay is likewise transport-only: it runs an isolated demo tab in Chrome and forwards JSON-RPC unchanged between stdio and the host's WebMCP transport. It does not advertise capabilities or parse the recipe.

The in-browser demo's official SkillsClient verifies the file before showing it. Reading doesn't change the pizza. A person must click Approve & build, which invokes the existing native WebMCP pizza actions. There is no checkout, secret, or SKILL.md HTTP endpoint.

[Live demo and walkthrough](https://itsnikhil.github.io/tab-skills-lab/) · [Browser trace](proof/browser-proof.json) · [Independent client trace](proof/relay-proof.json)

## Reproduce

Use Node 24 and a Chrome for Testing 160.0.8195.19 binary that supports native WebMCP.

```sh
npm ci
npm run build
CHROME=/path/to/chrome npm test
CHROME=/path/to/chrome npm run test:relay
```

To try the UI, run `node local.mjs` and open its loopback URL in Chrome started with `--enable-features=WebMCP`. The browser test verifies Market (three mushrooms) and Garden (four basil toppings) with the same skill URI and different digests, a no-skill control, and approval before writes. The independent stdio test uses the official SkillsClient and verifies the Garden skill over the full relay path. The traces show what passed locally; the live demo does not require the stdio relay. Claude Code integration was not tested.

The pizza renderer is adapted from GoogleChromeLabs' WebMCP zaMaker! example under Apache-2.0; see NOTICE and LICENSE.

Related work: [MCP-B](https://github.com/MiguelsPizza/WebMCP/blob/main/MCP-B%20Protocol.md) already described running an MCP SDK server in a browser tab. This experiment focuses on serving a tab-selected recipe through the official MCP Skills Extension.
