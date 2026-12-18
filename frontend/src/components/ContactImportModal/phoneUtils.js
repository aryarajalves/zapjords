import {
  COUNTRY_TO_DDI_MAP,
  INTERNATIONAL_DDI_INFO,
  resolveCountryToDdi
} from '../../utils/countryDdiMap';

export { COUNTRY_TO_DDI_MAP, INTERNATIONAL_DDI_INFO };

export const VALID_BRAZIL_DDDS = new Set([
  "11", "12", "13", "14", "15", "16", "17", "18", "19",
  "21", "22", "24", "27", "28",
  "31", "32", "33", "34", "35", "37", "38",
  "41", "42", "43", "44", "45", "46", "47", "48", "49",
  "51", "53", "54", "55",
  "61", "62", "63", "64", "65", "66", "67", "68", "69",
  "71", "73", "74", "75", "77", "79",
  "81", "82", "83", "84", "85", "86", "87", "88", "89",
  "91", "92", "93", "94", "95", "96", "97", "98", "99"
]);

export const digitsOnly = (v) => {
  let s = String(v ?? '').trim();
  if (/^-?\d+\.0+$/.test(s)) s = s.replace(/\.0+$/, '');
  return s.replace(/\D/g, '');
};

export const parseDdiVal = (v) => {
  if (!v) return '';
  const resolved = resolveCountryToDdi(v);
  if (resolved) return resolved;
  return digitsOnly(v);
};

export const detectPhoneOrigin = (dddValRaw, numValRaw, rawDdiValRaw) => {
  const cleanRawDdi = parseDdiVal(rawDdiValRaw);
  const cleanDdd = digitsOnly(dddValRaw);
  const cleanNum = digitsOnly(numValRaw);

  if (cleanRawDdi) {
    if (cleanRawDdi === '55') return { isBrazilian: true, country: 'Brasil', flag: '🇧🇷', detectedDdi: '55' };
    const info = INTERNATIONAL_DDI_INFO[cleanRawDdi];
    if (info) return { isBrazilian: false, country: info.country, flag: info.flag, detectedDdi: cleanRawDdi };
    return { isBrazilian: false, country: `DDI +${cleanRawDdi}`, flag: '🌍', detectedDdi: cleanRawDdi };
  }

  const rawStr = String(numValRaw ?? '').trim();
  const isExplicitPlus = rawStr.startsWith('+');

  if (!cleanNum) {
    return { isBrazilian: true, country: 'Brasil', flag: '🇧🇷', detectedDdi: '55' };
  }

  if (isExplicitPlus) {
    if (cleanNum.startsWith('55') && (cleanNum.length === 12 || cleanNum.length === 13)) {
      return { isBrazilian: true, country: 'Brasil', flag: '🇧🇷', detectedDdi: '55' };
    }
    const ddis = Object.keys(INTERNATIONAL_DDI_INFO).sort((a, b) => b.length - a.length);
    for (const ddi of ddis) {
      if (cleanNum.startsWith(ddi)) {
        const info = INTERNATIONAL_DDI_INFO[ddi];
        return { isBrazilian: false, country: info.country, flag: info.flag, detectedDdi: ddi };
      }
    }
    return { isBrazilian: false, country: 'Internacional', flag: '🌍', detectedDdi: '' };
  }

  if (cleanNum.startsWith('55') && (cleanNum.length === 12 || cleanNum.length === 13)) {
    return { isBrazilian: true, country: 'Brasil', flag: '🇧🇷', detectedDdi: '55' };
  }

  // 12 ou mais dígitos sem 55: 100% internacional
  if (cleanNum.length >= 12 && !cleanNum.startsWith('55')) {
    const ddis = Object.keys(INTERNATIONAL_DDI_INFO).sort((a, b) => b.length - a.length);
    for (const ddi of ddis) {
      if (cleanNum.startsWith(ddi)) {
        const info = INTERNATIONAL_DDI_INFO[ddi];
        return { isBrazilian: false, country: info.country, flag: info.flag, detectedDdi: ddi };
      }
    }
    return { isBrazilian: false, country: 'Internacional', flag: '🌍', detectedDdi: '' };
  }

  if (cleanNum.length === 11) {
    const dddCandidate = cleanNum.slice(0, 2);
    if (VALID_BRAZIL_DDDS.has(dddCandidate) && cleanNum[2] === '9') {
      return { isBrazilian: true, country: 'Brasil', flag: '🇧🇷', detectedDdi: '55' };
    }
    if (cleanNum.startsWith('1')) {
      return { isBrazilian: false, country: 'EUA / Canadá', flag: '🇺🇸', detectedDdi: '1' };
    }
  }

  if (cleanNum.length === 10) {
    const dddCandidate = cleanNum.slice(0, 2);
    if (VALID_BRAZIL_DDDS.has(dddCandidate) && ['2', '3', '4', '5'].includes(cleanNum[2])) {
      return { isBrazilian: true, country: 'Brasil', flag: '🇧🇷', detectedDdi: '55' };
    }
  }

  if (cleanDdd && VALID_BRAZIL_DDDS.has(cleanDdd)) {
    return { isBrazilian: true, country: 'Brasil', flag: '🇧🇷', detectedDdi: '55' };
  }

  if ([8, 9, 10, 11].includes(cleanNum.length)) {
    return { isBrazilian: true, country: 'Brasil', flag: '🇧🇷', detectedDdi: '55' };
  }

  return { isBrazilian: false, country: 'Internacional', flag: '🌍', detectedDdi: '' };
};

