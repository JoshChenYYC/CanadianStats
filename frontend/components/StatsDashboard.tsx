'use client';

import NumberFlow from '@number-flow/react';
import Link from 'next/link';
import type { CSSProperties } from 'react';
import { useCallback, useEffect, useState } from 'react';

type ScoreSource = {
  key: string;
  label: string;
  year: number;
  role: string;
  path: string;
  confidence: 'High' | 'Medium' | 'Low';
};

type BenchmarkProvince = {
  province: string;
  code: string;
  income_medians: Record<string, number>;
  rent_median_one_bedroom: number;
  metro_rent_medians: Record<string, number>;
  asset_resilience_rate: number;
  metro_count: number;
};

type BenchmarksResponse = {
  age_bands: string[];
  benchmark_years: Record<string, number>;
  provinces: BenchmarkProvince[];
  sources: ScoreSource[];
  caveats: string[];
};

type RankDirection = 'asc' | 'desc';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
const DEFAULT_PROVINCE = 'British Columbia';
const DEFAULT_AGE_BAND = '25 to 34 years';

const currency = new Intl.NumberFormat('en-CA', {
  style: 'currency',
  currency: 'CAD',
  maximumFractionDigits: 0,
});

const percent = new Intl.NumberFormat('en-CA', {
  maximumFractionDigits: 1,
});

const currencyFlowFormat: Intl.NumberFormatOptions = {
  style: 'currency',
  currency: 'CAD',
  currencyDisplay: 'narrowSymbol',
  maximumFractionDigits: 0,
};

const percentFlowFormat: Intl.NumberFormatOptions = {
  maximumFractionDigits: 1,
};

