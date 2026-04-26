'use client';

import React, { useMemo, useEffect } from 'react';
import { ApolloProvider } from '@apollo/client';
import { createApolloClient, setAccessTokenGetter } from './apollo-client';
import { useAuth } from './auth-context';

export function ApolloWrapper({ children }: { children: React.ReactNode }) {
  const { getAccessToken } = useAuth();

  useEffect(() => {
    setAccessTokenGetter(getAccessToken);
  }, [getAccessToken]);

  const client = useMemo(() => createApolloClient(), []);

  return <ApolloProvider client={client}>{children}</ApolloProvider>;
}
