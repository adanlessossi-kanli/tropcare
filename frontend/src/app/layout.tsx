import type { Metadata } from 'next';
import { Providers } from './providers';
import '@/styles/responsive.css';

export const metadata: Metadata = {
  title: 'TropCare — Gestion hospitalière',
  description: 'Application hospitalière pour les établissements de santé du Togo',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
