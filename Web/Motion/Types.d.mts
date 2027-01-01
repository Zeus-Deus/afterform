type V = [number, number, number];
type Q = [number, number, number, number];
type Vec = readonly [number, number, number] | Float32Array | Float64Array;
type Quat = readonly [number, number, number, number] | Float32Array | Float64Array;
type Side = 'left' | 'right';
type Pair<T> = Record<Side, T>;
type Joint = 'pelvis' | 'spine' | 'chest' | 'head' |
    `${Side}${'Hip' | 'Knee' | 'Ankle' | 'Shoulder' | 'Elbow' | 'Hand'}`;
type OptionalJoint = `${Side}Ball`;
export type MotionRig = Record<Joint | `${Side}${'Heel' | 'Toe'}`, Vec> &
    Partial<Record<`${Side}Palm`, Vec>> &
    /** How far the body reaches around each hip joint, in metres. Arms swing around it. Default 0, off. */
    {girth?: number} &
    (Record<OptionalJoint, Vec> | {leftBall?: never; rightBall?: never});
/** World position in metres and world rotation delta from bind, [x,y,z,w]. */
export interface MotionTransform { position: V; rotation: Q; }
export interface MotionStyle {
    swagger?: number; armSwing?: number; bounce?: number; stepLength?: number;
    energy?: number; width?: number; toeOut?: number; lift?: number; patience?: number;
}
export const motionWalks: readonly [
    'Natural', 'Neutral', 'Drunk', 'Old', 'Depressed', 'Proud', 'Angry', 'Zombie', 'Rushed',
    'Heavyset', 'Strutting', 'HandsInPockets', 'LimpLeft', 'March', 'Tiptoe', 'Robot', 'Crouched',
    'ArmsFolded', 'LeanBack', 'WiggleHips', 'SwingShoulders', 'OnPhoneLeft', 'Stiff', 'Monk', 'Heroic', 'Casual'
];
export const motionDances: readonly ['House', 'Salsa'];
export type MotionWalk = typeof motionWalks[number];
export type MotionDance = typeof motionDances[number];
type Blend<T> = {name: T; to?: T; blend?: number; strength?: number};
export interface MotionOptions {
    seed?: number;
    /** Synchronously sample the floor in metres. Also supply the root floor Z in position. */
    terrain?: (x: number, y: number) => number;
    rig?: MotionRig; position?: Vec; yaw?: number; style?: MotionStyle;
}
type Gait = MotionWalk | (Blend<Exclude<MotionWalk, 'Natural'>> & {restless?: number});
type Dance = MotionDance | (Blend<MotionDance> & {
    tempoBpm?: number; beats?: number; freedom?: number; energy?: number; mirror?: boolean;
});
export type MotionInput = ({walk?: Gait; dance?: never} | {dance: Dance; walk?: never}) & {
    /** World position of the floor under the character, not the pelvis. */
    position?: Vec;
    /** Radians. Positive turns from +X towards +Y. */
    yaw?: number;
    /** Carry the planted character by this translation before applying position. */
    shift?: Vec;
    /** Extra head roll, pitch and yaw in radians. */
    nod?: Vec;
    reach?: Partial<Pair<{position: Vec; rotation?: Quat; weight?: number}>>;
};
export interface MotionFoot {
    grounded: boolean; ankle: V; heel: V; toe: V; plant: V; tilt: number;
    /** Grounded sole endpoint closest to its own floor, null while airborne. */
    contact: V | null;
}
export interface MotionPose {
    joints: Record<Joint, MotionTransform> & Partial<Record<OptionalJoint, MotionTransform>>;
    weight: number; dancePhase: number;
    feet: Pair<MotionFoot>; handError: Pair<number>;
    body: V; velocity: V; yaw: number; spin: number; phase: number; amount: number; legError: number;
}
export interface Motion {
    readonly rig: MotionRig;
    readonly legLength: number;
    naturalSpeed(walk?: MotionWalk): number;
    reset(position?: Vec, yaw?: number): void;
    /** Advance by seconds (1e-6 to 0.125). Only position and heading persist. */
    step(dt: number, input?: MotionInput): MotionPose;
}
export function defaultMotionRig(scale?: number): MotionRig & Record<OptionalJoint | `${Side}Palm`, Vec>;
export function createMotion(options?: MotionOptions): Promise<Motion>;

export type MotionFinger = 'thumb' | 'index' | 'middle' | 'ring' | 'little';
export type HandRig = Record<MotionFinger, readonly [Vec, Vec, Vec, Vec]> & {
    wrist: Vec; thickness?: number;
};
export interface HandPropInput {
    position?: Vec; half?: Vec; radius?: number; side?: Vec; up?: Vec; seat?: boolean;
}
export interface HandProp {
    position: V; half: V; radius: number; side: V; up: V; face: V;
}
export interface HandShape {
    curl: Float32Array; swing: number; tuck: number; gather: number;
}
export interface HandPose {
    joints: Record<`${MotionFinger}${1 | 2 | 3}`, MotionTransform>;
    tips: Record<MotionFinger, V>;
    shape: HandShape;
    prop: HandProp | null;
    clearance: Record<MotionFinger, number> | null;
}
export interface HandInput {
    wrist?: {position: Vec; rotation?: Quat}; swing?: number; life?: number; grip?: number;
}
export interface Hand {
    readonly rig: HandRig;
    readonly palm: V; readonly across: V; readonly reach: V;
    reset(): void;
    /** Seat and close on a prop in bind space. Step returns the prop in world space. */
    hold(prop?: HandPropInput): HandProp;
    release(): void;
    setGoal(goal: 'relaxed' | 'open' | {
        curl: readonly number[] | Float32Array | Float64Array; swing?: number; tuck?: number; gather?: number;
    }): void;
    facing(fingers: Vec, knuckles: Vec): Q;
    along(bar: Vec, forearm: Vec, held?: Vec): Q;
    wristFor(world: Vec, inHand: Vec, rotation: Quat): V;
    /** Advance by seconds (1e-6 to 0.125), with an optional solved world wrist. */
    step(dt: number, input?: HandInput): HandPose;
}
export function defaultHandRig(side?: Side, scale?: number): HandRig;
export function createHand(options?: {side?: Side; rig?: HandRig}): Promise<Hand>;

export {};
