import type { Metadata } from 'next';
import { Public_Sans } from 'next/font/google';
import { Toaster } from 'sonner';
import './globals.css';

const publicSans = Public_Sans({ subsets: ['latin'], weight: ['400', '500', '600', '700'], variable: '--font-public-sans', display: 'swap' });

export const metadata: Metadata = {
  title: { default: 'JamundiEco-Vector', template: '%s · JamundiEco-Vector' },
  description: 'Prototipo académico de vigilancia ambiental comunitaria en Jamundí',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="es" className={publicSans.variable}>
      <body>
        {children}
        <Toaster position="bottom-right" closeButton duration={4500} />
      </body>
    </html>
  );
}
