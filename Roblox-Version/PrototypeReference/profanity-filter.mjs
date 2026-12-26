const LEET_MAP = {
  '0': 'o',
  '1': 'i',
  '3': 'e',
  '4': 'a',
  '5': 's',
  '7': 't',
  '8': 'b',
  '@': 'a',
  '$': 's',
  '!': 'i',
  '|': 'i',
  '+': 't'
};

// Whole-word / boundary English & Romanized Hindi explicit terms (avoids false positives on real names like Harshit, Kshitij, Gandhi, Kamini, Muthuswamy, Randhir).
const WORD_PATTERNS = [
  // English explicit & slurs
  /\bf+u+c*k+(?:ed|er|ers|ing|s|tard)?\b/,
  /\bf+u+k+(?:ed|er|ing|s)?\b/,
  /\bfck+(?:ed|er|ing|s)?\b/,
  /\bs+h+i+t+(?:s|ty|tier|tiest|head|hole|face|post)?\b/,
  /\bb+i+t+c+h+(?:es|ing|y)?\b/,
  /\ba+s+s+(?:es|hole|holes|wipe|hat|clown)?\b/,
  /\ba+r+s+e+(?:hole|holes)?\b/,
  /\bd+i+c+k+(?:s|head|heads|face)?\b/,
  /\bc+o+c+k+(?:s|sucker|suckers|head)?\b/,
  /\bp+u+s+s+y+(?:s|ies)?\b/,
  /\bc+u+n+t+(?:s|y)?\b/,
  /\bw+h+o+r+e+(?:s|ish)?\b/,
  /\bs+l+u+t+(?:s|ty)?\b/,
  /\bb+a+s+t+a+r+d+(?:s)?\b/,
  /\bp+o+r+n+(?:o|ography)?\b/,
  /\bn+i+g+g+(?:a|as|er|ers|uh)\b/,
  /\bf+a+g+(?:g+o+t+s?|s)?\b/,
  /\br+e+t+a+r+d+(?:ed|s)?\b/,
  /\br+a+p+e+(?:d|r|s|ist|ists)?\b/,
  /\bb+o+l+l+o+c+k+s?\b/,
  /\bw+a+n+k+(?:er|ers|ing)?\b/,
  /\bj+e+r+k+o+f+f+\b/,
  /\bt+i+t+(?:s|ty|ties)\b/,
  /\bb+o+o+b+(?:s|ies|y)?\b/,
  /\bp+e+n+i+s+(?:es)?\b/,
  /\bv+a+g+i+n+a+(?:s)?\b/,
  /\bs+e+x+(?:y|ual)?\b/,
  /\bn+u+d+e+(?:s)?\b/,
  /\bm+i+l+f+(?:s)?\b/,

  // Hindi / Hinglish explicit & slurs (Romanized)
  /\bm+a+d+a+r+c+h+o+d+(?:a|e|i|o)?\b/,
  /\bm+a+a+c+h+o+d+(?:a|e|i)?\b/,
  /\bm+c+\b/,
  /\bb+(?:e|a)?h+e+n+c+h+o+d+(?:a|e|i|o)?\b/,
  /\bb+h+e+n+c+h+o+d+(?:a|e|i)?\b/,
  /\bb+c+\b/,
  /\bb+h+o+s+d+(?:a|i|i+k+e+|i+w+a+l+[ae]|u+)\b/,
  /\bb+h+o+s+a+d+(?:a|i|i+k+e+)?\b/,
  /\bb+s+d+k+\b/,
  /\bc+h+u+t+(?:i+y+a+|i+y+e+|i+y+a+p+a+|m+a+r+i+k+e+|m+a+r+i+|y+a+|s)?\b/,
  /\bc+h+o+d+(?:u+|n+a+|w+a+|i+)?\b/,
  /\bc+h+u+d+(?:a+i+|w+a+|a+n+a+)\b/,
  /\bg+a+n+d+(?:u+|m+a+r+a+|m+a+r+i+|f+a+t+t+u+|m+a+s+t+i+)?\b/,
  /\bl+(?:a+u+|a+v+|o+)d+(?:a|e|u|y+a+)?\b/,
  /\bl+u+n+d+(?:s|f+a+k+i+r+|t+o+p+i+)?\b/,
  /\br+a+n+d+(?:i+|i+b+a+a+z+|i+k+h+a+n+a+|i+r+o+n+a+|w+a+|w+e+)\b/,
  /\bh+a+r+a+m+(?:i+|k+h+o+r+|z+a+d+[ae]|j+a+d+[ae])\b/,
  /\bb+h+a+d+w+(?:a|e|i)\b/,
  /\bc+h+i+n+a+a*l+\b/,
  /\bj+h+a+a*t+(?:u+|b+a+r+a+b+a+r+)?\b/,
  /\bk+a+m+i+n+(?:a|e|a+p+a+n+)\b/,
  /\bk+u+t+t+(?:a|e|i+y+a+)\b/,
  /\bs+a+a+l+(?:a|e|i)\b/,
  /\bs+u+a+r+\b/,
  /\bt+a+t+t+i+\b/,
  /\bc+h+h?a+k+k+(?:a|e)\b/,
  /\bm+u+t+h+(?:m+a+a*r+|b+a+a+z+|a+l+)\b/,
  /\bm+u+t+t+h+a+l+\b/,
  /\bh+a+w+a+s+(?:i+)?\b/,
  /\bt+e+r+i+m+a+a+\b/,
  /\bb+e+h+e+n+k+e+l+o+d+e+\b/,
  /\bp+e+n+c+h+o+d+\b/,
  /\bk+a+n+j+a+r+(?:i)?\b/
];

