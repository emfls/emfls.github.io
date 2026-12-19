import { calculateCatchUp, LIMITS_BY_YEAR, PAY_PERIODS } from './model.mjs';

const form = document.getElementById('catch-up-form');
const yearSelect = form.elements.year;
const ageInput = form.elements.age;
const employmentSelect = form.elements.employment;
const wagesInput = form.elements.wages;
const baseInput = form.elements.base;
const catchUpInput = form.elements.catchUp;
const results = document.getElementById('results');
const error = document.getElementById('error');
const copySummaryBtn = document.getElementById('copy-summary-btn');
const copyLinkBtn = document.getElementById('copy-link-btn');
const copyStatus = document.getElementById('copy-status');

const currency = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const wholeCurrency = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
});
const money = (amount) => currency.format(Math.abs(amount) < 0.005 ? 0 : amount);
const moneyWhole = (amount) => wholeCurrency.format(amount);

const ALLOWED_QUERY_KEYS = [
  'year',
  'age',
  'employment',
  'wages',
  'payPeriods',
  'base',
  'catchUp',
  'currentRate',
  'retirementRate',
  'years',
  'annualReturn',
  'gainsRate',
];

let previousYear = Number(yearSelect.value) || 2026;
let lastEstimate = null;
let copyStatusTimer = null;

function show(id, value) {
  const el = document.getElementById(id);
  if (el) el.textContent = value;
}

function getAgeCatchUpCap(age, limits) {
  if (!Number.isFinite(age) || age < 50) return 0;
  return age >= 60 && age <= 63 ? limits.superCatchUp : limits.standardCatchUp;
}

function syncYearCopy(taxYear) {
  const limits = LIMITS_BY_YEAR[taxYear] || LIMITS_BY_YEAR[2026];
  show('estimate-title', `Estimate your ${taxYear} catch-up`);
  show('age-label', `Age on December 31, ${taxYear}`);
  show('employment-label', `${limits.priorYear} wage situation`);
  show('emp-same', `${limits.priorYear} wages with this employer`);
  show('emp-new', `New employer, zero ${limits.priorYear} wages there`);
  show('wages-label', `${limits.priorYear} employer W-2 Box 3 wages ($)`);
  show(
    'wages-note',
    `Use ${limits.priorYear} Social Security wages from the employer sponsoring your ${taxYear} plan (over ${moneyWhole(limits.rothWageThreshold)} triggers Roth catch-up). The other wage options use $0.`
  );
  show('verdict-dt', `${taxYear} catch-up verdict`);
  show('employee-max-dt', `${taxYear} maximum employee contribution`);
  show('tax-diff-dt', `${taxYear} income tax increase if Roth`);
}

function handleYearChange() {
  const newYear = Number(yearSelect.value);
  const oldLimits = LIMITS_BY_YEAR[previousYear];
  const newLimits = LIMITS_BY_YEAR[newYear];
  if (oldLimits && newLimits && newYear !== previousYear) {
    if (baseInput.valueAsNumber === oldLimits.baseDeferral) {
      baseInput.value = String(newLimits.baseDeferral);
    }
    const age = ageInput.valueAsNumber;
    const oldCap = getAgeCatchUpCap(age, oldLimits);
    const newCap = getAgeCatchUpCap(age, newLimits);
    if (
      catchUpInput.valueAsNumber === oldCap ||
      catchUpInput.valueAsNumber === oldLimits.superCatchUp ||
      catchUpInput.valueAsNumber === oldLimits.standardCatchUp
    ) {
      if (catchUpInput.valueAsNumber === oldCap) {
        catchUpInput.value = String(newCap);
      } else if (catchUpInput.valueAsNumber === oldLimits.superCatchUp) {
        catchUpInput.value = String(newLimits.superCatchUp);
      } else if (catchUpInput.valueAsNumber === oldLimits.standardCatchUp) {
        catchUpInput.value = String(newLimits.standardCatchUp);
      }
    }
    previousYear = newYear;
  }
  syncYearCopy(newYear);
}

