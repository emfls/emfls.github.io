/**
 * Canada GST/HST Input Tax Credit (ITC) 2-Year vs 4-Year Late Claim Clock Model
 * Statutory reference: Excise Tax Act (R.S.C., 1985, c. E-15) ss. 225(4), 225(4.1), 249 (2026-27 current)
 * and CRA Guide RC4022 (General Information for GST/HST Registrants).
 *
 * Scope boundary: Evaluates ONLY the statutory timing clock and CRA-verified reporting period cutoff.
 * Does NOT establish substantive ITC entitlement, commercial-activity allocation, or documentary
 * invoice compliance under ETA s. 169(4).
 */

export const THRESHOLD_CAD = 6_000_000;
export const THRESHOLD_CENTS = THRESHOLD_CAD * 100; // 600,000,000 CAD cents
export const TOOL_MAX_CAD = 100_000_000; // Tool input cap only (NOT a statutory ETA limit)
export const TOOL_MAX_CENTS = TOOL_MAX_CAD * 100;
export const NON_FINANCIAL_TAXABLE_PCT_CUTOFF = 90;
export const SHORT_LIMIT_YEARS = 2;
export const REGULAR_LIMIT_YEARS = 4;

export const REGISTRATION_STATUSES = Object.freeze({
  STANDARD: 'standard',
  NEW_REGISTRANT_UNVERIFIED: 'new_registrant_unverified',
  CHANGED_FREQUENCY: 'changed_frequency',
  UNVERIFIED_SCHEDULE: 'unverified_schedule',
  UNVERIFIED_START_DATE: 'unverified_start_date',
});

const REVIEW_REGISTRATION_STATUSES = new Set([
  REGISTRATION_STATUSES.NEW_REGISTRANT_UNVERIFIED,
  REGISTRATION_STATUSES.CHANGED_FREQUENCY,
  REGISTRATION_STATUSES.UNVERIFIED_SCHEDULE,
  REGISTRATION_STATUSES.UNVERIFIED_START_DATE,
]);

const ISO_DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const CAD_STRING_RE = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$/;

function isLeapYear(year) {
  return (year % 4 === 0 && year % 100 !== 0) || (year % 400 === 0);
}

function daysInMonth(year, month) {
  if (month === 2) return isLeapYear(year) ? 29 : 28;
  if (month === 4 || month === 6 || month === 9 || month === 11) return 30;
  return 31;
}

function pad2(n) {
  return String(n).padStart(2, '0');
}

function pad4(n) {
  return String(n).padStart(4, '0');
}

export function isValidIsoDate(value) {
  if (typeof value !== 'string') return false;
  const trimmed = value.trim();
  const match = ISO_DATE_RE.exec(trimmed);
  if (!match) return false;
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  if (year < 1900 || year > 2200) return false;
  if (month < 1 || month > 12) return false;
  if (day < 1 || day > daysInMonth(year, month)) return false;
  return true;
}

function isoToUtcEpochDays(iso) {
  const match = ISO_DATE_RE.exec(iso.trim());
  const y = Number(match[1]);
  const m = Number(match[2]);
  const d = Number(match[3]);
  return Math.floor(Date.UTC(y, m - 1, d) / 86_400_000);
}

export function isWeekendIso(iso) {
  if (!isValidIsoDate(iso)) return false;
  const match = ISO_DATE_RE.exec(iso.trim());
  const dt = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
  const dow = dt.getUTCDay();
  return dow === 0 || dow === 6;
}

export function shiftWeekendToMondayIso(iso) {
  if (!isValidIsoDate(iso)) return iso;
  const match = ISO_DATE_RE.exec(iso.trim());
  const dt = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
  const dow = dt.getUTCDay();
  if (dow === 6) dt.setUTCDate(dt.getUTCDate() + 2);
  else if (dow === 0) dt.setUTCDate(dt.getUTCDate() + 1);
  return `${pad4(dt.getUTCFullYear())}-${pad2(dt.getUTCMonth() + 1)}-${pad2(dt.getUTCDate())}`;
}

/**
 * Adds whole calendar years to an ISO YYYY-MM-DD date.
 * Handles leap day (Feb 29 -> Feb 28 in non-leap target years) deterministically in UTC calendar math.
 */
