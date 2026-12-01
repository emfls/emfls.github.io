/**
 * UK VAT Return Late-Submission Penalty Points & £200 Threshold Snapshot Model
 *
 * Pure deterministic ESM module.
 * Scope: Regular UK VAT accounting periods starting on or after 2023-01-01
 * (confirmed current for 2026-27).
 *
 * Explicitly out of scope (returns status: 'REVIEW'):
 * - Unknown, missing, negative, non-integer, or out-of-range active points (P > T)
 * - First/final returns, exceptional returns, frequency changes, disputed/expired points,
 *   or multiple failures in the same calendar month
 * - Accounting periods starting before 2023-01-01
 * - Late-payment penalties and late-payment interest (never calculated here)
 */

export const REGIME_METADATA = Object.freeze({
  effectiveFrom: '2023-01-01',
  taxYearVerified: '2026-27',
  currency: 'GBP',
  thresholdPenaltyPounds: 200,
  thresholdPenaltyPence: 20000,
  lookbackReturnWindowMonths: 24,
  latePaymentPenaltiesIncluded: false,
  latePaymentInterestIncluded: false,
  adjudicatesHmrcTreatment: false,
});

export const FREQUENCY_CONFIG = Object.freeze({
  annual: Object.freeze({
    id: 'annual',
    label: 'Annual',
    threshold: 2,
    compliancePeriodMonths: 24,
    lookbackMonths: 24,
  }),
  quarterly: Object.freeze({
    id: 'quarterly',
    label: 'Quarterly',
    threshold: 4,
    compliancePeriodMonths: 12,
    lookbackMonths: 24,
  }),
  monthly: Object.freeze({
    id: 'monthly',
    label: 'Monthly',
    threshold: 5,
    compliancePeriodMonths: 6,
    lookbackMonths: 24,
  }),
});

export const SUPPORTED_FREQUENCIES = Object.freeze(Object.keys(FREQUENCY_CONFIG));

export const RETURN_TYPES = Object.freeze({
  regular: Object.freeze({
    id: 'regular',
    label: 'Regular VAT return',
    eligible: true,
    reviewMessage: null,
  }),
  first_or_final: Object.freeze({
    id: 'first_or_final',
    label: 'First or final VAT return',
    eligible: false,
    reviewMessage:
      'First and final VAT returns follow special HMRC rules and are excluded from this regular-return snapshot. Check your official HMRC VAT account.',
  }),
  exceptional: Object.freeze({
    id: 'exceptional',
    label: 'Exceptional or non-standard return',
    eligible: false,
    reviewMessage:
      'Exceptional or non-standard returns are excluded from this snapshot. Verify how HMRC treats this period in your official VAT account.',
  }),
  frequency_change: Object.freeze({
    id: 'frequency_change',
    label: 'Accounting period frequency change',
    eligible: false,
    reviewMessage:
      'Changing VAT filing frequency triggers HMRC transitional point-adjustment rules that cannot be modelled from a single return snapshot.',
  }),
  disputed_or_expired: Object.freeze({
    id: 'disputed_or_expired',
    label: 'Disputed, appealed, or potentially expired points',
    eligible: false,
    reviewMessage:
      'Disputed, appealed, or potentially expired points depend on HMRC adjudication and historical failure dates. Confirm your live active total with HMRC.',
  }),
  same_month_multi: Object.freeze({
    id: 'same_month_multi',
    label: 'Multiple missed deadlines in the same calendar month',
    eligible: false,
    reviewMessage:
      'Multiple late submissions in the same calendar month are subject to specific HMRC single-point aggregation rules and require official record review.',
  }),
});

export const OFFICIAL_REFERENCES = Object.freeze([
  Object.freeze({
    title: 'Penalty points and penalties if you submit your VAT return late',
    url: 'https://www.gov.uk/guidance/penalty-points-and-penalties-if-you-submit-your-vat-return-late',
    publisher: 'GOV.UK / HMRC',
  }),
  Object.freeze({
    title: "Remove penalty points you've received after submitting your VAT return late",
    url: 'https://www.gov.uk/guidance/remove-penalty-points-youve-received-after-submitting-your-vat-return-late',
    publisher: 'GOV.UK / HMRC',
  }),
  Object.freeze({
    title: 'HMRC Compliance Handbook CH192280 (VAT late submission points)',
    url: 'https://www.gov.uk/hmrc-internal-manuals/compliance-handbook/ch192280',
    publisher: 'GOV.UK / HMRC Internal Manual',
  }),
]);

