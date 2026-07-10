'use client';

import Link from 'next/link';
import { cloneElement, FormEvent, isValidElement, useEffect, useId, useMemo, useState } from 'react';

type Province =
  | 'Newfoundland and Labrador'
  | 'Prince Edward Island'
  | 'Nova Scotia'
  | 'New Brunswick'
  | 'Quebec'
  | 'Ontario'
  | 'Manitoba'
  | 'Saskatchewan'
  | 'Alberta'
  | 'British Columbia';

type ProvinceSelection = Province | '';

type ScoreResponse = {
  percentile_estimate: number;
  cooked_tier: string;
  roast_line: string;
  overall_score: number;
  confidence: string;
  metrics: Array<{
    label: string;
    score: number;
    status: string;
    summary: string;
    kind: 'percentile' | 'score';
    display_label: string;
  }>;
  highlights: {
    age_band: string;
    income_benchmark: number;
    income_percentile_age_band: string;
    income_percentile_geography: string;
    income_percentile_income_source: string;
    income_percentile_year: number;
    rent_benchmark: number;
    rent_benchmark_label: string;
    province_resilience_rate: number;
    rent_burden: number;
    liquid_months_of_rent: number;
    net_liquid_position: number;
  };
  notes: string[];
  benchmark_years: Record<string, number>;
};

type FormState = {
  age: string;
  province: ProvinceSelection;
  metro_area: string;
  annual_income: string;
  monthly_rent: string;
  savings: string;
  total_debt: string;
};

type TooltipField =
  | 'age'
  | 'province'
  | 'metro_area'
  | 'annual_income'
  | 'monthly_rent'
  | 'savings_and_investments'
  | 'total_debt';

const PROVINCES: Province[] = [
  'Newfoundland and Labrador',
  'Prince Edward Island',
  'Nova Scotia',
  'New Brunswick',
  'Quebec',
  'Ontario',
  'Manitoba',
  'Saskatchewan',
  'Alberta',
  'British Columbia',
];

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
const SHOW_SOURCE_DETAILS = process.env.NEXT_PUBLIC_SHOW_SOURCE_DETAILS !== 'false';

const currency = new Intl.NumberFormat('en-CA', {
  style: 'currency',
  currency: 'CAD',
  maximumFractionDigits: 0,
});

const FIELD_HELP: Record<TooltipField, string> = {
  age: 'Used in two ways: the income percentile uses tighter Census age bands like 20 to 24 or 25 to 29, while the benchmark chart still uses broader current Statistics Canada age bands.',
  province: 'Province is still the base comparison layer for income and resilience, and it also acts as the fallback for rent when no city or metro area is selected.',
  metro_area: 'Optional. If you choose a city or metro area, the calculator uses that 2025 CMHC rent benchmark. Otherwise it falls back to the province benchmark.',
  annual_income: 'Compared against 2024 median employment income from Statistics Canada. This is gross individual employment income, not take-home pay.',
  monthly_rent: 'Compared against a 2025 CMHC 1-bedroom median rent benchmark. If you choose a city or metro area, that benchmark is used; otherwise the calculator falls back to a province benchmark.',
  savings_and_investments:
    'Include cash savings and investment accounts here if that is how you think about your savings. The calculator still interprets this mainly as money you could realistically access, so home equity and locked-in assets are not a clean fit.',
  total_debt: 'Used as a drag on your financial position. The calculator does not yet separate student debt, consumer debt, or mortgages.',
};

const RESULT_HELP = {
  percentile: 'This estimates where your inputs land relative to the current benchmark model. It is a directional score, not a formal financial assessment.',
  tier: 'The tier is a simplified label built from the overall score. It is meant to be readable, not clinical.',
  confidence: 'Confidence reflects how well your inputs fit the available benchmark ranges and assumptions. It is not a statistical confidence interval.',
  metricPercentile: 'This is a real income percentile estimate interpolated from Statistics Canada Census Income Explorer cutpoints for the stated comparison group.',
  metricScore: 'This is a model score built from the benchmark inputs. It is useful for comparison inside the calculator, but it is not an official percentile.',
};

