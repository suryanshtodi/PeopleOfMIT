/** An avatar look is a short code of appearance choices, for example "m2-7.3a.k". Returns '' for anything else. */
export const validLook = v => typeof v === 'string' && /^[0-9a-z][0-9a-z.-]{0,63}$/.test(v) ? v : '';
