/**
 * Tool 512: Canada Construction Holdback (10%) & Cash-Flow Release Calculator
 * Ontario Construction Act (R.S.O. 1990, c. C.30, ss. 22, 26, 31, 87.4; O. Reg. 266/25, eff. Jan 1, 2026)
 * & British Columbia Builders Lien Act (S.B.C. 1997, c. 45, ss. 4, 5, 8, 20)
 *
 * Notice: Statutory payment windows in Ontario depend on actual Form 6 publication dates and owner receipt
 * records and are suppressed (`REVIEW`) whenever required events are missing or an impediment applies.
 * This calculator does not determine lien expiry or claim-bar deadlines.
 */

const DAY_MS = 86_400_000;
const ONTARIO_REFORM_EFFECTIVE = '2026-01-01';

/** Parse strict YYYY-MM-DD civil date in UTC; return Date or null if invalid. */
export function parseIsoDateUTC(iso) {
  if (typeof iso !== 'string') return null;
  const trimmed = iso.trim();
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(trimmed);
  if (!m) return null;
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  const ms = Date.UTC(y, mo - 1, d);
  const dt = new Date(ms);
  if (
    Number.isNaN(ms) ||
    dt.getUTCFullYear() !== y ||
    dt.getUTCMonth() !== mo - 1 ||
    dt.getUTCDate() !== d
  ) {
    return null;
  }
  return dt;
}

/** Format a UTC Date back into strict YYYY-MM-DD civil date. */
export function formatIsoDateUTC(utcDate) {
  return utcDate.toISOString().slice(0, 10);
}

/** Add civil days in UTC without local timezone or DST drift. */
export function addDaysUTC(iso, days) {
  const dt = parseIsoDateUTC(iso);
  if (!dt) return null;
  return formatIsoDateUTC(new Date(dt.getTime() + days * DAY_MS));
}

/** Add civil calendar years in UTC, clamping Feb 29 on non-leap target years. */
export function addYearsUTC(iso, years) {
  const dt = parseIsoDateUTC(iso);
  if (!dt) return null;
  const targetYear = dt.getUTCFullYear() + years;
  const month = dt.getUTCMonth();
  const day = dt.getUTCDate();
  const candidate = new Date(Date.UTC(targetYear, month, day));
  if (candidate.getUTCMonth() !== month) {
    return formatIsoDateUTC(new Date(Date.UTC(targetYear, month + 1, 0)));
  }
  return formatIsoDateUTC(candidate);
}

/** Return true if YYYY-MM-DD falls on Saturday (6) or Sunday (0) in UTC. */
export function isWeekendUTC(iso) {
  const dt = parseIsoDateUTC(iso);
  if (!dt) return false;
  const dow = dt.getUTCDay();
  return dow === 0 || dow === 6;
}

function resolveFirstEligibleAnniversary(startIso, transitionStatus) {
  if (!parseIsoDateUTC(startIso)) {
    return { firstEligibleAnniversary: null, transitionReviewRequired: true, reason: 'Invalid contract start date.' };
  }
  if (transitionStatus === 'unclear') {
    return {
      firstEligibleAnniversary: null,
      transitionReviewRequired: true,
      reason: 'Transitional status or prescribed exception requires legal confirmation under s. 87.4 / O. Reg. 266/25.'
    };
  }
  if (startIso >= ONTARIO_REFORM_EFFECTIVE) {
    return {
      firstEligibleAnniversary: addYearsUTC(startIso, 1),
      transitionReviewRequired: false,
      reason: ''
    };
  }
  if (transitionStatus === 'pre2026_general') {
    // Under s. 87.4(4), for general pre-2026 contracts, mandatory annual release starts on
    // the second contract anniversary occurring on or after January 1, 2026.
    let k = 1;
    let firstOnOrAfter = addYearsUTC(startIso, k);
    while (firstOnOrAfter && firstOnOrAfter < ONTARIO_REFORM_EFFECTIVE && k < 50) {
      k += 1;
      firstOnOrAfter = addYearsUTC(startIso, k);
    }
    const secondPostTransition = firstOnOrAfter ? addYearsUTC(firstOnOrAfter, 1) : null;
    return {
      firstEligibleAnniversary: secondPostTransition,
      transitionReviewRequired: false,
      reason: ''
    };
  }
  return {
    firstEligibleAnniversary: null,
    transitionReviewRequired: true,
    reason: 'Pre-2026 contracts require confirmation of s. 87.4 / O. Reg. 266/25 general transition status before calculating statutory dates.'
  };
}

