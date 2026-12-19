import { calculateConversion, SCHEDULES } from './model.mjs';

const byId = (id) => document.getElementById(id);
const form = byId('calculator');
const inputs = [...form.querySelectorAll('input')];
const coverage = [byId('partBCount'), byId('partDCount')];
const results = byId('results');
const error = byId('input-error');
const copySummaryBtn = byId('copy-summary-btn');
const copyLinkBtn = byId('copy-link-btn');
const copyStatus = byId('copy-status');

const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 });
const money = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 2 });

const STATUS_LABELS = {
  single: 'Single',
  joint: 'Married filing jointly',
  head: 'Head of household',
};

const QUERY_SELECT_OPTIONS = {
  year: ['2026', '2027'],
  status: ['single', 'joint', 'head'],
  targetRate: ['12', '22', '24'],
  partBCount: ['0', '1', '2'],
  partDCount: ['0', '1', '2'],
};

const QUERY_NUMBER_BOUNDS = {
  agi: { min: -100_000_000, max: 100_000_000, integer: true },
  proposed: { min: 0, max: 200_000_000, integer: true },
  taxExemptInterest: { min: 0, max: 100_000_000, integer: true },
  seniorAddbacks: { min: 0, max: 100_000_000, integer: true },
  age: { min: 0, max: 120, integer: false },
  spouseAge: { min: 0, max: 120, integer: false },
};

let lastContext = null;
let statusTimer = null;

function hydrateFromQuery() {
  const params = new URLSearchParams(window.location.search);
  for (const [key, allowed] of Object.entries(QUERY_SELECT_OPTIONS)) {
    const raw = params.get(key);
    if (raw !== null && allowed.includes(raw)) {
      const el = byId(key);
      if (el) el.value = raw;
    }
  }
  for (const [key, bounds] of Object.entries(QUERY_NUMBER_BOUNDS)) {
    const raw = params.get(key);
    if (raw === null || raw.trim() === '') continue;
    const num = Number(raw);
    if (!Number.isFinite(num)) continue;
    if (bounds.integer && !Number.isInteger(num)) continue;
    if (num < bounds.min || num > bounds.max) continue;
    const el = byId(key);
    if (el) el.value = String(num);
  }
}

function showScenario(prefix, scenario) {
  for (const key of ['conversion', 'magi']) byId(prefix + '-' + key).textContent = dollars.format(scenario[key]);
  for (const key of ['taxableIncome', 'seniorDeduction', 'addedTax', 'addedIrmaa', 'totalCost']) {
    byId(prefix + '-' + key).textContent = money.format(scenario[key]);
  }
  byId(prefix + '-tier').textContent = String(scenario.tier);
  byId(prefix + '-allInRate').textContent = scenario.allInRate === null ? '—' : percent.format(scenario.allInRate);
}

function syncYearLabels(year, schedule) {
  const { medicareYear, cmsBenchmarkYear } = schedule;
  byId('inputs').textContent = `Your ${year} conversion`;
  byId('label-agi').textContent = `${year} AGI before conversion ($)`;
  byId('label-age').textContent = `Converter's age at end of ${year}`;
  byId('label-spouseAge').textContent = `Spouse's age at end of ${year}`;
  byId('label-partBCount').textContent = `Expected Part B enrollees in ${medicareYear}`;
  byId('label-partDCount').textContent = `Expected Part D enrollees in ${medicareYear}`;
  byId('row-addedTax').textContent = `Added federal tax in ${year}`;
  byId('row-addedIrmaa').textContent = `Added annual IRMAA (${medicareYear} estimate)`;
  byId('results-note').textContent =
    `The IRMAA-safe amount fills your selected bracket as far as the household can go without a higher modeled surcharge. Added costs are measured against a $0 conversion. The all-in rate divides those costs by the taxable conversion. IRMAA assumes 12 months of coverage in ${medicareYear}, valued at the official ${cmsBenchmarkYear} CMS benchmark.`;
}

