'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { ClipboardList, LayoutDashboard, Map, Menu, FilePlus2, X } from 'lucide-react';
import { Brand, Footer } from './CitizenShell';
import { NotificationsControl, useForegroundMessages } from './NotificationsControl';

const LINKS = [
  { href: '/panel', label: 'Resumen', Icon: LayoutDashboard },
  { href: '/panel/mapa', label: 'Mapa', Icon: Map },
  { href: '/panel/reportes', label: 'Reportes', Icon: ClipboardList },
  { href: '/panel/reportar', label: 'Nuevo reporte', Icon: FilePlus2 },
];

function Nav({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname();
  const on = (h: string) => (h === '/panel' ? path === '/panel' : path === h || path.startsWith(h + '/'));
  return (
    <nav className="nav" aria-label="Principal">
      {LINKS.map(({ href, label, Icon }) => (
        <Link key={href} href={href} aria-current={on(href) ? 'page' : undefined} onClick={onNavigate}>
          <Icon size={18} strokeWidth={1.75} aria-hidden="true" className="icon" />{label}
        </Link>
      ))}
    </nav>
  );
}

export default function PanelShell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const path = usePathname();
  useEffect(() => { setOpen(false); }, [path]);
  useForegroundMessages();
  return (
    <div className="shell">
      <aside className="side">
        <Brand />
        <Nav />
        <div className="side-foot"><NotificationsControl /></div>
      </aside>
      <div className="topbar">
        <div className="topbar-row">
          <Brand />
          <button type="button" className="btn ghost" aria-expanded={open} aria-controls="menu-movil"
            aria-label={open ? 'Cerrar menú' : 'Abrir menú'} onClick={() => setOpen((o) => !o)} style={{ padding: 0, width: 44 }}>
            {open ? <X size={20} strokeWidth={1.75} aria-hidden="true" /> : <Menu size={20} strokeWidth={1.75} aria-hidden="true" />}
          </button>
        </div>
        <div id="menu-movil" hidden={!open}><Nav onNavigate={() => setOpen(false)} /><NotificationsControl /></div>
      </div>
      <div className="content">
        <div className="flagbar" aria-hidden="true"><span /><span /><span /></div>
        <main id="contenido">{children}</main>
        <Footer />
      </div>
    </div>
  );
}
