type Triple = [number, number, number];
type Vec = readonly [number, number, number] | Float32Array | Float64Array;
export type DynamicsRegion = 'chest' | 'hip' | 'leg' | 'arm' | 'belly';
export interface DynamicsControls {
    neural?: boolean;
    size?: number;
    firmness?: number;
    damping?: number;
    support?: number;
    heavy?: number;
    limbShare?: number;
}
export interface DynamicsBinding extends DynamicsControls {
    region?: DynamicsRegion;
    /** Metres for unit morph weight. */
    span?: number;
}
export interface DynamicsSample extends DynamicsControls {
    /** External drive in bind axes, m/s². */
    acceleration?: Vec;
    /** World position of the sampled patch in metres. Enables motion tracking. */
    position?: Vec;
    restToWorld?: Quat;
    /** Same patch sampled on the moving limb, world metres. Requires position. */
    limbPosition?: Vec;
    /** Thigh direction in anchor bind axes. */
    limb?: Vec;
}
export interface DynamicsOptions { regions?: readonly DynamicsBinding[]; weight?: number }
export interface DynamicsFrame { regions?: readonly DynamicsSample[]; weight?: number }
export interface DynamicsResult {
    displacement: Triple;
    morph: Triple;
    crease: number;
    stretch: number;
    anchorAcceleration: Triple;
}
export interface Dynamics {
    step(dt: number, input?: DynamicsFrame): DynamicsResult[];
    impulse(index: number, deltaVelocity: Vec): void;
    hold(index: number, acceleration: Vec): void;
    clearLoads(index?: number): void;
    reset(index?: number): void;
}
export function createDynamics(options?: DynamicsOptions): Promise<Dynamics>;

type Quat = readonly [number, number, number, number] | Float32Array | Float64Array;
type Hip = {position: Vec; rotation: Quat};
export function seatBindings(options?: {size?: number; heavy?: number}): DynamicsBinding[];
export function seatSamples(joints: {pelvis: {rotation: Quat}; leftHip: Hip; rightHip: Hip},
    halfWidth?: number): DynamicsSample[];

export type InteractionMode = 'orbit' | 'tap' | 'press' | 'push' | 'grab' | 'slap' | 'punch';
export interface InteractionInput {
    index?: number;
    mode?: InteractionMode;
    age?: number;
    held?: boolean;
    restart?: boolean;
    normal?: Vec;
    screenRight?: Vec;
    gesture?: Vec;
    grip?: number;
    force?: number;
    mobility?: number;
    firmness?: number;
    damping?: number;
    support?: number;
}
export interface InteractionResult {
    displacement: Triple;
    velocity: Triple;
    drive: Triple;
    duration: number;
    age: number;
}
export interface InteractionTip { a: Vec; b?: Vec; radius: number; region?: number }
export interface InteractionFinger { a: Triple; b: Triple; radius: number; region: number }
export interface Interaction {
    fingers(input?: {centre?: Vec; outward?: Vec; across?: Vec; spread?: number}): InteractionFinger[];
    pressureKernel(distance: number, radius: number): number;
    pressure(tips: readonly InteractionTip[], position: Vec, normal: Vec, depth: number): Triple;
    pressureField(tips: readonly InteractionTip[], positions: Float32Array, normals: Vec | Float32Array,
        depth: number): Float32Array;
    step(dt: number, input?: InteractionInput): InteractionResult;
    reset(index?: number): void;
}
export function createInteraction(options?: {contacts?: number}): Promise<Interaction>;

export {};
