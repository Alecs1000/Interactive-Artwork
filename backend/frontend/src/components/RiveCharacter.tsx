import { useRive, useStateMachineInput } from '@rive-app/react-canvas';
import { useEffect, useState } from 'react';
import { TrackingData } from '../types';

interface RiveCharacterProps {
  trackingData: TrackingData | null;
  riveFile?: string;
  stateMachineName?: string;
}

export function RiveCharacter({
  trackingData,
  riveFile = '/animated_artwork.riv',
  stateMachineName = 'State Machine 1',
}: RiveCharacterProps) {
  const { rive, RiveComponent } = useRive({
    src: riveFile,
    stateMachines: stateMachineName,
    autoplay: true,
  });

  // Get numeric state machine inputs
  const headXInput = useStateMachineInput(rive, stateMachineName, 'headX');
  const headYInput = useStateMachineInput(rive, stateMachineName, 'headY');
  const eyeOpenLeftInput = useStateMachineInput(rive, stateMachineName, 'eyeOpenLeft');
  const eyeOpenRightInput = useStateMachineInput(rive, stateMachineName, 'eyeOpenRight');

  // Get boolean state inputs (note: Rive file uses capital I and S)
  const isScaredInput = useStateMachineInput(rive, stateMachineName, 'IsScared');
  const isShyInput = useStateMachineInput(rive, stateMachineName, 'IsShy');
  const isAnnoyedInput = useStateMachineInput(rive, stateMachineName, 'IsAnnoyed');
  const isSleepyInput = useStateMachineInput(rive, stateMachineName, 'IsSleepy');

  // Debug: Log when Rive instance and state machine are ready
  useEffect(() => {
    if (rive) {
      console.log('[Rive Debug] ✓ Rive instance loaded');
    }
  }, [rive]);

  // Debug: Log input connections
  useEffect(() => {
    const connectedInputs = [headXInput, headYInput, eyeOpenLeftInput, eyeOpenRightInput, isScaredInput, isShyInput, isAnnoyedInput, isSleepyInput].filter(Boolean).length;
    console.log(`[Rive Debug] ${connectedInputs}/8 inputs connected`);
  }, [headXInput, headYInput, eyeOpenLeftInput, eyeOpenRightInput, isScaredInput, isShyInput, isAnnoyedInput, isSleepyInput]);

  // Track previous state to restore when brightness returns to normal
  const [previousState, setPreviousState] = useState<string>('neutral');

  // Force re-render when inputs change to update debug overlay
  const [, forceUpdate] = useState({});

  // Update numeric Rive inputs when tracking data changes
  useEffect(() => {
    if (!trackingData) return;

    try {
      let updated = false;
      if (headXInput) {
        headXInput.value = trackingData.headX;
        updated = true;
      }
      if (headYInput) {
        headYInput.value = trackingData.headY;
        updated = true;
      }
      if (eyeOpenLeftInput) {
        eyeOpenLeftInput.value = trackingData.eyeOpenLeft;
        updated = true;
      }
      if (eyeOpenRightInput) {
        eyeOpenRightInput.value = trackingData.eyeOpenRight;
        updated = true;
      }

      if (updated) {
        console.log('[Rive Numeric] Updated inputs:', {
          headX: trackingData.headX.toFixed(2),
          headY: trackingData.headY.toFixed(2),
          eyeOpenLeft: trackingData.eyeOpenLeft.toFixed(2),
          eyeOpenRight: trackingData.eyeOpenRight.toFixed(2),
        });
      }
    } catch (error) {
      console.error('[Rive Numeric] Error updating inputs:', error);
    }
  }, [trackingData, headXInput, headYInput, eyeOpenLeftInput, eyeOpenRightInput]);

  // Update Rive state inputs based only on trackingData.state
  useEffect(() => {
    if (!trackingData) return;

    // Reset all state inputs first
    if (isScaredInput) isScaredInput.value = false;
    if (isShyInput) isShyInput.value = false;
    if (isAnnoyedInput) isAnnoyedInput.value = false;
    if (isSleepyInput) isSleepyInput.value = false;

    // Set the active state
    switch (trackingData.state) {
      case 'scared':
        if (isScaredInput) isScaredInput.value = true;
        break;
      case 'shy':
        if (isShyInput) isShyInput.value = true;
        break;
      case 'annoyed':
        if (isAnnoyedInput) isAnnoyedInput.value = true;
        break;
      case 'sleepy':
        if (isSleepyInput) isSleepyInput.value = true;
        break;
      case 'neutral':
        // All inputs already reset
        break;
      default:
        // Unknown state, do nothing
        break;
    }
  }, [trackingData, isScaredInput, isShyInput, isAnnoyedInput, isSleepyInput]);

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative' }}>
      <RiveComponent />

      {/* Debug overlay */}
      <div style={{
        position: 'absolute',
        top: '10px',
        left: '10px',
        background: 'rgba(0,0,0,0.7)',
        color: 'white',
        padding: '10px',
        borderRadius: '5px',
        fontSize: '12px',
        fontFamily: 'monospace',
        pointerEvents: 'none',
      }}>
        <div>Rive Loaded: {rive ? '✓' : '✗'}</div>
        <div>Playing: {rive?.isPlaying ? '✓' : '✗'}</div>
        <div>Inputs Connected:</div>
        <div style={{ marginLeft: '10px' }}>
          isScared: {isScaredInput ? `✓ (${isScaredInput.value})` : '✗'}
        </div>
        <div style={{ marginLeft: '10px' }}>
          isShy: {isShyInput ? `✓ (${isShyInput.value})` : '✗'}
        </div>
        <div style={{ marginLeft: '10px' }}>
          isAnnoyed: {isAnnoyedInput ? `✓ (${isAnnoyedInput.value})` : '✗'}
        </div>
        <div style={{ marginLeft: '10px' }}>
          isSleepy: {isSleepyInput ? `✓ (${isSleepyInput.value})` : '✗'}
        </div>
        <div style={{ marginTop: '10px' }}>
          Active State: {trackingData?.state || 'none'}
        </div>
      </div>
    </div>
  );
}
