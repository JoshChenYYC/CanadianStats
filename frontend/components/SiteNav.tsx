import Link from 'next/link';

type SiteNavProps = {
  active: 'stats' | 'calculator';
};

export default function SiteNav({ active }: SiteNavProps) {
  return (
    <nav className="site-nav" aria-label="Primary navigation">
      <Link href="/" className="site-brand" aria-label="Canadian Stats home">
        Canadian Stats
      </Link>
      <div className="site-nav-links">
        <Link href="/" className={active === 'stats' ? 'site-nav-link is-active' : 'site-nav-link'}>
          Stats
        </Link>
        <Link href="/calculator" className={active === 'calculator' ? 'site-nav-link is-active' : 'site-nav-link'}>
          Calculator
        </Link>
      </div>
    </nav>
  );
}
