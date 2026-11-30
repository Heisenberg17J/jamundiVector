'use client';
import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { toast } from 'sonner';
import { Bell, BellOff, BellRing } from 'lucide-react';
import { NOTIF_ENABLED_EVENT, enableNotifications, getFirebaseApp, isConfigured, messagingSupported, readStoredState, resubscribeSilently, type NotifState } from '@/lib/firebase';

type View = NotifState | 'inactivas' | 'cargando';

const MESSAGES: Record<NotifState, string> = {
  activadas: 'Avisos activados en este navegador',
  denegadas: 'Permiso denegado: actívalo en la configuración del navegador',
  no_soportado: 'Este navegador no admite avisos push',
  no_configurado: 'Notificaciones en modo simulado',
  error: 'No se pudieron activar los avisos. Intenta de nuevo.',
};

/** Escucha avisos en primer plano cuando el permiso ya está concedido (o en cuanto se activa). */
export function useForegroundMessages() {
  const router = useRouter();
  const [enabledAt, setEnabledAt] = useState(0);
  useEffect(() => {
    const on = () => setEnabledAt(Date.now());
    window.addEventListener(NOTIF_ENABLED_EVENT, on);
    return () => window.removeEventListener(NOTIF_ENABLED_EVENT, on);
  }, []);
  useEffect(() => {
    if (!isConfigured() || typeof Notification === 'undefined' || Notification.permission !== 'granted') return;
    let off: (() => void) | undefined;
    let cancelled = false;
    (async () => {
      if (!(await messagingSupported())) return;
      const app = getFirebaseApp();
      if (!app || cancelled) return;
      const { getMessaging, onMessage } = await import('firebase/messaging');
      const unsub = onMessage(getMessaging(app), (payload) => {
        const id = payload.data?.report_id;
        toast(payload.notification?.title ?? 'JamundiEco-Vector', {
          description: payload.notification?.body,
          action: id ? { label: 'Ver reporte', onClick: () => router.push(`/panel/reportes/${id}`) } : undefined,
        });
      });
      if (cancelled) unsub(); else off = unsub;
      if (!enabledAt) void resubscribeSilently(); // al cargar el panel con permiso ya concedido
    })();
    return () => { cancelled = true; off?.(); };
  }, [router, enabledAt]);
}

export function NotificationsControl() {
  const [view, setView] = useState<View>('cargando');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    (async () => {
      if (!isConfigured()) { setView('no_configurado'); return; }
      if (!(await messagingSupported())) { setView('no_soportado'); return; }
      const perm = Notification.permission;
      if (perm === 'denied') setView('denegadas');
      else if (perm === 'granted' && readStoredState() === 'activadas') setView('activadas');
      else setView('inactivas');
    })();
  }, []);

  async function activate() {
    setBusy(true);
    const s = await enableNotifications();
    setView(s);
    setBusy(false);
    if (s === 'activadas') toast.success('Avisos activados');
  }

  const Icon = view === 'activadas' ? Bell : view === 'denegadas' ? BellOff : BellRing;
  return (
    <div className="notif-control">
      {(view === 'inactivas' || view === 'error') && (
        <button type="button" className="btn ghost notif-btn" onClick={activate} disabled={busy}>
          <BellRing size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />{busy ? 'Activando…' : 'Activar avisos'}
        </button>
      )}
      {view !== 'cargando' && view !== 'inactivas' && (
        <p className="notif-status" role="status">
          <Icon size={16} strokeWidth={1.75} aria-hidden="true" className="icon" />
          <span>{MESSAGES[view]}</span>
        </p>
      )}
    </div>
  );
}