function formatRate(rate) {
  return rate === null ? '—' : percent.format(rate);
}

function buildSummaryText({ payload, result }) {
  const { year, cmsBenchmarkYear, medicareYear, unlockYear, baseline, proposed, optimized, room, cliffCeiling, irmaaHeadroom, nextCliffCost } = result;
  const roomLine = room.map(({ rate, conversionRoom }) => `${rate}%: ${dollars.format(conversionRoom)}`).join(' | ');
  const irmaaLine = irmaaHeadroom === null
    ? `Starting Medicare MAGI: ${dollars.format(baseline.magi)} (Tier 5 — top tier under ${cmsBenchmarkYear} CMS benchmark)`
    : `Starting Medicare MAGI: ${dollars.format(baseline.magi)} (Tier ${baseline.tier}) | IRMAA headroom: ${dollars.format(irmaaHeadroom)} (to ${dollars.format(cliffCeiling)}; +$1 cliff cost: ${money.format(nextCliffCost)})`;

  return [
    `${year} Roth Conversion & Medicare IRMAA Summary (${cmsBenchmarkYear} CMS benchmark -> ${medicareYear} premiums)`,
    `Filing status: ${STATUS_LABELS[payload.status]} | Target bracket: ${payload.targetRate}% | Standard deduction: ${dollars.format(result.standardDeduction)}`,
    irmaaLine,
    `Proposed (${dollars.format(proposed.conversion)}): MAGI ${dollars.format(proposed.magi)} (Tier ${proposed.tier}) | Senior ded ${money.format(proposed.seniorDeduction)} | Tax ${money.format(proposed.addedTax)} | IRMAA ${money.format(proposed.addedIrmaa)} | Total ${money.format(proposed.totalCost)} (${formatRate(proposed.allInRate)})`,
    `IRMAA-safe (${dollars.format(optimized.conversion)}): MAGI ${dollars.format(optimized.magi)} (Tier ${optimized.tier}) | Senior ded ${money.format(optimized.seniorDeduction)} | Tax ${money.format(optimized.addedTax)} | IRMAA ${money.format(optimized.addedIrmaa)} | Total ${money.format(optimized.totalCost)} (${formatRate(optimized.allInRate)})`,
    `Federal bracket conversion room: ${roomLine}`,
    `Five-year conversion clock clears: January 1, ${unlockYear}`,
    `Calculator: https://emfls.github.io/util/us-roth-conversion-ladder-irmaa-bracket-filler-calculator-2026/`,
  ].join('\n');
}

function buildShareUrl(payload) {
  const url = new URL(window.location.href);
  url.hash = '';
  url.search = '';
  const orderedKeys = [
    'year', 'status', 'targetRate', 'agi', 'proposed',
    'taxExemptInterest', 'seniorAddbacks', 'age', 'spouseAge', 'partBCount', 'partDCount',
  ];
  for (const key of orderedKeys) {
    if (key === 'spouseAge' && payload.status !== 'joint') continue;
    url.searchParams.set(key, String(payload[key]));
  }
  return url.toString();
}

async function copyText(text) {
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Fall back to execCommand in insecure or restricted contexts.
    }
  }
  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', '');
  area.style.position = 'fixed';
  area.style.opacity = '0';
  document.body.appendChild(area);
  area.select();
  let ok = false;
  try {
    ok = document.execCommand('copy');
  } catch {
    ok = false;
  }
  area.remove();
  return ok;
}

function setCopyStatus(message) {
  if (!copyStatus) return;
  copyStatus.textContent = message;
  if (statusTimer) clearTimeout(statusTimer);
  statusTimer = setTimeout(() => {
    copyStatus.textContent = '';
    statusTimer = null;
  }, 2500);
}

