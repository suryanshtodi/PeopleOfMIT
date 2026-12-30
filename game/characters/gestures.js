// Emotes that no free clip shows: hands go along key points in front of the body (metres from the feet, x to the left, z forward).
import {B} from './rig.js';

const smooth = t => t * t * (3 - 2 * t);
/** Value of a track [[time, a, b, …], …] at time t, eased between the keys; loop = its length. */
function track(keys, t, loop) {
  if (loop) t %= loop;
  let i = 0;
  while (i < keys.length - 2 && keys[i + 1][0] < t) i++;
  const a = keys[i], b = keys[i + 1], k = smooth(Math.min(1, Math.max(0, (t - a[0]) / (b[0] - a[0]))));
  return a.slice(1).map((v, j) => v + (b[j + 1] - v) * k);
}
const swing = (t, inn, end, out) => smooth(Math.min(1, t / inn)) * smooth(Math.min(1, Math.max(0, (end - t) / out)));

// hand x y z, direction of bat x y z, turn of the body, bend
const SHOT = [[0, -.02, .80, .20, 0, -1, .12, -1.0, .30], [.35, -.02, .82, .18, 0, -1, .1, -1.0, .30], [.85, -.20, 1.10, -.10, -.2, .75, -.62, -1.25, .22], [1.12, .04, .82, .42, 0, -.92, .38, -.45, .30], [1.45, .22, 1.42, .28, .35, .55, -.75, .15, .02], [2.5, .22, 1.44, .26, .35, .55, -.75, .2, 0], [3.1, -.02, .82, .20, 0, -1, .12, -.9, .25]];
// left stick hand, right stick hand, hop
const DANDIYA = [[0, .10, 1.62, .34, -.10, 1.62, .34, .03], [.4, .46, 1.30, .22, -.46, 1.30, .22, 0], [.8, .08, 1.12, .42, -.08, 1.12, .42, .03], [1.2, .50, 1.05, .10, -.34, 1.66, .12, 0], [1.6, .10, 1.62, .34, -.10, 1.62, .34, .03]];

/** length in s, what the hands hold, act(figure, body, t, k) with k = 0 to 1 share of the gesture. */
export const GESTURES = {
  facepalm: {length: 3, act(f, b, t) {
    const k = swing(t, .4, 3, .45), X = b.x, h = B.head * 3;
    b.tilt(B.spine2, 1, 0, 0, .10 * k); b.tilt(B.neck, 1, 0, 0, .28 * k); b.tilt(B.head, 0, 1, 0, Math.sin(t * 5) * .10 * k * (t > .9 ? 1 : 0));
    f.reachTo(1, X[h] - .055, X[h + 1] - .030, X[h + 2] + .185, k, -.7, -1, .2); f.palm(1, [.35, .25, -.1], [.45, 1, .05], k);
    f.face.smile = -.3 * k; f.face.blink = k;
  }},
  selfie: {length: 4.4, item: 'phone', act(f, b, t) {
    const k = swing(t, .5, 4.4, .5), X = b.x, c = B.spine3 * 3;
    b.tilt(B.spine1, 0, 0, 1, .06 * k); b.tilt(B.head, 0, 0, 1, -.14 * k);
    f.reachTo(1, X[c] - .16, X[c + 1] + .30, X[c + 2] + .50, k, -.8, -1, .1); f.palm(1, [.1, 1, .1], [.35, .15, .9], k);
    f.reachTo(0, X[c] + .24, X[c + 1] + .14, X[c + 2] + .22, k, .8, -1, 0); f.palm(0, [-.9, .1, .1], [0, 1, .15], k); f.victory(0, k);
    f.face.smile = Math.max(f.face.smile, k);
  }},
  laugh: {length: 3.4, act(f, b, t) {
    const k = swing(t, .35, 3.4, .6), ha = Math.sin(t * 24) * Math.max(0, Math.sin(t * 2.6)), X = b.x, c = B.spine1 * 3;
    b.tilt(B.spine1, 1, 0, 0, (.14 + .16 * Math.sin(t * 2.1 - .6) + ha * .025) * k); b.tilt(B.spine3, 1, 0, 0, ha * .045 * k); b.tilt(B.head, 1, 0, 0, (-.22 * Math.max(0, -Math.sin(t * 2.1 - .6)) + ha * .03) * k);
    f.reachTo(1, X[c] - .03, X[c + 1] + .02, X[c + 2] + .20, k, -1, -.3, -.2); f.palm(1, [0, .9, .2], [1, .1, .1], k);
    f.face.smile = k; f.face.open = Math.max(0, .45 + ha * .35) * k; f.face.blink = .55 * k;
  }},
  cricket: {length: 3.1, item: 'bat', act(f, b, t) {
    const [x, y, z, u, v, w, turn, bend] = track(SHOT, t), k = swing(t, .3, 3.1, .3);
    b.tilt(B.pelvis, 0, 1, 0, turn * .55 * k); b.tilt(B.spine2, 0, 1, 0, turn * .45 * k); b.tilt(B.spine1, 1, 0, 0, bend * k); b.tilt(B.neck, 0, 1, 0, -turn * .8 * k);
    const l = Math.hypot(u, v, w); f.reachTo(1, x, y, z, k, -.8, -.6, -.4); f.palm(1, [u, v, w], [.75, -.2, .5], k); f.curl(1, 1.05 * k);
    f.reachTo(0, x - u / l * .10, y - v / l * .10, z - w / l * .10, k, .8, -.6, -.2); f.palm(0, [u, v, w], [-.75, -.2, .5], k); f.curl(0, 1.05 * k);
  }},
  dandiya: {length: 1.6, item: 'sticks', loop: true, act(f, b, t) {
    const [lx, ly, lz, rx, ry, rz, hop] = track(DANDIYA, t, 1.6), k = Math.min(1, t / .3), side = Math.sin(t / 1.6 * Math.PI);
    b.shift(side * .06 * k, (hop - .035) * k, 0); b.tilt(B.pelvis, 0, 1, 0, side * .35 * k); b.tilt(B.spine2, 0, 0, 1, -side * .10 * k);
    f.reachTo(0, lx, ly, lz, k, .8, -.8, -.1); f.palm(0, [-.55, .8, .15], [-.2, .2, 1], k); f.curl(0, 1 * k);
    f.reachTo(1, rx, ry, rz, k, -.8, -.8, -.1); f.palm(1, [.55, .8, .15], [.2, .2, 1], k); f.curl(1, 1 * k); f.face.smile = .8 * k;
  }}
};