const METRIC_HELP: Record<string, string> = {
  Income: 'Shows where your employment income lands within the Census income distribution for your age band and province.',
  'Rent Pain': 'Shows how heavy your rent looks against your income, the 30% affordability threshold, and the rent benchmark used for your selected city or province fallback.',
  Cushion: 'Shows how much short-term breathing room you appear to have after comparing rent runway, debt, and what you have left after debt.',
};

export default function CookedCalculator() {
  const [form, setForm] = useState<FormState>({
    age: '',
    province: '',
    metro_area: '',
    annual_income: '',
    monthly_rent: '',
    savings: '',
    total_debt: '',
  });
  const [result, setResult] = useState<ScoreResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [metroOptions, setMetroOptions] = useState<Record<string, string[]>>({});

  const sortedMetrics = useMemo(() => {
    return result ? [...result.metrics].sort((a, b) => b.score - a.score) : [];
  }, [result]);

  const provinceMetroOptions = metroOptions[form.province] ?? [];
  const missingFields = getMissingFields(form);

  useEffect(() => {
    let isMounted = true;

    const loadRentLocations = async () => {
      try {
        const response = await fetch(`${API_URL}/api/score/rent-locations`);
        if (!response.ok) {
          return;
        }

        const payload = (await response.json()) as { locations_by_province?: Record<string, string[]> };
        if (isMounted) {
          setMetroOptions(payload.locations_by_province ?? {});
        }
      } catch (fetchError) {
        console.error(fetchError);
      }
    };

    loadRentLocations();

    return () => {
      isMounted = false;
    };
  }, []);

  useEffect(() => {
    setForm((current) => {
      if (!current.metro_area) {
        return current;
      }

      const nextOptions = metroOptions[current.province] ?? [];
      if (nextOptions.includes(current.metro_area)) {
        return current;
      }

      return { ...current, metro_area: '' };
    });
  }, [metroOptions, form.province]);

  const onSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);

    if (missingFields.length > 0) {
      setResult(null);
      setError(`Missing: ${missingFields.join(', ')}.`);
      return;
    }

    setIsSubmitting(true);

    try {
      const response = await fetch(`${API_URL}/api/score/calculate`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          age: Number(form.age),
          province: form.province,
          metro_area: form.metro_area || undefined,
          annual_income: Number(form.annual_income),
          monthly_rent: Number(form.monthly_rent),
          savings: Number(form.savings),
          total_debt: Number(form.total_debt),
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to calculate score');
      }

      setResult((await response.json()) as ScoreResponse);
    } catch (submitError) {
      console.error(submitError);
      setError('Could not calculate your result. Check that the backend is running, then try again.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="tool-grid">
      <section className="work-surface">
        <div className="section-heading">
          <p className="eyebrow">Calculator</p>
          <h2>Your details</h2>
          <p className="section-copy">Use rough numbers. Nothing is saved.</p>
        </div>

        <form className="input-grid" onSubmit={onSubmit}>
          <Field label="Age" help={FIELD_HELP.age}>
            <input className="input" type="number" min={20} max={40} placeholder="27" value={form.age} onChange={(event) => setForm({ ...form, age: event.target.value })} />
          </Field>

          <Field label="Province" help={FIELD_HELP.province}>
            <select className="input" value={form.province} onChange={(event) => setForm({ ...form, province: event.target.value as ProvinceSelection })}>
              <option value="">Select a province</option>
              {PROVINCES.map((province) => (
                <option key={province} value={province}>
                  {province}
                </option>
              ))}
            </select>
          </Field>

          <Field label="City or metro area" help={FIELD_HELP.metro_area}>
            <select className="input" value={form.metro_area} onChange={(event) => setForm({ ...form, metro_area: event.target.value })}>
              <option value="">Province-wide benchmark</option>
              {provinceMetroOptions.map((metroArea) => (
                <option key={metroArea} value={metroArea}>
                  {metroArea}
                </option>
              ))}
            </select>
          </Field>

          <Field label="Annual income" help={FIELD_HELP.annual_income}>
            <input className="input" type="number" min={0} step={1} placeholder="62000" value={form.annual_income} onChange={(event) => setForm({ ...form, annual_income: event.target.value })} />
          </Field>

          <Field label="Monthly rent" help={FIELD_HELP.monthly_rent}>
            <input className="input" type="number" min={0} step={1} placeholder="1850" value={form.monthly_rent} onChange={(event) => setForm({ ...form, monthly_rent: event.target.value })} />
          </Field>

          <Field label="Savings and investments" help={FIELD_HELP.savings_and_investments}>
            <input className="input" type="number" min={0} step={1} placeholder="8000" value={form.savings} onChange={(event) => setForm({ ...form, savings: event.target.value })} />
          </Field>

          <Field label="Total debt" help={FIELD_HELP.total_debt}>
            <input className="input" type="number" min={0} step={1} placeholder="9000" value={form.total_debt} onChange={(event) => setForm({ ...form, total_debt: event.target.value })} />
          </Field>

          <div className="form-actions">
            <button className="btn btn-primary" disabled={isSubmitting} type="submit">
              {isSubmitting ? 'Calculating...' : 'Calculate score'}
            </button>
            {error ? <p className="form-error">{error}</p> : null}
          </div>
        </form>
      </section>

      <section className="score-column">
        <div className="receipt">
          <div className="receipt-top">
            <div className="score-summary">
              <p className="eyebrow">Result</p>
              <p className="score-number">{result ? result.percentile_estimate : '--'}</p>
              <p className="score-caption">
                estimated percentile
                <InfoTip label="About estimated percentile">{RESULT_HELP.percentile}</InfoTip>
              </p>
            </div>
            <div className="tier-block">
              <span>{result ? result.cooked_tier : 'Ready'}</span>
              <small>{result ? `${result.confidence} confidence` : 'No score yet'}</small>
            </div>
          </div>

          <p className="roast-line">{result ? result.roast_line : 'Enter your details and calculate to see the result.'}</p>
        </div>

        <div className="breakdown">
          <div className="section-heading compact">
            <p className="eyebrow">Breakdown</p>
            <h2>Key factors</h2>
          </div>

          {result ? (
            <>
              <div className="metric-list">
                {result.metrics.map((metric) => (
                  <MetricRow key={metric.label} metric={metric} />
                ))}
              </div>

              <div className="signal-strip">
                <span>Strongest: {sortedMetrics[0]?.label}</span>
                <span>Needs work: {sortedMetrics[sortedMetrics.length - 1]?.label}</span>
              </div>

              {SHOW_SOURCE_DETAILS ? (
                <details className="source-details">
                  <summary>Benchmark details</summary>
                  <div className="source-grid">
                    <span>Age band</span>
                    <strong>{result.highlights.age_band}</strong>
                    <span>Income percentile source</span>
                    <strong>{result.highlights.income_percentile_income_source}</strong>
                    <span>Income geography</span>
                    <strong>{result.highlights.income_percentile_geography}</strong>
                    <span>Income percentile age band</span>
                    <strong>{result.highlights.income_percentile_age_band}</strong>
                    <span>Income data year</span>
                    <strong>{result.highlights.income_percentile_year}</strong>
                    <span>2024 chart median</span>
                    <strong>{currency.format(result.highlights.income_benchmark)}</strong>
                    <span>Rent benchmark area</span>
                    <strong>{result.highlights.rent_benchmark_label}</strong>
                    <span>Rent benchmark</span>
                    <strong>{currency.format(result.highlights.rent_benchmark)}</strong>
                    <span>Rent burden</span>
                    <strong>{Math.round(result.highlights.rent_burden * 100)}%</strong>
                    <span>Months of rent saved</span>
                    <strong>{result.highlights.liquid_months_of_rent}</strong>
                    <span>Net liquid</span>
                    <strong>{currency.format(result.highlights.net_liquid_position)}</strong>
                  </div>
                  <p className="source-note">
                    Scoring years: income percentile {result.benchmark_years.income}, rent {result.benchmark_years.rent}, resilience {result.benchmark_years.asset_resilience}. Chart median: 2024.
                  </p>
                </details>
              ) : null}
            </>
          ) : (
            <p className="empty-state">Run a calculation to see which inputs matter most.</p>
          )}
        </div>
      </section>

      <section className="calculator-context-panel">
        <div className="section-heading compact">
          <p className="eyebrow">Benchmarks</p>
          <h2>Want the full stats?</h2>
          <p className="section-copy">
            The score uses Census income percentile cutpoints, 2024 income medians, 2025 CMHC rent benchmarks, and 2023 asset resilience context.
          </p>
        </div>
        <Link href="/" className="btn btn-secondary">
          Open stats dashboard
        </Link>

        <footer className="sources-footer">
          <p>
            Sources: Statistics Canada 2021 Census income percentile cutpoints for employment income, Statistics Canada 2024 provincial median employment income for the chart, CMHC 2025 1-bedroom rent benchmarks, and Statistics Canada 2023 asset resilience.
          </p>
          <p>
            Uses city rent where available, otherwise a province benchmark, and does not yet include taxes, household size, childcare, transportation, or debt-type differences.
          </p>
        </footer>
      </section>
    </div>
  );
}

