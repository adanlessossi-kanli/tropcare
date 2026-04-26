/**
 * Hook for network status detection with ≤5s switch to degraded mode.
 * Uses navigator.onLine + online/offline events + periodic ping when offline.
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { pingServer } from '@/lib/offline/sync-manager';

const PING_INTERVAL_MS = 5000; // Ping every 5s when offline

export interface NetworkStatus {
  /** Browser reports online */
  browserOnline: boolean;
  /** Server is actually reachable */
  serverReachable: boolean;
  /** Combined: true only if both browser online AND server reachable */
  isOnline: boolean;
}

export function useNetworkStatus(): NetworkStatus {
  const [browserOnline, setBrowserOnline] = useState(
    typeof navigator !== 'undefined' ? navigator.onLine : true,
  );
  const [serverReachable, setServerReachable] = useState(true);
  const pingIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const checkServer = useCallback(async () => {
    const reachable = await pingServer();
    setServerReachable(reachable);
  }, []);

  // Listen to browser online/offline events
  useEffect(() => {
    const handleOnline = () => {
      setBrowserOnline(true);
      // Immediately check server when browser goes online
      checkServer();
    };
    const handleOffline = () => {
      setBrowserOnline(false);
      setServerReachable(false);
    };

    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);

    // Initial server check
    checkServer();

    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, [checkServer]);

  // Periodic ping when offline to detect reconnection within ≤5s
  useEffect(() => {
    if (!browserOnline || !serverReachable) {
      // Start pinging
      pingIntervalRef.current = setInterval(checkServer, PING_INTERVAL_MS);
    } else {
      // Stop pinging when online
      if (pingIntervalRef.current) {
        clearInterval(pingIntervalRef.current);
        pingIntervalRef.current = null;
      }
    }

    return () => {
      if (pingIntervalRef.current) {
        clearInterval(pingIntervalRef.current);
        pingIntervalRef.current = null;
      }
    };
  }, [browserOnline, serverReachable, checkServer]);

  const isOnline = browserOnline && serverReachable;

  return { browserOnline, serverReachable, isOnline };
}