// Unambiguous severe terms checked even when obfuscated without spaces (e.g. f.u.c.k, c_h_u_t_i_y_a).
const SQUASHED_TERMS = [
  'fuck',
  'motherfucker',
  'cocksucker',
  'bitch',
  'cunt',
  'nigger',
  'faggot',
  'asshole',
  'dickhead',
  'whore',
  'madarchod',
  'maachod',
  'bhenchod',
  'behenchod',
  'bhosdike',
  'bhosdiwale',
  'bhosad',
  'chutiya',
  'chutiyapa',
  'chutmarike',
  'gandmara',
  'haramkhor',
  'haramzada',
  'bhadwa',
  'behenkelode'
];

// Devanagari Hindi explicit terms and abusive slurs.
const DEVANAGARI_TERMS = [
  'मादरचोद',
  'बहनचोद',
  'भेंचोद',
  'चूतिया',
  'चूत',
  'भोसड़ी',
  'भोसडीके',
  'भोसड़ा',
  'गांडू',
  'गांड',
  'लौड़ा',
  'लंड',
  'रंडी',
  'हरामी',
  'हरामखोर',
  'हरामजादा',
  'भड़वा',
  'भड़वे',
  'कमीना',
  'कमीने',
  'कुत्ता',
  'कुत्ती',
  'कुतिया',
  'टट्टी',
  'छक्का',
  'छिनाल',
  'झाँट',
  'झांट',
  'मुट्ठल',
  'चोदू',
  'चोदना'
];

function applyLeet(text) {
  return text.replace(/[0134578@$!|+]/g, ch => LEET_MAP[ch] || ch);
}

function normalizeLatinForWords(raw) {
  const ascii = raw
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
  const spaced = applyLeet(ascii)
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
  // Collapse spaced single-letter obfuscation like "f u c k" or "m c"
  const joinedSingles = spaced.replace(/\b([a-z0-9])(?:\s+(?=[a-z0-9]\b))+/g, '$1');
  return { spaced, joinedSingles };
}

function squashLatin(raw) {
  const ascii = raw
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
  const rawLetters = applyLeet(ascii).replace(/[^a-z]/g, '');
  const deduped = rawLetters.replace(/(.)\1+/g, '$1');
  return { rawLetters, deduped };
}

function normalizeDevanagari(raw) {
  return raw
    .normalize('NFC')
    .replace(/[\u200B-\u200F\uFEFF\s._-]+/g, '');
}

/**
 * Checks whether text contains explicit or abusive English/Hindi words.
 * Returns { blocked: boolean, reason?: string }.
 */
export function checkProfanity(input) {
  const text = String(input || '').trim();
  if (!text) return { blocked: false };

  const devanagari = normalizeDevanagari(text);
  for (const term of DEVANAGARI_TERMS) {
    if (devanagari.includes(term)) {
      return { blocked: true, reason: 'Explicit or abusive Hindi language is not allowed.' };
    }
  }

  const { spaced, joinedSingles } = normalizeLatinForWords(text);
  for (const candidate of [spaced, joinedSingles]) {
    for (const pattern of WORD_PATTERNS) {
      if (pattern.test(candidate)) {
        return { blocked: true, reason: 'Explicit or abusive language is not allowed.' };
      }
    }
  }

  const { rawLetters, deduped } = squashLatin(text);
  for (const term of SQUASHED_TERMS) {
    const collapsedTerm = term.replace(/(.)\1+/g, '$1');
    if (rawLetters.includes(term) || deduped.includes(collapsedTerm)) {
      return { blocked: true, reason: 'Explicit or abusive language is not allowed.' };
    }
  }

  return { blocked: false };
}