function Field({
  label,
  help,
  children,
}: {
  label: string;
  help: string;
  children: React.ReactNode;
}) {
  const inputId = useId();
  const control = isValidElement(children)
    ? cloneElement(children, { id: inputId })
    : children;

  return (
    <div className="field">
      <label className="field-label" htmlFor={inputId}>
        {label}
        <InfoTip label={`About ${label}`}>{help}</InfoTip>
      </label>
      {control}
    </div>
  );
}

function InfoTip({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <button
      type="button"
      className="metric-info"
      aria-label={label}
      onMouseDown={(event) => event.preventDefault()}
    >
      <span className="metric-info-glyph" aria-hidden="true">?</span>
      <span className="metric-tooltip metric-tooltip-wide" role="tooltip">
        {children}
      </span>
    </button>
  );
}

function MetricRow({ metric }: { metric: ScoreResponse['metrics'][number] }) {
  const statusClassName = ['metric-status', getStatusToneClass(metric.status)].join(' ');
  const isPercentile = metric.kind === 'percentile';
  const metricValue = isPercentile ? formatOrdinal(Math.round(metric.score)) : String(Math.round(metric.score));

  return (
    <div className="metric-row">
      <div>
        <div className="metric-title">
          <div className="metric-name">
            <strong>{metric.label}</strong>
            <button type="button" className="metric-info" aria-label={`About ${metric.label}`}>
              <span className="metric-info-glyph" aria-hidden="true">?</span>
              <span className="metric-tooltip metric-tooltip-wide" role="tooltip">
                {METRIC_HELP[metric.label] ?? 'This metric explains one part of the overall score.'}
              </span>
            </button>
          </div>
          <span className={statusClassName}>{metric.status}</span>
        </div>
        <p className="metric-summary">{metric.summary}</p>
      </div>
      <div className="metric-score-block">
        <span className="metric-score">{metricValue}</span>
      </div>
    </div>
  );
}