export const THRESHOLD_RESTORATION_GUIDE = Object.freeze({
  isAutoExpirationEngine: false,
  disclaimer:
    'Guide only — not an automatic expiration calculator. Exact expiry and reset dates depend on HMRC records of every previous failure and filing date.',
  lookbackReturnsMonths: 24,
  belowThresholdRule: Object.freeze({
    heading: 'Below threshold (rolling active points: P < T)',
    summary:
      'While your active point total stays below your frequency threshold, individual points normally expire after 24 months (counted from the month after the month in which the missed deadline occurred), as long as you do not reach the threshold.',
  }),
  atThresholdRule: Object.freeze({
    heading: 'At threshold (capped points reset route: P = T)',
    summary:
      'Once you reach the penalty threshold, individual points stop expiring on a rolling 24-month basis. To reset your active points to 0, you must satisfy BOTH conditions: (1) complete a full period of compliance submitting every return on time, AND (2) have submitted all VAT returns due for the previous 24 months.',
  }),
  byFrequency: Object.freeze({
    annual: Object.freeze({
      frequency: 'annual',
      label: 'Annual',
      threshold: 2,
      compliancePeriodMonths: 24,
      previousReturnsRequiredMonths: 24,
      summary:
        'Threshold 2 points. Reset from 2 to 0 requires 24 months of on-time compliance PLUS all returns due in the previous 24 months submitted.',
    }),
    quarterly: Object.freeze({
      frequency: 'quarterly',
      label: 'Quarterly',
      threshold: 4,
      compliancePeriodMonths: 12,
      previousReturnsRequiredMonths: 24,
      summary:
        'Threshold 4 points. Reset from 4 to 0 requires 12 months of on-time compliance PLUS all returns due in the previous 24 months submitted.',
    }),
    monthly: Object.freeze({
      frequency: 'monthly',
      label: 'Monthly',
      threshold: 5,
      compliancePeriodMonths: 6,
      previousReturnsRequiredMonths: 24,
      summary:
        'Threshold 5 points. Reset from 5 to 0 requires 6 months of on-time compliance PLUS all returns due in the previous 24 months submitted.',
    }),
  }),
});

const ISO_DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/;
const MS_PER_DAY = 86400000;

/**
 * Strictly validates a civil YYYY-MM-DD date string (e.g. rejects 2026-02-30).
 * Returns { iso, utcMs } or null if invalid.
 */
export function parseCivilDate(value) {
  if (typeof value !== 'string') return null;
  const trimmed = value.trim();
  const match = ISO_DATE_RE.exec(trimmed);
  if (!match) return null;

  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);

  if (month < 1 || month > 12 || day < 1 || day > 31) return null;

  const utcMs = Date.UTC(year, month - 1, day);
  const check = new Date(utcMs);
  if (
    check.getUTCFullYear() !== year ||
    check.getUTCMonth() !== month - 1 ||
    check.getUTCDate() !== day
  ) {
    return null;
  }

  return { iso: trimmed, utcMs };
}

/**
 * Parses an integer point count without EVER coercing null, undefined, "", whitespace,
 * booleans, floats, or NaN to 0.
 */
function parsePointsValue(raw) {
  if (raw === null || raw === undefined) {
    return { valid: false, code: 'POINTS_MISSING', value: null };
  }
  if (typeof raw === 'boolean') {
    return { valid: false, code: 'POINTS_INVALID', value: null };
  }
  if (typeof raw === 'string') {
    const trimmed = raw.trim();
    if (trimmed === '') {
      return { valid: false, code: 'POINTS_MISSING', value: null };
    }
    if (!/^-?\d+$/.test(trimmed)) {
      return { valid: false, code: 'POINTS_INVALID', value: null };
    }
    const parsed = Number(trimmed);
    if (!Number.isSafeInteger(parsed)) {
      return { valid: false, code: 'POINTS_INVALID', value: null };
    }
    return { valid: true, code: null, value: parsed };
  }
  if (typeof raw === 'number') {
    if (!Number.isFinite(raw) || !Number.isInteger(raw)) {
      return { valid: false, code: 'POINTS_INVALID', value: null };
    }
    return { valid: true, code: null, value: raw };
  }
  return { valid: false, code: 'POINTS_INVALID', value: null };
}