export const decomposeAndBuildPhone = (dddValRaw, numValRaw, rawDdiValRaw, manualDdiRaw, forceApplyDdi = null) => {
  const dddClean = digitsOnly(dddValRaw);
  const numClean = digitsOnly(numValRaw);
  const rawDdiClean = parseDdiVal(rawDdiValRaw);
  const manualDdiClean = parseDdiVal(manualDdiRaw);
  const ddiClean = rawDdiClean || manualDdiClean;

  if (!numClean && !dddClean) {
    return { ddi: ddiClean, ddd: '', number: '', full: '', isBrazilian: true, country: 'Brasil', flag: '🇧🇷', ddiApplied: false };
  }

  const origin = detectPhoneOrigin(dddValRaw, numValRaw, rawDdiValRaw);
  const isBrazilian = origin.isBrazilian;

  let applyDdi = false;
  if (forceApplyDdi !== null) {
    applyDdi = Boolean(forceApplyDdi);
  } else {
    if (!isBrazilian && ddiClean === '55') {
      applyDdi = false;
    } else {
      applyDdi = Boolean(ddiClean);
    }
  }

  if (!applyDdi) {
    const detectedDdi = origin.detectedDdi || '';
    if (detectedDdi && numClean.startsWith(detectedDdi) && numClean.length >= detectedDdi.length + 6) {
      const remainder = numClean.slice(detectedDdi.length);
      return { ddi: detectedDdi, ddd: dddClean, number: remainder, full: numClean, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: false };
    }
    if (ddiClean === '55' && numClean.startsWith('55') && numClean.length >= 12) {
      const remainder = numClean.slice(2);
      return { ddi: '', ddd: dddClean, number: remainder, full: `${dddClean}${remainder}`, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: false };
    }
    const base = `${dddClean}${numClean}`;
    return { ddi: '', ddd: dddClean, number: numClean, full: base, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: false };
  }

  if (ddiClean === '55') {
    if (numClean.startsWith('55') && numClean.length >= 12) {
      const remainder = numClean.slice(2);
      if (dddClean && remainder.startsWith(dddClean)) {
        return { ddi: '55', ddd: dddClean, number: remainder.slice(dddClean.length), full: numClean, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: true };
      } else if (dddClean) {
        return { ddi: '55', ddd: dddClean, number: remainder, full: numClean, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: true };
      } else {
        return { ddi: '55', ddd: '', number: remainder, full: numClean, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: true };
      }
    }
  } else if (ddiClean) {
    if (numClean.startsWith(ddiClean) && numClean.length >= ddiClean.length + 8) {
      const remainder = numClean.slice(ddiClean.length);
      return { ddi: ddiClean, ddd: dddClean, number: remainder, full: numClean, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: true };
    }
  }

  const base = `${dddClean}${numClean}`;

  if (ddiClean === '55') {
    if (base.startsWith('55') && base.length >= 12) {
      const remainder = base.slice(2);
      const retDdd = dddClean || '';
      const retNum = !retDdd ? remainder : numClean;
      return { ddi: '55', ddd: retDdd, number: retNum, full: base, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: true };
    } else {
      const full = `55${base}`;
      return { ddi: '55', ddd: dddClean, number: numClean, full, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: true };
    }
  } else if (ddiClean) {
    if (base.startsWith(ddiClean) && base.length >= ddiClean.length + 8) {
      const retNum = !dddClean ? base.slice(ddiClean.length) : numClean;
      return { ddi: ddiClean, ddd: dddClean, number: retNum, full: base, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: true };
    } else {
      const full = `${ddiClean}${base}`;
      return { ddi: ddiClean, ddd: dddClean, number: numClean, full, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: true };
    }
  } else {
    if (base.startsWith('55') && base.length >= 12) {
      const remainder = base.slice(2);
      return { ddi: '55', ddd: dddClean, number: !dddClean ? remainder : numClean, full: base, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: true };
    }
    return { ddi: '', ddd: dddClean, number: numClean, full: base, isBrazilian, country: origin.country, flag: origin.flag, ddiApplied: false };
  }
};
