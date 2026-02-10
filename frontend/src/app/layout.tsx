import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: 'GrokTrade — Agent SNIPER',
  description: 'Agent trader IA propulsé par Grok',
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="fr">
      <body className="min-h-screen bg-white">
        {children}
      </body>
    </html>
  );
}
