import type { Metadata } from 'next';
import Link from 'next/link';
import Image from 'next/image';
import CitizenShell from '@/components/CitizenShell';

export const metadata: Metadata = { title: 'Prevención' };

export default function Page() {
  return (
    <CitizenShell current="prevencion">
      <article className="prev">
        <h1>Prevención: dónde se crían y cómo cuidarte</h1>
        <p className="lead">El mosquito Aedes necesita agua estancada para reproducirse. Si la eliminas en casa y en tu cuadra, cortas el ciclo antes de que nazcan los mosquitos.</p>

        <section aria-labelledby="criaderos-t">
          <h2 id="criaderos-t">¿Dónde se crían los mosquitos?</h2>
          <figure className="infog">
            <Image src="/img/infografia-criaderos.webp" width={1493} height={2000} sizes="(max-width: 800px) 100vw, 760px"
              alt="Infografía de los lugares donde se crían los mosquitos: cacharros, baldes y macetas con agua; llantas en desuso; canales obstruidos y desagües en patios y techos; charcos temporales y botellas o basura en el jardín." />
          </figure>
          <ul className="tips">
            <li><strong>Tapa</strong><span>tanques, baldes y albercas sin uso.</span></li>
            <li><strong>Voltea</strong><span>canecas, botellas y recipientes que no estés usando.</span></li>
            <li><strong>Limpia</strong><span>canaletas, desagües y las paredes de los recipientes con agua, cada semana.</span></li>
          </ul>
        </section>

        <section aria-labelledby="enf-t">
          <h2 id="enf-t">Dengue, chikungunya y zika</h2>
          <p>Estas tres enfermedades las transmite el mismo mosquito. Conocer los síntomas comunes ayuda a buscar atención a tiempo.</p>
          <figure className="infog crop">
            <div className="clip">
              <Image src="/img/infografia-enfermedades.webp" width={1493} height={2000} sizes="(max-width: 800px) 100vw, 760px"
                alt="Infografía con cuatro paneles: dengue (fiebre alta, dolor de cabeza y detrás de los ojos, dolores musculares y articulares, erupciones); chikungunya (fiebre alta, dolor articular severo, inflamación, sarpullido); zika (fiebre leve, sarpullido, conjuntivitis, dolor muscular y articular, riesgo especial en el embarazo); y prevención y cuidado (repelente, ropa de manga larga, mosquiteros, acudir al médico y no automedicarse). Cierra con el lema: elimina los criaderos, tapa, voltea y limpia." />
            </div>
          </figure>
          <div className="callout" role="note"><p>Ante síntomas, acude a un servicio de salud. Este sistema no diagnostica.</p></div>
        </section>

        <div className="cta">
          <Link href="/reportar" className="btn lg">Reportar un posible criadero</Link>
        </div>
      </article>
    </CitizenShell>
  );
}
