import Link from 'next/link';
import { TXT } from '@/lib/constants';
import BrandMark from './BrandMark';

export function Brand() {
  return <Link href="/" className="brand"><BrandMark /><span>Jamundi<em>Eco</em>-Vector</span></Link>;
}

export function Footer() {
  return (
    <footer className="foot">
      <div className="foot-in">
        <p>{TXT.footer}</p>
        <p>{TXT.brandNote}</p>
      </div>
    </footer>
  );
}

export default function CitizenShell({ children, back, wide, bare, current }: {
  children: React.ReactNode; back?: boolean; wide?: boolean; bare?: boolean; current?: 'prevencion';
}) {
  return (
    <div className={['citizen', wide || bare ? 'wide' : '', bare ? 'bare' : ''].filter(Boolean).join(' ')}>
      <div className={bare ? 'top-wrap on-yellow' : 'top-wrap'}>
        <header className="citizen-top">
          <Brand />
          <nav className="top-nav" aria-label="Secciones">
            <Link href="/prevencion" aria-current={current === 'prevencion' ? 'page' : undefined}>Prevención</Link>
            {back && <Link href="/">Volver al inicio</Link>}
            <Link href="/panel">Acceso operadores</Link>
          </nav>
        </header>
      </div>
      <main className="citizen-main" id="contenido">{children}</main>
      <Footer />
    </div>
  );
}