/**
 * Parses optional VAT owed in integer pence while strictly preserving unknown (null) vs 0.
 */
function parseOptionalVatOwedPence(raw) {
  if (raw === null || raw === undefined) {
    return { known: false, valid: true, pence: null };
  }
  if (typeof raw === 'string') {
    const trimmed = raw.trim();
    if (trimmed === '') {
      return { known: false, valid: true, pence: null };
    }
    if (!/^-?\d+$/.test(trimmed)) {
      return { known: false, valid: false, pence: null };
    }
    const parsed = Number(trimmed);
    if (!Number.isSafeInteger(parsed)) {
      return { known: false, valid: false, pence: null };
    }
    return { known: true, valid: true, pence: parsed };
  }
  if (typeof raw === 'number') {
    if (!Number.isFinite(raw) || !Number.isInteger(raw)) {
      return { known: false, valid: false, pence: null };
    }
    return { known: true, valid: true, pence: raw };
  }
  return { known: false, valid: false, pence: null };
}

/**
 * Returns the separate Threshold Restoration Guide metadata (never an auto-expiration engine).
 */
export function getThresholdRestorationGuide(frequency = null) {
  if (frequency && Object.prototype.hasOwnProperty.call(THRESHOLD_RESTORATION_GUIDE.byFrequency, frequency)) {
    return {
      ...THRESHOLD_RESTORATION_GUIDE,
      selected: THRESHOLD_RESTORATION_GUIDE.byFrequency[frequency],
    };
  }
  return {
    ...THRESHOLD_RESTORATION_GUIDE,
    selected: null,
  };
}

/**
 * Formats integer pence as a UK sterling string (e.g. 20000 -> "£200.00").
 */
export function formatGbpFromPence(pence) {
  if (!Number.isInteger(pence)) return '—';
  const sign = pence < 0 ? '-' : '';
  const abs = Math.abs(pence);
  const pounds = Math.floor(abs / 100);
  const remPence = String(abs % 100).padStart(2, '0');
  const grouped = pounds.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return `${sign}£${grouped}.${remPence}`;
}

/**
 * Evaluates a single UK VAT return late-submission penalty point & £200 threshold snapshot.
 *
 * @param {object} input
 * @param {'annual'|'quarterly'|'monthly'} input.frequency
 * @param {number|string|null|undefined} input.currentPoints
 * @param {'regular'|'first_or_final'|'exceptional'|'frequency_change'|'disputed_or_expired'|'same_month_multi'} input.returnType
 * @param {string} input.dueDate - YYYY-MM-DD civil date
 * @param {string|null|undefined} [input.submissionDate] - YYYY-MM-DD civil date, or null/empty if not yet submitted
 * @param {string|null|undefined} [input.asOfDate] - YYYY-MM-DD civil date (required when submissionDate is absent)
 * @param {string|null|undefined} [input.periodStartDate] - Optional YYYY-MM-DD; periods before 2023-01-01 trigger REVIEW
 * @param {number|string|null|undefined} [input.vatOwedPence] - Optional integer pence; preserved (unknown vs 0) and explicitly ignored for points
 */
