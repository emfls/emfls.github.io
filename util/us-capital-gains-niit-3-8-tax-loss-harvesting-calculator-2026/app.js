import { calculate, parametersByYear } from './model.mjs';

const form = document.querySelector('#tax-form');
const amounts = Array.from(form.querySelectorAll('input[type="number"]'));
const yearSelect = form.elements.namedItem('year');
const statusSelect = form.elements.namedItem('status');
const deductionField = form.elements.namedItem('deduction');
const advancedDetails = form.querySelector('details.advanced');
const activeYearEl = document.querySelector('#active-year');
const estimates = document.querySelector('#estimates');
const error = document.querySelector('#error');
const metrics = estimates.querySelectorAll('dd[id]');
const copySummaryBtn = document.querySelector('#copy-summary-btn');
const copyLinkBtn = document.querySelector('#copy-link-btn');
const copyStatus = document.querySelector('#copy-status');
const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const wholeDollars = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 0,
});

const STATUS_LABELS = Object.freeze({
  single: 'Single',
  mfj: 'Married filing jointly',
  hoh: 'Head of household',
  mfs: 'Married filing separately',
});

let lastResult = null;
let lastInputs = null;
let copyTimer = null;

function showError(message) {
  error.textContent = message;
  error.hidden = false;
  estimates.hidden = true;
  lastResult = null;
}

function setCopyStatus(message) {
  if (!copyStatus) return;
  copyStatus.textContent = message;
  if (copyTimer) clearTimeout(copyTimer);
  if (message) {
    copyTimer = setTimeout(() => {
      copyStatus.textContent = '';
    }, 2500);
  }
}

async function copyText(text) {
  if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fall through to execCommand fallback for non-secure contexts.
    }
  }
  const helper = document.createElement('textarea');
  helper.value = text;
  helper.setAttribute('readonly', '');
  helper.style.position = 'fixed';
  helper.style.top = '-9999px';
  helper.style.left = '-9999px';
  document.body.appendChild(helper);
  helper.focus();
  helper.select();
  let ok = false;
  try {
    ok = document.execCommand('copy');
  } catch {
    ok = false;
  } finally {
    helper.remove();
  }
  return ok;
}

function hydrateFromQuery() {
  if (!window.location.search) return;
  const params = new URLSearchParams(window.location.search);

  const qYear = params.get('year');
  if (qYear && Object.hasOwn(parametersByYear, Number(qYear))) {
    yearSelect.value = String(Number(qYear));
  }

  const qStatus = params.get('status');
  if (qStatus && Object.hasOwn(STATUS_LABELS, qStatus)) {
    statusSelect.value = qStatus;
  }

  for (const field of amounts) {
    if (!params.has(field.name)) continue;
    const raw = (params.get(field.name) ?? '').trim();
    if (field.name === 'deduction' && raw === '') {
      field.value = '';
      continue;
    }
    if (raw === '') continue;
    const num = Number(raw);
    const min = field.min !== '' ? Number(field.min) : -Infinity;
    const max = field.max !== '' ? Number(field.max) : Infinity;
    if (Number.isFinite(num) && num >= min && num <= max) {
      field.value = String(num);
      if (advancedDetails && (field.name === 'deduction' || (field.name === 'magiAdjustment' && num !== 0))) {
        advancedDetails.open = true;
      }
    }
  }
}

function buildSummary(inputs, result) {
  const label = STATUS_LABELS[inputs.status] ?? inputs.status;
  return [
    `Capital Gains, NIIT & Tax-Loss Harvesting Estimate (${result.year} · ${label})`,
    `Remaining 0% LTCG headroom: ${dollars.format(result.zeroHeadroom)}`,
    `Additional gain with no modeled federal tax increase: ${dollars.format(result.zeroTaxHarvest)}`,
    `Estimated regular federal income tax + NIIT: ${dollars.format(result.totalTax)}`,
    `3.8% NIIT: ${dollars.format(result.niit)}`,
    `Taxable income: ${dollars.format(result.taxableIncome)} (Deduction: ${dollars.format(result.deduction)})`,
    `Schedule D combined net: ${dollars.format(result.combinedNet)} | Loss deduction: ${dollars.format(result.lossDeduction)} | Carryover: ${dollars.format(result.carryTotal)}`,
  ].join('\n');
}

function buildShareUrl() {
  const url = new URL(window.location.href);
  url.search = '';
  url.searchParams.set('year', yearSelect.value);
  url.searchParams.set('status', statusSelect.value);
  for (const field of amounts) {
    if (field.value !== '') {
      url.searchParams.set(field.name, field.value);
    }
  }
  return url.toString();
}

function syncYearContext() {
  const selectedYear = Number(yearSelect.value);
  if (activeYearEl) {
    activeYearEl.textContent = String(selectedYear);
  }
  const yearRules = parametersByYear[selectedYear]?.[statusSelect.value];
  if (deductionField && yearRules) {
    deductionField.placeholder = `${selectedYear} basic standard: ${wholeDollars.format(yearRules.standard)}`;
  }
}

function update() {
  syncYearContext();
  const invalid = amounts.find((field) => !field.validity.valid);
  if (invalid) {
    showError(`${invalid.labels[0].textContent}: ${invalid.validationMessage}`);
    return;
  }

  const inputs = {
    year: Number(yearSelect.value),
    status: statusSelect.value,
  };
  for (const field of amounts) {
    if (field.value !== '') inputs[field.name] = field.valueAsNumber;
  }
  let result;
  try {
    result = calculate(inputs);
  } catch (exception) {
    if (!(exception instanceof RangeError)) throw exception;
    showError(exception.message);
    return;
  }

  lastInputs = inputs;
  lastResult = result;
  error.hidden = true;
  for (const metric of metrics) {
    metric.textContent = dollars.format(result[metric.dataset.metric ?? metric.id]);
  }
  estimates.hidden = false;
}

if (copySummaryBtn) {
  copySummaryBtn.addEventListener('click', async () => {
    if (!lastResult || !lastInputs) return;
    const copied = await copyText(buildSummary(lastInputs, lastResult));
    setCopyStatus(copied ? 'Copied!' : 'Copy unavailable in this browser.');
  });
}

if (copyLinkBtn) {
  copyLinkBtn.addEventListener('click', async () => {
    if (!lastResult || !lastInputs) return;
    const copied = await copyText(buildShareUrl());
    setCopyStatus(copied ? 'Share link copied!' : 'Copy unavailable in this browser.');
  });
}

form.addEventListener('input', update);
form.addEventListener('change', update);
form.addEventListener('submit', (event) => event.preventDefault());

hydrateFromQuery();
update();
