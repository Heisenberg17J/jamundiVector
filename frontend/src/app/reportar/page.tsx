import { Suspense } from 'react';
import type { Metadata } from 'next';
import CitizenShell from '@/components/CitizenShell';
import ReportForm from '@/components/ReportForm';
import { Loading } from '@/components/AsyncState';

export const metadata: Metadata = { title: 'Reportar un posible criadero' };

export default function Page() {
  return (
    <CitizenShell back>
      <Suspense fallback={<Loading height={400} label="Cargando formulario" />}>
        <ReportForm />
      </Suspense>
    </CitizenShell>
  );
}