export function addYearsIso(isoDate, years) {
  if (!isValidIsoDate(isoDate)) {
    return {
      ok: false,
      date: null,
      leapDayAdjusted: false,
      code: 'INVALID_DATE',
      reason: 'Enter a valid ISO calendar date (YYYY-MM-DD).',
    };
  }
  if (!Number.isInteger(years) || years < 0 || years > 100) {
    return {
      ok: false,
      date: null,
      leapDayAdjusted: false,
      code: 'INVALID_YEARS',
      reason: 'Years to add must be a non-negative integer.',
    };
  }
  const match = ISO_DATE_RE.exec(isoDate.trim());
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const targetYear = year + years;
  const maxDay = daysInMonth(targetYear, month);
  const clampedDay = Math.min(day, maxDay);
  const leapDayAdjusted = clampedDay !== day;

  return {
    ok: true,
    date: `${pad4(targetYear)}-${pad2(month)}-${pad2(clampedDay)}`,
    leapDayAdjusted,
    code: 'OK',
    reason: null,
  };
}

/**
 * Converts a CAD dollar input to exact integer CAD cents.
 * Preserves null / undefined / '' / NaN as missing (distinct from 0).
 * Enforces the 0..$100,000,000 tool input cap (explicitly not a statutory ETA ceiling).
 */
export function parseCadToCents(raw, label = 'Amount') {
  if (raw === null || raw === undefined) {
    return { ok: false, cents: null, cad: null, code: 'MISSING', reason: `${label} is missing.` };
  }
  if (typeof raw === 'boolean') {
    return { ok: false, cents: null, cad: null, code: 'INVALID_TYPE', reason: `${label} must be a numeric CAD amount.` };
  }

  let cents;
  if (typeof raw === 'string') {
    const cleaned = raw.trim().replace(/,/g, '');
    if (cleaned === '') {
      return { ok: false, cents: null, cad: null, code: 'MISSING', reason: `${label} is blank.` };
    }
    if (!CAD_STRING_RE.test(cleaned)) {
      return { ok: false, cents: null, cad: null, code: 'INVALID_NUMBER', reason: `${label} is not a valid number.` };
    }
    const numeric = Number(cleaned);
    if (!Number.isFinite(numeric)) {
      return { ok: false, cents: null, cad: null, code: 'INVALID_NUMBER', reason: `${label} is not finite.` };
    }
    if (numeric < 0) {
      return { ok: false, cents: null, cad: null, code: 'NEGATIVE', reason: `${label} cannot be negative.` };
    }
    if (numeric > TOOL_MAX_CAD) {
      return {
        ok: false,
        cents: null,
        cad: null,
        code: 'OVER_TOOL_CAP',
        reason: `${label} exceeds this tool's $100,000,000 CAD input cap (a tool cap, not a statutory ETA limit); review manually with a qualified tax advisor.`,
      };
    }
    const parts = cleaned.replace(/^\+/, '').split('.');
    const whole = Number(parts[0] || '0');
    const fracRaw = parts[1] || '';
    if (fracRaw.length <= 2) {
      const fracPadded = (fracRaw + '00').slice(0, 2);
      cents = whole * 100 + Number(fracPadded);
    } else {
      cents = Math.round(numeric * 100);
    }
  } else if (typeof raw === 'number') {
    if (!Number.isFinite(raw)) {
      return { ok: false, cents: null, cad: null, code: 'MISSING_OR_NAN', reason: `${label} is missing or NaN.` };
    }
    if (raw < 0) {
      return { ok: false, cents: null, cad: null, code: 'NEGATIVE', reason: `${label} cannot be negative.` };
    }
    if (raw > TOOL_MAX_CAD) {
      return {
        ok: false,
        cents: null,
        cad: null,
        code: 'OVER_TOOL_CAP',
        reason: `${label} exceeds this tool's $100,000,000 CAD input cap (a tool cap, not a statutory ETA limit); review manually with a qualified tax advisor.`,
      };
    }
    cents = Math.round(raw * 100);
  } else {
    return { ok: false, cents: null, cad: null, code: 'INVALID_TYPE', reason: `${label} must be a numeric CAD amount.` };
  }

  if (!Number.isSafeInteger(cents) || cents < 0 || cents > TOOL_MAX_CENTS) {
    return { ok: false, cents: null, cad: null, code: 'OUT_OF_RANGE', reason: `${label} is outside the $0 to $100,000,000 tool input cap.` };
  }

  return { ok: true, cents, cad: cents / 100, code: 'OK', reason: null };
}

/**
 * Parses a percentage value in [0, 100].
 * Preserves null / undefined / '' / NaN as missing (distinct from 0).
 */
