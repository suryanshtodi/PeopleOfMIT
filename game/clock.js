// The shared sky and timetable clock as this client sees it.
import {gameDay, gameTime, strike, untilHour, weather} from '../shared/clock.mjs';

export function createClock() {
  let offset = 0, target = 0, synced = false, last = Date.now(), override = null;
  const sky = {rain: 0, wet: 0, cloud: 0, wind: 0, thunder: 0};
  const clock = {
    hour: 12, day: 0, weather: sky, strike: null,
    /** Server time in epoch milliseconds. Buggies, sky and missions use it, never Date.now(). */
    now: () => Date.now() + offset,
    get synced() { return synced; },
    /** Best guess is the message that travelled fastest; older ones are forgotten slowly. */
    sync(serverTime) {
      const seen = serverTime - Date.now();
      if (!synced || Math.abs(seen - target) > 3000) { target = offset = seen; synced = true; } else target = Math.max(seen, target - .5);
    },
    get override() { return override; },
    /** Test aid for this screen only: {hour, rain, wet, cloud, wind, thunder} or null. */
    setOverride(value) { override = value ? {...override, ...value} : null; clock.update(); },
    untilHour: hour => untilHour(clock.now(), hour),
    update() {
      const real = Date.now(), step = Math.min(40, Math.max(0, real - last) * .05);
      last = real;
      // Slew, so that vehicles never jump.
      offset += Math.max(-step, Math.min(step, target - offset));
      const now = clock.now();
      clock.hour = gameTime(now);
      clock.day = gameDay(now);
      weather(now, sky);
      clock.strike = strike(now);
      if (override) {
        if (Number.isFinite(override.hour)) clock.hour = override.hour;
        for (const key of Object.keys(sky)) if (Number.isFinite(override[key])) sky[key] = override[key];
        if (Number.isFinite(override.thunder) && !override.thunder) clock.strike = null;
      }
    }
  };
  clock.update();
  return clock;
}
