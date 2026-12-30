// Quick messages. Players send the index of a line, never text, so there is nothing to moderate. Add new lines at the end.
const L = (id, text) => ({id, text});
export const LINES = [
  L('hello', 'Hey!'), L('coming', 'Coming!'), L('wait', 'Wait for me'), L('follow', 'Follow me'), L('where', 'Where are you?'), L('go', 'Go, go, go!'),
  L('thanks', 'Thank you'), L('sorry', 'Sorry!'), L('nice', 'Nice one!'), L('gg', 'Good game'), L('chai', 'Chai?'), L('sp', 'SP in five?'),
  L('mess', 'Mess or FC2?'), L('seat', 'Save me a seat'), L('eight', 'Class at eight'), L('perm', 'Perm time, run!'), L('buggy', 'Buggy is here'), L('rain', 'Raining again'),
  L('block', 'Which block?'), L('bye', 'See you tomorrow')
];
/** How long a line stays above the head, and how soon the next one may follow, in milliseconds. */
export const SAY_MS = 6000, SAY_GAP = 3000;
