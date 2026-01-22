# Animated Artwork - Interactive Camera Tracking Project

An interactive artwork that uses computer vision to track hand gestures and facial movements, displaying them through a Rive animation controlled via WebSocket communication.

## 🏗️ Architecture

### Backend (Python)
- **Camera Tracking**: MediaPipe for hand and face detection
- **Computer Vision**: OpenCV for video capture and processing
- **WebSocket Server**: Real-time data streaming on `ws://localhost:8080`
- **Features**:
  - Hand gesture recognition (fist, waving, applause)
  - Face and eye position tracking
  - Brightness detection
  - Temporal smoothing for stable tracking

### Frontend (React + TypeScript)
- **UI Framework**: React with Vite
- **Animation**: Rive state machine integration
- **Real-time Updates**: WebSocket client for live tracking data
- **Features**:
  - Live connection status
  - Debug panel showing tracking values
  - Responsive Rive character animation

### Data Flow
```
Camera → MediaPipe → Python Processing → WebSocket → React → Rive Animation
```

## 🚀 Quick Start

### Prerequisites
- Python 3.13+ installed
- Node.js and npm installed
- Webcam/camera access

### Installation

Dependencies are already installed, but if needed:

```bash
# Backend dependencies
cd backend
pip3 install -r requirements.txt

# Frontend dependencies
cd ../frontend
npm install
```

### Running the Application

**Option 1: Using startup scripts (recommended)**

Open two terminal windows:

Terminal 1 - Backend:
```bash
chmod +x start_backend.sh
./start_backend.sh
```

Terminal 2 - Frontend:
```bash
chmod +x start_frontend.sh
./start_frontend.sh
```

**Option 2: Manual startup**

Terminal 1 - Backend:
```bash
cd backend
python3 main.py
```

Terminal 2 - Frontend:
```bash
cd frontend
npm run dev
```

### Access the Application

1. Backend WebSocket: `ws://localhost:8080`
2. Frontend UI: `http://localhost:5173`

## 📊 Data Format

The backend sends tracking data in this format:

```json
{
  "frame": 12345,
  "timestamp": "2026-01-22T15:30:00.000",
  "brightness": 0.65,
  "eyes_detected": true,
  "left_hand": { "present": true, "gesture": "waving", ... },
  "right_hand": { "present": true, "gesture": "idle", ... },
  "applause": false,
  "rive": {
    "headX": 0.15,
    "headY": -0.23,
    "headRotation": 0.0,
    "eyeOpenLeft": 1.0,
    "eyeOpenRight": 1.0,
    "state": "engaged"
  }
}
```

## 🎮 Rive State Machine

The Rive animation (`animated_artwork.riv`) should have a state machine named "State Machine 1" with these inputs:

- `headX` (Number): Horizontal head position (-1 to 1)
- `headY` (Number): Vertical head position (-1 to 1)
- `eyeOpenLeft` (Number): Left eye openness (0 to 1)
- `eyeOpenRight` (Number): Right eye openness (0 to 1)

States: `idle`, `engaged`, `looking_left`, `looking_right`, `looking_up`, `looking_down`, `away`

## 📁 Project Structure

```
.
├── backend/
│   ├── core/
│   │   ├── brightness.py       # Brightness calculation
│   │   ├── face_tracking.py    # Face detection logic
│   │   ├── hands_tracking.py   # Hand gesture recognition
│   │   └── utils.py            # Helper functions
│   ├── communication/          # WebSocket utilities
│   ├── main.py                 # Main backend entry point
│   └── requirements.txt        # Python dependencies
├── frontend/
│   ├── public/
│   │   └── animated_artwork.riv  # Rive animation file
│   ├── src/
│   │   ├── components/
│   │   │   └── RiveCharacter.tsx  # Rive integration
│   │   ├── hooks/
│   │   │   └── useTrackingSocket.ts  # WebSocket hook
│   │   ├── App.tsx             # Main React component
│   │   └── types.ts            # TypeScript types
│   └── package.json            # Node dependencies
├── start_backend.sh            # Backend startup script
├── start_frontend.sh           # Frontend startup script
└── README.md                   # This file
```

## 🔧 Configuration

### Backend (main.py)
- `WS_PORT = 8080` - WebSocket port
- `TARGET_FPS = 30` - Processing frame rate
- `SMOOTHING_FRAMES` - Temporal smoothing window

### Frontend (useTrackingSocket.ts)
- `url = 'ws://localhost:8080'` - WebSocket URL
- `reconnectInterval = 3000` - Reconnection delay (ms)
- `maxReconnectAttempts = 10` - Max reconnection tries

## 🐛 Troubleshooting

**Backend won't start:**
- Check camera permissions
- Verify Python dependencies: `pip3 list | grep mediapipe`
- Try different camera index in `main.py`

**Frontend can't connect:**
- Ensure backend is running first
- Check WebSocket URL matches backend port
- Check browser console for errors

**Rive animation not working:**
- Verify state machine name matches "State Machine 1"
- Check input names in Rive file match code
- Open browser dev tools to see data flow

## 📝 Development

### Building for Production
```bash
cd frontend
npm run build
```

### Linting
```bash
cd frontend
npm run lint
```

## 🎯 Next Steps

- [ ] Fine-tune gesture detection thresholds
- [ ] Add more gesture types
- [ ] Implement eye blink detection
- [ ] Add recording/playback functionality
- [ ] Create calibration interface
- [ ] Add multiple Rive character support

## 📄 License

Educational project for IxD Programming course.
