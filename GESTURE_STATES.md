# Artwork States & Gesture Mapping

## 🎭 The 4 Artwork States

Your animated artwork responds to hand gestures with these emotional states:

### 1. **Neutral** (Default)
- **Trigger**: No gestures detected
- **Description**: The artwork's default, calm state when nothing is happening
- **Backend State**: `"neutral"`
- **Visual**: Green state indicator

### 2. **Shy**
- **Trigger**: 👏 Applause (both hands clapping)
- **Description**: Character becomes shy when receiving applause
- **Backend State**: `"shy"`
- **Visual**: Pink state indicator
- **Detection**: When both hands are close together and detected as clapping

### 3. **Scared**
- **Trigger**: 👊 Fist (closed hand)
- **Description**: Character gets scared when seeing a threatening fist
- **Backend State**: `"scared"`
- **Visual**: Red state indicator
- **Detection**: When hand is closed into a fist shape

### 4. **Annoyed**
- **Trigger**: 👋 Waving (open hand moving)
- **Description**: Character gets annoyed when someone waves at it
- **Backend State**: `"annoyed"`
- **Visual**: Orange state indicator
- **Detection**: When hand is open and moving side to side

## 🎯 State Priority Logic

The backend processes gestures in this priority order (highest to lowest):

```
1. SCARED (Fist)      - Highest priority
2. ANNOYED (Waving)   - Medium-high priority
3. SHY (Applause)     - Medium-low priority
4. NEUTRAL (Default)  - Lowest priority (fallback)
```

**Example**: If you're waving AND have a fist up, the system will show "scared" because fist has higher priority.

## 🔧 Technical Implementation

### Backend (main.py:162-176)

```python
# State detection logic
state = "neutral"  # Default

if left_gesture == "fist" or right_gesture == "fist":
    state = "scared"
elif left_gesture == "waving" or right_gesture == "waving":
    state = "annoyed"
elif clap_sm:
    state = "shy"
# else: state remains "neutral"
```

### Frontend Types (types.ts)

```typescript
export type TrackingState =
  | 'neutral'   // Default state
  | 'shy'       // Applause detected
  | 'scared'    // Fist detected
  | 'annoyed';  // Waving detected
```

### Hand Gesture Detection

The backend uses MediaPipe hand tracking (when available) to detect:

- **Fist**: All fingers curled down, hand closed
- **Open Hand**: All fingers extended, hand open
- **Waving**: Open hand + wrist movement detected
- **Clapping**: Both hands detected close together

## 🎨 Rive State Machine Configuration

Your Rive animation should have a state machine with these inputs:

### Number Inputs
- `headX` (Number): -1 to 1, horizontal head position
- `headY` (Number): -1 to 1, vertical head position
- `eyeOpenLeft` (Number): 0 to 1, left eye openness
- `eyeOpenRight` (Number): 0 to 1, right eye openness

### State Triggers (optional)
You can create triggers or transitions based on the state value:
- `neutral` → Default animation loop
- `shy` → Blushing/hiding animation
- `scared` → Frightened/cowering animation
- `annoyed` → Frustrated/irritated animation

## 📊 Data Flow

```
Camera
  ↓
MediaPipe Hand Tracking
  ↓
Gesture Recognition (fist/waving/clapping)
  ↓
State Priority Logic
  ↓
WebSocket (port 8080)
  ↓
React Frontend
  ↓
Rive State Machine
  ↓
Artwork Animation
```

## 🎮 Testing Your Gestures

### On the Webcam View

You'll see:
- **State Label**: Top-left corner, color-coded:
  - 🟢 Green = NEUTRAL
  - 🔴 Red = SCARED
  - 🟠 Orange = ANNOYED
  - 🌸 Pink = SHY

- **Gesture Instructions**: Bottom-left corner shows:
  - 👊 Fist → Scared
  - 👋 Wave → Annoyed
  - 👏 Clap → Shy

- **Tracking Visualization**:
  - Green circle around detected head
  - Eye dots showing eye detection
  - Crosshair showing exact head position

### Testing Each State

1. **Test Neutral**: Do nothing, hands down → should show "neutral"
2. **Test Scared**: Make a fist with either hand → should show "scared"
3. **Test Annoyed**: Open hand and wave side to side → should show "annoyed"
4. **Test Shy**: Clap your hands together → should show "shy"

## 🐛 Troubleshooting

### State not changing?
- Check WebSocket connection (should show 🟢 Connected)
- Verify hand tracking is working (look for console warnings)
- Make sure your gestures are clear and in camera view
- Try with better lighting

### Gesture not detected?
- **Fist**: Make sure all fingers are clearly curled
- **Waving**: Hand must be open AND moving
- **Clapping**: Both hands must be visible and close together

### State stuck on one value?
- Check backend console for gesture detection logs
- Look at debug panel for raw gesture values
- Verify smoothing thresholds aren't too aggressive

## 📝 Next Steps

1. **Configure Rive State Machine**:
   - Create 4 animation states in Rive
   - Set up transitions based on the state value
   - Test each animation independently

2. **Fine-tune Detection**:
   - Adjust gesture thresholds in `hands_tracking.py`
   - Modify smoothing parameters in `utils.py`
   - Change state priority order if needed

3. **Add Visual Feedback**:
   - Customize colors for each state
   - Add sound effects (optional)
   - Create smooth transitions between states

## 🎨 Rive Animation Tips

For best results:
- Make state transitions smooth (use blend times)
- Consider adding idle animations within each state
- Use the head position (headX/headY) to add subtle reactions
- Eye openness can enhance expressions
- Test with different gesture speeds and combinations
