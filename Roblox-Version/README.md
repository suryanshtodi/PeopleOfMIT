# People of MIT — Roblox Version

This folder is the handoff package for rebuilding the plaza game as a native Roblox experience. The current website is a Three.js/Node.js prototype; its JavaScript and server code are included only as behavior references and do not run in Roblox Studio.

## Project decisions carried forward

- **Setting:** a fictionalized student plaza inspired by monsoon-season campus life. Do not use MAHE/Manipal trademarks, identifiable student likenesses, or photo references as in-game textures without permission.
- **Audience:** public Roblox experience for age-checked players 16+; no student-ID or college-email verification.
- **Launch play:** explore the plaza, meet up, walk/run/jump, sit together, enter the canteen, carry/use chai, noodles, and umbrellas, and personalize the avatar.
- **Social safety:** Roblox account identity; minimal optional bio; block/report; any later player-to-player chat must use Roblox TextChatService.
- **Economy:** Machaas for fixed-price items; Robux packs and direct fixed-price cosmetics can be considered at launch. All purchases must be server-verified, idempotent, and clearly confirmed. No paid random rewards.
- **Build approach:** Roblox Studio and Luau, server-authoritative gameplay and persistence, mobile/desktop controls, iterative playtests. The web backend, SQLite, WebSockets, and Cloudflare Durable Objects are not the Roblox runtime.

## Package contents

- `ROBLOX-ROADMAP.md` — game concept, milestone plan, and test gates.
- `Context/` — copies of the original pilot plan, local handoff, and completion status.
- `Assets/StudentPlaza/` — plaza `.glb` model for Studio import and optimization.
- `Assets/PhotoReferences/` — copies of the provided plaza reference images for visual study.
- `PrototypeReference/` — selected web client/server files that document existing mechanics and interaction behavior. These are not Roblox scripts.
- `VisualReference/` — representative desktop, mobile, seating, HUD, canteen, and 16-client screenshots from the web prototype.

The SQLite pilot database and runtime data are intentionally excluded. No Roblox place file has been created in this folder yet.

## Current Roblox status

No Roblox place was connected when this handoff was prepared. Open the target experience in Roblox Studio and reconnect the Studio MCP before beginning the import milestone. Import the plaza into a copy/place under the project’s Roblox group, verify scale/collision/materials, then test before continuing.