export function parsePercentage(raw, label = 'Percentage') {
  if (raw === null || raw === undefined) {
    return { ok: false, value: null, code: 'MISSING', reason: `${label} is missing.` };
  }
  if (typeof raw === 'boolean') {
    return { ok: false, value: null, code: 'INVALID_TYPE', reason: `${label} must be a percentage from 0 to 100.` };
  }
  let num;
  if (typeof raw === 'string') {
    const cleaned = raw.trim();
    if (cleaned === '') {
      return { ok: false, value: null, code: 'MISSING', reason: `${label} is blank.` };
    }
    if (!CAD_STRING_RE.test(cleaned)) {
      return { ok: false, value: null, code: 'INVALID_NUMBER', reason: `${label} is not a valid number.` };
    }
    num = Number(cleaned);
  } else if (typeof raw === 'number') {
    num = raw;
  } else {
    return { ok: false, value: null, code: 'INVALID_TYPE', reason: `${label} must be a number from 0 to 100.` };
  }

  if (!Number.isFinite(num)) {
    return { ok: false, value: null, code: 'MISSING_OR_NAN', reason: `${label} is missing or NaN.` };
  }
  if (num < 0 || num > 100) {
    return { ok: false, value: null, code: 'OUT_OF_RANGE', reason: `${label} must be between 0% and 100%.` };
  }
  return { ok: true, value: num, code: 'OK', reason: null };
}

/**
 * Parses a strict boolean flag (true/false).
 * Treats null / undefined / '' as missing -> REVIEW.
 */
export function parseStrictBoolean(raw, label = 'Flag') {
  if (typeof raw === 'boolean') {
    return { ok: true, value: raw, code: 'OK', reason: null };
  }
  if (raw === null || raw === undefined || raw === '') {
    return { ok: false, value: null, code: 'MISSING', reason: `${label} is missing.` };
  }
  return { ok: false, value: null, code: 'INVALID_TYPE', reason: `${label} must be true or false.` };
}

/**
 * Classifies whether the 2-year specified-person limit or 4-year general limit applies under ETA ss. 225(4), 225(4.1) & 249.
 * Statutory fiscal-year pairing (different windows for threshold vs 90% supply share):
 *   - §249(1) threshold amount: particular FY (FY containing E -> T1 / thresholdParticularFy)
 *     and immediately preceding FY (FY-1 -> T0 / thresholdPriorFy) must BOTH strictly exceed C$6,000,000.
 *   - Taxable non-financial supply share (<90%): immediately preceding FY (FY-1 -> P1 / supplyPriorFy)
 *     and second preceding FY (FY-2 -> P0 / supplySecondPriorFy) must BOTH be below 90% (i.e. >=90% in either FY-1 or FY-2 gives 4-year).
 *   short = L || (!C && T(FY) > $6,000,000 && T(FY-1) > $6,000,000 && P(FY-1) < 90 && P(FY-2) < 90)
 */
