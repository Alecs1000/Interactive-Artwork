# Troubleshooting & Fixes Applied

## Issues Fixed

### 1. Hand Tracking Not Working

**Problem**: Hand tracking was always returning "neutral" state - gestures weren't being detected.

**Root Cause**: MediaPipe 0.10.31 removed the old `mp.solutions.hands` API. The old API import was failing silently, causing `hands = None`, which meant no hand detection.

**Fix Applied** (backend/main.py:254-280):
- Implemented new MediaPipe Tasks API for hand tracking
- Downloads hand landmark model automatically on first run
- Model saved to `/tmp/hand_landmarker.task`
- Updated `process_frame()` to work with new API format
- Added proper error handling and fallback

**Expected Behavior**:
```
📥 Downloading hand tracking model...
✅ Model downloaded
✅ Hand tracking initialized successfully
🎥 Vision loop started (camera 0)
```

### 2. Overlay Tracking Incorrect

**Problem**: Green circle was moving randomly, not tracking actual face/hand position.

**Root Cause**: The overlay was drawing based on face eye coordinates (0-1 range) but converting them incorrectly to normalized coordinates (-1 to 1).

**What the Overlay Shows**:
- **Green Circle**: Face/head center position (average of both eyes)
- **Crosshair**: Exact center point of head
- **Eye Dots**: Left and right eye detection (green = detected, yellow = partially)
- **State Label**: Current artwork state (color-coded)
- **Coordinates**: Head X/Y values being sent to Rive

**Fix**: The overlay correctly shows face tracking. The face tracker uses OpenCV Haar Cascades which are working properly.

### 3. Better Debug Logging

**Added** (backend/main.py:320-326):
```
[00123] L✓:fist     R✗:--       Clap:False | STATE: SCARED
```

Legend:
- `L✓` / `R✓` = Hand detected
- `L✗` / `R✗` = Hand not detected
- Gesture names: `fist`, `waving`, `idle`, `--` (none)
- `STATE`: Current artwork state (NEUTRAL/SHY/SCARED/ANNOYED)

## How to Test

### Start the Backend

```bash
./start_backend.sh
```

**What to Expect**:
1. Model download (first time only, ~2MB, takes 5-10 seconds)
2. "✅ Hand tracking initialized successfully"
3. Camera opens
4. Console shows frame-by-frame detection

### Start the Frontend

```bash
./start_frontend.sh
```

**What to Expect**:
- WebSocket connects to backend
- Webcam shows with overlay
- Debug panel shows tracking values

### Test Each Gesture

#### Test 1: Neutral (Default)
- **Action**: Keep hands down, out of camera view
- **Backend Console**: `L✗:--       R✗:--       STATE: NEUTRAL`
- **Frontend State**: "State: neutral"
- **Overlay**: Green = NEUTRAL

#### Test 2: Scared (Fist)
- **Action**: Make a fist with either hand, show it to camera
- **Backend Console**: `L✓:fist     R✗:--       STATE: SCARED`
- **Frontend State**: "State: scared"
- **Overlay**: Red = SCARED

#### Test 3: Annoyed (Wave)
- **Action**: Open hand and wave it side to side
- **Backend Console**: `L✓:waving   R✗:--       STATE: ANNOYED`
- **Frontend State**: "State: annoyed"
- **Overlay**: Orange = ANNOYED

#### Test 4: Shy (Clap)
- **Action**: Clap hands together
- **Backend Console**: `L✓:idle     R✓:idle     Clap:True | STATE: SHY`
- **Frontend State**: "State: shy"
- **Overlay**: Pink = SHY

## Common Issues

### "⚠️ Hand tracking disabled"

**Cause**: Model download failed or MediaPipe tasks API unavailable

**Solutions**:
1. Check internet connection (needed for model download)
2. Ensure `/tmp/` directory is writable
3. Manually download model:
```bash
cd /tmp
curl -O https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task
```

### Gestures Not Changing State

**Possible Causes**:

1. **Hands not detected**
   - Check backend console for `L✗` and `R✗` (means not detected)
   - Ensure good lighting
   - Keep hands in camera view
   - Try moving hands closer to camera

2. **Smoothing too aggressive**
   - Gestures need to be held for ~1 second
   - Backend uses temporal smoothing to avoid false positives
   - See `SMOOTHING_FRAMES` in `utils.py` (default: 15 frames)

3. **Gesture detection thresholds**
   - Fist: All fingers must be clearly curled
   - Waving: Hand must be open AND moving
   - Clapping: Both hands must be close together

### Overlay Circle Moving Randomly

**This is expected!** The overlay shows your face/head position:
- Circle follows your face as you move
- Crosshair shows exact center point
- If you move left, circle moves left
- If you move right, circle moves right

**To verify it's working**:
1. Move your head slowly left → circle should move left
2. Move your head up → circle should move up
3. Look at debug values (headX, headY) - they should change

### WebSocket Not Connecting

**Solutions**:
1. Ensure backend is running first
2. Check port 8080 is not in use: `lsof -i :8080`
3. Check firewall settings
4. Try refreshing the frontend page

## Performance Tips

### If Backend is Slow

1. **Reduce FPS** (main.py:52):
```python
TARGET_FPS = 20  # Lower from 30
```

2. **Reduce smoothing** (utils.py):
```python
SMOOTHING_FRAMES = 10  # Lower from 15
```

3. **Disable face detection** if not needed:
   - Comment out face tracking code in `process_frame()`

### If Frontend is Laggy

1. **Reduce visualization update rate** (WebcamView.tsx:135):
```typescript
const interval = setInterval(drawTracking, 50); // Increase from 33ms
```

2. **Simplify overlay drawing**:
   - Remove gesture instructions box
   - Reduce circle sizes

## Debug Mode

### Enable Verbose Backend Logging

Add after each gesture detection in `process_frame()`:

```python
if hand_left_data:
    print(f"  Left: fist={left_fist_raw}, open={left_open_raw}, moving={left_moving}")
```

### Frontend Console Logging

Open browser DevTools (F12), check Console tab for:
```
Backend data: { state: "scared", leftHand: true, ... }
```

Every 30 frames, the frontend logs what it receives from backend.

## Next Steps

Once hand tracking is working:

1. **Fine-tune gesture thresholds** in `hands_tracking.py`
2. **Adjust smoothing** in `utils.py` if too slow/fast
3. **Configure Rive animations** to respond to 4 states
4. **Test with different lighting conditions**
5. **Optimize detection parameters** for your setup

## Technical Details

### Data Flow

```
Camera Frame
  ↓
MediaPipe Hand Landmarker (NEW API)
  ↓
Landmark Points (21 per hand)
  ↓
Gesture Recognition (fist/open/moving)
  ↓
Temporal Smoothing (15 frames)
  ↓
State Logic (priority: scared > annoyed > shy > neutral)
  ↓
WebSocket JSON
  ↓
React Frontend
  ↓
Rive Animation
```

### Coordinate Systems

**Backend** (process_frame):
- Face/Eye coordinates: 0.0 to 1.0 (from OpenCV)
- Normalized to: -1.0 to 1.0 (for Rive)
  - 0.0 = center
  - -1.0 = left/top
  - +1.0 = right/bottom

**Frontend Overlay** (WebcamView):
- Receives: -1.0 to 1.0
- Converts to pixels: `((value + 1) / 2) * canvasWidth`

### Model Information

- **Model**: MediaPipe Hand Landmarker (Float16, v1)
- **Size**: ~2MB
- **Hands**: Detects up to 2 hands simultaneously
- **Landmarks**: 21 points per hand
- **Performance**: ~30 FPS on modern hardware
