import { useEffect, useRef, useState } from 'react';
import { TrackingData } from '../types';

interface WebcamViewProps {
  showControls?: boolean;
  trackingData?: TrackingData | null;
  fullData?: any;
  onBrightnessChange?: (brightness: number) => void;
}

export function WebcamView({ showControls = false, trackingData, fullData, onBrightnessChange }: WebcamViewProps) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let stream: MediaStream | null = null;

    const startWebcam = async () => {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          video: {
            width: { ideal: 1280 },
            height: { ideal: 720 },
            facingMode: 'user'
          },
          audio: false
        });

        if (videoRef.current) {
          videoRef.current.srcObject = stream;
          setIsLoading(false);
        }
      } catch (err) {
        console.error('Error accessing webcam:', err);
        setError('Could not access webcam. Please check permissions.');
        setIsLoading(false);
      }
    };

    startWebcam();

    return () => {
      if (stream) {
        stream.getTracks().forEach(track => track.stop());
      }
    };
  }, []);

  // Draw tracking visualization
  useEffect(() => {
    if (!canvasRef.current || !videoRef.current || !trackingData) return;

    const canvas = canvasRef.current;
    const video = videoRef.current;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const drawTracking = () => {
      // Match canvas size to video
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;

      // Clear canvas
      ctx.clearRect(0, 0, canvas.width, canvas.height);

      const w = canvas.width;
      const h = canvas.height;

      // Convert normalized coordinates (-1 to 1) to pixel coordinates for face
      const headX = ((trackingData.headX + 1) / 2) * w;
      const headY = ((trackingData.headY + 1) / 2) * h;

      // Draw head position indicator (GREEN - Face Tracking)
      ctx.strokeStyle = '#00ff00';
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(headX, headY, 40, 0, 2 * Math.PI);
      ctx.stroke();

      // Draw crosshair at head position
      ctx.beginPath();
      ctx.moveTo(headX - 20, headY);
      ctx.lineTo(headX + 20, headY);
      ctx.moveTo(headX, headY - 20);
      ctx.lineTo(headX, headY + 20);
      ctx.stroke();

      // Label for face tracker with background
      ctx.fillStyle = 'rgba(0, 255, 0, 0.3)';
      ctx.fillRect(headX - 25, headY - 65, 50, 18);
      ctx.fillStyle = '#00ff00';
      ctx.font = 'bold 12px monospace';
      ctx.fillText('FACE', headX - 20, headY - 52);

      // Draw eyes (simplified - just show if detected)
      if (trackingData.eyeOpenLeft > 0.5 && trackingData.eyeOpenRight > 0.5) {
        const eyeY = headY - 10;
        const eyeSpacing = 30;

        // Left eye
        ctx.fillStyle = trackingData.eyeOpenLeft > 0.8 ? '#00ff00' : '#ffff00';
        ctx.beginPath();
        ctx.arc(headX - eyeSpacing, eyeY, 8, 0, 2 * Math.PI);
        ctx.fill();

        // Right eye
        ctx.fillStyle = trackingData.eyeOpenRight > 0.8 ? '#00ff00' : '#ffff00';
        ctx.beginPath();
        ctx.arc(headX + eyeSpacing, eyeY, 8, 0, 2 * Math.PI);
        ctx.fill();
      }

      // Draw hand positions if available from fullData
      if (fullData?.left_hand?.present && fullData.left_hand.x && fullData.left_hand.y) {
        const leftHandX = fullData.left_hand.x * w;
        const leftHandY = fullData.left_hand.y * h;

        // Get gesture color
        let handColor = '#ffffff';
        if (fullData.left_hand.gesture === 'fist') handColor = '#ff0000';
        else if (fullData.left_hand.gesture === 'waving') handColor = '#ff9800';
        else if (fullData.left_hand.gesture === 'idle') handColor = '#00ff00';

        // Draw left hand indicator
        ctx.strokeStyle = handColor;
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.arc(leftHandX, leftHandY, 30, 0, 2 * Math.PI);
        ctx.stroke();

        // Draw raw gesture indicators
        const rawFist = fullData.left_hand.raw_fist ? 'F' : '-';
        const rawOpen = fullData.left_hand.raw_open ? 'O' : '-';
        const rawMoving = fullData.left_hand.raw_moving ? 'M' : '-';

        // Label with raw state
        ctx.fillStyle = 'rgba(0, 0, 0, 0.7)';
        ctx.fillRect(leftHandX - 30, leftHandY - 55, 60, 35);

        ctx.fillStyle = handColor;
        ctx.font = 'bold 14px monospace';
        ctx.fillText('LEFT', leftHandX - 25, leftHandY - 40);
        ctx.font = '11px monospace';
        ctx.fillText(`[${rawFist}${rawOpen}${rawMoving}]`, leftHandX - 20, leftHandY - 25);
      }

      if (fullData?.right_hand?.present && fullData.right_hand.x && fullData.right_hand.y) {
        const rightHandX = fullData.right_hand.x * w;
        const rightHandY = fullData.right_hand.y * h;

        // Get gesture color
        let handColor = '#ffffff';
        if (fullData.right_hand.gesture === 'fist') handColor = '#ff0000';
        else if (fullData.right_hand.gesture === 'waving') handColor = '#ff9800';
        else if (fullData.right_hand.gesture === 'idle') handColor = '#00ff00';

        // Draw right hand indicator
        ctx.strokeStyle = handColor;
        ctx.lineWidth = 3;
        ctx.beginPath();
        ctx.arc(rightHandX, rightHandY, 30, 0, 2 * Math.PI);
        ctx.stroke();

        // Draw raw gesture indicators
        const rawFist = fullData.right_hand.raw_fist ? 'F' : '-';
        const rawOpen = fullData.right_hand.raw_open ? 'O' : '-';
        const rawMoving = fullData.right_hand.raw_moving ? 'M' : '-';

        // Label with raw state
        ctx.fillStyle = 'rgba(0, 0, 0, 0.7)';
        ctx.fillRect(rightHandX - 30, rightHandY - 55, 60, 35);

        ctx.fillStyle = handColor;
        ctx.font = 'bold 14px monospace';
        ctx.fillText('RIGHT', rightHandX - 25, rightHandY - 40);
        ctx.font = '11px monospace';
        ctx.fillText(`[${rawFist}${rawOpen}${rawMoving}]`, rightHandX - 20, rightHandY - 25);
      }

      // Draw state label with color coding
      let stateColor = '#00ff00';
      switch (trackingData.state) {
        case 'scared': stateColor = '#ff0000'; break;
        case 'annoyed': stateColor = '#ff9800'; break;
        case 'shy': stateColor = '#ff69b4'; break;
        case 'neutral': stateColor = '#00ff00'; break;
      }

      ctx.fillStyle = stateColor;
      ctx.font = 'bold 18px monospace';
      ctx.fillText(`State: ${trackingData.state.toUpperCase()}`, 10, 30);

      // Draw coordinates
      ctx.fillStyle = '#00ff00';
      ctx.font = '12px monospace';
      ctx.fillText(`X: ${trackingData.headX.toFixed(2)}`, 10, 55);
      ctx.fillText(`Y: ${trackingData.headY.toFixed(2)}`, 10, 75);

      // Draw gesture instructions
      ctx.fillStyle = 'rgba(0, 0, 0, 0.7)';
      ctx.fillRect(10, h - 120, 250, 110);

      ctx.fillStyle = '#ffffff';
      ctx.font = 'bold 13px monospace';
      ctx.fillText('Gesture Controls:', 15, h - 100);
      ctx.font = '11px monospace';
      ctx.fillText('👊 Fist → SCARED', 15, h - 80);
      ctx.fillText('👋 Wave (move hand) → ANNOYED', 15, h - 60);
      ctx.fillText('👏 Clap → SHY', 15, h - 40);
      ctx.fillText('🟢 Green = Face tracking', 15, h - 20);
      ctx.fillText('[F=Fist O=Open M=Moving]', 15, h - 5);
    };

    const interval = setInterval(drawTracking, 33); // ~30fps

    return () => clearInterval(interval);
  }, [trackingData, fullData]);

  // Brightness detection with logging and smoothing
  useEffect(() => {
    if (!canvasRef.current || !videoRef.current || !onBrightnessChange) return;

    const video = videoRef.current;
    let brightnessHistory: number[] = [];
    const HISTORY_SIZE = 5; // 5 samples = 1 second at 200ms intervals

    const detectBrightness = () => {
      if (video.readyState !== video.HAVE_ENOUGH_DATA) return;

      // Create a temporary canvas for brightness sampling
      const tempCanvas = document.createElement('canvas');
      const tempCtx = tempCanvas.getContext('2d');
      if (!tempCtx) return;

      // Sample at reduced resolution for performance
      const sampleWidth = 160;
      const sampleHeight = 120;
      tempCanvas.width = sampleWidth;
      tempCanvas.height = sampleHeight;

      // Draw video frame to temp canvas
      tempCtx.drawImage(video, 0, 0, sampleWidth, sampleHeight);

      // Get image data
      const imageData = tempCtx.getImageData(0, 0, sampleWidth, sampleHeight);
      const data = imageData.data;

      // Calculate average brightness
      let totalBrightness = 0;
      const pixelCount = sampleWidth * sampleHeight;

      for (let i = 0; i < data.length; i += 4) {
        const r = data[i];
        const g = data[i + 1];
        const b = data[i + 2];
        // Calculate perceived brightness using standard formula (0-1 scale)
        const brightness = (0.299 * r + 0.587 * g + 0.114 * b) / 255;
        totalBrightness += brightness;
      }

      const instantBrightness = totalBrightness / pixelCount;

      // Add to history and smooth
      brightnessHistory.push(instantBrightness);
      if (brightnessHistory.length > HISTORY_SIZE) {
        brightnessHistory.shift();
      }

      // Calculate smoothed average
      const smoothedBrightness = brightnessHistory.reduce((a, b) => a + b, 0) / brightnessHistory.length;

      // Log brightness values for debugging
      console.log(`[Brightness] Instant: ${(instantBrightness * 100).toFixed(1)}%, Smoothed: ${(smoothedBrightness * 100).toFixed(1)}%, Threshold: 10%`);

      onBrightnessChange(smoothedBrightness);
    };

    const brightnessInterval = setInterval(detectBrightness, 200); // Check every 200ms

    return () => {
      clearInterval(brightnessInterval);
      brightnessHistory = [];
    };
  }, [onBrightnessChange]);

  return (
    <div className="webcam-container">
      {isLoading && (
        <div className="webcam-loading">
          <div className="spinner"></div>
          <p>Starting webcam...</p>
        </div>
      )}

      {error && (
        <div className="webcam-error">
          <p>{error}</p>
        </div>
      )}

      <div className="video-wrapper" style={{ display: isLoading ? 'none' : 'block' }}>
        <video
          ref={videoRef}
          autoPlay
          playsInline
          muted
          controls={showControls}
          className="webcam-video"
        />
        <canvas
          ref={canvasRef}
          className="tracking-overlay"
        />
      </div>

      <div className="webcam-label">
        Live Camera Feed
        {trackingData && <span className="tracking-indicator"> • Tracking Active</span>}
      </div>
    </div>
  );
}
