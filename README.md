# Tab Skills Lab — browser-hosted MCP Skills

The pizza iframe runs the official TypeScript SDK's MCP server and attaches the MCP Skills Extension (SEP-2640). It generates `house-slice/SKILL.md` from the current tab's sessionStorage and gives it to the SDK as an in-memory file. The SDK answers `server/discover`, `skills/list`, `skills/get`, and `resources/read` **inside that Chrome document**. The SDK's in-page Request/Response handler never performs a network fetch.

The WebMCP tool `mcp_exchange` is just a transport carrying JSON-RPC between the host and the iframe. There are no custom list/read skill tools. The optional Node relay is likewise transport-only: it runs an isolated demo tab in Chrome and forwards JSON-RPC unchanged between stdio and the host's WebMCP transport. It does not advertise capabilities or parse the recipe.

The in-browser demo's official SkillsClient verifies the file before showing it. Reading doesn't change the pizza. A person must click Approve & build, which invokes the existing native WebMCP pizza actions. There is no checkout, secret, or SKILL.md HTTP endpoint.

[Live demo and walkthrough](https://itsnikhil.github.io/tab-skills-lab/) · [Browser trace](proof/browser-proof.json) · [Independent client trace](proof/relay-proof.json)

## Reproduce

Use Node 24 and Chrome for Testing with native WebMCP; tested Linux builds: 159.0.8154.59 and 160.0.8195.19.

```sh
npm ci
npm run build
CHROME=/path/to/chrome npm test
CHROME=/path/to/chrome npm run test:relay
```

To try the UI, run `node local.mjs` and open its loopback URL in Chrome started with `--enable-features=WebMCP`. The browser test verifies Market (three mushrooms) and Garden (four basil toppings) with the same skill URI and different digests, a no-skill control, and approval before writes. The independent stdio test uses the official SkillsClient and verifies the Garden skill over the full relay path. The traces show what passed locally; the live demo does not require the stdio relay. Claude Code integration was not tested.

## Troubleshooting

Use the [direct lab URL](https://itsnikhil.github.io/tab-skills-lab/lab/) in desktop Chrome with native WebMCP. This source was tested on Chrome for Testing 159.0.8154.59 and 160.0.8195.19 (Linux) with `--enable-features=WebMCP`. The [walkthrough](https://itsnikhil.github.io/tab-skills-lab/) works without WebMCP. See [Chrome's WebMCP docs](https://developer.chrome.com/docs/ai/webmcp) for current browser support.

| What you see | What it means and what to try |
| --- | --- |
| **Native WebMCP unavailable** | The browser does not expose the in-page discovery API. Use a compatible Chrome build or watch the walkthrough. |
| **Version negotiation probe failed: Tool missing or document changed** on an older build | The MCP client never reached the skill server. The expected WebMCP tool was missing from the current pizza iframe, or the frame changed during discovery. Two conditions reproduced this error: delayed registration, and older host code ignoring an already-registered tool on Chrome 159. Chrome 160 renamed the tool’s frame reference from `window` to `source`; the updated host accepts both and still checks the exact frame and origin. The error alone does not diagnose a specific device. Reloading and waiting can help a registration race, but an older host on Chrome 159 needs the compatibility fix or a Chrome 160 build. |
| **The pizza frame did not register its WebMCP tool** | The updated host waited for the expected same-origin frame tool, but it did not appear. Reload the direct lab in the tested configuration or use the walkthrough. If it still fails, report the Chrome version from `chrome://version` and the exact lab URL. |
| **Document changed** | The pizza frame reloaded, such as after switching menus or toggling skills. Discover and preview again before approving. |
| **This tab has no skill** | The pizza frame is working but the skill is hidden. Use **Show skills** in the pizza frame and discover again. |

The registration wait applies only before discovery; it does not retry pizza actions or bypass the approval gate. Local tests cover delayed registration, permanently missing registration, both menus, and the no-skill case.

The pizza renderer is adapted from GoogleChromeLabs' WebMCP zaMaker! example under Apache-2.0; see NOTICE and LICENSE.

Related work: [MCP-B](https://github.com/MiguelsPizza/WebMCP/blob/main/MCP-B%20Protocol.md) already described running an MCP SDK server in a browser tab. This experiment focuses on serving a tab-selected recipe through the official MCP Skills Extension.