export function classifyItcLimit(params = {}) {
  const {
    L,
    C,
    T1,
    T0,
    P1,
    P0,
    thresholdParticularFy,
    thresholdPriorFy,
    supplyPriorFy,
    supplySecondPriorFy,
    registrationStatus = REGISTRATION_STATUSES.STANDARD,
    specialException = false,
  } = params;
  const rawT1 = thresholdParticularFy !== undefined ? thresholdParticularFy : T1;
  const rawT0 = thresholdPriorFy !== undefined ? thresholdPriorFy : T0;
  const rawP1 = supplyPriorFy !== undefined ? supplyPriorFy : P1;
  const rawP0 = supplySecondPriorFy !== undefined ? supplySecondPriorFy : P0;
  const reasons = [];

  const parsedL = parseStrictBoolean(L, 'Listed financial institution (§149) status (L)');
  const parsedC = parseStrictBoolean(C, 'Charity status (C)');
  const parsedT1 = parseCadToCents(rawT1, 'Particular FY (FY containing E) §249 threshold amount');
  const parsedT0 = parseCadToCents(rawT0, 'Immediately preceding FY (FY-1) §249 threshold amount');
  const parsedP1 = parsePercentage(rawP1, 'Immediately preceding FY (FY-1) taxable non-financial supply share');
  const parsedP0 = parsePercentage(rawP0, 'Second preceding FY (FY-2) taxable non-financial supply share');

  for (const res of [parsedL, parsedC, parsedT1, parsedT0, parsedP1, parsedP0]) {
    if (!res.ok) reasons.push(res.reason);
  }

  if (registrationStatus === null || registrationStatus === '') {
    reasons.push('Registration / reporting-period status is missing; confirm CRA filing status before relying on a clock.');
  } else if (typeof registrationStatus !== 'string') {
    reasons.push('Registration / reporting-period status is invalid.');
  } else if (REVIEW_REGISTRATION_STATUSES.has(registrationStatus)) {
    const statusMap = {
      [REGISTRATION_STATUSES.NEW_REGISTRANT_UNVERIFIED]:
        'New registrant without verified period start or comparative records requires manual review.',
      [REGISTRATION_STATUSES.CHANGED_FREQUENCY]:
        'Changed reporting period frequency requires verification against official CRA period start/end dates.',
      [REGISTRATION_STATUSES.UNVERIFIED_SCHEDULE]:
        'Unverified CRA reporting period schedule requires confirmation in CRA My Business Account or CRA notices.',
      [REGISTRATION_STATUSES.UNVERIFIED_START_DATE]:
        'Unverified earliest reporting period start/end date requires documentary verification before applying the clock.',
    };
    reasons.push(statusMap[registrationStatus]);
  } else if (registrationStatus !== REGISTRATION_STATUSES.STANDARD) {
    reasons.push(`Unrecognized registration status "${registrationStatus}"; manual review required.`);
  }

  if (specialException === true) {
    reasons.push(
      'Delayed assessment or tax erroneously charged/claimed by another person (ETA s. 225(4)(c)/(4.1) exceptions) is outside this calculator and requires professional tax review.'
    );
  } else if (specialException !== false && specialException !== undefined) {
    reasons.push('Special exception flag must be boolean.');
  }

  const normalized = {
    L: parsedL.value,
    C: parsedC.value,
    T1Cents: parsedT1.cents,
    T0Cents: parsedT0.cents,
    T1Cad: parsedT1.cad,
    T0Cad: parsedT0.cad,
    P1: parsedP1.value,
    P0: parsedP0.value,
    registrationStatus,
    specialException: Boolean(specialException),
  };

  if (reasons.length > 0) {
    return {
      status: 'REVIEW',
      short: null,
      years: null,
      classification: 'REVIEW',
      basis: 'REVIEW',
      normalized,
      reasons,
      toolCapNote: 'Tool CAD input cap is $0 to $100,000,000 (not a statutory ETA limit).',
    };
  }

  const exceedsThresholdBothYears =
    parsedT1.cents > THRESHOLD_CENTS && parsedT0.cents > THRESHOLD_CENTS;
  const belowNinetyBothYears =
    parsedP1.value < NON_FINANCIAL_TAXABLE_PCT_CUTOFF &&
    parsedP0.value < NON_FINANCIAL_TAXABLE_PCT_CUTOFF;

  const short = parsedL.value || (!parsedC.value && exceedsThresholdBothYears && belowNinetyBothYears);
  const years = short ? SHORT_LIMIT_YEARS : REGULAR_LIMIT_YEARS;

  let basis;
  if (parsedL.value) {
    basis = 'LISTED_FI_149';
  } else if (parsedC.value) {
    basis = 'CHARITY_EXEMPT_FROM_THRESHOLD';
  } else if (short) {
    basis = 'THRESHOLD_AND_TAXABLE_PCT';
  } else {
    basis = 'BELOW_THRESHOLD_OR_90_PCT';
  }

  return {
    status: 'OK',
    short,
    years,
    classification: short ? 'SPECIFIED_2_YEAR' : 'GENERAL_4_YEAR',
    basis,
    normalized,
    reasons: [],
    toolCapNote: 'Tool CAD input cap is $0 to $100,000,000 (not a statutory ETA limit).',
  };
}

/**
 * Convenience wrapper matching the 6-element DOT fixture tuple: [L, C, T1, T0, P1, P0].
 */
export function classifyItcLimitTuple(tuple) {
  if (!Array.isArray(tuple) || tuple.length !== 6) {
    return {
      status: 'REVIEW',
      short: null,
      years: null,
      classification: 'REVIEW',
      basis: 'REVIEW',
      normalized: null,
      reasons: ['Expected a 6-element tuple [L, C, T1, T0, P1, P0].'],
      toolCapNote: 'Tool CAD input cap is $0 to $100,000,000 (not a statutory ETA limit).',
    };
  }
  const [L, C, T1, T0, P1, P0] = tuple;
  return classifyItcLimit({ L, C, T1, T0, P1, P0 });
}

/**
 * Parses custom schedule text ("YYYY-MM-DD, YYYY-MM-DD" per line; ignores blank lines and # comments).
 */
export function parseScheduleText(text) {
  if (typeof text !== 'string' || text.trim() === '') {
    return { ok: false, schedule: [], errors: ['Verified CRA reporting period schedule is empty.'] };
  }
  const lines = text.split(/\r?\n/);
  const schedule = [];
  const errors = [];

  lines.forEach((rawLine, index) => {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) return;
    const parts = line.split(/[,\t|;]+/).map(s => s.trim()).filter(Boolean);
    if (parts.length !== 2) {
      errors.push(`Line ${index + 1}: expected "YYYY-MM-DD, YYYY-MM-DD" (period end, CRA due date).`);
      return;
    }
    const [periodEnd, dueDate] = parts;
    if (!isValidIsoDate(periodEnd) || !isValidIsoDate(dueDate)) {
      errors.push(`Line ${index + 1}: invalid ISO calendar date ("${line}").`);
      return;
    }
    if (dueDate < periodEnd) {
      errors.push(`Line ${index + 1}: due date (${dueDate}) cannot precede period end (${periodEnd}).`);
      return;
    }
    schedule.push({ periodEnd, dueDate });
  });

  if (schedule.length === 0 && errors.length === 0) {
    errors.push('Verified CRA reporting period schedule contains no period entries.');
  }

  return { ok: errors.length === 0 && schedule.length > 0, schedule, errors };
}