function getStatusToneClass(status: string) {
  const normalized = status.trim().toLowerCase();

  if (normalized === 'carrying') {
    return 'metric-status-positive';
  }

  if (normalized === 'stable' || normalized === 'holding on' || normalized === 'shaky') {
    return 'metric-status-warning';
  }

  if (normalized === 'getting cooked' || normalized === 'cooked') {
    return 'metric-status-danger';
  }

  return 'metric-status-neutral';
}

function getMissingFields(form: FormState) {
  const requiredFields: Array<{ key: keyof FormState; label: string }> = [
    { key: 'age', label: 'age' },
    { key: 'province', label: 'province' },
    { key: 'annual_income', label: 'annual income' },
    { key: 'monthly_rent', label: 'monthly rent' },
    { key: 'savings', label: 'savings and investments' },
    { key: 'total_debt', label: 'total debt' },
  ];

  return requiredFields
    .filter(({ key }) => !String(form[key]).trim())
    .map(({ label }) => label);
}

function formatOrdinal(value: number) {
  const remainder100 = value % 100;
  if (remainder100 >= 11 && remainder100 <= 13) {
    return `${value}th`;
  }

  switch (value % 10) {
    case 1:
      return `${value}st`;
    case 2:
      return `${value}nd`;
    case 3:
      return `${value}rd`;
    default:
      return `${value}th`;
  }
}
