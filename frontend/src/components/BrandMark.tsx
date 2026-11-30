import Image from 'next/image';

// Bandera de Jamundí (imagen entregada por el equipo). Acompaña al texto de la marca, por eso alt vacío.
export default function BrandMark({ width = 36 }: { width?: number }) {
  return (
    <Image className="brandmark" src="/img/bandera-jamundi.png" alt="" width={width} height={Math.round((width * 2) / 3)} priority />
  );
}
