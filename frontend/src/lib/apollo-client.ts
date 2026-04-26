import {
  ApolloClient,
  InMemoryCache,
  createHttpLink,
  ApolloLink,
  split,
} from '@apollo/client';
import { setContext } from '@apollo/client/link/context';
import { getMainDefinition } from '@apollo/client/utilities';
import { GraphQLWsLink } from '@apollo/client/link/subscriptions';
import { createClient } from 'graphql-ws';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';
const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:8000/graphql';

// This will be set by the ApolloWrapper component
let getAccessTokenFn: (() => Promise<string | null>) | null = null;

export function setAccessTokenGetter(fn: () => Promise<string | null>) {
  getAccessTokenFn = fn;
}

const httpLink = createHttpLink({
  uri: `${API_URL}/graphql`,
  credentials: 'include',
});

const authLink = setContext(async (_, { headers }) => {
  let token: string | null = null;
  if (getAccessTokenFn) {
    token = await getAccessTokenFn();
  }
  return {
    headers: {
      ...headers,
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  };
});

const httpLinkWithAuth = ApolloLink.from([authLink, httpLink]);

function createWsLink(): GraphQLWsLink {
  return new GraphQLWsLink(
    createClient({
      url: WS_URL,
      connectionParams: async () => {
        let token: string | null = null;
        if (getAccessTokenFn) {
          token = await getAccessTokenFn();
        }
        return token ? { Authorization: `Bearer ${token}` } : {};
      },
      shouldRetry: () => true,
      retryAttempts: Infinity,
      retryWait: async (retries) => {
        const delay = Math.min(1000 * 2 ** retries, 30_000);
        await new Promise((resolve) => setTimeout(resolve, delay));
      },
    }),
  );
}

function createLink(): ApolloLink {
  // WebSocket is only available on the client side (Next.js SSR consideration)
  if (typeof window === 'undefined') {
    return httpLinkWithAuth;
  }

  const wsLink = createWsLink();

  return split(
    ({ query }) => {
      const definition = getMainDefinition(query);
      return (
        definition.kind === 'OperationDefinition' &&
        definition.operation === 'subscription'
      );
    },
    wsLink,
    httpLinkWithAuth,
  );
}

export function createApolloClient() {
  return new ApolloClient({
    link: createLink(),
    cache: new InMemoryCache(),
    defaultOptions: {
      watchQuery: { fetchPolicy: 'cache-and-network' },
    },
  });
}
