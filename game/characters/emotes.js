// Emotes: 0 to 15 play once, 16 to 31 loop until the player moves.
const once = [['wave', 'Wave', 'wave'], ['clap', 'Clap', 'clap'], ['cheer', 'Cheer', 'cheer'], ['namaste', 'Namaste', 'pray'], ['yes', 'Nod', 'yes'], ['no', 'No way', 'no'], ['salute', 'Salute', 'salute'], ['victory', 'Victory', 'victory'], ['selfie', 'Selfie', 'selfie'], ['confused', 'Confused', 'confused'], ['cricket', 'Cricket shot', 'cricket'], ['dab', 'Dab', 'dab'], ['throw', 'Bowl a ball', 'throw'], ['stretch', 'Stretch', 'stretch'], ['facepalm', 'Facepalm', 'facepalm'], ['laugh', 'Laugh', 'laugh']];
const loops = [['dance', 'Dance', 'dance'], ['bhangra', 'Arm pump dance', 'pump'], ['roll', 'Body roll', 'roll'], ['dandiya', 'Dandiya', 'dandiya'], ['hip', 'Reach and hip', 'hip'], ['moonwalk', 'Moonwalk', 'moonwalk'], ['guitar', 'Air guitar', 'guitar'], ['drums', 'Air drums', 'drums'], ['sing', 'Sing', 'sing'], ['jacks', 'Jumping jacks', 'jacks'], ['pushup', 'Push-ups', 'pushup'], ['meditate', 'Meditate', 'meditate'], ['lie', 'Lie down', 'sleep'], ['talk', 'Chat', 'talk'], ['phone', 'Phone call', 'phone'], ['ground', 'Sit on the ground', 'sitground']];
const CLIP = {}, HOLDS = {selfie: 'phone', cricket: 'bat', dandiya: 'sticks'};
export const emotes = [...once.map((e, i) => [i, ...e]), ...loops.map((e, i) => [i + 16, ...e])].map(([index, id, name, clip]) => { CLIP[index] = CLIP[id] = {name: clip, loop: index > 15, item: HOLDS[clip]}; return {index, id, name, loop: index > 15}; });
/** Clip and time for an emote. `left` = milliseconds until it ends, `a` remembers when it began. */
export function emoteClip(which, left, a) {
  const c = CLIP[which];
  if (!c) return null;
  const now = performance.now();
  if (a.emoteWas !== which || left > (a.emoteLeft ?? 0) + 200) a.emoteFrom = now;
  a.emoteWas = which; a.emoteLeft = left;
  return {...c, t: (now - a.emoteFrom) / 1000};
}
