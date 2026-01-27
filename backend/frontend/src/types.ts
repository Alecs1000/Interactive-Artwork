export interface TrackingData {
  headX: number;
  headY: number;
  headRotation: number;
  eyeOpenLeft: number;
  eyeOpenRight: number;
  state: TrackingState;
  brightness?: number;
}

export type TrackingState =
  | 'neutral'   // Default state - nothing happening
  | 'shy'       // Waving detected
  | 'scared'    // Fist detected
  | 'annoyed'   // No face detected
  | 'sleepy';   // Low brightness detected

export interface RiveInputs {
  headX: number;
  headY: number;
  eyeOpenLeft: number;
  eyeOpenRight: number;
}