export function evaluateVatLateSubmission(input) {
  const safeInput = input && typeof input === 'object' ? input : {};
  const reviewReasons = [];
  const messages = [];

  const freqConfig =
    typeof safeInput.frequency === 'string' &&
    Object.prototype.hasOwnProperty.call(FREQUENCY_CONFIG, safeInput.frequency)
      ? FREQUENCY_CONFIG[safeInput.frequency]
      : null;

  if (!freqConfig) {
    reviewReasons.push('INVALID_FREQUENCY');
    messages.push('Select a supported VAT filing frequency: annual, quarterly, or monthly.');
  }

  const returnTypeKey = typeof safeInput.returnType === 'string' ? safeInput.returnType : '';
  const returnTypeMeta = Object.prototype.hasOwnProperty.call(RETURN_TYPES, returnTypeKey)
    ? RETURN_TYPES[returnTypeKey]
    : null;

  if (!returnTypeMeta) {
    reviewReasons.push('INVALID_RETURN_TYPE');
    messages.push('Confirm whether this is a regular VAT return or an excluded special return type.');
  } else if (!returnTypeMeta.eligible) {
    reviewReasons.push(`EXCLUDED_RETURN_TYPE:${returnTypeMeta.id}`);
    messages.push(returnTypeMeta.reviewMessage);
  }

  // Current active points P: strict validation, NEVER coerce missing/invalid to 0
  const parsedPoints = parsePointsValue(safeInput.currentPoints);
  let verifiedCurrentPoints = null;

  if (!parsedPoints.valid) {
    reviewReasons.push(parsedPoints.code);
    if (parsedPoints.code === 'POINTS_MISSING') {
      messages.push(
        'Verified current active penalty points (P) from your HMRC VAT account are missing. Unknown points are never assumed to be 0.'
      );
    } else {
      messages.push('Current active penalty points (P) must be a whole integer.');
    }
  } else if (parsedPoints.value < 0) {
    reviewReasons.push('POINTS_NEGATIVE');
    messages.push('Current active penalty points (P) cannot be negative. Check your official HMRC VAT account.');
  } else if (freqConfig && parsedPoints.value > freqConfig.threshold) {
    reviewReasons.push('POINTS_EXCEED_THRESHOLD');
    messages.push(
      `Entered points (${parsedPoints.value}) exceed the ${freqConfig.label.toLowerCase()} threshold of ${freqConfig.threshold}. Active points are capped at the threshold — review your HMRC record.`
    );
  } else {
    verifiedCurrentPoints = parsedPoints.value;
  }

  // Optional VAT owed in integer pence (strictly ignored for points; unknown stays null, 0 stays 0)
  const parsedVatOwed = parseOptionalVatOwedPence(safeInput.vatOwedPence);
  if (!parsedVatOwed.valid) {
    reviewReasons.push('INVALID_VAT_OWED_PENCE');
    messages.push('Optional VAT owed must be an integer pence amount or left blank if unknown.');
  }

  // Optional periodStartDate check (>= 2023-01-01)
  const rawPeriodStart =
    typeof safeInput.periodStartDate === 'string' ? safeInput.periodStartDate.trim() : safeInput.periodStartDate;
  let parsedPeriodStart = null;
  if (rawPeriodStart !== null && rawPeriodStart !== undefined && rawPeriodStart !== '') {
    parsedPeriodStart = parseCivilDate(rawPeriodStart);
    if (!parsedPeriodStart) {
      reviewReasons.push('INVALID_PERIOD_START_DATE');
      messages.push('VAT period start date must be a valid YYYY-MM-DD civil date.');
    } else if (parsedPeriodStart.iso < REGIME_METADATA.effectiveFrom) {
      reviewReasons.push('PRE_2023_REGIME');
      messages.push(
        `This penalty points regime applies to VAT accounting periods starting on or after ${REGIME_METADATA.effectiveFrom}. Older periods require manual review under legacy default surcharge rules.`
      );
    }
  }

  // Due date (required)
  const parsedDueDate = parseCivilDate(safeInput.dueDate);
  if (!parsedDueDate) {
    reviewReasons.push('INVALID_DUE_DATE');
    messages.push('Enter a valid VAT return due date (YYYY-MM-DD).');
  } else if (parsedDueDate.iso < REGIME_METADATA.effectiveFrom) {
    reviewReasons.push('PRE_2023_DUE_DATE');
    messages.push(
      `Due date ${parsedDueDate.iso} predates the ${REGIME_METADATA.effectiveFrom} penalty points regime and requires manual review.`
    );
  }

  // Submission date (optional: null/empty means still not submitted)
  const rawSub =
    typeof safeInput.submissionDate === 'string' ? safeInput.submissionDate.trim() : safeInput.submissionDate;
  const hasSubmissionInput = rawSub !== null && rawSub !== undefined && rawSub !== '';
  let parsedSubmissionDate = null;
  if (hasSubmissionInput) {
    parsedSubmissionDate = parseCivilDate(rawSub);
    if (!parsedSubmissionDate) {
      reviewReasons.push('INVALID_SUBMISSION_DATE');
      messages.push('Submission date must be a valid YYYY-MM-DD civil date, or left blank if still unsubmitted.');
    }
  }

  // As-of date (required when submissionDate is absent; validated if present)
  const rawAsOf = typeof safeInput.asOfDate === 'string' ? safeInput.asOfDate.trim() : safeInput.asOfDate;
  const hasAsOfInput = rawAsOf !== null && rawAsOf !== undefined && rawAsOf !== '';
  let parsedAsOfDate = null;
  if (hasAsOfInput) {
    parsedAsOfDate = parseCivilDate(rawAsOf);
    if (!parsedAsOfDate) {
      reviewReasons.push('INVALID_AS_OF_DATE');
      messages.push('As-of check date must be a valid YYYY-MM-DD civil date.');
    }
  } else if (!hasSubmissionInput) {
    reviewReasons.push('AS_OF_DATE_REQUIRED');
    messages.push('Enter an as-of check date (YYYY-MM-DD) when the VAT return has not yet been submitted.');
  }

  const threshold = freqConfig ? freqConfig.threshold : null;
  const restorationGuide = getThresholdRestorationGuide(freqConfig ? freqConfig.id : null);

  if (reviewReasons.length > 0) {
    return {
      status: 'REVIEW',
      frequency: freqConfig ? freqConfig.id : null,
      frequencyLabel: freqConfig ? freqConfig.label : null,
      threshold,
      returnType: returnTypeMeta ? returnTypeMeta.id : null,
      currentPoints: verifiedCurrentPoints,
      nextPoints: null,
      pointsAdded: null,
      penaltyPounds: null,
      penaltyPence: null,
      penaltyFormatted: 'REVIEW',
      isLate: null,
      timeliness: 'REVIEW',
      daysLate: null,
      dueDate: parsedDueDate ? parsedDueDate.iso : null,
      submissionDate: parsedSubmissionDate ? parsedSubmissionDate.iso : null,
      asOfDate: parsedAsOfDate ? parsedAsOfDate.iso : null,
      periodStartDate: parsedPeriodStart ? parsedPeriodStart.iso : null,
      vatOwedPence: parsedVatOwed.known ? parsedVatOwed.pence : null,
      vatOwedKnown: parsedVatOwed.known,
      vatOwedIgnoredForPoints: true,
      isNilOrRepaymentReturn: parsedVatOwed.known ? parsedVatOwed.pence <= 0 : null,
      atThresholdBefore: null,
      atThresholdAfter: null,
      pointsRemainingBeforeThreshold: null,
      reviewReasons,
      messages,
      requiresHmrcRecordReview: true,
      latePaymentScopeNote:
        'Late-payment penalties and late-payment interest are separate HMRC rules and are NOT calculated by this tool.',
      restorationGuide,
      regime: REGIME_METADATA,
    };
  }

  // Deterministic timeliness check via UK civil YYYY-MM-DD comparison
  let isLate = false;
  let timeliness = 'ON_TIME';
  let daysLate = 0;

  if (parsedSubmissionDate) {
    if (parsedSubmissionDate.iso <= parsedDueDate.iso) {
      isLate = false;
      timeliness = parsedSubmissionDate.iso === parsedDueDate.iso ? 'ON_TIME_AT_DUE' : 'ON_TIME_EARLY';
      daysLate = 0;
    } else {
      isLate = true;
      timeliness = 'LATE_SUBMITTED';
      daysLate = Math.round((parsedSubmissionDate.utcMs - parsedDueDate.utcMs) / MS_PER_DAY);
    }
  } else {
    // Not yet submitted: compare asOfDate against dueDate
    if (parsedAsOfDate.iso <= parsedDueDate.iso) {
      isLate = false;
      timeliness = 'NOT_YET_DUE';
      daysLate = 0;
    } else {
      isLate = true;
      timeliness = 'LATE_STILL_MISSING';
      daysLate = Math.round((parsedAsOfDate.utcMs - parsedDueDate.utcMs) / MS_PER_DAY);
    }
  }

  const P = verifiedCurrentPoints;
  const T = freqConfig.threshold;
  let nextPoints = P;
  let pointsAdded = 0;
  let penaltyPounds = 0;
  let outcomeCode = 'NO_POINT_NO_PENALTY';
  let summary = '';

  if (!isLate) {
    nextPoints = P;
    pointsAdded = 0;
    penaltyPounds = 0;
    if (timeliness === 'NOT_YET_DUE') {
      outcomeCode = 'NOT_YET_DUE';
      summary = `As of ${parsedAsOfDate.iso}, the return due on ${parsedDueDate.iso} is not yet overdue. Active points remain ${P} of ${T} with £0 late-submission penalty.`;
    } else if (timeliness === 'ON_TIME_AT_DUE') {
      outcomeCode = 'ON_TIME_AT_DUE';
      summary = `Submitted on the due date (${parsedDueDate.iso}). On-time filing adds 0 points: active points remain ${P} of ${T} with £0 late-submission penalty.`;
    } else {
      outcomeCode = 'ON_TIME_EARLY';
      summary = `Submitted on ${parsedSubmissionDate.iso} before the due date (${parsedDueDate.iso}). Active points remain ${P} of ${T} with £0 late-submission penalty.`;
    }
  } else if (P < T) {
    nextPoints = P + 1;
    pointsAdded = 1;
    penaltyPounds = nextPoints === T ? REGIME_METADATA.thresholdPenaltyPounds : 0;
    if (nextPoints === T) {
      outcomeCode = 'THRESHOLD_REACHED_200';
      summary = `Late submission adds 1 penalty point (${P} → ${nextPoints}), reaching your ${freqConfig.label.toLowerCase()} threshold of ${T} and triggering a £200 late-submission financial penalty.`;
    } else {
      outcomeCode = 'POINT_ADDED_BELOW_THRESHOLD';
      const remaining = T - nextPoints;
      summary = `Late submission adds 1 penalty point (${P} → ${nextPoints} of ${T}). No £200 financial penalty yet; ${remaining} more point${remaining === 1 ? '' : 's'} would reach the threshold.`;
    }
  } else {
    // P === T (already capped at threshold)
    nextPoints = P;
    pointsAdded = 0;
    penaltyPounds = REGIME_METADATA.thresholdPenaltyPounds;
    outcomeCode = 'AT_THRESHOLD_ADDITIONAL_200';
    summary = `Already at the ${freqConfig.label.toLowerCase()} threshold (${T} of ${T}). Active points stay capped at ${T}, and this late submission triggers another £200 late-submission financial penalty.`;
  }

  const penaltyPence = penaltyPounds * 100;
  const isNilOrRepaymentReturn = parsedVatOwed.known ? parsedVatOwed.pence <= 0 : null;

  const notes = [
    summary,
    'VAT owed (including £0 nil returns or repayment returns) is ignored for late-submission penalty points and the £200 threshold penalty.',
    'This is a single-return planning snapshot. Verify your official active point balance, expiry dates, and HMRC notices in your HMRC VAT online account.',
  ];

  return {
    status: 'OK',
    outcomeCode,
    frequency: freqConfig.id,
    frequencyLabel: freqConfig.label,
    threshold: T,
    returnType: returnTypeMeta.id,
    currentPoints: P,
    nextPoints,
    pointsAdded,
    penaltyPounds,
    penaltyPence,
    penaltyFormatted: formatGbpFromPence(penaltyPence),
    isLate,
    timeliness,
    daysLate,
    dueDate: parsedDueDate.iso,
    submissionDate: parsedSubmissionDate ? parsedSubmissionDate.iso : null,
    asOfDate: parsedAsOfDate ? parsedAsOfDate.iso : null,
    periodStartDate: parsedPeriodStart ? parsedPeriodStart.iso : null,
    vatOwedPence: parsedVatOwed.known ? parsedVatOwed.pence : null,
    vatOwedKnown: parsedVatOwed.known,
    vatOwedIgnoredForPoints: true,
    isNilOrRepaymentReturn,
    atThresholdBefore: P === T,
    atThresholdAfter: nextPoints === T,
    pointsRemainingBeforeThreshold: T - nextPoints,
    reviewReasons: [],
    messages: notes,
    summary,
    requiresHmrcRecordReview: true,
    latePaymentScopeNote:
      'Late-payment penalties and late-payment interest are separate HMRC rules and are NOT calculated by this tool.',
    restorationGuide,
    regime: REGIME_METADATA,
  };
}