/**
 * Full ETA s. 225(4) ITC late-claim clock evaluation combining:
 * 1) 2-year vs 4-year classification,
 * 2) cutoff boundary date (F + 2 years when short, E + 4 years otherwise),
 * 3) latest qualifying CRA-verified reporting period (E <= periodEnd <= cutoffBoundary), and
 * 4) optional filing date timing comparison (D <= dueDate).
 */
export function evaluateItcClock(input = {}) {
  const {
    L,
    C,
    T1,
    T0,
    P1,
    P0,
    thresholdParticularFy,
    thresholdPriorFy,
    supplyPriorFy,
    supplySecondPriorFy,
    earliestPeriodEnd = input.E,
    fiscalYearEnd = input.F,
    schedule = input.R,
    actualFilingDate = input.D,
    confirmedEffectiveDueDates = true,
    registrationStatus = REGISTRATION_STATUSES.STANDARD,
    specialException = false,
  } = input;

  const eligibilitySeparation = Object.freeze({
    checksOnlyTimingClock: true,
    substantiveEligibilityVerified: false,
    summary:
      'Timing clock result is separate from substantive ITC entitlement. Valid commercial-activity use, GST/HST registration at the relevant time, and prescribed invoice/documentary evidence under ETA s. 169(4) must be verified independently against official CRA records and with a qualified Canadian tax advisor.',
  });

  const rule = classifyItcLimit({
    L,
    C,
    T1,
    T0,
    P1,
    P0,
    thresholdParticularFy,
    thresholdPriorFy,
    supplyPriorFy,
    supplySecondPriorFy,
    registrationStatus,
    specialException,
  });
  const reasons = [...rule.reasons];
  const notes = [];

  const eTrimmed = typeof earliestPeriodEnd === 'string' ? earliestPeriodEnd.trim() : '';
  const fTrimmed = typeof fiscalYearEnd === 'string' ? fiscalYearEnd.trim() : '';
  const dTrimmed = typeof actualFilingDate === 'string' ? actualFilingDate.trim() : '';

  const eValid = isValidIsoDate(eTrimmed);
  const fProvided = fTrimmed !== '';
  const fValid = fProvided && isValidIsoDate(fTrimmed);

  if (!eValid) {
    reasons.push('Earliest reporting period end date (E) is missing or not a valid ISO YYYY-MM-DD date.');
  }

  if (rule.status === 'OK' && rule.short === true) {
    if (!fValid) {
      reasons.push('Fiscal year-end date (F) is required for the 2-year specified-person clock.');
    } else if (eValid && eTrimmed > fTrimmed) {
      reasons.push(`Earliest reporting period end (${eTrimmed}) cannot be later than fiscal year-end (${fTrimmed}).`);
    }
  } else if (fProvided) {
    if (!fValid) {
      reasons.push('Fiscal year-end date (F) is not a valid ISO YYYY-MM-DD date.');
    } else if (eValid && eTrimmed > fTrimmed) {
      reasons.push(`Earliest reporting period end (${eTrimmed}) cannot be later than fiscal year-end (${fTrimmed}).`);
    }
  }

  // Compute cutoff boundary if classification and anchor date are valid
  let cutoffBoundary = null;
  let cutoffAnchor = null;
  let leapDayAdjusted = false;
  if (rule.status === 'OK') {
    if (rule.short && fValid && (!eValid || eTrimmed <= fTrimmed)) {
      cutoffAnchor = 'F_PLUS_2_YEARS';
      const added = addYearsIso(fTrimmed, SHORT_LIMIT_YEARS);
      if (added.ok) {
        cutoffBoundary = added.date;
        leapDayAdjusted = added.leapDayAdjusted;
      } else {
        reasons.push(added.reason);
      }
    } else if (!rule.short && eValid) {
      cutoffAnchor = 'E_PLUS_4_YEARS';
      const added = addYearsIso(eTrimmed, REGULAR_LIMIT_YEARS);
      if (added.ok) {
        cutoffBoundary = added.date;
        leapDayAdjusted = added.leapDayAdjusted;
      } else {
        reasons.push(added.reason);
      }
    }
  }

  if (leapDayAdjusted) {
    notes.push(
      'Leap-day calendar adjustment applied (Feb 29 mapped to Feb 28 in a non-leap target year); confirm exact CRA reporting period dates in CRA My Business Account.'
    );
  }

  // Validate verified CRA schedule
  let scheduleStatus = 'OK';
  const normalizedSchedule = [];
  if (!Array.isArray(schedule) || schedule.length === 0) {
    scheduleStatus = 'MISSING_SCHEDULE';
    reasons.push(
      'Verified CRA reporting period schedule (period end and official due dates) is missing; manual verification required.'
    );
  } else {
    const seenByEnd = new Map();
    for (let i = 0; i < schedule.length; i += 1) {
      const entry = schedule[i];
      if (!entry || typeof entry !== 'object') {
        scheduleStatus = 'INVALID_SCHEDULE';
        reasons.push(`Schedule entry #${i + 1} is invalid.`);
        continue;
      }
      const pEnd = typeof entry.periodEnd === 'string' ? entry.periodEnd.trim() : '';
      const due = typeof entry.dueDate === 'string' ? entry.dueDate.trim() : '';
      if (!isValidIsoDate(pEnd) || !isValidIsoDate(due)) {
        scheduleStatus = 'INVALID_SCHEDULE';
        reasons.push(`Schedule entry #${i + 1} has an invalid ISO date.`);
        continue;
      }
      if (due < pEnd) {
        scheduleStatus = 'INVALID_SCHEDULE';
        reasons.push(`Schedule entry #${i + 1}: due date (${due}) precedes period end (${pEnd}).`);
        continue;
      }
      if (seenByEnd.has(pEnd) && seenByEnd.get(pEnd) !== due) {
        scheduleStatus = 'CONFLICTING_SCHEDULE';
        reasons.push(`Conflicting CRA due dates found for period ending ${pEnd}.`);
        continue;
      }
      seenByEnd.set(pEnd, due);
      normalizedSchedule.push({ periodEnd: pEnd, dueDate: due });
    }
  }

  // Deduplicate and sort schedule by periodEnd ascending
  const dedupedSchedule = Array.from(
    new Map(normalizedSchedule.map(item => [item.periodEnd, item])).values()
  ).sort((a, b) => (a.periodEnd < b.periodEnd ? -1 : a.periodEnd > b.periodEnd ? 1 : 0));

  let qualifyingPeriods = [];
  let latestQualifyingPeriod = null;

  if (eValid && cutoffBoundary && scheduleStatus === 'OK') {
    qualifyingPeriods = dedupedSchedule.filter(
      item => item.periodEnd >= eTrimmed && item.periodEnd <= cutoffBoundary
    );
    if (qualifyingPeriods.length === 0) {
      scheduleStatus = 'NO_QUALIFYING_PERIOD';
      reasons.push(
        `No CRA-verified reporting period in the supplied schedule has a period end between ${eTrimmed} and ${cutoffBoundary}.`
      );
    } else {
      latestQualifyingPeriod = qualifyingPeriods[qualifyingPeriods.length - 1];
    }
  }

  if (scheduleStatus === 'OK') {
    if (confirmedEffectiveDueDates !== true) {
      scheduleStatus = 'UNCONFIRMED_NOMINAL_DUE_DATES';
      reasons.push(
        'Entered schedule due dates are not yet confirmed as CRA-verified effective business-day deadlines (after weekend/public-holiday adjustments). Confirm in CRA My Business Account or CRA notices before relying on a timing judgment (nominal calendar dates stay REVIEW).'
      );
    } else if (latestQualifyingPeriod && isWeekendIso(latestQualifyingPeriod.dueDate)) {
      scheduleStatus = 'WEEKEND_NOMINAL_DUE_DATE';
      reasons.push(
        `Qualifying due date (${latestQualifyingPeriod.dueDate} for period ending ${latestQualifyingPeriod.periodEnd}) falls on a Saturday or Sunday and appears to be an unadjusted nominal date. Under CRA weekend rules, a return due on a Saturday, Sunday, or CRA-recognized public holiday is timely if received on the next business day (e.g., Sunday 2027-01-31 -> Monday 2027-02-01). Verify the exact CRA effective due date in CRA My Business Account before adjudicating.`
      );
    } else if (qualifyingPeriods.some(item => isWeekendIso(item.dueDate))) {
      const wk = qualifyingPeriods.find(item => isWeekendIso(item.dueDate));
      scheduleStatus = 'WEEKEND_NOMINAL_DUE_DATE';
      reasons.push(
        `Schedule includes a weekend due date (${wk.dueDate} for period ending ${wk.periodEnd}); confirm all CRA effective business-day due dates rather than using unadjusted weekend calendar dates.`
      );
    }
  }

  // Check actual/planned filing date D against latest qualifying period's effective due date
  let filingTimingStatus = 'NOT_PROVIDED';
  let withinDeadline = null;
  let daysRemainingOrOver = null;

  if (actualFilingDate !== undefined && actualFilingDate !== null && dTrimmed !== '') {
    if (!isValidIsoDate(dTrimmed)) {
      filingTimingStatus = 'INVALID_FILING_DATE';
      reasons.push('Actual or planned filing date (D) is not a valid ISO YYYY-MM-DD date.');
    } else if (eValid && dTrimmed < eTrimmed) {
      filingTimingStatus = 'BEFORE_EARLIEST_PERIOD_END';
      reasons.push(
        `Filing date (${dTrimmed}) is earlier than the earliest reporting period end (${eTrimmed}); verify which reporting period applies.`
      );
    } else if (latestQualifyingPeriod && scheduleStatus === 'OK') {
      daysRemainingOrOver =
        isoToUtcEpochDays(latestQualifyingPeriod.dueDate) - isoToUtcEpochDays(dTrimmed);
      if (dTrimmed <= latestQualifyingPeriod.dueDate) {
        filingTimingStatus = 'TIMELY_WITHIN_CLOCK';
        withinDeadline = true;
      } else {
        filingTimingStatus = 'PAST_STATUTORY_CLOCK';
        withinDeadline = false;
      }
    }
  }

  notes.push(
    'Period-end cutoff boundaries (F + 2y or E + 4y) never shift for weekends; only CRA filing due dates adjust to the next business day for weekends or CRA-recognized public holidays. Always confirm effective due dates in CRA My Business Account.'
  );

  const status = reasons.length === 0 ? 'OK' : 'REVIEW';

  return {
    status,
    short: rule.short,
    years: rule.years,
    classification: status === 'OK' ? rule.classification : 'REVIEW',
    basis: status === 'OK' ? rule.basis : 'REVIEW',
    earliestPeriodEnd: eValid ? eTrimmed : null,
    fiscalYearEnd: fValid ? fTrimmed : null,
    cutoffAnchor,
    cutoffBoundary,
    leapDayAdjusted,
    scheduleStatus,
    qualifyingPeriods,
    latestQualifyingPeriod,
    latestQualifyingDueDate: latestQualifyingPeriod ? latestQualifyingPeriod.dueDate : null,
    actualFilingDate: dTrimmed && isValidIsoDate(dTrimmed) ? dTrimmed : null,
    filingTimingStatus,
    withinDeadline,
    daysRemainingOrOver,
    reasons,
    notes,
    normalized: rule.normalized,
    toolCapNote: rule.toolCapNote,
    eligibilitySeparation,
  };
}

