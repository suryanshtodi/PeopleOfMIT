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

For the Cloudflare realtime path, [wrangler.jsonc](wrangler.jsonc) defines one SQLite-backed Durable Object per plaza room. It accepts the same input protocol, verifies HMAC-signed sessions, keeps live room state in WebSocket attachments that survive hibernation, and uses the WebSocket Hibernation API. Movement does not write a SQLite row on every input. The private staging build stores player data in the PilotAccounts object. Local Node and the separate production gateway still use the Node account store.

Capacity depends on combined traffic across rooms, control messages, active duration and the current [Durable Objects pricing](https://developers.cloudflare.com/durable-objects/platform/pricing/). A single room with 16 players sending three updates per second for eight hours generates 1,382,400 incoming messages before other activity.

## Private friends build

Staging uses Worker assets, one SQLite-backed account object and the existing room objects. The game runs without a home server. Keep the Workers Free plan and expect daily limits. The main Worker configuration serves the landing page and sends /play to the private staging rooms. Cloudflare Builds can run npm run build and npx wrangler deploy --env production. A bare wrangler deploy uses the same main Worker. Never put the local demo login or unverified college-ID flow online.

Use Node 24 and npm ci. Run npm run test:entry to check the main site locally. Run npm run test:friends for the local invite, account and two-browser ride checks. On a **new installation only**, run node cloudflare/passes.mjs init once. Back up data/staging privately. The roster contains account credentials and a signing key. Never publish this directory or send the entire invite list.

1. Run npm run cf:friends to publish staging with its encrypted bindings. Use npm run cf:deploy for later code-only changes. The public build takes files only from the allowlist.
2. Run node cloudflare/passes.mjs test for the live desktop and phone-sized smoke test. It uses two dedicated test accounts.
3. Send each friend one different link from data/staging/invites.txt. Save the original link to return on another device. Opening it again replaces the previous session. The fragment is removed when the game opens. Anyone with the link can take over that account.
4. To verify a student, match the player number in person to a current student ID, or confirm it directly via their campus mailbox. Do not keep ID images. Run node cloudflare/passes.mjs verify 2 for player 2, then npm run cf:friends and have the player sign in again. This confirms the host checked the student, not their chosen display name. Use unverify to remove the badge. Use replace to revoke a leaked link for the same owner. Never reassign saved accounts.
5. Keep private checks separate from public registration. This build has no automatic university sign-in. Do not open production without an identity provider and a reviewed moderation process.

For a local demo use node scripts/play.mjs --local. Visit http://127.0.0.1:3000/home or http://127.0.0.1:3000/ for the game. npm run test:edge exercises the optional Node gateway locally, using a temporary database and keys. The gateway requires API_ORIGIN, PLAZA_ORIGIN_KEY and PLAZA_REALTIME_SECRET matching a separate trusted backend. Staging never calls that gateway.

### Owner testing

Run `node cloudflare/passes.mjs owner` once for an existing roster, then `npm run cf:friends`. The separate pass is in `data/staging/owner.txt`. Only its hash goes into the Worker secrets. Anyone with the pass can use the owner account. Keep it out of URLs, screenshots and messages. To replace it, run `node cloudflare/passes.mjs rotate-owner` followed by `npm run cf:friends`.

Open the public site, choose Play and paste the owner pass in Player pass. Your session starts alone. Open **Menu → God Mode** or press **7** to teleport, fly the camera, test weather, restock your inventory or clear effects. Move the camera with the joystick or WASD. Land here moves your character to open ground near the centre marker. Return leaves the character where you started. Join friends opens the room picker. Leave any party before switching back to solo. Sign out on shared devices.

`npm run test:friends` exercises these controls locally. `node cloudflare/passes.mjs test --main` checks two regular players from the public homepage. Add `--owner` for a separate live check that signs in as Campus Host, replaces any active owner session, restocks the test kit and clears effects.
