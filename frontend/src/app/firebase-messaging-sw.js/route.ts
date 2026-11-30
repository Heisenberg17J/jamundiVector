import { version } from 'firebase/package.json';

export const dynamic = 'force-dynamic';

export function GET() {
  const cfg = {
    apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
    authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
    projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
    messagingSenderId: process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID,
    appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
  };
  const base = `https://www.gstatic.com/firebasejs/${version}`;
  const js = `importScripts('${base}/firebase-app-compat.js');
importScripts('${base}/firebase-messaging-compat.js');
firebase.initializeApp(${JSON.stringify(cfg)});
const messaging = firebase.messaging();
messaging.onBackgroundMessage((payload) => {
  // Si el mensaje trae "notification", el SDK de FCM ya la muestra: dibujarla aquí la duplicaría.
  if (payload.notification) return;
  const data = payload.data || {};
  self.registration.showNotification('JamundiEco-Vector', {
    body: 'Un reporte requiere revisión',
    icon: '/icon.png',
    data: { report_id: data.report_id || null },
  });
});
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const d = event.notification.data || {};
  // Notificación propia: d.report_id. Notificación mostrada por el SDK: d.FCM_MSG.data.report_id.
  const id = d.report_id || (d.FCM_MSG && d.FCM_MSG.data && d.FCM_MSG.data.report_id);
  const url = id ? '/panel/reportes/' + id : '/panel';
  event.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((list) => {
    for (const c of list) { if ('focus' in c) { c.navigate(url); return c.focus(); } }
    return self.clients.openWindow(url);
  }));
});
`;
  return new Response(js, {
    headers: {
      'Content-Type': 'application/javascript; charset=utf-8',
      'Service-Worker-Allowed': '/',
      'Cache-Control': 'no-store',
    },
  });
}