/**
 * Generates standard calendar-month CRA period schedules (periodEnd = month-end, dueDate = last day of following month).
 * Used ONLY to populate illustrative RC4022 presets; users must replace with CRA-verified dates when holidays/special due dates apply.
 */
export function buildMonthlyCalendarSchedule(startYear, startMonth, count, { adjustWeekends = false } = {}) {
  const rows = [];
  let y = startYear;
  let m = startMonth;
  for (let i = 0; i < count; i += 1) {
    const endDay = daysInMonth(y, m);
    const nextM = m === 12 ? 1 : m + 1;
    const nextY = m === 12 ? y + 1 : y;
    const dueDay = daysInMonth(nextY, nextM);
    const rawDue = `${pad4(nextY)}-${pad2(nextM)}-${pad2(dueDay)}`;
    rows.push({
      periodEnd: `${pad4(y)}-${pad2(m)}-${pad2(endDay)}`,
      dueDate: adjustWeekends ? shiftWeekendToMondayIso(rawDue) : rawDue,
    });
    m = nextM;
    y = nextY;
  }
  return rows;
}

/**
 * Generates standard calendar-quarter CRA period schedules (periodEnd = quarter-end, dueDate = last day of month following quarter-end).
 */
export function buildQuarterlyCalendarSchedule(startYear, startQuarter, count, { adjustWeekends = false } = {}) {
  const rows = [];
  let y = startYear;
  let q = startQuarter; // 1..4
  for (let i = 0; i < count; i += 1) {
    const endMonth = q * 3;
    const endDay = daysInMonth(y, endMonth);
    const dueMonth = endMonth === 12 ? 1 : endMonth + 1;
    const dueYear = endMonth === 12 ? y + 1 : y;
    const dueDay = daysInMonth(dueYear, dueMonth);
    const rawDue = `${pad4(dueYear)}-${pad2(dueMonth)}-${pad2(dueDay)}`;
    rows.push({
      periodEnd: `${pad4(y)}-${pad2(endMonth)}-${pad2(endDay)}`,
      dueDate: adjustWeekends ? shiftWeekendToMondayIso(rawDue) : rawDue,
    });
    if (q === 4) {
      q = 1;
      y += 1;
    } else {
      q += 1;
    }
  }
  return rows;
}

