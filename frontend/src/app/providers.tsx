'use client';

import React from 'react';
import { AuthProvider } from '@/lib/auth-context';
import { ApolloWrapper } from '@/lib/apollo-wrapper';
import { OfflineProvider } from '@/hooks/useOfflineMode';
import { OfflineIndicator } from '@/components/offline/OfflineIndicator';
import { SyncConflictDialog } from '@/components/offline/SyncConflictDialog';

export function Providers({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      <ApolloWrapper>
        <OfflineProvider>
          <OfflineIndicator />
          <SyncConflictDialog />
          {children}
        </OfflineProvider>
      </ApolloWrapper>
    </AuthProvider>
  );
}