function render() {
  const year = Number(byId('year').value);
  const schedule = SCHEDULES[year] ?? SCHEDULES[2026];
  syncYearLabels(year, schedule);

  const status = byId('status').value;
  const joint = status === 'joint';
  byId('spouse-field').hidden = !joint;
  byId('spouseAge').disabled = !joint;
  for (const select of coverage) {
    select.options[2].hidden = !joint;
    select.options[2].disabled = !joint;
    if (!joint && select.value === '2') select.value = '1';
  }

  let valid = true;
  for (const input of inputs) {
    const invalid = !input.disabled && !input.validity.valid;
    input.setAttribute('aria-invalid', String(invalid));
    valid = valid && !invalid;
  }
  error.hidden = valid;
  results.hidden = !valid;
  if (!valid) {
    lastContext = null;
    return;
  }

  const payload = {
    year,
    status,
    ...Object.fromEntries(inputs.map((input) => [input.id, input.valueAsNumber])),
    partBCount: Number(coverage[0].value),
    partDCount: Number(coverage[1].value),
    targetRate: Number(byId('targetRate').value),
  };

  const result = calculateConversion(payload);
  lastContext = { payload, result };
  const { baseline, cliffCeiling, irmaaHeadroom, nextCliffCost, proposed, optimized, cmsBenchmarkYear, medicareYear } = result;

  showScenario('proposed', proposed);
  showScenario('optimized', optimized);

  byId('cliff-summary').textContent = irmaaHeadroom === null
    ? `Starting Medicare MAGI is ${dollars.format(baseline.magi)} (tier 5). There is no higher tier under the official ${cmsBenchmarkYear} CMS benchmark.`
    : `Starting Medicare MAGI is ${dollars.format(baseline.magi)} (tier ${baseline.tier}). IRMAA headroom before the next tier is ${dollars.format(irmaaHeadroom)}, up to ${dollars.format(cliffCeiling)} in MAGI (${cmsBenchmarkYear} CMS benchmark).`;
  const warning = byId('cliff-warning');
  warning.hidden = !nextCliffCost;
  if (nextCliffCost) {
    const crossing = `A conversion of ${dollars.format(irmaaHeadroom + 1)} reaches the next tier and adds ${money.format(nextCliffCost)} for one full ${medicareYear} premium year at your enrollment counts.`;
    warning.textContent = proposed.addedIrmaa > 0
      ? `Your proposal adds ${money.format(proposed.addedIrmaa)} in annual IRMAA. ${crossing}`
      : crossing;
  }

  byId('baseline').textContent = `Before conversion, ${year} federal taxable income is ${money.format(baseline.taxableIncome)} after a ${dollars.format(result.standardDeduction)} standard deduction and a ${money.format(baseline.seniorDeduction)} OBBBA enhanced senior deduction.`;
  for (const { rate, taxableRoom, conversionRoom } of result.room) {
    byId('taxable-' + rate).textContent = money.format(taxableRoom);
    byId('conversion-' + rate).textContent = dollars.format(conversionRoom);
  }

  const ladder = byId('ladder-warning');
  ladder.hidden = !result.earlyWithdrawalWarning;
  ladder.textContent = `Roth conversion ladder: the five-tax-year conversion period ends January 1, ${result.unlockYear}. If you withdraw taxable converted principal earlier and are still under 59½, a 10% additional tax may apply unless you qualify for an exception. Earnings have separate rules.`;
}

if (copySummaryBtn) {
  copySummaryBtn.addEventListener('click', async () => {
    if (!lastContext) return;
    const ok = await copyText(buildSummaryText(lastContext));
    setCopyStatus(ok ? 'Copied!' : 'Copy unavailable. Select text to copy.');
  });
}

if (copyLinkBtn) {
  copyLinkBtn.addEventListener('click', async () => {
    if (!lastContext) return;
    const ok = await copyText(buildShareUrl(lastContext.payload));
    setCopyStatus(ok ? 'Share link copied!' : 'Copy unavailable. Copy URL from address bar.');
  });
}

form.addEventListener('input', render);
form.addEventListener('change', render);
form.addEventListener('submit', (event) => event.preventDefault());

hydrateFromQuery();
render();
