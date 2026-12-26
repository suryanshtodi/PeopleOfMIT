# People of MIT

A stylized 3D multiplayer web prototype of MIT Manipal and Student Plaza built with Three.js, Node.js, WebSockets, and an optional Cloudflare Durable Object realtime service.

## Prerequisites

- [Node.js](https://nodejs.org/) (v22.5+ or v24+, for built-in `node:sqlite`)

## Setup & Run

```bash
npm install
npm start
```

By default, the server listens on port `3000` (`0.0.0.0` for LAN access):

- **Landing page:** `http://127.0.0.1:3000/home`
- **Student Plaza:** `http://127.0.0.1:3000/`

To use a different port, set `PEOPLEOFMIT_PLAY_PORT` before running `npm start`.

## Controls

- **Desktop:** `W A S D` or arrow keys to walk, `Shift` to run, `Space` to jump, `E` to sit or stand near the steps, and click/drag to look around.
- **Mobile:** On-screen joystick and touch buttons (`Sprint`, `Jump`, `Sit`/`Stand`).

## Multiplayer transport

The local pilot now uses one WebSocket connection per player instead of polling `/tick` 20 times per second. Inputs are sent at 4 Hz while moving and once every 10 seconds while idle. The Cloudflare endpoint targets 3 Hz movement updates, enforces a 4 Hz input ceiling, and uses an adaptive interpolation delay starting at 410 ms. The local Node endpoint uses 4 Hz with a target delay starting at 325 ms. The server simulates movement between inputs. Room updates send changed player states, and the client lerps position, yaw, and animation between timestamped snapshots. A 20 second origin heartbeat keeps the existing Node account session alive; it does not carry movement.

For the Cloudflare realtime path, [wrangler.jsonc](wrangler.jsonc) defines one SQLite-backed Durable Object per plaza room. It accepts the same input protocol, verifies HMAC-signed sessions, keeps live room state in WebSocket attachments that survive hibernation, and uses the WebSocket Hibernation API. Movement does not write a SQLite row on every input. Set the same random secret in the Node origin and Cloudflare Worker. The existing account, inventory, party, and purchase APIs still use the Node server and SQLite; this change moves live room transport/state and does not migrate account storage to D1.

Capacity depends on combined traffic across rooms, control messages, active duration and the current [Durable Objects pricing](https://developers.cloudflare.com/durable-objects/platform/pricing/). A single room with 16 players sending three updates per second for eight hours generates 1,382,400 incoming messages before other activity.

## Running and deploying the campus

Use Node 24 and `npm ci`. For a private local pilot run `node scripts/play.mjs --local` then visit [/home](http://127.0.0.1:3000/home) for the landing page or [the game](http://127.0.0.1:3000/) directly. The desktop and touch browser tests need Edge. Run `npm test`, `npm run test:pilot` and `npm run test:campus` in sequence. To add network delay use `PLAZA_SLOW=1` with the movement test. Test accounts use in-memory databases.

The [campus study](campus/README.md) describes the source imagery, estimated heights and asset build. In game, N opens a searchable north-up map. V opens the shuttle timetable. Travel to a stop, wait for a parked buggy, then use E or the touch action to board or hop off.

### Cloudflare

Run `npm run cf:check` for a production dry run. `npm run test:edge` launches Wrangler locally on 8787 and a temporary Node origin on 4198, runs two browser clients through the gateway and WebSockets, then closes them. These checks do not publish anything. The Worker package includes an allowlist of game files and the streamed zones. It excludes pilot data, test tools, reference photos, standalone scene files and administrator endpoints. The hosted landing page is at `/` and the game is at `/play`.

The existing production Worker is `peopleofmit`. The staging Worker is `peopleofmit-staging`. Both use the existing v1 SQLite Durable Object migration, separate room namespaces and exact origin checks. Change the corresponding ALLOWED_ORIGIN when using a custom domain. The static landing page stays in preview mode until the account origin is configured.

1. Keep the pilot private. Entering a registration number and a name does not verify control of a college account. Use an access-controlled environment for testing. Before opening registration to students, integrate a trusted identity provider and require verified identity on the account server.
2. Deploy the Node account service on one persistent host with an HTTPS origin, a persistent PLAZA_DB path and backups. Keep origin access private. Set REALTIME_WS_URL to the appropriate Worker wss URL ending in /realtime. A production game needs capacity planning for the account server and the room limits too.
3. Set two independent random secrets of at least 32 characters, PLAZA_ORIGIN_KEY and PLAZA_REALTIME_SECRET, identically on the origin and on the selected Worker. Use `npx wrangler secret put NAME --env staging` for each. The third Worker setting API_ORIGIN is the bare HTTPS backend URL with no trailing slash. Use the same secret command to keep that address out of source control. Never put secret values in the assets or Git.
4. After authorization, deploy staging with `npm run cf:deploy`. Check /health, /status, sign-in, movement, a shared ride and canteen transactions. Configure separate production secrets with --env production. `npm run cf:deploy:prod` replaces the existing realtime Worker and serves the site on its domain. Verify its origin and account settings before cutover. Keep the previous Worker version available for rollback.

The headers file uses revalidation on unversioned campus assets so a fresh deployment cannot mix old wall data with new models. The game has no requirement for a D1 deployment. Its account store is still Node with SQLite.
