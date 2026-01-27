import { useRive, useStateMachineInput } from '@rive-app/react-canvas';
import { useEffect, useState, useRef } from 'react';
import { TrackingData } from '../types';

interface RiveCharacterProps {
  trackingData: TrackingData | null;
  brightness: number;
  riveFile?: string;
  stateMachineName?: string;
}

export function RiveCharacter({
  trackingData,
  brightness,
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
  const isSleepyActive = useRef(false);

  // Force re-render when inputs change to update debug overlay
  const [, forceUpdate] = useState({});

  // Hysteresis counters to prevent flickering
  const lowBrightnessCounter = useRef(0);
  const normalBrightnessCounter = useRef(0);
  const FRAMES_REQUIRED = 3; // Require 3 consecutive frames (600ms) to change state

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

  // Combined state management with brightness priority
  useEffect(() => {
    const BRIGHTNESS_ENTER_THRESHOLD = 0.1; // 10% - enter sleepy
    const BRIGHTNESS_EXIT_THRESHOLD = 0.15; // 15% - exit sleepy (hysteresis)
    const isLowBrightness = brightness < BRIGHTNESS_ENTER_THRESHOLD;
    const isNormalBrightness = brightness > BRIGHTNESS_EXIT_THRESHOLD;

    console.log(`[Rive State] Brightness: ${(brightness * 100).toFixed(1)}%, isSleepyActive: ${isSleepyActive.current}, Tracking state: ${trackingData?.state || 'none'}`);

    // PRIORITY 1: Check brightness for sleepy state
    if (isLowBrightness && !isSleepyActive.current) {
      // Count consecutive low brightness frames
      lowBrightnessCounter.current++;
      normalBrightnessCounter.current = 0;

      if (lowBrightnessCounter.current >= FRAMES_REQUIRED) {
        // Entering sleepy state - save current state
        if (trackingData?.state && trackingData.state !== 'sleepy') {
          setPreviousState(trackingData.state);
          console.log(`[Rive State] Saving previous state: ${trackingData.state}`);
        }
        isSleepyActive.current = true;

        console.log('[Rive State] ⚠️  ENTERING SLEEPY STATE - OVERRIDING ALL OTHER STATES');

        // Activate sleepy state
        if (isSleepyInput) {
          isSleepyInput.value = true;
          console.log(`[Rive State] ✓ Setting isSleepy = true`);
        } else {
          console.error('[Rive State] ✗ isSleepyInput is null!');
        }

        // Deactivate all other states
        if (isScaredInput) {
          isScaredInput.value = false;
          console.log('[Rive State] ✓ Deactivated isScared');
        }
        if (isShyInput) {
          isShyInput.value = false;
          console.log('[Rive State] ✓ Deactivated isShy');
        }
        if (isAnnoyedInput) {
          isAnnoyedInput.value = false;
          console.log('[Rive State] ✓ Deactivated isAnnoyed');
        }
      }
    } else if (isNormalBrightness && isSleepyActive.current) {
      // Count consecutive normal brightness frames
      normalBrightnessCounter.current++;
      lowBrightnessCounter.current = 0;

      console.log(`[Rive State] Normal brightness detected (${normalBrightnessCounter.current}/${FRAMES_REQUIRED} frames)`);

      if (normalBrightnessCounter.current >= FRAMES_REQUIRED) {
        // Exiting sleepy state
        isSleepyActive.current = false;

        console.log('[Rive State] ⚠️  EXITING SLEEPY STATE');

        if (isSleepyInput) {
          isSleepyInput.value = false;
          console.log(`[Rive State] ✓ Setting isSleepy = false`);
        }

        // Don't restore previous state here - let the tracking data effect handle it
        console.log('[Rive State] Allowing tracking data to take over');
      }
    } else {
      // Reset counters if brightness is in the middle zone
      if (!isLowBrightness && brightness < BRIGHTNESS_EXIT_THRESHOLD && isSleepyActive.current) {
        // Stay in sleepy state
        normalBrightnessCounter.current = 0;
      } else if (!isNormalBrightness && brightness > BRIGHTNESS_ENTER_THRESHOLD && !isSleepyActive.current) {
        // Stay in normal state
        lowBrightnessCounter.current = 0;
      }
    }

    // PRIORITY 2: Update states from tracking data (ONLY if not sleepy)
    if (!trackingData) {
      console.log('[Rive State] No tracking data available');
      return;
    }

    if (isSleepyActive.current) {
      console.log('[Rive State] 🔒 Sleepy is active - BLOCKING tracking state updates');
      return;
    }

    console.log(`[Rive State] 📝 Applying tracking state: ${trackingData.state}`);

    // Reset all state inputs first
    if (isScaredInput) isScaredInput.value = false;
    if (isShyInput) isShyInput.value = false;
    if (isAnnoyedInput) isAnnoyedInput.value = false;

    // Set the active state
    switch (trackingData.state) {
      case 'scared':
        if (isScaredInput) {
          isScaredInput.value = true;
          console.log('[Rive State] ✓ Set isScared = true');
        } else {
          console.error('[Rive State] ✗ isScaredInput is null!');
        }
        break;
      case 'shy':
        if (isShyInput) {
          isShyInput.value = true;
          console.log('[Rive State] ✓ Set isShy = true');
        } else {
          console.error('[Rive State] ✗ isShyInput is null!');
        }
        break;
      case 'annoyed':
        if (isAnnoyedInput) {
          isAnnoyedInput.value = true;
          console.log('[Rive State] ✓ Set isAnnoyed = true');
        } else {
          console.error('[Rive State] ✗ isAnnoyedInput is null!');
        }
        break;
      case 'neutral':
        console.log('[Rive State] ✓ State is neutral, all inputs reset');
        break;
      default:
        console.log(`[Rive State] ⚠️  Unknown state: ${trackingData.state}`);
    }

    // Log final state of all inputs
    console.log('[Rive State] 📊 Final input values:', {
      isScared: isScaredInput?.value ?? 'null',
      isShy: isShyInput?.value ?? 'null',
      isAnnoyed: isAnnoyedInput?.value ?? 'null',
      isSleepy: isSleepyInput?.value ?? 'null',
    });

    // Force re-render to update debug overlay
    forceUpdate({});
  }, [brightness, trackingData?.state, isSleepyInput, isScaredInput, isShyInput, isAnnoyedInput, previousState, trackingData]);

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
          Active State: {isSleepyActive.current ? 'SLEEPY' : trackingData?.state || 'none'}
        </div>
        <div>Brightness: {(brightness * 100).toFixed(0)}%</div>
      </div>
    </div>
  );
}
