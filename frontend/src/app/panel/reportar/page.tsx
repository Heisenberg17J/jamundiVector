import { Suspense } from 'react';
import type { Metadata } from 'next';
import ReportForm from '@/components/ReportForm';
import { Loading } from '@/components/AsyncState';

export const metadata: Metadata = { title: 'Nuevo reporte' };

export default function Page() {
  return (
    <Suspense fallback={<Loading height={400} label="Cargando formulario" />}>
      <ReportForm context="panel" />
    </Suspense>
  );
}
