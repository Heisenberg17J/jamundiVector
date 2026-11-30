'use client';
import Link from 'next/link';
import Image from 'next/image';
import dynamic from 'next/dynamic';
import useSWR from 'swr';
import { ArrowRight, PackageCheck, RotateCcw, Sparkles } from 'lucide-react';
import { api } from '@/lib/api';
import { CATEGORY_IMG, PRIORITY_LABELS } from '@/lib/constants';
import type { Category, PriorityLevel } from '@/lib/types';
import CitizenShell from '@/components/CitizenShell';
import InterpretationNote from '@/components/InterpretationNote';
import { Empty, ErrorBox, Loading } from '@/components/AsyncState';

const PublicMap = dynamic(() => import('@/components/PublicMap'), {
  ssr: false, loading: () => <Loading height={480} label="Cargando mapa" />,
});
const DOT: Record<PriorityLevel, string> = { baja: 'var(--p-baja)', media: 'var(--p-media)', alta: 'var(--p-alta)' };

const BREEDING: { cat: Category; title: string; line: string; cls: string; sizes: string }[] = [
  { cat: 'recipiente_con_agua', title: 'Recipientes con agua', line: 'Vacía y tapa baldes, tanques y materas.', cls: 'big', sizes: '(max-width: 899px) 42vw, 38vw' },
  { cat: 'llantas', title: 'Llantas en desuso', line: 'Guárdalas bajo techo: el agua de lluvia se estanca en ellas.', cls: 'row', sizes: '(max-width: 899px) 42vw, 230px' },
  { cat: 'canal_o_charco', title: 'Canaletas y desagües', line: 'Retira hojas y barro de los canales de patios y techos.', cls: 'row', sizes: '(max-width: 899px) 42vw, 230px' },
  { cat: 'residuos', title: 'Charcos y basura', line: 'Recoge botellas y envases, y rellena los charcos del patio.', cls: 'row', sizes: '(max-width: 899px) 42vw, 230px' },
];

const ACTIONS = [
  { Icon: PackageCheck, title: 'Tapa', text: 'Cubre tanques, baldes y albercas sin uso para que el mosquito no ponga huevos.' },
  { Icon: RotateCcw, title: 'Voltea', text: 'Pon boca abajo canecas, botellas y recipientes que no estés usando.' },
  { Icon: Sparkles, title: 'Limpia', text: 'Cepilla cada semana las paredes de los recipientes con agua para quitar los huevos.' },
];

const stagger = (i: number) => ({ ['--i' as string]: i }) as React.CSSProperties;

export default function Home() {
  const geo = useSWR('public-geojson', () => api.reportsGeoJson());
  const sum = useSWR('public-summary', api.summary);

  return (
    <CitizenShell bare>
      <section className="hero-field" aria-labelledby="hero-title">
        <div className="hero-copy">
          <h1 id="hero-title" className="home-enter" style={stagger(0)}>Reporta posibles criaderos de mosquitos en Jamundí</h1>
          <p className="home-enter" style={stagger(1)}>JamundiEco-Vector es un prototipo académico: tú marcas el lugar en el mapa y una persona de la secretaría ambiental revisa cada reporte y le da seguimiento.</p>
          <div className="actions home-enter" style={stagger(2)}>
            <Link href="/reportar" className="btn dark lg">Reportar un posible criadero</Link>
            <Link href="/prevencion" className="link-arrow">Cómo prevenir<ArrowRight size={16} strokeWidth={2} aria-hidden="true" /></Link>
          </div>
        </div>
        <figure className="hero-photo home-enter" style={stagger(1)}>
          <Image src="/img/aedes.webp" alt="Mosquito Aedes de patas con franjas blancas y negras sobre la piel, con fondo verde desenfocado" fill priority sizes="(max-width: 899px) 100vw, 46vw" />
          <figcaption>Mosquito del género Aedes, vector del dengue, el zika y el chikungunya.</figcaption>
        </figure>
      </section>

      <section className="sec" aria-labelledby="breed-title">
        <div className="wrap">
          <div className="sec-head home-enter" style={stagger(3)}>
            <h2 id="breed-title">Dónde se crían</h2>
            <p>El mosquito deposita sus huevos en agua estancada. Estos son los lugares donde más se repite.</p>
          </div>
          <ul className="breed">
            {BREEDING.map((b, i) => {
              const img = CATEGORY_IMG[b.cat]!;
              return (
                <li key={b.cat} className={`crianza ${b.cls} home-enter`} style={stagger(4 + i)}>
                  <span className="art">
                    <Image src={img.src} alt={img.alt} width={img.w} height={img.h} sizes={b.sizes} />
                  </span>
                  <div className="txt">
                    <h3>{b.title}</h3>
                    <p>{b.line}</p>
                    <Link href={`/reportar?categoria=${b.cat}`} className="go link-arrow">Reportar este tipo<ArrowRight size={16} strokeWidth={2} aria-hidden="true" /></Link>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      </section>

      <section className="campaign" aria-labelledby="campaign-title">
        <div className="wrap">
          <h2 id="campaign-title">Tapa, voltea y limpia</h2>
          <ul className="actions3">
            {ACTIONS.map(({ Icon, title, text }) => (
              <li key={title}>
                <span className="t"><Icon size={22} strokeWidth={1.75} aria-hidden="true" />{title}</span>
                <p>{text}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="live-sec" aria-labelledby="live-title">
        <div className="wrap live-grid">
          <div className="live-side">
            <h2 id="live-title">Reportes en el mapa</h2>
            <p className="live-count num" role="status">
              {sum.data ? `${sum.data.total} reportes registrados · ${sum.data.attended} atendidos` : ' '}
            </p>
            <div className="map-legend" role="group" aria-label="Leyenda">
              {(Object.keys(PRIORITY_LABELS) as PriorityLevel[]).map((k) => (
                <span key={k}><span className="dot" style={{ background: DOT[k] }} aria-hidden="true" />Prioridad {PRIORITY_LABELS[k].toLowerCase()}</span>
              ))}
              <span><span className="dashed" aria-hidden="true" />Borde punteado: registro de demostración</span>
            </div>
            <InterpretationNote />
            <h3 className="how-title">Cómo funciona</h3>
            <ol className="steps">
              <li>Describes lo que ves y marcas el lugar en el mapa.</li>
              <li>La IA sugiere una categoría y una prioridad.</li>
              <li>Una persona de la secretaría revisa el reporte y le da seguimiento.</li>
            </ol>
          </div>
          <div className="live-map">
            {geo.error && !geo.data ? <ErrorBox error={geo.error} onRetry={() => geo.mutate()} />
              : !geo.data ? <Loading height={480} label="Cargando reportes" />
              : geo.data.features.length === 0 ? <Empty text="Aún no hay reportes registrados." />
              : <div className="mapbox public-map"><PublicMap data={geo.data} /></div>}
          </div>
        </div>
      </section>
    </CitizenShell>
  );
}