function hydrateFromQuery() {
  const params = new URLSearchParams(window.location.search);
  if (![...params.keys()].some((k) => ALLOWED_QUERY_KEYS.includes(k))) {
    syncYearCopy(previousYear);
    return;
  }

  const rawYear = params.get('year');
  if (rawYear && Object.prototype.hasOwnProperty.call(LIMITS_BY_YEAR, Number(rawYear))) {
    yearSelect.value = String(Number(rawYear));
    previousYear = Number(rawYear);
  }

  const rawEmployment = params.get('employment');
  if (rawEmployment && ['same', 'new', 'self'].includes(rawEmployment)) {
    employmentSelect.value = rawEmployment;
  }

  const rawPayPeriods = params.get('payPeriods');
  if (rawPayPeriods && PAY_PERIODS.includes(Number(rawPayPeriods))) {
    form.elements.payPeriods.value = String(Number(rawPayPeriods));
  }

  for (const field of form.querySelectorAll('input[type="number"]')) {
    const raw = params.get(field.name);
    if (raw === null || raw.trim() === '') continue;
    const num = Number(raw);
    const min = field.min !== '' ? Number(field.min) : -Infinity;
    const max = field.max !== '' ? Number(field.max) : Infinity;
    const whole = field.step === '1';
    if (Number.isFinite(num) && num >= min && num <= max && (!whole || Number.isInteger(num))) {
      field.value = String(num);
    }
  }

  syncYearCopy(Number(yearSelect.value) || 2026);
}

function setCopyStatus(message) {
  if (!copyStatus) return;
  copyStatus.textContent = message;
  if (copyStatusTimer) window.clearTimeout(copyStatusTimer);
  copyStatusTimer = window.setTimeout(() => {
    copyStatus.textContent = '';
  }, 2500);
}

async function copyText(text, successLabel) {
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      await navigator.clipboard.writeText(text);
      setCopyStatus(successLabel);
      return;
    }
  } catch {
    // Fall through to execCommand fallback.
  }

  try {
    const area = document.createElement('textarea');
    area.value = text;
    area.setAttribute('readonly', '');
    area.style.position = 'fixed';
    area.style.opacity = '0';
    area.style.pointerEvents = 'none';
    document.body.appendChild(area);
    area.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(area);
    setCopyStatus(ok ? successLabel : 'Copy failed — please copy manually.');
  } catch {
    setCopyStatus('Copy failed — please copy manually.');
  }
}

function buildSummaryText(estimate) {
  const lines = [
    `${estimate.year} 401(k) Roth Catch-Up Estimate (EMFLS)`,
    `Verdict: ${estimate.verdict} (${money(estimate.employerWages)} applicable ${estimate.priorYear} wages; threshold > ${moneyWhole(estimate.rothWageThreshold)})`,
    `Maximum employee contribution: ${money(estimate.maxEmployee)} (${money(estimate.baseDeferralLimit)} regular + ${money(estimate.catchUpLimit)} catch-up; ${money(estimate.maxWithEmployer)} §415(c) ceiling w/ catch-up)`,
    `Modeled contribution: ${money(estimate.appliedTotal)} (${money(estimate.appliedBase)} regular + ${money(estimate.appliedCatchUp)} catch-up)`,
    `${estimate.year} income tax increase if Roth: ${money(estimate.taxDifference)} (${money(estimate.paycheckChange)} net per paycheck)`,
    `Projected after-tax retirement value: Roth ${money(estimate.rothValue)} vs. Pre-tax + invested savings ${money(estimate.pretaxTotalValue)}`,
    `Higher projected value: ${estimate.winner}${estimate.wealthDifference !== 0 ? ` (+${money(Math.abs(estimate.wealthDifference))})` : ''}`,
  ];
  return lines.join('\n');
}

