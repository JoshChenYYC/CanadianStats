import SiteNav from '@/components/SiteNav';
import StatsDashboard from '@/components/StatsDashboard';

export default function Home() {
  return (
    <div className="app-shell">
      <SiteNav active="stats" />
      <header className="app-header">
        <div className="header-copy">
          <p className="eyebrow">Canadian affordability stats</p>
          <h1>Where Canadian provinces stand</h1>
        </div>
      </header>

      <StatsDashboard />
    </div>
  );
}
