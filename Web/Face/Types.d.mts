export type FaceShape =
    | 'browDownLeft' | 'browDownRight' | 'browInnerUp' | 'browOuterUpLeft'
    | 'browOuterUpRight' | 'cheekPuff' | 'cheekSquintLeft' | 'cheekSquintRight'
    | 'eyeBlinkLeft' | 'eyeBlinkRight' | 'eyeLookDownLeft' | 'eyeLookDownRight'
    | 'eyeLookInLeft' | 'eyeLookInRight' | 'eyeLookOutLeft' | 'eyeLookOutRight'
    | 'eyeLookUpLeft' | 'eyeLookUpRight' | 'eyeSquintLeft' | 'eyeSquintRight'
    | 'eyeWideLeft' | 'eyeWideRight' | 'jawForward' | 'jawLeft'
    | 'jawOpen' | 'jawRight' | 'mouthClose' | 'mouthDimpleLeft'
    | 'mouthDimpleRight' | 'mouthFrownLeft' | 'mouthFrownRight' | 'mouthFunnel'
    | 'mouthLeft' | 'mouthLowerDownLeft' | 'mouthLowerDownRight' | 'mouthPressLeft'
    | 'mouthPressRight' | 'mouthPucker' | 'mouthRight' | 'mouthRollLower'
    | 'mouthRollUpper' | 'mouthShrugLower' | 'mouthShrugUpper' | 'mouthSmileLeft'
    | 'mouthSmileRight' | 'mouthStretchLeft' | 'mouthStretchRight' | 'mouthUpperUpLeft'
    | 'mouthUpperUpRight' | 'noseSneerLeft' | 'noseSneerRight' | 'tongueOut';

/** [yaw, pitch] in radians; positive to the character's left and up. */
export type FaceAim = readonly [number, number] | Float32Array | Float64Array;
export interface FaceMood {
    joy?: number;
    anger?: number;
    sadness?: number;
    fear?: number;
    surprise?: number;
    disgust?: number;
}
export interface FaceInput {
    mood?: FaceMood;
    energy?: number;
    unevenness?: number;
    attention?: number;
    listener?: FaceAim;
    carried?: FaceAim;
    /** Optional recording playhead in seconds, at the end of this step. */
    time?: number;
}
export interface FaceFrame {
    weights: Record<FaceShape, number>;
    headYaw: number;
    headPitch: number;
    headRoll: number;
    eyeYaw: number;
    eyePitch: number;
    breath: number;
    level: number;
    probabilities: Float32Array;
    time: number | null;
}
export const faceLips: readonly [
    'rest', 'closed', 'tuck', 'tongue', 'ridge', 'hiss', 'hush', 'back',
    'glide', 'curl', 'ah', 'eh', 'ee', 'oh', 'oo', 'uh'
];
export interface FaceClip {
    duration: number;
    aligned: boolean;
    words: {text: string; start: number; end: number}[];
    sounds: {word: number; lip: typeof faceLips[number]; start: number; end: number}[];
}
export interface Face {
    step(dt: number, input?: FaceInput): FaceFrame;
    speak(pcm: Float32Array, sampleRate: number, options?: {text?: string; language?: string}): FaceClip;
    hear(pcm: Float32Array, sampleRate: number): void;
    glance(aim: FaceAim, seconds?: number): void;
    flinch(strength?: number): void;
    stop(): void;
    reset(): void;
}
export function createFace(options?: {seed?: number}): Promise<Face>;

export {};
