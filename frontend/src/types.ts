export interface TrackingData {
  headX: number;
  headY: number;
  headRotation: number;
  eyeOpenLeft: number;
  eyeOpenRight: number;
  state: TrackingState;
}

export type TrackingState =
  | 'neutral'   // Default state - nothing happening
  | 'shy'       // Applause detected
  | 'scared'    // Fist detected
  | 'annoyed'   // Waving detected
  | 'sleepy';   // Low brightness detected

export interface RiveInputs {
  headX: number;
  headY: number;
  eyeOpenLeft: number;
  eyeOpenRight: number;
}
