import { useEffect } from 'react';
import { useTrackingSocket } from './hooks/useTrackingSocket';
import { RiveCharacter } from './components/RiveCharacter';
import { WebcamView } from './components/WebcamView';
import './App.css';

function App() {
  const { trackingData, fullData, isConnected, error, reconnect } = useTrackingSocket();

  return (
    <div className="app">
      <header className="status-bar">
        <div className={`connection-status ${isConnected ? 'connected' : 'disconnected'}`}>
          {isConnected ? '🟢 Connected' : '🔴 Disconnected'}
        </div>
        {error && (
          <button className="reconnect-btn" onClick={reconnect}>
            Reconnect
          </button>
        )}
      </header>

      <main className="split-container">
        <div className="left-panel">
          <WebcamView
            trackingData={trackingData}
            fullData={fullData}
          />

          {trackingData && (
            <div className="debug-panel">
              <h3>Tracking Data</h3>
              <div className="debug-grid">
                <div className="debug-value">
                  <span>Head (X, Y):</span>
                  <span>
                    {trackingData.state === 'annoyed'
                      ? 'N/A'
                      : `${(((trackingData.headX + 1) / 2) * 100).toFixed(1)}, ${(((trackingData.headY + 1) / 2) * 100).toFixed(1)}`}
                  </span>
                </div>
                <div className="debug-value">
                  <span>Brightness:</span>
                  <span>{trackingData.brightness !== undefined ? (trackingData.brightness) + '%' : 'N/A'}</span>
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="right-panel">
          <div className="artwork-label">Animated Artwork</div>
          {trackingData ? (
            <RiveCharacter trackingData={trackingData} />
          ) : (
            <div style={{ padding: '20px', background: '#f0f0f0', borderRadius: '8px' }}>
              Waiting for tracking data...
            </div>
          )}
        </div>
      </main>
    </div>
  );
}

export default App;
