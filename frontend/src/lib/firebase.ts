import { getApp, getApps, initializeApp, type FirebaseApp } from 'firebase/app';
import { subscribeNotifications } from './api';

export type NotifState = 'activadas' | 'denegadas' | 'no_soportado' | 'no_configurado' | 'error';

export const NOTIF_STORAGE_KEY = 'jev-avisos';
/** Se emite al activar los avisos para que el oyente de primer plano se conecte sin recargar. */
export const NOTIF_ENABLED_EVENT = 'jev-avisos-activados';

// Las variables NEXT_PUBLIC_* deben referenciarse literalmente para que Next las inyecte.
function config() {
  return {
    apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
    authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
    projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
    messagingSenderId: process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID,
    appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
  };
}
const vapidKey = () => process.env.NEXT_PUBLIC_FIREBASE_VAPID_KEY;

export function isConfigured(): boolean {
  return Object.values(config()).every(Boolean) && !!vapidKey();
}

export function getFirebaseApp(): FirebaseApp | null {
  if (typeof window === 'undefined' || !isConfigured()) return null;
  return getApps().length ? getApp() : initializeApp(config() as Record<string, string>);
}

export function readStoredState(): NotifState | null {
  try {
    const v = localStorage.getItem(NOTIF_STORAGE_KEY);
    return v === 'activadas' || v === 'denegadas' ? v : null;
  } catch { return null; }
}
function store(s: NotifState) {
  try { localStorage.setItem(NOTIF_STORAGE_KEY, s); } catch { /* sin almacenamiento */ }
}

export async function messagingSupported(): Promise<boolean> {
  if (typeof window === 'undefined' || !('serviceWorker' in navigator) || !('Notification' in window)) return false;
  const { isSupported } = await import('firebase/messaging');
  return isSupported().catch(() => false);
}

/** Debe llamarse a partir de un clic del usuario (pide permiso al navegador). */
export async function enableNotifications(): Promise<NotifState> {
  if (!isConfigured()) return 'no_configurado';
  try {
    if (!(await messagingSupported())) return 'no_soportado';
    const permission = await Notification.requestPermission();
    if (permission !== 'granted') { store('denegadas'); return 'denegadas'; }
    const app = getFirebaseApp();
    if (!app) return 'no_configurado';
    const { getMessaging, getToken } = await import('firebase/messaging');
    const registration = await navigator.serviceWorker.register('/firebase-messaging-sw.js');
    await navigator.serviceWorker.ready;
    const token = await getToken(getMessaging(app), { vapidKey: vapidKey(), serviceWorkerRegistration: registration });
    if (!token) return 'error';
    await subscribeNotifications(token);
    store('activadas');
    window.dispatchEvent(new Event(NOTIF_ENABLED_EVENT));
    return 'activadas';
  } catch (e) {
    console.warn('No se pudieron activar los avisos:', e instanceof Error ? e.name : 'error');
    return 'error';
  }
}

/** Con el permiso ya concedido, renueva el token y la suscripción al tema sin pedir nada al usuario.
 *  Los tokens de FCM pueden cambiar; volver a suscribir es idempotente. Nunca lanza. */
export async function resubscribeSilently(): Promise<void> {
  try {
    if (!isConfigured() || typeof Notification === 'undefined' || Notification.permission !== 'granted') return;
    if (!(await messagingSupported())) return;
    const app = getFirebaseApp();
    if (!app) return;
    const { getMessaging, getToken } = await import('firebase/messaging');
    const registration = await navigator.serviceWorker.register('/firebase-messaging-sw.js');
    await navigator.serviceWorker.ready;
    const token = await getToken(getMessaging(app), { vapidKey: vapidKey(), serviceWorkerRegistration: registration });
    if (token) { await subscribeNotifications(token); store('activadas'); }
  } catch {
    /* sin conexión o permiso revocado: se reintenta en la próxima carga */
  }
}
