# People of MIT

A stylized 3D multiplayer web prototype of MIT Manipal's Student Plaza built with Three.js, Node.js, WebSockets, and an optional Cloudflare Durable Object realtime service.

## Prerequisites

- [Node.js](https://nodejs.org/) (v22.5+ or v24+, for built-in `node:sqlite`)

## Setup & Run

```bash
npm install
npm start
```

By default, the server listens on port `4180` (`0.0.0.0` for LAN access):

- **Landing page:** `http://127.0.0.1:4180/home`
- **Student Plaza:** `http://127.0.0.1:4180/`

To use a different port, set `PEOPLEOFMIT_PLAY_PORT` before running `npm start`.

## Controls

- **Desktop:** `W A S D` or arrow keys to walk, `Shift` to run, `Space` to jump, `E` to sit or stand near the steps, and click/drag to look around.
- **Mobile:** On-screen joystick and touch buttons (`Sprint`, `Jump`, `Sit`/`Stand`).

## Multiplayer transport

The local pilot now uses one WebSocket connection per player instead of polling `/tick` 20 times per second. Inputs are sent at 4 Hz while moving and once every 10 seconds while idle. The Cloudflare endpoint targets 3 Hz movement updates, enforces a 4 Hz input ceiling, and uses a 350 ms interpolation buffer; the local Node endpoint uses 4 Hz and 260 ms. The server simulates movement between inputs. Room updates send changed player states, and the client lerps position, yaw, and animation between timestamped snapshots. A 20 second origin heartbeat keeps the existing Node account session alive; it does not carry movement.

For the Cloudflare realtime path, [wrangler.jsonc](wrangler.jsonc) defines one SQLite-backed Durable Object per plaza room. It accepts the same input protocol, verifies HMAC-signed sessions, keeps live room state in WebSocket attachments that survive hibernation, and uses the WebSocket Hibernation API. Movement does not write a SQLite row on every input. Set the same random secret in the Node origin and Cloudflare Worker. The existing account, inventory, party, and purchase APIs still use the Node server and SQLite; this change moves live room transport/state and does not migrate account storage to D1.

Cloudflare's current free Durable Objects allowance is 100,000 billed requests per day. Incoming WebSocket messages use a 20:1 request-billing ratio and outgoing WebSocket messages are not billed as requests. At 16 players moving continuously for 8 hours/day with 3 updates/second, this is about 69,120 billed message requests plus 16 connection requests. The 4 Hz hard ceiling would be about 92,160 message requests plus 16 connection requests. That estimate leaves some room for occasional controls, but the allowance is shared across all rooms and activity. Three full rooms at the target rate exceed the free allowance; a viral launch needs paid capacity and load-based scaling. See [Cloudflare Durable Objects pricing](https://developers.cloudflare.com/durable-objects/platform/pricing/).

To enable the Cloudflare path:

1. Install Wrangler with `npm install --save-dev wrangler`.
2. Set `ALLOWED_ORIGIN` in `wrangler.jsonc` to the exact origin serving the game, then run `npx wrangler deploy`.
3. Add a secret of at least 32 random characters to Cloudflare with `npx wrangler secret put PLAZA_REALTIME_SECRET`.
4. Configure the Node origin with that same secret and `REALTIME_WS_URL=wss://<your-worker-host>/realtime`. Node signs room tickets; the Durable Object verifies them. Position proofs from the Durable Object protect shop-distance checks on the existing account API.

For local Wrangler development, put the same development-only secret in `.dev.vars` as `PLAZA_REALTIME_SECRET="..."`. Run Wrangler on port `8787`; in a separate terminal, set `PLAZA_REALTIME_SECRET` and `REALTIME_WS_URL=ws://127.0.0.1:8787/realtime` in the Node process environment and start the plaza on port `4180`.

The Worker is a separate realtime endpoint. The site and existing Node API still need to be hosted and routed as before; this configuration does not deploy the whole website or replace its SQLite account database.
