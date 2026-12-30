// The real local server on the small campus of world.mjs, one per test file, so that files can run at the same time.
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import test from 'node:test';
import assert from 'node:assert/strict';
import './hooks.mjs';
import {freePort} from './port.mjs';
export const {Bot, wait, until} = await import('./bot.mjs');
export const world = (await import('../shared/physics.mjs')).campus();
export const near = (a, b, d, text = '') => assert.ok(Math.abs(a - b) <= d, `${text}: ${a} is not ${b}`);
export const gap = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);

export async function local() {
  const port = await freePort();
  const origin = 'http://127.0.0.1:' + port;
  const server = spawn(process.execPath, ['--import', './tests/hooks.mjs', 'scripts/play.mjs', '--local'], {env: {...process.env, PEOPLEOFMIT_PLAY_PORT: String(port), PLAZA_DB: ':memory:'}, stdio: ['ignore', 'pipe', 'inherit']});
  await once(server.stdout, 'data');
  test.after(() => server.kill());
  /** A demo account in the room until the test ends. at: [x, z] to start from there. Every test uses its own accounts, 1 to 16. */
  async function join(t, account, {at, ...body} = {}) {
    const bot = await new Bot(origin, world).join('/join?account=' + account, body);
    t.after(() => bot.post('/leave'));
    if (at) {
      assert.equal((await bot.post('/owner', {type: 'visit', destination: {x: at[0], z: at[1]}})).status, 200, 'start at ' + at);
      await until(() => gap(bot.me, {x: at[0], z: at[1]}) < 1.5, 'the start');
    }
    return bot;
  }
  return {origin, join};
}
