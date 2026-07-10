import SiteNav from '@/components/SiteNav';
import CookedCalculator from '@/components/CookedCalculator';

export default function CalculatorPage() {
  return (
    <div className="app-shell">
      <SiteNav active="calculator" />
      <header className="app-header">
        <div className="header-copy">
          <p className="eyebrow">Calculator</p>
          <h1>How cooked are you?</h1>
          <p className="section-copy">
            Enter your own numbers after checking the province-level benchmarks.
          </p>
        </div>
      </header>

      <CookedCalculator />
    </div>
  );
}
