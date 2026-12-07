# People of MIT

A stylized 3D multiplayer web prototype of MIT Manipal's Student Plaza built with Three.js and Node.js.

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
