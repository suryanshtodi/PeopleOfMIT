// What hangs on the notice board and shows in the phone: forecast, timetable of the campus, and today's mission.
import {h, icon, clockText} from './kit.js';
import {skyIcon} from './hud.js';
import {gameTime, weather} from '../../shared/clock.mjs';

const DAY = [[6, 'Gates of the forest path open', 'Quiet hours end'], [7.5, 'Breakfast', 'All messes, until 9:30 AM'], [12, 'Lunch', 'All messes, until 2:00 PM'], [16, 'Visiting hours', 'At hostel receptions, until 6:00 PM'], [16.5, 'Snacks', 'All messes, until 5:45 PM'], [19.5, 'Dinner', 'All messes, until 9:30 PM'], [21.5, 'Punch-in starts', 'At your own block, until 11:30 PM'], [22, 'Quiet hours', 'Until 6:00 AM. The block hears everything'], [23.5, 'Perm time', 'Hostel doors close. Be inside']];
const skyName = (w, hour) => ({sun: 'Clear', moon: 'Clear night', suncloud: 'Some clouds', cloud: 'Cloudy', rain: w.rain > .5 ? 'Heavy rain' : 'Drizzle', storm: 'Thunderstorm'})[skyIcon(w, hour)] ?? 'Clouds';

/** The next few spells of weather, looked up in the same clock everybody shares. */
export function forecast(clock, count = 5) {
  const list = [];
  for (let i = 0; i < count; i++) {
    const at = clock.now() + i * 7 * 60000 / 2, w = i ? weather(at) : clock.weather, hour = i ? gameTime(at) : clock.hour;
    list.push({hour, icon: skyIcon(w, hour), name: skyName(w, hour), now: i === 0});
  }
  return list;
}
/** Things that happen next on the campus clock. */
export function comingUp(clock, count = 4) {
  return DAY.map(([hour, title, text]) => ({hour, title, text, ms: clock.untilHour(hour)})).sort((a, b) => a.ms - b.ms).slice(0, count);
}
const inMinutes = ms => ms < 60000 ? 'in a moment' : `in ${Math.round(ms / 60000)} min`;

export function notices(ui, {open} = {}) {
  const {ctx} = ui, {clock} = ctx, all = ctx.play?.missions ?? [], today = all.length ? all[clock.day % all.length] : null;
  return [
    h('article.notice.sky', {}, h('h3.sign', {}, 'Weather over Manipal'), h('ol.forecast', {}, ...forecast(clock).map(f => h('li', {}, h('b', {}, f.now ? 'Now' : clockText(f.hour).replace(/:\d\d/, '')), icon(f.icon), h('span', {}, f.name))))),
    today && h('article.notice.yellow', {}, h('h3.sign', {}, 'Mission of the day'), h('p', {}, h('b', {}, today.name + '. '), today.line), h('button.btn.small', {onclick: () => { ui.panels.closeAll(); ui.open('mission', {mission: today}); }}, 'See the hall ticket')),
    h('article.notice', {}, h('h3.sign', {}, 'Coming up'), h('ol.upcoming', {}, ...comingUp(clock).map(e => h('li', {}, h('b', {}, clockText(e.hour)), h('span', {}, h('strong', {}, e.title), ' ', h('small', {}, e.text)), h('em', {}, inMinutes(e.ms)))))),
    h('article.notice.pink', {}, h('h3.sign', {}, 'Attendance'), h('p', {}, 'Below 75 percent the hall ticket gets a red DT stamp. Nobody has ever talked their way out of one.')),
    h('article.notice.mint', {}, h('h3.sign', {}, 'Lost and found'), h('p', {}, 'One black umbrella, left at the plaza canteen. Yes, another one. Buy your own at the store and it stays with you.')),
    h('article.notice.sky', {}, h('h3.sign', {}, 'Cycles'), h('p', {}, 'Take any cycle that stands free and leave it where the next person will find it. Not on the stairs.'))
  ];
}