function buildShareUrl() {
  const params = new URLSearchParams();
  params.set('year', yearSelect.value);
  params.set('age', ageInput.value);
  params.set('employment', employmentSelect.value);
  if (employmentSelect.value === 'same') {
    params.set('wages', wagesInput.value);
  }
  params.set('payPeriods', form.elements.payPeriods.value);
  params.set('base', baseInput.value);
  params.set('catchUp', catchUpInput.value);
  params.set('currentRate', form.elements.currentRate.value);
  params.set('retirementRate', form.elements.retirementRate.value);
  params.set('years', form.elements.years.value);
  params.set('annualReturn', form.elements.annualReturn.value);
  params.set('gainsRate', form.elements.gainsRate.value);
  return `${window.location.origin}${window.location.pathname}?${params.toString()}`;
}

function update() {
  const employment = employmentSelect.value;
  wagesInput.disabled = employment !== 'same';

  if (!form.checkValidity()) {
    const field = form.querySelector(':invalid');
    const labelText = field?.labels?.[0]?.textContent || 'Input';
    error.textContent = `${labelText}. ${field.validationMessage}`;
    results.hidden = true;
    lastEstimate = null;
    return;
  }

  const inputs = Object.fromEntries(new FormData(form));
  for (const field of form.querySelectorAll('input[type="number"]:enabled')) {
    inputs[field.name] = field.valueAsNumber;
  }
  inputs.year = Number(inputs.year);
  inputs.payPeriods = Number(inputs.payPeriods);

  let estimate;
  try {
    estimate = calculateCatchUp(inputs);
  } catch (err) {
    error.textContent = err instanceof Error ? err.message : 'Check your inputs and try again.';
    results.hidden = true;
    lastEstimate = null;
    return;
  }

  lastEstimate = estimate;

  const verdictNote = estimate.catchUpLimit === 0
    ? 'Age-based catch-up starts at age 50 at year-end.'
    : `${money(estimate.employerWages)} in applicable ${estimate.priorYear} wages (threshold: over ${moneyWhole(estimate.rothWageThreshold)}). ${estimate.mandatoryRoth
      ? 'Any eligible catch-up must go to Roth.'
      : 'Tax treatment depends on the options your plan offers.'}`;
  show('verdict', estimate.verdict);
  show('verdict-note', verdictNote);
  show('employee-max', money(estimate.maxEmployee));
  show('limit-detail', `${money(estimate.catchUpLimit)} catch-up limit · ${money(estimate.maxWithEmployer)} 401(k) ceiling including employer contributions`);
  show('tax-difference', money(estimate.taxDifference));
  show('paycheck-change', money(estimate.paycheckChange));
  show('applied', `${money(estimate.appliedTotal)} modeled: ${money(estimate.appliedBase)} regular deferral + ${money(estimate.appliedCatchUp)} catch-up.`);
  const notes = [];
  if (estimate.reclassified) notes.push('The model fills the regular deferral limit first and recalculates the catch-up portion.');
  if (estimate.excess > 0) notes.push(`${money(estimate.excess)} above the employee limit was excluded.`);
  show('allocation-note', notes.join(' '));
  show('roth-value', money(estimate.rothValue));
  show('pretax-value', money(estimate.pretaxTotalValue));
  show('pretax-detail', `Includes ${money(estimate.netTaxSavingsValue)} from investing the tax savings.`);
  show('winner', estimate.winner);
  show('wealth-detail', estimate.wealthDifference === 0 ? '' : `${money(Math.abs(estimate.wealthDifference))} more at retirement in this scenario.`);
  show('comparison-note', estimate.mandatoryRoth
    ? 'The pre-tax catch-up case is hypothetical for this wage and age combination.'
    : 'Both estimates use the same catch-up dollars and a qualified Roth distribution.');
  error.textContent = '';
  results.hidden = false;
}

yearSelect.addEventListener('change', () => {
  handleYearChange();
  update();
});
form.addEventListener('input', (event) => {
  if (event.target === yearSelect) return;
  update();
});
form.addEventListener('submit', (event) => event.preventDefault());

if (copySummaryBtn) {
  copySummaryBtn.addEventListener('click', () => {
    if (!lastEstimate) return;
    copyText(buildSummaryText(lastEstimate), 'Copied!');
  });
}

if (copyLinkBtn) {
  copyLinkBtn.addEventListener('click', () => {
    copyText(buildShareUrl(), 'Share link copied!');
  });
}

hydrateFromQuery();
update();