/**
 * Model Canadian 10% statutory construction holdback cash flow and Ontario/BC calendars.
 */
export function calculateConstructionHoldback(params = {}) {
  const {
    province = 'ON',
    totalContractValue = 2500000,
    projectDurationYears = 3,
    lineOfCreditInterestRate = 7.5,
    startDate = '2026-01-15',
    form6PublicationDate = '',
    actualOwnerReceiptDate = '',
    blockingLienOrSetoff = false,
    transitionStatus = 'auto'
  } = params;

  const contractVal = Math.max(0, parseFloat(totalContractValue) || 0);
  const years = Math.max(1, Math.min(20, parseInt(projectDurationYears, 10) || 1));
  const locRate = Math.max(0, parseFloat(lineOfCreditInterestRate) || 0) / 100;
  const holdbackRate = 0.10;
  const totalHoldback = contractVal * holdbackRate;
  const annualContractProgress = contractVal / years;
  const annualHoldbackAccrued = annualContractProgress * holdbackRate;

  const isBlocking = blockingLienOrSetoff === true || blockingLienOrSetoff === 'true' || blockingLienOrSetoff === 'yes';
  const validStart = parseIsoDateUTC(startDate) ? startDate.trim() : null;
  const validForm6 = parseIsoDateUTC(form6PublicationDate) ? form6PublicationDate.trim() : '';
  const validReceipt = parseIsoDateUTC(actualOwnerReceiptDate) ? actualOwnerReceiptDate.trim() : '';

  const {
    firstEligibleAnniversary,
    transitionReviewRequired,
    reason: transitionReason
  } = validStart
    ? resolveFirstEligibleAnniversary(validStart, transitionStatus)
    : { firstEligibleAnniversary: null, transitionReviewRequired: true, reason: 'Contract start date is required.' };

  const reviewReasons = [];
  if (isBlocking) {
    reviewReasons.push('Blocking lien, notice of non-payment, or set-off reported — s. 26(7) applies separately once the impediment ceases.');
  }
  if (transitionReviewRequired && transitionReason) {
    reviewReasons.push(transitionReason);
  }
  if (!isBlocking && !transitionReviewRequired && !validForm6) {
    reviewReasons.push('Actual Form 6 publication date is required before establishing the statutory 60–74 day owner release window.');
  }

  let statutoryStatus = 'REVIEW';
  let releaseWindowStart = null;
  let releaseWindowEnd = null;
  let weekendReviewRequired = false;
  let weekendReviewNote = '';

  if (!isBlocking && !transitionReviewRequired && validForm6) {
    statutoryStatus = 'OK';
    releaseWindowStart = addDaysUTC(validForm6, 60);
    releaseWindowEnd = addDaysUTC(validForm6, 74);
    weekendReviewRequired = isWeekendUTC(releaseWindowStart) || isWeekendUTC(releaseWindowEnd);
    if (weekendReviewRequired) {
      weekendReviewNote = 'Window boundary falls on a weekend — review holiday and business-day adjustment rules under applicable law.';
    }
  }

  let subcontractorStatus = 'PENDING_RECEIPT';
  let subcontractorFlowDownDeadline = null;
  let subcontractorWeekendReview = false;

  if (isBlocking) {
    subcontractorStatus = 'REVIEW';
  } else if (validReceipt) {
    subcontractorFlowDownDeadline = addDaysUTC(validReceipt, 14);
    subcontractorWeekendReview = isWeekendUTC(subcontractorFlowDownDeadline);
    subcontractorStatus = 'OK';
  }

  const ontarioSchedule = [];
  let ontarioCumulativeInterestSaved = 0;

  for (let yr = 1; yr <= years; yr++) {
    const yearsAccelerated = years - yr;
    const interestSaved = annualHoldbackAccrued * locRate * yearsAccelerated;
    ontarioCumulativeInterestSaved += interestSaved;

    const anniversaryDate = firstEligibleAnniversary ? addYearsUTC(firstEligibleAnniversary, yr - 1) : null;
    const form6NoticeDeadline = anniversaryDate ? addDaysUTC(anniversaryDate, 14) : null;
    const isRowOne = yr === 1;

    ontarioSchedule.push({
      year: yr,
      annualBilling: Math.round(annualContractProgress),
      holdbackRetained: Math.round(annualHoldbackAccrued),
      anniversaryDate,
      form6NoticeDeadline,
      releaseStatus: isRowOne ? statutoryStatus : 'REVIEW',
      form6PublicationDate: isRowOne && validForm6 ? validForm6 : null,
      releaseWindowStart: isRowOne ? releaseWindowStart : null,
      releaseWindowEnd: isRowOne ? releaseWindowEnd : null,
      weekendReviewRequired: isRowOne ? weekendReviewRequired : false,
      subcontractorFlowDownDeadline: isRowOne ? subcontractorFlowDownDeadline : null,
      yearsAccelerated,
      interestSaved: Math.round(interestSaved),
      illustrativeFinancingOnly: true
    });
  }

  let traditionalTotalInterestCost = 0;
  for (let yr = 1; yr <= years; yr++) {
    const yearsHeld = years - yr + 0.5;
    traditionalTotalInterestCost += annualHoldbackAccrued * locRate * yearsHeld;
  }

  const bcCompletionDate = validStart ? addYearsUTC(validStart, years) : null;
  const bcLienDeadline = bcCompletionDate ? addDaysUTC(bcCompletionDate, 45) : null;
  const bcHoldbackReleaseDate = bcCompletionDate ? addDaysUTC(bcCompletionDate, 55) : null;
  const bcMandatoryJointAccount = contractVal > 100000;

  return {
    province,
    totalContractValue: Math.round(contractVal),
    projectDurationYears: years,
    lineOfCreditInterestRate: Math.round(locRate * 10000) / 100,
    statutoryHoldbackRate: 10,
    totalHoldback: Math.round(totalHoldback),
    annualHoldbackAccrued: Math.round(annualHoldbackAccrued),
    traditionalTotalInterestCost: Math.round(traditionalTotalInterestCost),
    illustrativeFinancingModel: true,
    ontarioAnnualReform: {
      status: statutoryStatus,
      statutoryStatus,
      reviewReasons,
      firstEligibleAnniversary,
      form6PublicationDate: validForm6 || null,
      releaseWindowStart,
      releaseWindowEnd,
      weekendReviewRequired,
      weekendReviewNote,
      actualOwnerReceiptDate: validReceipt || null,
      subcontractorStatus,
      subcontractorFlowDownDeadline,
      subcontractorWeekendReview,
      blockingLienOrSetoff: isBlocking,
      transitionStatus,
      notLienExpiryToolNotice:
        'Statutory release dates require an actual Form 6 publication date (days 60–74 inclusive) and absence of blocking liens or s. 26(7) impediments. This tool does not determine lien expiry or claim-bar deadlines.',
      illustrativeFinancingModel: true,
      totalInterestSaved: Math.round(ontarioCumulativeInterestSaved),
      netCarryingCostWithAnnualRelease: Math.round(Math.max(0, traditionalTotalInterestCost - ontarioCumulativeInterestSaved)),
      schedule: ontarioSchedule
    },
    bcBuildersLien: {
      substantialCompletionDate: bcCompletionDate,
      lienFiling45DayDeadline: bcLienDeadline,
      holdbackRelease55DayDate: bcHoldbackReleaseDate,
      mandatoryJointAccountRequired: bcMandatoryJointAccount,
      statutoryReference: 'BC Builders Lien Act s. 4 & s. 5 (Joint Trust Account required for private projects >$100,000)'
    }
  };
}
