import { useState } from 'react';
import { useTrackingSocket } from './hooks/useTrackingSocket';
import { RiveCharacter } from './components/RiveCharacter';
import { WebcamView } from './components/WebcamView';
import './App.css';

function App() {
  const { trackingData, fullData, isConnected, error, reconnect } = useTrackingSocket();
  const [brightness, setBrightness] = useState<number>(1.0);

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
        {trackingData && (
          <div className="tracking-state">State: {trackingData.state}</div>
        )}
      </header>

      <main className="split-container">
        <div className="left-panel">
          <WebcamView
            trackingData={trackingData}
            fullData={fullData}
            onBrightnessChange={setBrightness}
          />

          {trackingData && (
            <div className="debug-panel">
              <h3>Tracking Data</h3>
              <div className="debug-grid">
                <div className="debug-value">
                  <span>Head X:</span>
                  <span>{trackingData.headX.toFixed(2)}</span>
                </div>
                <div className="debug-value">
                  <span>Head Y:</span>
                  <span>{trackingData.headY.toFixed(2)}</span>
                </div>
                <div className="debug-value">
                  <span>Eye Open Left:</span>
                  <span>{trackingData.eyeOpenLeft.toFixed(2)}</span>
                </div>
                <div className="debug-value">
                  <span>Eye Open Right:</span>
                  <span>{trackingData.eyeOpenRight.toFixed(2)}</span>
                </div>
              </div>
            </div>
          )}
        </div>

        <div className="right-panel">
          <div className="artwork-label">Animated Artwork</div>
          {trackingData ? (
            <RiveCharacter trackingData={trackingData} brightness={brightness} />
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