export default function StatsDashboard() {
  const [data, setData] = useState<BenchmarksResponse | null>(null);
  const [selectedProvince, setSelectedProvince] = useState(DEFAULT_PROVINCE);
  const [selectedAgeBand, setSelectedAgeBand] = useState(DEFAULT_AGE_BAND);
  const [selectedRentArea, setSelectedRentArea] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadBenchmarks = useCallback(async () => {
    setIsLoading(true);
    setError(null);

    try {
      const response = await fetch(`${API_URL}/api/score/benchmarks`);
      if (!response.ok) {
        throw new Error('Benchmark request failed');
      }

      const payload = (await response.json()) as BenchmarksResponse;
      setData(payload);
      setSelectedProvince((currentProvince) =>
        payload.provinces.some((province) => province.province === currentProvince)
          ? currentProvince
          : payload.provinces[0]?.province ?? DEFAULT_PROVINCE
      );
      setSelectedAgeBand((currentAgeBand) =>
        payload.age_bands.includes(currentAgeBand) ? currentAgeBand : payload.age_bands[0] ?? DEFAULT_AGE_BAND
      );
    } catch (fetchError) {
      console.error(fetchError);
      setError('The benchmark data could not be loaded. Check that the backend is running, then try again.');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBenchmarks();
  }, [loadBenchmarks]);

  useEffect(() => {
    if (!data || !selectedRentArea) {
      return;
    }

    const province = data.provinces.find((candidate) => candidate.province === selectedProvince);
    if (!province?.metro_rent_medians[selectedRentArea]) {
      setSelectedRentArea('');
    }
  }, [data, selectedProvince, selectedRentArea]);

  if (isLoading) {
    return (
      <section className="stats-loading" aria-live="polite">
        <div className="stats-loading-block"></div>
        <div className="stats-loading-grid">
          <span></span>
          <span></span>
          <span></span>
          <span></span>
        </div>
      </section>
    );
  }

  if (error || !data) {
    return (
      <section className="stats-error">
        <div>
          <p className="eyebrow">Stats unavailable</p>
          <h2>Could not load the province scoreboard</h2>
          <p>{error ?? 'The benchmark response was empty.'}</p>
        </div>
        <div className="stats-error-actions">
          <button type="button" className="btn btn-primary" onClick={loadBenchmarks}>
            Retry
          </button>
          <Link href="/calculator" className="btn btn-secondary">
            Open calculator
          </Link>
        </div>
      </section>
    );
  }

  const selected = data.provinces.find((province) => province.province === selectedProvince) ?? data.provinces[0];
  const totalProvinces = data.provinces.length;
  const selectedIncome = selected.income_medians[selectedAgeBand] ?? 0;
  const selectedProvinceRent = selected.rent_median_one_bedroom;
  const selectedRentAreaValue = selectedRentArea ? selected.metro_rent_medians[selectedRentArea] : undefined;
  const selectedRent = selectedRentAreaValue ?? selectedProvinceRent;
  const selectedRentShare = getRentShare(selectedIncome, selectedRent);
  const provinceRentShare = getRentShare(selectedIncome, selectedProvinceRent);
  const metroOptions = Object.keys(selected.metro_rent_medians ?? {});
  const selectedAgeLabel = formatAgeBand(selectedAgeBand);
  const rentAreaLabel = selectedRentArea ? formatAreaName(selectedRentArea) : 'Province-wide benchmark';

  const incomeRank = getRank(
    data.provinces,
    selectedProvince,
    (province) => province.income_medians[selectedAgeBand] ?? 0,
    'desc'
  );
  const rentRank = getRank(data.provinces, selectedProvince, (province) => province.rent_median_one_bedroom, 'asc');
  const rentShareRank = getRank(
    data.provinces,
    selectedProvince,
    (province) => getRentShare(province.income_medians[selectedAgeBand] ?? 0, province.rent_median_one_bedroom),
    'asc'
  );
  const resilienceRank = getRank(
    data.provinces,
    selectedProvince,
    (province) => province.asset_resilience_rate,
    'desc'
  );

  return (
    <section className="stats-dashboard">
      <div className="stats-toolbar">
        <div>
          <p className="eyebrow">Province scoreboard</p>
          <h2>Compare the pressure points</h2>
        </div>

        <div className="stats-filters" aria-label="Scoreboard filters">
          <label className="filter-group">
            <span className="filter-label">Province</span>
            <select
              className="input stats-select"
              value={selectedProvince}
              onChange={(event) => setSelectedProvince(event.target.value)}
            >
              {data.provinces.map((province) => (
                <option key={province.province} value={province.province}>
                  {province.province}
                </option>
              ))}
            </select>
          </label>

          <div className="filter-group">
            <span className="filter-label">Age band</span>
            <div className="age-filter" role="group" aria-label="Age band">
              {data.age_bands.map((ageBand) => (
                <button
                  key={ageBand}
                  type="button"
                  className={ageBand === selectedAgeBand ? 'filter-pill is-active' : 'filter-pill'}
                  onClick={() => setSelectedAgeBand(ageBand)}
                >
                  {formatAgeBand(ageBand)}
                </button>
              ))}
            </div>
          </div>

          <label className="filter-group">
            <span className="filter-label">Rent area</span>
            <select
              className="input stats-select"
              value={selectedRentArea}
              onChange={(event) => setSelectedRentArea(event.target.value)}
            >
              <option value="">Province-wide benchmark</option>
              {metroOptions.map((metroArea) => (
                <option key={metroArea} value={metroArea}>
                  {formatAreaName(metroArea)}
                </option>
              ))}
            </select>
            <span className="filter-note">City filters update selected rent cards only.</span>
          </label>
        </div>
      </div>

      <div className="stats-grid">
        <StatCard
          label={`${selectedAgeLabel} median income`}
          value={selectedIncome}
          format={currencyFlowFormat}
          note={`Rank #${incomeRank} of ${totalProvinces}, higher is better`}
        />
        <StatCard
          label="Median 1-bedroom rent"
          value={selectedRent}
          format={currencyFlowFormat}
          note={
            selectedRentArea
              ? `Province rank #${rentRank}; ${rentAreaLabel} is rent-only`
              : `Rank #${rentRank} of ${totalProvinces}, lower is better`
          }
        />
        <StatCard
          label="Rent share of income"
          value={selectedRentShare}
          format={percentFlowFormat}
          suffix="%"
          note={
            selectedRentArea
              ? `Province rank #${rentShareRank} is ${percent.format(provinceRentShare)}%; city rent only`
              : `Rank #${rentShareRank} of ${totalProvinces}, lower is better`
          }
        />
        <StatCard
          label="Asset resilience"
          value={selected.asset_resilience_rate}
          format={percentFlowFormat}
          suffix="%"
          note={`Rank #${resilienceRank} of ${totalProvinces}, ages 18 to 64`}
        />
      </div>

      <div className="stats-charts-grid">
        <section className="stats-panel">
          <div className="stats-panel-header">
            <div>
              <p className="eyebrow">Income rank</p>
              <h2>{selectedAgeLabel} median income</h2>
            </div>
            <p>{data.benchmark_years.income} employment-income medians.</p>
          </div>
          <RankedBarList
            activeProvince={selectedProvince}
            direction="desc"
            formatter={(value) => currency.format(value)}
            getValue={(province) => province.income_medians[selectedAgeBand] ?? 0}
            onSelectProvince={setSelectedProvince}
            provinces={data.provinces}
          />
        </section>

        <section className="stats-panel">
          <div className="stats-panel-header">
            <div>
              <p className="eyebrow">Rent rank</p>
              <h2>Province 1-bedroom rent</h2>
            </div>
            <p>{data.benchmark_years.rent} CMHC median rent, sorted low to high.</p>
          </div>
          <RankedBarList
            activeProvince={selectedProvince}
            direction="asc"
            formatter={(value) => currency.format(value)}
            getValue={(province) => province.rent_median_one_bedroom}
            onSelectProvince={setSelectedProvince}
            provinces={data.provinces}
          />
        </section>

        <section className="stats-panel">
          <div className="stats-panel-header">
            <div>
              <p className="eyebrow">Pressure rank</p>
              <h2>Rent share by province</h2>
            </div>
            <p>Province rent compared with {selectedAgeLabel.toLowerCase()} median income.</p>
          </div>
          <RankedBarList
            activeProvince={selectedProvince}
            direction="asc"
            formatter={(value) => `${percent.format(value)}%`}
            getValue={(province) =>
              getRentShare(province.income_medians[selectedAgeBand] ?? 0, province.rent_median_one_bedroom)
            }
            onSelectProvince={setSelectedProvince}
            provinces={data.provinces}
          />
        </section>

        <section className="stats-panel">
          <div className="stats-panel-header">
            <div>
              <p className="eyebrow">Resilience rank</p>
              <h2>Asset resilience</h2>
            </div>
            <p>{data.benchmark_years.asset_resilience} share of people 18 to 64 resilient for at least three months.</p>
          </div>
          <RankedBarList
            activeProvince={selectedProvince}
            direction="desc"
            formatter={(value) => `${percent.format(value)}%`}
            getValue={(province) => province.asset_resilience_rate}
            onSelectProvince={setSelectedProvince}
            provinces={data.provinces}
          />
        </section>
      </div>

      <section className="stats-panel">
        <div className="stats-panel-header">
          <div>
            <p className="eyebrow">Table</p>
            <h2>All provinces at a glance</h2>
          </div>
          <p>The income and rent-share columns follow the selected age band.</p>
        </div>
        <BenchmarkTable
          activeProvince={selectedProvince}
          ageBand={selectedAgeBand}
          onSelectProvince={setSelectedProvince}
          provinces={data.provinces}
        />
      </section>

      <section className="stats-panel stats-sources-panel">
        <div className="stats-panel-header">
          <div>
            <p className="eyebrow">Source notes</p>
            <h2>Benchmarks and caveats</h2>
          </div>
          <Link href="/calculator" className="btn btn-secondary">
            Try the calculator
          </Link>
        </div>

        <div className="source-list">
          {data.sources.map((source) => (
            <article key={source.key}>
              <strong>{source.label}</strong>
              <span>
                {source.year} / {source.confidence} confidence / {source.role}
              </span>
            </article>
          ))}
        </div>

        <ul className="caveat-list">
          {data.caveats.map((caveat) => (
            <li key={caveat}>{caveat}</li>
          ))}
        </ul>
      </section>
    </section>
  );
}

function StatCard({
  label,
  value,
  note,
  format,
  suffix,
}: {
  label: string;
  value: number;
  note: string;
  format: Intl.NumberFormatOptions;
  suffix?: string;
}) {
  return (
    <article className="stat-card">
      <span className="stat-label">{label}</span>
      <strong className="stat-value">
        <NumberFlow
          className="stat-number-flow"
          value={value}
          locales="en-CA"
          format={format}
          suffix={suffix}
          isolate
          spinTiming={{ duration: 650, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' }}
          transformTiming={{ duration: 450, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' }}
          opacityTiming={{ duration: 120, easing: 'ease-out' }}
        />
      </strong>
      <span className="stat-note">{note}</span>
    </article>
  );
}

function RankedBarList({
  activeProvince,
  direction,
  formatter,
  getValue,
  onSelectProvince,
  provinces,
}: {
  activeProvince: string;
  direction: RankDirection;
  formatter: (value: number) => string;
  getValue: (province: BenchmarkProvince) => number;
  onSelectProvince: (province: string) => void;
  provinces: BenchmarkProvince[];
}) {
  const rankedProvinces = [...provinces].sort((first, second) => {
    const firstValue = getValue(first);
    const secondValue = getValue(second);
    return direction === 'asc' ? firstValue - secondValue : secondValue - firstValue;
  });
  const maxValue = Math.max(...rankedProvinces.map(getValue), 1);

  return (
    <div className="bar-list">
      {rankedProvinces.map((province, index) => {
        const value = getValue(province);
        const isActive = province.province === activeProvince;
        const barScale = Math.max(value / maxValue, 0.02);
        const barStyle = {
          '--bar-scale': barScale,
          '--bar-delay': `${index * 24}ms`,
        } as CSSProperties;

        return (
          <button
            key={province.province}
            type="button"
            className={isActive ? 'bar-row is-active' : 'bar-row'}
            onClick={() => onSelectProvince(province.province)}
          >
            <span className="bar-rank">#{index + 1}</span>
            <span className="bar-label">
              <strong>{province.code}</strong>
              {province.province}
            </span>
            <span className="bar-meter" aria-hidden="true">
              <span key={`${province.province}-${value}`} style={barStyle}></span>
            </span>
            <span className="bar-value">{formatter(value)}</span>
          </button>
        );
      })}
    </div>
  );
}

function BenchmarkTable({
  activeProvince,
  ageBand,
  onSelectProvince,
  provinces,
}: {
  activeProvince: string;
  ageBand: string;
  onSelectProvince: (province: string) => void;
  provinces: BenchmarkProvince[];
}) {
  return (
    <div className="table-wrap">
      <table className="stats-table">
        <thead>
          <tr>
            <th>Province</th>
            <th>{formatAgeBand(ageBand)} income</th>
            <th>1BR rent</th>
            <th>Rent share</th>
            <th>Asset resilience</th>
          </tr>
        </thead>
        <tbody>
          {provinces.map((province) => {
            const income = province.income_medians[ageBand] ?? 0;
            const isActive = province.province === activeProvince;

            return (
              <tr key={province.province} className={isActive ? 'is-active' : undefined}>
                <td>
                  <button type="button" className="table-province-button" onClick={() => onSelectProvince(province.province)}>
                    <strong>{province.code}</strong>
                    <span>{province.province}</span>
                  </button>
                </td>
                <td>{currency.format(income)}</td>
                <td>{currency.format(province.rent_median_one_bedroom)}</td>
                <td>{percent.format(getRentShare(income, province.rent_median_one_bedroom))}%</td>
                <td>{percent.format(province.asset_resilience_rate)}%</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function getRank(
  provinces: BenchmarkProvince[],
  activeProvince: string,
  getValue: (province: BenchmarkProvince) => number,
  direction: RankDirection
) {
  const active = provinces.find((province) => province.province === activeProvince);
  if (!active) {
    return provinces.length;
  }

  const activeValue = getValue(active);
  return (
    provinces.filter((province) => {
      const value = getValue(province);
      return direction === 'asc' ? value < activeValue : value > activeValue;
    }).length + 1
  );
}

function getRentShare(annualIncome: number, monthlyRent: number) {
  if (annualIncome <= 0) {
    return 0;
  }

  return (monthlyRent * 12 * 100) / annualIncome;
}

function formatAgeBand(ageBand: string) {
  return ageBand.replace(' years', '');
}

function formatAreaName(area: string) {
  return area
    .toLowerCase()
    .split(' ')
    .map((word) => (word.length > 2 ? word.charAt(0).toUpperCase() + word.slice(1) : word.toUpperCase()))
    .join(' ');
}