export const CRA_PRESETS = Object.freeze({
  cra_monthly_specified_2y: Object.freeze({
    id: 'cra_monthly_specified_2y',
    label: 'CRA Monthly Example (Specified Person — 2-Year)',
    description:
      'Specified monthly filer example: particular FY (FY2024)=$7M, FY-1 (FY2023)=$7M (both >$6M) while FY-1/FY-2 taxable supplies are 80%/80% (<90%; FY2024 own 95% does NOT enter the 90% test). E=2024-09-30, F=2024-12-31 -> cutoff 2026-12-31. Nominal Sunday 2027-01-31 shifts under CRA weekend rule to effective business-day due 2027-02-01.',
    L: false,
    C: false,
    T1: 7_000_000,
    T0: 7_000_000,
    P1: 80,
    P0: 80,
    earliestPeriodEnd: '2024-09-30',
    fiscalYearEnd: '2024-12-31',
    actualFilingDate: '2027-02-01',
    confirmedEffectiveDueDates: true,
    registrationStatus: REGISTRATION_STATUSES.STANDARD,
    specialException: false,
    schedule: Object.freeze(buildMonthlyCalendarSchedule(2024, 9, 29, { adjustWeekends: true })), // 2026-12-31 effective due 2027-02-01 (Mon)
  }),
  cra_quarterly_regular_4y: Object.freeze({
    id: 'cra_quarterly_regular_4y',
    label: 'CRA Quarterly Example (Regular Registrant — 4-Year)',
    description:
      'General quarterly filer (4-year limit). E = 2024-12-31 -> cutoff 2028-12-31 (stays unshifted even though 2028-12-31 is a Sunday); Q4 2028 return effective due Wednesday 2029-01-31.',
    L: false,
    C: false,
    T1: 1_200_000,
    T0: 1_100_000,
    P1: 100,
    P0: 100,
    earliestPeriodEnd: '2024-12-31',
    fiscalYearEnd: '2024-12-31',
    actualFilingDate: '2029-01-31',
    confirmedEffectiveDueDates: true,
    registrationStatus: REGISTRATION_STATUSES.STANDARD,
    specialException: false,
    schedule: Object.freeze(buildQuarterlyCalendarSchedule(2024, 4, 18, { adjustWeekends: true })), // 2024-12-31 through 2029-03-31
  }),
  listed_fi_2y: Object.freeze({
    id: 'listed_fi_2y',
    label: 'Listed Financial Institution §149 (2-Year)',
    description:
      'Listed financial institution under ETA §149 (excluding deemed §150): 2-year limit applies regardless of threshold or 90% share.',
    L: true,
    C: false,
    T1: 0,
    T0: 0,
    P1: 100,
    P0: 100,
    earliestPeriodEnd: '2025-03-31',
    fiscalYearEnd: '2025-12-31',
    actualFilingDate: '2028-01-31',
    confirmedEffectiveDueDates: true,
    registrationStatus: REGISTRATION_STATUSES.STANDARD,
    specialException: false,
    schedule: Object.freeze(buildMonthlyCalendarSchedule(2025, 3, 35, { adjustWeekends: true })),
  }),
  charity_over_6m_4y: Object.freeze({
    id: 'charity_over_6m_4y',
    label: 'Charity Over $6M (4-Year)',
    description:
      'Registered charity (not a listed FI under §149) remains on the 4-year clock even when both particular FY and FY-1 thresholds exceed $6M.',
    L: false,
    C: true,
    T1: 6_500_000,
    T0: 6_200_000,
    P1: 20,
    P0: 15,
    earliestPeriodEnd: '2024-12-31',
    fiscalYearEnd: '2024-12-31',
    actualFilingDate: '2029-01-31',
    confirmedEffectiveDueDates: true,
    registrationStatus: REGISTRATION_STATUSES.STANDARD,
    specialException: false,
    schedule: Object.freeze(buildQuarterlyCalendarSchedule(2024, 4, 18, { adjustWeekends: true })),
  }),
  missing_input_review: Object.freeze({
    id: 'missing_input_review',
    label: 'Missing Prior Threshold (REVIEW Demo)',
    description:
      'Demonstrates strict missing-value preservation: blank FY-1 threshold returns REVIEW rather than silently treating blank as $0.',
    L: false,
    C: false,
    T1: 6_000_001,
    T0: null,
    P1: 10,
    P0: 10,
    earliestPeriodEnd: '2024-09-30',
    fiscalYearEnd: '2024-12-31',
    actualFilingDate: '',
    confirmedEffectiveDueDates: true,
    registrationStatus: REGISTRATION_STATUSES.STANDARD,
    specialException: false,
    schedule: Object.freeze(buildMonthlyCalendarSchedule(2024, 9, 29, { adjustWeekends: true })),
  }),
});
