import { useEffect, useRef, useState, useCallback } from 'react';
import { TrackingData } from '../types';

interface UseTrackingSocketOptions {
  url?: string;
  reconnectInterval?: number;
  maxReconnectAttempts?: number;
}

interface UseTrackingSocketReturn {
  trackingData: TrackingData | null;
  fullData: any | null;
  isConnected: boolean;
  error: string | null;
  reconnect: () => void;
}

const DEFAULT_TRACKING_DATA: TrackingData = {
  headX: 0,
  headY: 0,
  headRotation: 0,
  eyeOpenLeft: 1,
  eyeOpenRight: 1,
  state: 'neutral',
};

export function useTrackingSocket(
  options: UseTrackingSocketOptions = {}
): UseTrackingSocketReturn {
  const {
    url = 'ws://localhost:8080',
    reconnectInterval = 3000,
    maxReconnectAttempts = 10,
  } = options;

  const [trackingData, setTrackingData] = useState<TrackingData | null>(null);
  const [fullData, setFullData] = useState<any | null>(null);
  const [isConnected, setIsConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const reconnectTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const connect = useCallback(() => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      return;
    }

    try {
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        console.log('WebSocket connected');
        setIsConnected(true);
        setError(null);
        reconnectAttemptsRef.current = 0;
      };

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);

          // Ignore keepalive messages
          if (data.type === 'keepalive') {
            return;
          }

          // Store full data for debugging and visualization
          setFullData(data);

          // Extract Rive data from backend payload
          if (data.rive) {
            setTrackingData(data.rive as TrackingData);
          } else {
            // Fallback to direct data if no nested rive object
            setTrackingData(data as TrackingData);
          }
        } catch (e) {
          console.error('Failed to parse tracking data:', e);
        }
      };

      ws.onerror = (event) => {
        console.error('WebSocket error:', event);
        setError('WebSocket connection error');
      };

      ws.onclose = (event) => {
        console.log('WebSocket closed:', event.code, event.reason);
        setIsConnected(false);
        wsRef.current = null;

        // Attempt reconnection
        if (reconnectAttemptsRef.current < maxReconnectAttempts) {
          reconnectAttemptsRef.current += 1;
          console.log(
            `Reconnecting... attempt ${reconnectAttemptsRef.current}/${maxReconnectAttempts}`
          );

          reconnectTimeoutRef.current = setTimeout(() => {
            connect();
          }, reconnectInterval);
        } else {
          setError('Max reconnection attempts reached');
        }
      };
    } catch (e) {
      console.error('Failed to create WebSocket:', e);
      setError('Failed to create WebSocket connection');
    }
  }, [url, reconnectInterval, maxReconnectAttempts]);

  const reconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
    }
    reconnectAttemptsRef.current = 0;

    if (wsRef.current) {
      wsRef.current.close();
    }

    connect();
  }, [connect]);

  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [connect]);

  return {
    trackingData: trackingData ?? DEFAULT_TRACKING_DATA,
    fullData,
    isConnected,
    error,
    reconnect,
  };
}
